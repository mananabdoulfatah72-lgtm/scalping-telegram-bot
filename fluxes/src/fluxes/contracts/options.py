"""Normalised options-exposure snapshot (FederGEX, Phase 2).

The shape follows the structure OBSERVED in real FederGEX responses (2026-12-03, docs/02):
top-level gamma metrics, gamma per strike, Flow and Build trackers (one entry per price level)
and, for SPX and SPY only, per-strike Greeks (``state``). Every value is a :class:`MetricValue`
in canonical names and may be UNAVAILABLE. The raw -> canonical mapping is a versioned file
(``config/mappings``); the snapshot records which version produced it (``mapping_version``).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from fluxes.contracts.market_data import EventHeader
from fluxes.core.enums import Source
from fluxes.core.errors import ContractViolationError
from fluxes.core.metrics import MetricValue

PULSE_KINDS = ("flow", "build")


def _freeze(metrics: Mapping[str, MetricValue], owner: str) -> Mapping[str, MetricValue]:
    for key, metric in metrics.items():
        if key != metric.name:
            raise ContractViolationError(f"{owner}: key {key!r} does not match metric name {metric.name!r}")
    return MappingProxyType(dict(metrics))


def _check_sorted_unique(values: list[float], owner: str) -> None:
    if values != sorted(values) or len(set(values)) != len(values):
        raise ContractViolationError(f"{owner}: strikes must be unique and sorted ascending")


@dataclass(frozen=True, slots=True)
class StrikeExposure:
    """Exposure metrics at one strike, as delivered by the source (e.g. gamma_vol, gamma_oi)."""

    strike: float
    metrics: Mapping[str, MetricValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metrics", _freeze(self.metrics, f"strike {self.strike}"))


@dataclass(frozen=True, slots=True)
class PulseLevel:
    """One price level of a Flow or Build tracker.

    ``price`` is kept as provided. A price of 0 is observed in real responses (one Flow entry in
    every snapshot) and its meaning is not documented: ``has_price`` is False for it.
    """

    price: float
    metrics: Mapping[str, MetricValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metrics", _freeze(self.metrics, f"pulse level {self.price}"))

    @property
    def has_price(self) -> bool:
        return self.price > 0


@dataclass(frozen=True, slots=True)
class PulseState:
    """Flow or Build tracker: net, maxima, add/remove counts and last pulse per price level.

    Add/Remove counts are provider classifications, NOT counts of contracts bought or sold.
    """

    kind: str
    levels: tuple[PulseLevel, ...] = ()

    def __post_init__(self) -> None:
        if self.kind not in PULSE_KINDS:
            raise ContractViolationError(f"unknown pulse kind {self.kind!r}")


@dataclass(frozen=True, slots=True)
class GreekStrike:
    """One strike of a Greek profile: provider value and call/put implied volatility."""

    strike: float
    metrics: Mapping[str, MetricValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metrics", _freeze(self.metrics, f"greek strike {self.strike}"))


@dataclass(frozen=True, slots=True)
class GreekExposure:
    """One block of the provider's ``state`` group, SPX and SPY only: ``delta`` is the delta
    exposure (DEX), ``vanna`` and ``charm`` the vanna and charm exposures (confirmed in writing by
    FederGEX support, 2026-12-04). Values are in the provider's native scale (``declared_units``);
    formulas and sign conventions are not disclosed, so a sign is never read as a direction.

    ``ts_source_ns`` is the provider's own time for this block. It stops advancing when the
    content freezes (observed at the close), which makes it the best freshness evidence.
    """

    greek: str
    ts_source_ns: int | None
    ts_provider_recv_ns: int | None
    min_dte: int | None
    next_min_dte: int | None
    declared_units: str | None
    summary: Mapping[str, MetricValue] = field(default_factory=dict)
    provider_levels: Mapping[str, MetricValue] = field(default_factory=dict)
    strikes: tuple[GreekStrike, ...] = ()

    def __post_init__(self) -> None:
        if not self.greek:
            raise ContractViolationError("a greek block needs a name")
        object.__setattr__(self, "summary", _freeze(self.summary, f"{self.greek} summary"))
        object.__setattr__(self, "provider_levels", _freeze(self.provider_levels, f"{self.greek} levels"))
        _check_sorted_unique([s.strike for s in self.strikes], f"greek {self.greek}")


@dataclass(frozen=True, slots=True)
class OptionsExposureSnapshot:
    header: EventHeader
    """``ts_source_ns``: the provider's snapshot time (``timestamp``) when present."""
    underlying: str
    mapping_version: str
    metrics: Mapping[str, MetricValue]
    strikes: tuple[StrikeExposure, ...]
    flow: PulseState | None
    build: PulseState | None
    limitations: tuple[str, ...]
    """Known analytical limitations of the source, carried WITH the data (spec 3.1)."""
    greeks: Mapping[str, GreekExposure] = field(default_factory=dict)
    provider_status: str | None = None
    """Status announced by the provider (``live``, ``stale``): NOT proof of new information."""
    session_id: str | None = None
    fetched_at_ns: int | None = None
    provider_age_ms: int | None = None
    content_sha256: str = ""
    """Fingerprint of the content without the fields that change at every response
    (mapping ``volatile_paths``): equal fingerprints mean no new information."""

    def __post_init__(self) -> None:
        if self.header.source is not Source.FEDERGEX:
            raise ContractViolationError("an options exposure snapshot comes from FEDERGEX")
        if not self.mapping_version:
            raise ContractViolationError("mapping_version is mandatory (confirmed raw->canonical mapping)")
        if not self.limitations:
            raise ContractViolationError("source limitations must travel with the snapshot")
        if self.flow is not None and self.flow.kind != "flow":
            raise ContractViolationError("the flow tracker must be of kind 'flow'")
        if self.build is not None and self.build.kind != "build":
            raise ContractViolationError("the build tracker must be of kind 'build'")
        object.__setattr__(self, "metrics", _freeze(self.metrics, f"snapshot {self.header.event_id}"))
        _check_sorted_unique([s.strike for s in self.strikes], f"snapshot {self.header.event_id}")
        for name, greek in self.greeks.items():
            if name != greek.greek:
                raise ContractViolationError(f"greek key {name!r} does not match block {greek.greek!r}")
        object.__setattr__(self, "greeks", MappingProxyType(dict(self.greeks)))

    @property
    def unavailable_metrics(self) -> tuple[str, ...]:
        return tuple(name for name, metric in self.metrics.items() if not metric.usable)
