"""Risk-assessment contract (section 11).

The risk controller is independent from detection. Its verdict always takes precedence:
a RISK_REJECTED turns any candidate into NO_TRADE, whatever the quality of the signal.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Final

from fluxes.contracts.scenario import CANDIDATE_STATUSES
from fluxes.core.enums import RiskVerdict, ScenarioStatus
from fluxes.core.errors import ContractViolationError


class RiskCheckName(StrEnum):
    POLICY_COMPLETENESS = "POLICY_COMPLETENESS"
    POLICY_VERIFICATION = "POLICY_VERIFICATION"
    DATA_INTEGRITY = "DATA_INTEGRITY"
    TRAILING_DRAWDOWN = "TRAILING_DRAWDOWN"
    DAILY_LOSS = "DAILY_LOSS"
    MAX_RISK_PER_TRADE = "MAX_RISK_PER_TRADE"
    CONTRACT_SIZE = "CONTRACT_SIZE"
    SESSION = "SESSION"
    CONSECUTIVE_LOSSES = "CONSECUTIVE_LOSSES"
    EMERGENCY_MARGIN = "EMERGENCY_MARGIN"


MANDATORY_CHECKS: Final = frozenset(
    {
        RiskCheckName.POLICY_COMPLETENESS,
        RiskCheckName.POLICY_VERIFICATION,
        RiskCheckName.DATA_INTEGRITY,
        RiskCheckName.TRAILING_DRAWDOWN,
        RiskCheckName.DAILY_LOSS,
        RiskCheckName.MAX_RISK_PER_TRADE,
        RiskCheckName.CONTRACT_SIZE,
        RiskCheckName.SESSION,
    }
)

_SEVERITY: Final = {
    RiskVerdict.RISK_ACCEPTABLE: 0,
    RiskVerdict.RISK_WARNING: 1,
    RiskVerdict.RISK_REJECTED: 2,
}


def combine_verdicts(verdicts: Iterable[RiskVerdict]) -> RiskVerdict:
    """Worst verdict wins. No verdict at all means REJECTED (fail-closed)."""
    worst: RiskVerdict | None = None
    for verdict in verdicts:
        if worst is None or _SEVERITY[verdict] > _SEVERITY[worst]:
            worst = verdict
    return RiskVerdict.RISK_REJECTED if worst is None else worst


@dataclass(frozen=True, slots=True)
class RiskCheck:
    name: RiskCheckName
    verdict: RiskVerdict
    reason: str

    def __post_init__(self) -> None:
        if not self.reason:
            raise ContractViolationError(f"risk check {self.name} must explain its verdict")


@dataclass(frozen=True, slots=True)
class RiskAssessment:
    assessment_id: str
    scenario_id: str
    ts_ns: int
    policy_id: str
    policy_hash: str
    checks: tuple[RiskCheck, ...]
    risk_ticks: int | None = None
    risk_usd: Decimal | None = None
    costs_usd: Decimal | None = None
    reward_risk_net: Decimal | None = None

    def __post_init__(self) -> None:
        if not self.assessment_id or not self.scenario_id or not self.policy_id or not self.policy_hash:
            raise ContractViolationError("assessment, scenario and policy identifiers are mandatory")
        present = {check.name for check in self.checks}
        missing = MANDATORY_CHECKS - present
        if missing:
            raise ContractViolationError(f"risk assessment is missing mandatory checks {sorted(missing)}")
        if len(present) != len(self.checks):
            raise ContractViolationError("each risk check may appear only once")

    @property
    def verdict(self) -> RiskVerdict:
        return combine_verdicts(check.verdict for check in self.checks)


def apply_risk_precedence(status: ScenarioStatus, verdict: RiskVerdict) -> ScenarioStatus:
    """A rejected risk always overrides a bullish or bearish candidate (spec 11)."""
    if verdict is RiskVerdict.RISK_REJECTED and status in CANDIDATE_STATUSES:
        return ScenarioStatus.NO_TRADE
    return status
