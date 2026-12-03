"""Evidence: one observable fact (or its absence) classified against a hypothesis."""

from __future__ import annotations

from dataclasses import dataclass

from fluxes.core.enums import AnalysisLayer, EvidenceClass
from fluxes.core.errors import ContractViolationError
from fluxes.core.metrics import MetricValue

_DIRECTIONAL = (EvidenceClass.SUPPORTING, EvidenceClass.CONTRADICTING)


@dataclass(frozen=True, slots=True)
class Evidence:
    """A classified piece of evidence, with the metrics and raw records that justify it.

    SUPPORTING and CONTRADICTING evidence must rest on at least one usable metric: an
    unverifiable statement can only be NEUTRAL, INSUFFICIENT or INVALID.
    """

    evidence_id: str
    layer: AnalysisLayer
    claim: str
    classification: EvidenceClass
    reason: str
    ts_ns: int
    metrics: tuple[MetricValue, ...] = ()
    raw_refs: tuple[str, ...] = ()
    observed_fact: bool = True
    """False when the evidence is an interpretation (e.g. 'potential absorption'), not a direct
    observation. Interpretations are always displayed as such (spec 4.4 C)."""

    def __post_init__(self) -> None:
        if not self.evidence_id or not self.claim or not self.reason:
            raise ContractViolationError("evidence needs an id, a claim and a reason")
        if self.classification in _DIRECTIONAL:
            if not self.metrics:
                raise ContractViolationError(
                    f"{self.evidence_id}: {self.classification} evidence needs metrics"
                )
            unusable = [m.name for m in self.metrics if not m.usable]
            if unusable:
                raise ContractViolationError(
                    f"{self.evidence_id}: {self.classification} evidence cannot rest on "
                    f"unusable metrics {unusable}"
                )
