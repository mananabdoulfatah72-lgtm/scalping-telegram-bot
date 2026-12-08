"""Shared machinery of the options engines v1 (spec 4.1 Options Intelligence, 4.2 Gamma Dynamics, 4.3 Greeks
Intelligence) on the FederGEX snapshots of one channel (SPX, SPY).

Rules, units and limits: docs/formulas/options_v1.md (``FORMULA_ID``). Parameters: config/options.yaml
(starting values, NOT statistically validated).

* A measure is a series with one value per minute of the regular session (09:30-16:00 New York): the
  value of the last usable snapshot received before the end of the minute, if it is not older than the
  maximum age of config/sources/federgex.yaml. Otherwise the minute has no value, with its reason:
  nothing is ever computed from stale data.
* No absolute threshold. A change over a horizon is ranked by its size among the changes of the same
  measure, over the same horizon, at the same minutes (+/- ``reference.minutes``) of the previous
  sessions of the same channel: SIGNIFICANT from the ``significant`` quantile, NOT SIGNIFICANT below,
  UNDETERMINED with fewer than ``min_values`` reference values. A level is ranked the same way:
  unusually low or high outside the ``unusual`` quantiles.
* The day profile (every known minute value, the pulse amounts) is the reference of the following
  sessions only.

Pure: the clock is never read.
"""

from __future__ import annotations

import bisect
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from types import MappingProxyType
from typing import Any, Final

from fluxes.config.models import OptionsQuantiles
from fluxes.core.errors import ContractViolationError
from fluxes.core.units import Unit

FORMULA_ID: Final = "options_v1"
"""Every computed value references docs/formulas/options_v1.md."""
UNDETERMINED: Final = "INDETERMINE"
SINCE_OPEN: Final = "seance"
"""Horizon of the change since the value of the first minute of the regular session."""
UNDERLYING: Final = "UNDERLYING"
"""Unit marker of a price level: index points for SPX, dollars for SPY (mapping ``underlying_units``)."""

SIGNIFICANT: Final = "SIGNIFICATIVE"
NOT_SIGNIFICANT: Final = "NON_SIGNIFICATIVE"
UNUSUALLY_LOW: Final = "INHABITUELLEMENT_BAS"
USUAL: Final = "HABITUEL"
UNUSUALLY_HIGH: Final = "INHABITUELLEMENT_HAUT"

LABEL_FR: Final[Mapping[str, str]] = MappingProxyType(
    {
        SIGNIFICANT: "significative",
        NOT_SIGNIFICANT: "non significative",
        UNUSUALLY_LOW: "inhabituellement bas",
        USUAL: "habituel",
        UNUSUALLY_HIGH: "inhabituellement haut",
        UNDETERMINED: "indéterminé",
    }
)


class RankKind(StrEnum):
    VARIATION = "VARIATION"
    """The size of its change over each horizon is ranked."""
    NIVEAU = "NIVEAU"
    """Its level is ranked: unusually low or high."""
    AUCUN = "AUCUN"
    """Kept in the states and the day profile, never ranked."""


@dataclass(frozen=True, slots=True)
class SeriesSpec:
    """One measure of an engine, with one value per minute of the regular session."""

    name: str
    engine: str
    """``options`` (4.1), ``gamma`` (4.2) or ``greeks`` (4.3)."""
    label: str
    """French name, as printed."""
    unit: str
    """A :class:`Unit` value, or ``UNDERLYING`` for a price level of the channel."""
    rank: RankKind = RankKind.AUCUN
    code: str = ""
    """Code of its events (``VARIATION_<code>_<horizon>``, ``INHABITUEL_<code>_<side>``); empty: none."""
    sides: frozenset[str] = frozenset({UNUSUALLY_LOW, UNUSUALLY_HIGH})
    """NIVEAU: the unusual sides that give an event."""
    provided: bool = False
    """The value is the provider's, as sent (else FLUXES computed it from provider values)."""

    def unit_for(self, underlying: Unit) -> Unit:
        return underlying if self.unit == UNDERLYING else Unit(self.unit)


@dataclass(frozen=True, slots=True)
class Reading:
    """The value of a measure at the end of a minute, or why it has none."""

    value: float | None
    reason: str | None = None
    ref: str | None = None
    """Raw reference of the snapshot the value comes from."""

    def __post_init__(self) -> None:
        if (self.value is None) == (self.reason is None):
            raise ContractViolationError("a reading has either a value or the reason why it has none")


@dataclass(frozen=True, slots=True)
class SeriesRank:
    """Where a change (VARIATION) or a level (NIVEAU) stands among its reference values."""

    series: str
    horizon: str | None
    """``5min``, ``15min``, ``seance`` for a change; None for a level."""
    value: float | None
    """Signed change, or the level."""
    rank: float | None
    """Percentile rank in [0, 1] of the size of the change, or of the level."""
    label: str
    reference_values: int
    reference_sessions: int
    reason: str | None = None
    """Why the label is UNDETERMINED."""
    base_minute: int | None = None
    """For a change: the minute it is measured from."""


def horizon_name(minutes: int | None) -> str:
    return SINCE_OPEN if minutes is None else f"{minutes}min"


def percentile(ordered: Sequence[float], value: float) -> float:
    """(values below + half the equal ones) / size, ``ordered`` sorted ascending."""
    below = bisect.bisect_left(ordered, value)
    equal = bisect.bisect_right(ordered, value) - below
    return (below + 0.5 * equal) / len(ordered)


# ================================================================================ day profiles
def _pairs(raw: Any, what: str) -> tuple[tuple[int, float], ...]:
    out: list[tuple[int, float]] = []
    for item in raw:
        minute, value = item
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ContractViolationError(f"{what} : valeur non numérique {value!r}")
        out.append((int(minute), float(value)))
    return tuple(out)


@dataclass(frozen=True, slots=True)
class OptionsDayProfile:
    """The known minute values of one channel's session, its pulse amounts and the measured update
    cadences: the reference of the following sessions of that channel."""

    channel: str
    trading_day: date
    minutes: int
    """Minutes of the regular session (390 from 09:30 to 16:00)."""
    series: Mapping[str, tuple[tuple[int, float], ...]]
    """Measure -> (minute, value) for the known minutes only."""
    pulses: Mapping[str, tuple[tuple[int, float], ...]] = field(default_factory=dict)
    """Tracker (flow, build) -> (minute, amount) of every new pulse seen."""
    cadence: Mapping[str, Mapping[str, float]] = field(default_factory=dict)
    """Family (gamma, delta, vanna, charm) -> count, median and 90th percentile of the update intervals."""

    def __post_init__(self) -> None:
        object.__setattr__(self, "series", MappingProxyType(dict(self.series)))
        object.__setattr__(self, "pulses", MappingProxyType(dict(self.pulses)))
        object.__setattr__(
            self, "cadence", MappingProxyType({k: MappingProxyType(dict(v)) for k, v in self.cadence.items()})
        )

    @property
    def values(self) -> int:
        """Known values: the fuller of two profiles of a day is kept."""
        return sum(len(v) for v in self.series.values()) + sum(len(p) for p in self.pulses.values())

    def column(self, name: str) -> list[float | None]:
        out: list[float | None] = [None] * self.minutes
        for minute, value in self.series.get(name, ()):
            if 0 <= minute < self.minutes:
                out[minute] = value
        return out

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "profil_options",
            "formule": FORMULA_ID,
            "canal": self.channel,
            "journee": self.trading_day.isoformat(),
            "minutes_seance": self.minutes,
            "series": {name: [list(p) for p in pairs] for name, pairs in sorted(self.series.items())},
            "impulsions": {name: [list(p) for p in pairs] for name, pairs in sorted(self.pulses.items())},
            "cadence": {name: dict(stats) for name, stats in sorted(self.cadence.items())},
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> OptionsDayProfile:
        if data.get("type") != "profil_options" or data.get("formule") != FORMULA_ID:
            raise ContractViolationError("pas un profil options options_v1")
        minutes = int(data["minutes_seance"])
        if not 1 <= minutes <= 24 * 60:
            raise ContractViolationError(f"minutes de séance invalides : {minutes}")
        return cls(
            channel=str(data["canal"]),
            trading_day=date.fromisoformat(str(data["journee"])),
            minutes=minutes,
            series={str(k): _pairs(v, str(k)) for k, v in data["series"].items()},
            pulses={str(k): _pairs(v, str(k)) for k, v in data.get("impulsions", {}).items()},
            cadence={
                str(k): {str(n): float(x) for n, x in v.items()} for k, v in data.get("cadence", {}).items()
            },
        )


# =================================================================================== reference
class Reference:
    """The previous sessions of one channel, by minute of the regular session (read once per day)."""

    def __init__(self, profiles: Sequence[OptionsDayProfile], minutes: int, window: int) -> None:
        self.profiles = tuple(p for p in profiles if p.minutes == minutes)
        self.sessions = len(self.profiles)
        self.minutes = minutes
        self.window = window
        self._columns: dict[str, list[list[float | None]]] = {}
        self._pulses: dict[str, list[list[tuple[int, float]]]] = {}
        self._pulse_cache: dict[tuple[str, int], tuple[list[float], int]] = {}

    def _span(self, minute: int) -> range:
        return range(max(0, minute - self.window), min(self.minutes, minute + self.window + 1))

    def _column(self, name: str) -> list[list[float | None]]:
        columns = self._columns.get(name)
        if columns is None:
            columns = self._columns[name] = [p.column(name) for p in self.profiles]
        return columns

    def changes(self, name: str, minute: int, horizon: int | None) -> tuple[list[float], int]:
        """Sizes of the changes of ``name`` over ``horizon`` minutes (None: since the first minute),
        ending at the minutes around ``minute``, in each previous session; and how many sessions gave
        at least one."""
        out: list[float] = []
        used = 0
        for column in self._column(name):
            before = len(out)
            for m in self._span(minute):
                base = 0 if horizon is None else m - horizon
                if base < 0 or base >= m:
                    continue
                now, then = column[m], column[base]
                if now is not None and then is not None:
                    out.append(abs(now - then))
            used += len(out) > before
        return out, used

    def levels(self, name: str, minute: int) -> tuple[list[float], int]:
        out: list[float] = []
        used = 0
        for column in self._column(name):
            before = len(out)
            out.extend(v for m in self._span(minute) if (v := column[m]) is not None)
            used += len(out) > before
        return out, used

    def pulse_amounts(self, tracker: str, minute: int) -> tuple[list[float], int]:
        """Sorted amounts of the pulses of ``tracker`` around ``minute`` in the previous sessions."""
        key = (tracker, minute)
        cached = self._pulse_cache.get(key)
        if cached is not None:
            return cached
        by_minute = self._pulses.get(tracker)
        if by_minute is None:
            by_minute = [[] for _ in range(self.minutes)]
            for index, profile in enumerate(self.profiles):
                for m, amount in profile.pulses.get(tracker, ()):
                    if 0 <= m < self.minutes:
                        by_minute[m].append((index, amount))
            self._pulses[tracker] = by_minute
        values: list[float] = []
        sessions: set[int] = set()
        for m in self._span(minute):
            for index, amount in by_minute[m]:
                values.append(amount)
                sessions.add(index)
        values.sort()
        result = (values, len(sessions))
        self._pulse_cache[key] = result
        return result


def _insufficient(count: int, sessions: int, minimum: int) -> str:
    return (
        f"référence insuffisante : {count} valeur(s) de {sessions} séance(s) précédente(s) aux mêmes "
        f"heures (minimum {minimum})"
    )


def rank_change(
    reference: Reference,
    spec: SeriesSpec,
    minute: int,
    horizon: int | None,
    change: float | None,
    why: str | None,
    quantiles: OptionsQuantiles,
    min_values: int,
    base_minute: int | None,
) -> SeriesRank:
    name = horizon_name(horizon)
    if change is None:
        return SeriesRank(spec.name, name, None, None, UNDETERMINED, 0, 0, why or "variation inconnue")
    sample, sessions = reference.changes(spec.name, minute, horizon)
    if len(sample) < min_values:
        reason = _insufficient(len(sample), sessions, min_values)
        return SeriesRank(
            spec.name, name, change, None, UNDETERMINED, len(sample), sessions, reason, base_minute
        )
    sample.sort()
    rank = percentile(sample, abs(change))
    label = SIGNIFICANT if rank >= quantiles.significant else NOT_SIGNIFICANT
    return SeriesRank(spec.name, name, change, rank, label, len(sample), sessions, None, base_minute)


def rank_level(
    reference: Reference,
    spec: SeriesSpec,
    minute: int,
    level: float | None,
    why: str | None,
    quantiles: OptionsQuantiles,
    min_values: int,
) -> SeriesRank:
    if level is None:
        return SeriesRank(spec.name, None, None, None, UNDETERMINED, 0, 0, why or "valeur inconnue")
    sample, sessions = reference.levels(spec.name, minute)
    if len(sample) < min_values:
        return SeriesRank(
            spec.name, None, level, None, UNDETERMINED, len(sample), sessions,
            _insufficient(len(sample), sessions, min_values),
        )  # fmt: skip
    sample.sort()
    rank = percentile(sample, level)
    if rank <= quantiles.unusual_low:
        label = UNUSUALLY_LOW
    elif rank >= quantiles.unusual_high:
        label = UNUSUALLY_HIGH
    else:
        label = USUAL
    return SeriesRank(spec.name, None, level, rank, label, len(sample), sessions)
