"""Events of the options engines v1 (spec 4.1 to 4.3) and the facts they keep.

Every event keeps its facts (the provider values it rests on, as delivered, and what FLUXES computed
from them) and the raw references of the snapshots behind it (spec: « chaque événement doit conserver ses
données brutes justificatives »). Its ``sens`` is the way the measure or the level moved, never a market
direction: the sign conventions of the provider are not disclosed. Nothing is statistically validated.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import Final

from fluxes.contracts.events import NOT_VALIDATED, Nature, Sens
from fluxes.core.enums import Provenance, QualityStatus, Source
from fluxes.core.metrics import MetricValue
from fluxes.core.time import ns_to_zone
from fluxes.core.units import Unit
from fluxes.options.series import FORMULA_ID

ENGINES: Final = ("options", "gamma", "greeks")
ENGINE_FR: Final[Mapping[str, str]] = MappingProxyType(
    {"options": "OPTIONS", "gamma": "GAMMA", "greeks": "GREEKS"}
)
"""Engine names as printed: 4.1 Options Intelligence, 4.2 Gamma Dynamics, 4.3 Greeks Intelligence."""
ENGINE_SPEC: Final[Mapping[str, str]] = MappingProxyType({"options": "4.1", "gamma": "4.2", "greeks": "4.3"})


class OptionsFamily(StrEnum):
    CROISEMENT = "CROISEMENT"
    """The spot of the channel crossed a level of the provider (zero gamma, major levels)."""
    NIVEAU_DEPLACE = "NIVEAU_DEPLACE"
    """A major gamma level of the provider moved to another price."""
    SIGNE = "SIGNE"
    """The sign of a net exposure changed (provider convention, never read as a direction)."""
    VARIATION = "VARIATION"
    """A significant change of a measure over a horizon."""
    INHABITUEL = "INHABITUEL"
    """An unusually low or high level of a measure."""
    PULSATION = "PULSATION"
    """A Flow or Build pulse of unusual amount, classified Add or Remove by the provider."""
    EXTREME_DEPLACE = "EXTREME_DEPLACE"
    """The strike of the largest positive or negative value of a Greek profile moved."""


@dataclass(frozen=True, slots=True)
class OptionsEvent:
    event_id: str
    engine: str
    family: OptionsFamily
    code: str
    nature: Nature
    channel: str
    at_ns: int
    """Receipt time (PC clock) from which it is known: its snapshot's, or the end of its minute."""
    text: str
    """French statement; provider values in their own scale, levels in the channel's price scale."""
    facts: tuple[MetricValue, ...]
    parameters: Mapping[str, float | int | str]
    raw_refs: tuple[str, ...]
    """Raw responses it rests on (archive references): replayable byte for byte."""
    quality: QualityStatus = QualityStatus.OK
    reasons: tuple[str, ...] = ()
    sens: Sens | None = None
    """Way the measure or the level moved (HAUSSE, BAISSE); None for a sign or a classification."""
    from_minute: bool = False
    """Given by the close of a minute (changes, unusual levels), not by a snapshot."""
    validation: str = NOT_VALIDATED
    extra: Mapping[str, float | int | str | None] = field(default_factory=dict)

    @property
    def kind(self) -> str:
        return f"{self.family.value}_{self.code}"


def provider_fact(
    name: str, value: float | int | bool, unit: Unit, at_ns: int, source_ns: int | None, ref: str
) -> MetricValue:
    """A value as the provider sent it (its own scale for exposures, the channel's price scale for levels)."""
    return MetricValue(
        name=name,
        value=value,
        unit=unit,
        provenance=Provenance.SOURCE_PROVIDED,
        source=Source.FEDERGEX,
        ts_computed_ns=at_ns,
        ts_event_ns=source_ns,
        input_refs=(ref,),
        quality=QualityStatus.OK,
    )


def computed_fact(
    name: str, value: float | int, unit: Unit, at_ns: int, refs: tuple[str, ...]
) -> MetricValue:
    """A value FLUXES computed from provider values (docs/formulas/options_v1.md)."""
    return MetricValue(
        name=name,
        value=value,
        unit=unit,
        provenance=Provenance.INTERNALLY_CALCULATED,
        source=Source.FLUXES,
        ts_computed_ns=at_ns,
        ts_event_ns=at_ns,
        formula_id=FORMULA_ID,
        input_refs=refs,
        quality=QualityStatus.OK,
    )


class EventIds:
    """Event identifiers of one channel: <channel>-<UTC time>-<kind>-<sequence>."""

    def __init__(self, channel: str) -> None:
        self.channel = channel
        self._sequence = 0

    def next(self, at_ns: int, kind: str) -> str:
        self._sequence += 1
        return f"{self.channel}-{ns_to_zone(at_ns, 'UTC'):%Y%m%dT%H%M%S}Z-{kind}-{self._sequence}"


def make_event(
    ids: EventIds,
    *,
    engine: str,
    family: OptionsFamily,
    code: str,
    at_ns: int,
    text: str,
    facts: tuple[MetricValue, ...],
    parameters: Mapping[str, float | int | str],
    raw_refs: tuple[str, ...],
    sens: Sens | None = None,
    nature: Nature = Nature.FAIT_OBSERVE,
    from_minute: bool = False,
    extra: Mapping[str, float | int | str | None] | None = None,
) -> OptionsEvent:
    kind = f"{family.value}_{code}"
    return OptionsEvent(
        event_id=ids.next(at_ns, kind),
        engine=engine,
        family=family,
        code=code,
        nature=nature,
        channel=ids.channel,
        at_ns=at_ns,
        text=text,
        facts=facts,
        parameters=MappingProxyType(dict(parameters)),
        raw_refs=tuple(dict.fromkeys(r for r in raw_refs if r)),
        sens=sens,
        from_minute=from_minute,
        extra=MappingProxyType(dict(extra or {})),
    )


def way(move: float | None) -> Sens | None:
    """HAUSSE or BAISSE for a move of a measure or a level; None when nil or unknown."""
    if not move:
        return None
    return Sens.HAUSSE if move > 0 else Sens.BAISSE
