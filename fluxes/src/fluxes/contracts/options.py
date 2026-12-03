"""Normalised options-exposure snapshot (FederGEX, Phase 2).

The real FederGEX JSON structure is NOT known yet. This contract is therefore expressed in
canonical metric names, each a :class:`MetricValue` that may be UNAVAILABLE. The mapping
from raw JSON paths to canonical names is a versioned file written only after inspecting
real payloads (``mapping_version``); no structure is assumed in code.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from fluxes.contracts.market_data import EventHeader
from fluxes.core.enums import Source
from fluxes.core.errors import ContractViolationError
from fluxes.core.metrics import MetricValue


def _freeze(metrics: Mapping[str, MetricValue], owner: str) -> Mapping[str, MetricValue]:
    for key, metric in metrics.items():
        if key != metric.name:
            raise ContractViolationError(f"{owner}: key {key!r} does not match metric name {metric.name!r}")
    return MappingProxyType(dict(metrics))


@dataclass(frozen=True, slots=True)
class StrikeExposure:
    """Exposure metrics at one strike, as delivered by the source (e.g. gammaVol, gammaOi)."""

    strike: float
    metrics: Mapping[str, MetricValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metrics", _freeze(self.metrics, f"strike {self.strike}"))


@dataclass(frozen=True, slots=True)
class PulseState:
    """State of a Flow or Build tracker (price, net, maxPos, maxNeg, add/remove counts, last pulse).

    Add/Remove counts are provider classifications, NOT counts of contracts bought or sold.
    """

    kind: str
    metrics: Mapping[str, MetricValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.kind not in ("flow", "build"):
            raise ContractViolationError(f"unknown pulse kind {self.kind!r}")
        object.__setattr__(self, "metrics", _freeze(self.metrics, self.kind))


@dataclass(frozen=True, slots=True)
class OptionsExposureSnapshot:
    header: EventHeader
    underlying: str
    mapping_version: str
    metrics: Mapping[str, MetricValue]
    strikes: tuple[StrikeExposure, ...]
    flow: PulseState | None
    build: PulseState | None
    limitations: tuple[str, ...]
    """Known analytical limitations of the source, carried WITH the data (spec 3.1)."""

    def __post_init__(self) -> None:
        if self.header.source is not Source.FEDERGEX:
            raise ContractViolationError("an options exposure snapshot comes from FEDERGEX")
        if not self.mapping_version:
            raise ContractViolationError("mapping_version is mandatory (confirmed raw->canonical mapping)")
        if not self.limitations:
            raise ContractViolationError("source limitations must travel with the snapshot")
        object.__setattr__(self, "metrics", _freeze(self.metrics, f"snapshot {self.header.event_id}"))
        strikes = [s.strike for s in self.strikes]
        if strikes != sorted(strikes) or len(set(strikes)) != len(strikes):
            raise ContractViolationError("strikes must be unique and sorted ascending")

    @property
    def unavailable_metrics(self) -> tuple[str, ...]:
        return tuple(name for name, metric in self.metrics.items() if not metric.usable)
