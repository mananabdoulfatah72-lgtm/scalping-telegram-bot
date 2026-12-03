"""Data-quality assessments and gate decisions (section 8)."""

from __future__ import annotations

from dataclasses import dataclass

from fluxes.core.enums import QualityStatus
from fluxes.core.errors import ContractViolationError


@dataclass(frozen=True, slots=True)
class QualityAssessment:
    """Health of one feed (or derived feature) at one instant. Anything but OK explains itself."""

    feed_id: str
    status: QualityStatus
    ts_evaluated_ns: int
    reasons: tuple[str, ...] = ()
    age_ns: int | None = None

    def __post_init__(self) -> None:
        if not self.feed_id:
            raise ContractViolationError("feed_id is mandatory")
        if self.status is not QualityStatus.OK and not self.reasons:
            raise ContractViolationError(f"{self.feed_id}: status {self.status} requires a reason")


@dataclass(frozen=True, slots=True)
class GateDecision:
    """Whether an analysis may run given the state of the feeds it depends on."""

    allowed: bool
    required: tuple[str, ...]
    blocking: tuple[QualityAssessment, ...]
    degraded: tuple[QualityAssessment, ...]
    reasons: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.allowed and self.blocking:
            raise ContractViolationError("a gate cannot allow an analysis while feeds are blocking")
        if not self.allowed and not self.reasons:
            raise ContractViolationError("a closed gate must state why")
