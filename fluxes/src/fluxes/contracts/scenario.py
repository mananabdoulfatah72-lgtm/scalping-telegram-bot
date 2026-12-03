"""Scenario contract (section 7): every field the specification requires, with invariants.

Key rule encoded here: a LONG/SHORT *candidate* can only come from a configuration whose
edge has been VALIDATED out of sample. Anything else is RESEARCH_ONLY (spec 5.5).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from fluxes.contracts.evidence import Evidence
from fluxes.contracts.quality import QualityAssessment
from fluxes.core.enums import Direction, EvidenceClass, Horizon, ScenarioStatus, ValidationStatus
from fluxes.core.errors import ContractViolationError

CANDIDATE_STATUSES = (ScenarioStatus.LONG_CANDIDATE, ScenarioStatus.SHORT_CANDIDATE)


@dataclass(frozen=True, slots=True)
class CostAssumptions:
    """Costs assumed when estimating a scenario (one reference model for every horizon)."""

    cost_model_id: str
    commission_round_turn_usd: Decimal
    slippage_ticks_entry: Decimal
    slippage_ticks_exit: Decimal

    def __post_init__(self) -> None:
        if not self.cost_model_id:
            raise ContractViolationError("cost_model_id is mandatory")
        for name in ("commission_round_turn_usd", "slippage_ticks_entry", "slippage_ticks_exit"):
            value: Decimal = getattr(self, name)
            if not value.is_finite() or value < 0:
                raise ContractViolationError(f"{name} must be a finite non-negative Decimal")


@dataclass(frozen=True, slots=True)
class TradePlan:
    """How a scenario would be traded MANUALLY. FLUXES never transmits it anywhere."""

    direction: Direction
    trigger: str
    invalidation: str
    entry_method: str
    stop_method: str
    target_method: str
    entry_reference_ticks: int
    stop_ticks: int
    target_ticks: int
    contracts: int

    def __post_init__(self) -> None:
        texts = (self.trigger, self.invalidation, self.entry_method, self.stop_method, self.target_method)
        if not all(texts):
            raise ContractViolationError("trigger, invalidation and entry/stop/target methods are mandatory")
        if self.contracts <= 0:
            raise ContractViolationError("contracts must be positive")
        if self.direction is Direction.LONG:
            ordered = self.stop_ticks < self.entry_reference_ticks < self.target_ticks
        elif self.direction is Direction.SHORT:
            ordered = self.target_ticks < self.entry_reference_ticks < self.stop_ticks
        else:
            raise ContractViolationError("a trade plan needs a LONG or SHORT direction")
        if not ordered:
            raise ContractViolationError(
                f"{self.direction} plan: stop / entry / target are on the wrong sides"
            )

    @property
    def risk_ticks(self) -> int:
        return abs(self.entry_reference_ticks - self.stop_ticks)

    @property
    def reward_ticks(self) -> int:
        return abs(self.target_ticks - self.entry_reference_ticks)


@dataclass(frozen=True, slots=True)
class Scenario:
    scenario_id: str
    ts_ns: int
    instrument: str
    status: ScenarioStatus
    direction: Direction
    decision_reason: str
    evidence: tuple[Evidence, ...] = ()
    data_quality: tuple[QualityAssessment, ...] = ()
    horizon: Horizon | None = None
    regime: str | None = None
    configuration_id: str | None = None
    confidence: ValidationStatus = ValidationStatus.DRAFT
    validation_ref: str | None = None
    plan: TradePlan | None = None
    costs: CostAssumptions | None = None

    def __post_init__(self) -> None:
        if not self.scenario_id or not self.instrument or not self.decision_reason:
            raise ContractViolationError("scenario_id, instrument and decision_reason are mandatory")
        if self.status in CANDIDATE_STATUSES:
            self._check_candidate()
        if self.status is ScenarioStatus.CONTRADICTORY and not (self.supporting and self.contradicting):
            raise ContractViolationError("CONTRADICTORY needs both supporting and contradicting evidence")
        if self.status is ScenarioStatus.INSUFFICIENT_DATA:
            weak_evidence = any(
                e.classification in (EvidenceClass.INSUFFICIENT, EvidenceClass.INVALID) for e in self.evidence
            )
            bad_feed = any(not q.status.usable for q in self.data_quality)
            if not (weak_evidence or bad_feed):
                raise ContractViolationError("INSUFFICIENT_DATA must point to the missing or invalid data")

    def _check_candidate(self) -> None:
        expected = Direction.LONG if self.status is ScenarioStatus.LONG_CANDIDATE else Direction.SHORT
        if self.direction is not expected:
            raise ContractViolationError(f"{self.status} requires direction {expected}")
        missing = [
            name
            for name, value in (
                ("horizon", self.horizon),
                ("plan", self.plan),
                ("costs", self.costs),
                ("configuration_id", self.configuration_id),
                ("validation_ref", self.validation_ref),
            )
            if value is None
        ]
        if missing:
            raise ContractViolationError(f"{self.status} is missing {missing}")
        if self.confidence is not ValidationStatus.VALIDATED:
            raise ContractViolationError(
                f"{self.status} requires a VALIDATED configuration; unvalidated ideas are RESEARCH_ONLY"
            )
        plan = self.plan
        if plan is None:  # already reported above; explicit narrowing without assert
            raise ContractViolationError(f"{self.status} is missing a plan")
        if plan.direction is not self.direction:
            raise ContractViolationError("plan direction differs from scenario direction")
        if not self.supporting:
            raise ContractViolationError(f"{self.status} needs at least one SUPPORTING evidence")
        if not self.data_quality:
            raise ContractViolationError(f"{self.status} must state the quality of the data it used")
        unusable = [q.feed_id for q in self.data_quality if not q.status.usable]
        if unusable:
            raise ContractViolationError(f"{self.status} cannot rely on unusable feeds {unusable}")

    @property
    def supporting(self) -> tuple[Evidence, ...]:
        return tuple(e for e in self.evidence if e.classification is EvidenceClass.SUPPORTING)

    @property
    def contradicting(self) -> tuple[Evidence, ...]:
        return tuple(e for e in self.evidence if e.classification is EvidenceClass.CONTRADICTING)
