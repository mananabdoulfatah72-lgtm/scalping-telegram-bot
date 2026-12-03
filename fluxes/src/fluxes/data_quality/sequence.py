"""Sequence and ordering monitors: gaps, duplicates, out-of-order events, clock regressions."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from fluxes.contracts.quality import QualityAssessment
from fluxes.core.enums import QualityStatus
from fluxes.core.errors import ContractViolationError


class SequenceEvent(StrEnum):
    FIRST = "FIRST"
    IN_ORDER = "IN_ORDER"
    GAP = "GAP"
    DUPLICATE = "DUPLICATE"
    OUT_OF_ORDER = "OUT_OF_ORDER"


@dataclass(frozen=True, slots=True)
class SequenceObservation:
    event: SequenceEvent
    seq: int
    missing: int = 0


class SequenceMonitor:
    """Source sequence numbers of ONE stream. Call :meth:`reset` after a re-subscription,
    because sequences legitimately restart; never infer a restart silently."""

    def __init__(self, feed_id: str) -> None:
        self.feed_id = feed_id
        self._last: int | None = None
        self._seen_recent: set[int] = set()
        self.gaps = 0
        self.missing_total = 0
        self.duplicates = 0
        self.out_of_order = 0

    def observe(self, seq: int) -> SequenceObservation:
        if seq < 0:
            raise ContractViolationError(f"{self.feed_id}: negative sequence number")
        if self._last is None:
            self._last = seq
            self._remember(seq)
            return SequenceObservation(SequenceEvent.FIRST, seq)
        if seq == self._last + 1:
            self._last = seq
            self._remember(seq)
            return SequenceObservation(SequenceEvent.IN_ORDER, seq)
        if seq > self._last + 1:
            missing = seq - self._last - 1
            self.gaps += 1
            self.missing_total += missing
            self._last = seq
            self._remember(seq)
            return SequenceObservation(SequenceEvent.GAP, seq, missing)
        if seq in self._seen_recent:
            self.duplicates += 1
            return SequenceObservation(SequenceEvent.DUPLICATE, seq)
        self.out_of_order += 1
        self._remember(seq)
        return SequenceObservation(SequenceEvent.OUT_OF_ORDER, seq)

    def _remember(self, seq: int) -> None:
        self._seen_recent.add(seq)
        if len(self._seen_recent) > 4096:
            floor = (self._last or 0) - 2048
            self._seen_recent = {s for s in self._seen_recent if s >= floor}

    def reset(self) -> None:
        self._last = None
        self._seen_recent.clear()
        self.gaps = self.missing_total = self.duplicates = self.out_of_order = 0

    def assessment(
        self, now_ns: int, *, gap_status: QualityStatus = QualityStatus.INVALID
    ) -> QualityAssessment:
        """``gap_status``: INVALID for streams that rebuild state (depth: the book is wrong until
        a new snapshot), DEGRADED for additive streams (trades: totals are incomplete)."""
        reasons: list[str] = []
        status = QualityStatus.OK
        if self._last is None:
            return QualityAssessment(
                self.feed_id, QualityStatus.UNKNOWN, now_ns, ("no sequence observed yet",)
            )
        if self.gaps:
            reasons.append(f"{self.gaps} gap(s), {self.missing_total} missing event(s) since subscription")
            status = gap_status
        if self.out_of_order:
            reasons.append(f"{self.out_of_order} out-of-order event(s)")
            status = gap_status
        if self.duplicates:
            reasons.append(f"{self.duplicates} duplicate(s) ignored")
            if status is QualityStatus.OK:
                status = QualityStatus.DEGRADED
        return QualityAssessment(self.feed_id, status, now_ns, tuple(reasons))


class TimestampOrderMonitor:
    """Detects timestamps that go backwards by more than ``tolerance_ns`` (e.g. a wall-clock step)."""

    def __init__(self, feed_id: str, tolerance_ns: int = 0) -> None:
        self.feed_id = feed_id
        self._tolerance = tolerance_ns
        self._max_seen: int | None = None
        self.regressions = 0
        self.worst_regression_ns = 0

    def observe(self, ts_ns: int) -> bool:
        if self._max_seen is None or ts_ns >= self._max_seen:
            self._max_seen = ts_ns
            return True
        regression = self._max_seen - ts_ns
        if regression <= self._tolerance:
            return True
        self.regressions += 1
        self.worst_regression_ns = max(self.worst_regression_ns, regression)
        return False

    def assessment(self, now_ns: int) -> QualityAssessment:
        if self.regressions:
            return QualityAssessment(
                self.feed_id,
                QualityStatus.DEGRADED,
                now_ns,
                (f"{self.regressions} timestamp regression(s), worst {self.worst_regression_ns} ns",),
            )
        return QualityAssessment(self.feed_id, QualityStatus.OK, now_ns)
