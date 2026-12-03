"""Freshness of a feed, measured from an EXPLICIT reference timestamp (source or receipt)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from fluxes.contracts.quality import QualityAssessment
from fluxes.core.enums import QualityStatus
from fluxes.core.errors import ContractViolationError
from fluxes.core.time import NS_PER_MS


@dataclass(frozen=True, slots=True)
class FreshnessRule:
    feed_id: str
    max_age_ns: int
    reference: Literal["source", "receipt"]
    """'source': age of the information itself (provider timestamp). 'receipt': time since
    FLUXES last received anything (detects silent feeds when no source time exists)."""
    max_future_ns: int = 0
    """Tolerance for timestamps slightly in the future (clock offset between machines)."""

    def __post_init__(self) -> None:
        if self.max_age_ns <= 0 or self.max_future_ns < 0:
            raise ContractViolationError(f"{self.feed_id}: invalid freshness thresholds")


def assess_freshness(
    rule: FreshnessRule, *, now_ns: int, last_source_ts_ns: int | None, last_recv_ts_ns: int | None
) -> QualityAssessment:
    if last_recv_ts_ns is None:
        return QualityAssessment(rule.feed_id, QualityStatus.UNKNOWN, now_ns, ("no data received yet",))
    reference = last_source_ts_ns if rule.reference == "source" else last_recv_ts_ns
    if reference is None:
        return QualityAssessment(
            rule.feed_id,
            QualityStatus.UNKNOWN,
            now_ns,
            ("source timestamp unavailable: freshness cannot be verified",),
        )
    age = now_ns - reference
    if age < -rule.max_future_ns:
        return QualityAssessment(
            rule.feed_id,
            QualityStatus.INVALID,
            now_ns,
            (f"{rule.reference} timestamp {-age / NS_PER_MS:.1f} ms in the future (clock skew?)",),
            age_ns=age,
        )
    if age > rule.max_age_ns:
        return QualityAssessment(
            rule.feed_id,
            QualityStatus.STALE,
            now_ns,
            (f"{rule.reference} age {age / NS_PER_MS:.0f} ms > limit {rule.max_age_ns / NS_PER_MS:.0f} ms",),
            age_ns=age,
        )
    return QualityAssessment(rule.feed_id, QualityStatus.OK, now_ns, age_ns=age)
