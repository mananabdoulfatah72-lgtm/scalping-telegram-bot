"""Quality board (latest assessment per feed) and the fail-closed gate.

An analysis declares the feeds it depends on; the gate opens only if every one of them has
a usable assessment that is recent enough. Fail-closed rules:

* no assessment published for a feed        -> UNKNOWN, blocking;
* assessment older than ``max_assessment_age_ns`` -> blocking (the monitor itself went quiet);
* DEGRADED                                  -> allowed only if ``allow_degraded`` and disclosed;
* an analysis declaring no dependency at all -> blocking (nothing can be vouched for);
* an assessment evaluated AFTER ``now_ns``  -> LookAheadError (replay integrity violation).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from fluxes.contracts.quality import GateDecision, QualityAssessment
from fluxes.core.enums import QualityStatus
from fluxes.core.errors import ContractViolationError, LookAheadError
from fluxes.core.time import NS_PER_MS


class QualityBoard:
    def __init__(self) -> None:
        self._latest: dict[str, QualityAssessment] = {}

    def publish(self, assessment: QualityAssessment) -> None:
        current = self._latest.get(assessment.feed_id)
        if current is not None and assessment.ts_evaluated_ns < current.ts_evaluated_ns:
            return  # an older assessment never overwrites a newer one
        self._latest[assessment.feed_id] = assessment

    def get(self, feed_id: str) -> QualityAssessment | None:
        return self._latest.get(feed_id)

    def snapshot(self) -> Mapping[str, QualityAssessment]:
        return dict(self._latest)

    def gate(
        self,
        required: Iterable[str],
        *,
        now_ns: int,
        max_assessment_age_ns: int,
        allow_degraded: bool = True,
    ) -> GateDecision:
        return evaluate_gate(
            required,
            self._latest,
            now_ns=now_ns,
            max_assessment_age_ns=max_assessment_age_ns,
            allow_degraded=allow_degraded,
        )


def evaluate_gate(
    required: Iterable[str],
    board: Mapping[str, QualityAssessment],
    *,
    now_ns: int,
    max_assessment_age_ns: int,
    allow_degraded: bool = True,
) -> GateDecision:
    if max_assessment_age_ns <= 0:
        raise ContractViolationError("max_assessment_age_ns must be positive")
    required_feeds = tuple(dict.fromkeys(required))
    blocking: list[QualityAssessment] = []
    degraded: list[QualityAssessment] = []
    for feed in required_feeds:
        assessment = board.get(feed)
        if assessment is None:
            blocking.append(
                QualityAssessment(feed, QualityStatus.UNKNOWN, now_ns, ("no quality assessment published",))
            )
            continue
        if assessment.ts_evaluated_ns > now_ns:
            raise LookAheadError(
                f"{feed}: assessment evaluated at {assessment.ts_evaluated_ns} used at {now_ns}"
            )
        age = now_ns - assessment.ts_evaluated_ns
        if age > max_assessment_age_ns:
            blocking.append(
                QualityAssessment(
                    feed,
                    QualityStatus.UNKNOWN,
                    now_ns,
                    (
                        f"last assessment ({assessment.status}) is {age / NS_PER_MS:.0f} ms old "
                        f"> {max_assessment_age_ns / NS_PER_MS:.0f} ms: monitor silent",
                    ),
                )
            )
        elif not assessment.status.usable:
            blocking.append(assessment)
        elif assessment.status is QualityStatus.DEGRADED:
            (degraded if allow_degraded else blocking).append(assessment)
    if not required_feeds:
        blocking.append(
            QualityAssessment(
                "<none>", QualityStatus.UNKNOWN, now_ns, ("analysis declared no data dependency",)
            )
        )
    reasons = tuple(f"{a.feed_id}: {a.status} - {'; '.join(a.reasons)}" for a in (*blocking, *degraded))
    return GateDecision(
        allowed=not blocking,
        required=required_feeds,
        blocking=tuple(blocking),
        degraded=tuple(degraded),
        reasons=reasons,
    )
