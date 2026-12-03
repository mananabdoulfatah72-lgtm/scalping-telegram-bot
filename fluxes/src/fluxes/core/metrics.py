"""Traceable metric values: every number carries its provenance, unit, source and timestamps."""

from __future__ import annotations

import math
from dataclasses import dataclass

from fluxes.core.enums import Provenance, QualityStatus, Source
from fluxes.core.errors import ContractViolationError
from fluxes.core.units import Unit

Scalar = float | int | bool | str

_WITHOUT_VALUE = (Provenance.UNAVAILABLE, Provenance.INVALID)
_COMPUTED = (Provenance.INTERNALLY_CALCULATED, Provenance.MODEL_ESTIMATED)


@dataclass(frozen=True, slots=True)
class MetricValue:
    """One value with everything needed to audit it.

    Invariants (checked at construction, so an invalid metric cannot exist):

    * UNAVAILABLE / INVALID carry no value and must state a reason in ``note``;
    * a value is never NaN or infinite (classify it INVALID instead);
    * SOURCE_PROVIDED values come from an external source and have no formula;
    * INTERNALLY_CALCULATED / MODEL_ESTIMATED values come from FLUXES and reference a
      documented formula (docs/formulas/<formula_id>.md).
    """

    name: str
    value: Scalar | None
    unit: Unit
    provenance: Provenance
    source: Source
    ts_computed_ns: int
    ts_event_ns: int | None = None
    formula_id: str | None = None
    input_refs: tuple[str, ...] = ()
    quality: QualityStatus = QualityStatus.UNKNOWN
    note: str | None = None

    def __post_init__(self) -> None:
        if not self.name:
            raise ContractViolationError("metric name is empty")
        if self.provenance in _WITHOUT_VALUE:
            if self.value is not None:
                raise ContractViolationError(f"{self.name}: {self.provenance} metric must not carry a value")
            if not self.note:
                raise ContractViolationError(f"{self.name}: {self.provenance} metric must state a reason")
        else:
            if self.value is None:
                raise ContractViolationError(
                    f"{self.name}: missing value; use MetricValue.unavailable() to declare absence"
                )
            if isinstance(self.value, float) and not math.isfinite(self.value):
                raise ContractViolationError(f"{self.name}: NaN/inf is never a valid value")
        if self.provenance is Provenance.SOURCE_PROVIDED:
            if self.source in (Source.FLUXES, Source.MANUAL):
                raise ContractViolationError(f"{self.name}: SOURCE_PROVIDED requires an external source")
            if self.formula_id is not None:
                raise ContractViolationError(f"{self.name}: a source-provided value has no formula")
        if self.provenance in _COMPUTED:
            if self.source is not Source.FLUXES:
                raise ContractViolationError(f"{self.name}: computed values must have source FLUXES")
            if not self.formula_id:
                raise ContractViolationError(f"{self.name}: computed values must reference a formula_id")
        if self.provenance is Provenance.INVALID and self.quality is not QualityStatus.INVALID:
            raise ContractViolationError(f"{self.name}: an INVALID metric must have quality INVALID")

    @property
    def usable(self) -> bool:
        """True when the value may enter an analysis: valid provenance, usable quality, known unit."""
        return self.provenance not in _WITHOUT_VALUE and self.quality.usable and self.unit.is_determined

    @classmethod
    def unavailable(
        cls, name: str, unit: Unit, source: Source, ts_computed_ns: int, reason: str
    ) -> MetricValue:
        return cls(
            name=name,
            value=None,
            unit=unit,
            provenance=Provenance.UNAVAILABLE,
            source=source,
            ts_computed_ns=ts_computed_ns,
            note=reason,
        )

    @classmethod
    def invalid(cls, name: str, unit: Unit, source: Source, ts_computed_ns: int, reason: str) -> MetricValue:
        return cls(
            name=name,
            value=None,
            unit=unit,
            provenance=Provenance.INVALID,
            source=source,
            ts_computed_ns=ts_computed_ns,
            quality=QualityStatus.INVALID,
            note=reason,
        )
