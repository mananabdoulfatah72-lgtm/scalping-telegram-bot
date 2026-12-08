"""Volatility & Market Regime v1 (spec 4.6) on the closed order-flow bars of one futures symbol (ES / MES).

Rules, units and limits: docs/formulas/volatility_v1.md (``FORMULA_ID``). Parameters:
config/volatility.yaml (starting values, NOT statistically validated: every event says so).

Measurable features of each bar, read on contiguous complete bars only (a hole or a bar with missing
trades restarts the windows):

* realized volatility over the last ``short_bars`` and ``long_bars`` bars: root mean square of the
  bar-to-bar changes of the close, in ticks;
* volatility trend: short realized volatility / long realized volatility;
* directionality: efficiency ratio of the closes over the short window (|net move| / sum of the
  absolute changes) and the net move itself;
* the volume of the bar.

No feature is compared with an absolute threshold. Each is ranked (percentile rank) among the values of
the same feature at the same time of day (+/- ``reference.minutes``, within the same period of the day) in
the previous sessions of the same instrument, read from the day profiles this engine stores at the end
of each trading day. Below ``reference.min_values`` values, the regime is UNDETERMINED: the first
sessions of an instrument have none. The rank cut points (``quantiles``) give the regimes:

* volatility: low / normal / high;
* volatility trend: contraction / stable / expansion;
* directionality: range / intermediate / directional;
* volume: unusually low / usual / unusually high.

A change of regime is announced once it has held ``confirm_bars`` bars in a row; a directional
expansion when the trend is expanding and the market directional at once; an unusual volume at each
bar. The periods of the day (config/volatility.yaml) are summarised when they end, ranked against the
same period of the previous sessions. Every event keeps its facts. Pure: the clock is never read.
"""

from __future__ import annotations

import bisect
import itertools
import math
from collections import Counter, deque
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from datetime import time as clock_time
from enum import StrEnum
from types import MappingProxyType
from typing import Any, Final, Protocol

from fluxes.config.models import VolatilitySettings
from fluxes.contracts.events import NOT_VALIDATED, Nature, Sens
from fluxes.core.calendar import CmeCalendar
from fluxes.core.enums import Provenance, QualityStatus, Source
from fluxes.core.errors import ContractViolationError
from fluxes.core.instruments import InstrumentSpec
from fluxes.core.metrics import MetricValue
from fluxes.core.time import NS_PER_S, format_ns_iso, ns_to_zone
from fluxes.core.units import Unit

FORMULA_ID: Final = "volatility_v1"
"""Every computed value references docs/formulas/volatility_v1.md."""
NS_PER_MIN: Final = 60 * NS_PER_S
UNDETERMINED: Final = "INDETERMINE"


# ===================================================================================== inputs
class VolatilityBar(Protocol):
    """What the engine reads from a closed bar (``FlowBar`` provides it)."""

    @property
    def symbol(self) -> str: ...
    @property
    def start_ns(self) -> int: ...
    @property
    def end_ns(self) -> int: ...
    @property
    def open_ticks(self) -> int | None: ...
    @property
    def high_ticks(self) -> int | None: ...
    @property
    def low_ticks(self) -> int | None: ...
    @property
    def close_ticks(self) -> int | None: ...
    @property
    def volume(self) -> int: ...
    def price_gaps(self) -> list[str]:
        """Why some trades of the bar may be missing (empty: none is)."""
        ...


class Dimension(StrEnum):
    VOLATILITE = "volatilite"
    TENDANCE = "tendance_volatilite"
    DIRECTIONNALITE = "directionnalite"
    VOLUME = "volume"


LABELS: Final[Mapping[Dimension, tuple[str, str, str]]] = MappingProxyType(
    {
        Dimension.VOLATILITE: ("FAIBLE", "NORMALE", "FORTE"),
        Dimension.TENDANCE: ("CONTRACTION", "STABLE", "EXPANSION"),
        Dimension.DIRECTIONNALITE: ("RANGE", "INTERMEDIAIRE", "DIRECTIONNEL"),
        Dimension.VOLUME: ("FAIBLE", "HABITUEL", "ELEVE"),
    }
)
"""Low, middle and high rank of each dimension's feature among its reference values."""


class VolatilityKind(StrEnum):
    VOLATILITE_FAIBLE = "VOLATILITE_FAIBLE"
    VOLATILITE_NORMALE = "VOLATILITE_NORMALE"
    VOLATILITE_FORTE = "VOLATILITE_FORTE"
    CONTRACTION_VOLATILITE = "CONTRACTION_VOLATILITE"
    VOLATILITE_STABLE = "VOLATILITE_STABLE"
    EXPANSION_VOLATILITE = "EXPANSION_VOLATILITE"
    MARCHE_EN_RANGE = "MARCHE_EN_RANGE"
    MARCHE_INTERMEDIAIRE = "MARCHE_INTERMEDIAIRE"
    MARCHE_DIRECTIONNEL = "MARCHE_DIRECTIONNEL"
    EXPANSION_DIRECTIONNELLE = "EXPANSION_DIRECTIONNELLE"
    """Expanding volatility and a directional market at once."""
    VOLUME_FAIBLE = "VOLUME_FAIBLE"
    VOLUME_ELEVE = "VOLUME_ELEVE"
    PERIODE = "PERIODE"
    """A period of the day ended: its summary, ranked against the same period of previous sessions."""


_REGIME_KINDS: Final[Mapping[tuple[Dimension, str], VolatilityKind]] = MappingProxyType(
    {
        (Dimension.VOLATILITE, "FAIBLE"): VolatilityKind.VOLATILITE_FAIBLE,
        (Dimension.VOLATILITE, "NORMALE"): VolatilityKind.VOLATILITE_NORMALE,
        (Dimension.VOLATILITE, "FORTE"): VolatilityKind.VOLATILITE_FORTE,
        (Dimension.TENDANCE, "CONTRACTION"): VolatilityKind.CONTRACTION_VOLATILITE,
        (Dimension.TENDANCE, "STABLE"): VolatilityKind.VOLATILITE_STABLE,
        (Dimension.TENDANCE, "EXPANSION"): VolatilityKind.EXPANSION_VOLATILITE,
        (Dimension.DIRECTIONNALITE, "RANGE"): VolatilityKind.MARCHE_EN_RANGE,
        (Dimension.DIRECTIONNALITE, "INTERMEDIAIRE"): VolatilityKind.MARCHE_INTERMEDIAIRE,
        (Dimension.DIRECTIONNALITE, "DIRECTIONNEL"): VolatilityKind.MARCHE_DIRECTIONNEL,
    }
)
_CODES: Final[Mapping[VolatilityKind, str]] = MappingProxyType(
    {
        VolatilityKind.VOLATILITE_FAIBLE: "VFA",
        VolatilityKind.VOLATILITE_NORMALE: "VNO",
        VolatilityKind.VOLATILITE_FORTE: "VFO",
        VolatilityKind.CONTRACTION_VOLATILITE: "CTR",
        VolatilityKind.VOLATILITE_STABLE: "STA",
        VolatilityKind.EXPANSION_VOLATILITE: "EXP",
        VolatilityKind.MARCHE_EN_RANGE: "RNG",
        VolatilityKind.MARCHE_INTERMEDIAIRE: "INT",
        VolatilityKind.MARCHE_DIRECTIONNEL: "DIR",
        VolatilityKind.EXPANSION_DIRECTIONNELLE: "EXD",
        VolatilityKind.VOLUME_FAIBLE: "VLF",
        VolatilityKind.VOLUME_ELEVE: "VLE",
        VolatilityKind.PERIODE: "PER",
    }
)
DIMENSION_FR: Final[Mapping[Dimension, str]] = MappingProxyType(
    {
        Dimension.VOLATILITE: "volatilité",
        Dimension.TENDANCE: "tendance de la volatilité",
        Dimension.DIRECTIONNALITE: "directionnalité",
        Dimension.VOLUME: "volume",
    }
)
LABEL_FR: Final[Mapping[str, str]] = MappingProxyType(
    {
        "FAIBLE": "faible",
        "NORMALE": "normale",
        "FORTE": "forte",
        "CONTRACTION": "contraction",
        "STABLE": "stable",
        "EXPANSION": "expansion",
        "RANGE": "range",
        "INTERMEDIAIRE": "intermédiaire",
        "DIRECTIONNEL": "directionnel",
        "HABITUEL": "habituel",
        "ELEVE": "élevé",
        UNDETERMINED: "indéterminé",
    }
)
_KIND_FR: Final[Mapping[VolatilityKind, str]] = MappingProxyType(
    {
        VolatilityKind.VOLATILITE_FAIBLE: "volatilité faible",
        VolatilityKind.VOLATILITE_NORMALE: "volatilité normale",
        VolatilityKind.VOLATILITE_FORTE: "volatilité forte",
        VolatilityKind.CONTRACTION_VOLATILITE: "contraction de la volatilité",
        VolatilityKind.VOLATILITE_STABLE: "volatilité stable (ni contraction ni expansion)",
        VolatilityKind.EXPANSION_VOLATILITE: "expansion de la volatilité",
        VolatilityKind.MARCHE_EN_RANGE: "marché en range",
        VolatilityKind.MARCHE_INTERMEDIAIRE: "marché intermédiaire (ni range ni directionnel)",
        VolatilityKind.MARCHE_DIRECTIONNEL: "marché directionnel",
    }
)


# ============================================================================== day profiles
@dataclass(frozen=True, slots=True)
class BarFeatures:
    """The features of one bar, as stored in its day profile (the reference of the next sessions)."""

    minute: int
    """Minutes from the start of the trading day to the start of the bar."""
    rv_short: float | None
    rv_long: float | None
    ratio: float | None
    efficiency: float | None
    volume: int | None
    """Volume of a complete bar (None when trades may be missing)."""

    def value(self, dimension: Dimension) -> float | None:
        if dimension is Dimension.VOLATILITE:
            return self.rv_short
        if dimension is Dimension.TENDANCE:
            return self.ratio
        if dimension is Dimension.DIRECTIONNALITE:
            return self.efficiency
        return None if self.volume is None else float(self.volume)


@dataclass(frozen=True, slots=True)
class PeriodSummary:
    """What a period of the day was, from its bars."""

    name: str
    start_ns: int
    end_ns: int
    expected_bars: int
    complete_bars: int
    """Complete bars inside the period (contiguous or not)."""
    rv: float | None
    """Root mean square of the bar-to-bar changes of the close inside the period, in ticks."""
    volume: int
    """Volume of its complete bars (the whole period's only when ``complete``)."""
    range_ticks: int | None
    net_ticks: int | None
    """Last close minus first open of the bars with trades."""
    efficiency: float | None
    """|net move| / path (first bar's open to close, then close to close), from 0 to 1; None when a
    hole or a bar with missing trades hides part of the path."""

    @property
    def complete(self) -> bool:
        return self.complete_bars == self.expected_bars


@dataclass(frozen=True, slots=True)
class DayProfile:
    """Features of every bar of one trading day and its period summaries: the reference of the
    following sessions of the same instrument (root: ES or MES), whatever the contract."""

    instrument: str
    symbol: str
    trading_day: date
    bar_seconds: int
    bars: tuple[BarFeatures, ...]
    periods: tuple[PeriodSummary, ...]

    @property
    def values(self) -> int:
        """Number of known feature values: the fuller of two profiles of a day is kept."""
        return sum(v is not None for b in self.bars for v in (b.rv_short, b.ratio, b.efficiency, b.volume))

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "profil_volatilite",
            "formule": FORMULA_ID,
            "instrument": self.instrument,
            "contrat": self.symbol,
            "journee": self.trading_day.isoformat(),
            "barre_s": self.bar_seconds,
            "colonnes": ["minute", "rv_courte", "rv_longue", "rapport", "efficacite", "volume"],
            "barres": [[b.minute, b.rv_short, b.rv_long, b.ratio, b.efficiency, b.volume] for b in self.bars],
            "periodes": [
                {
                    "nom": p.name,
                    "debut_ns": p.start_ns,
                    "fin_ns": p.end_ns,
                    "barres_attendues": p.expected_bars,
                    "barres_completes": p.complete_bars,
                    "rv": p.rv,
                    "volume": p.volume,
                    "etendue_ticks": p.range_ticks,
                    "mouvement_net_ticks": p.net_ticks,
                    "efficacite": p.efficiency,
                }
                for p in self.periods
            ],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DayProfile:
        if data.get("type") != "profil_volatilite" or data.get("formule") != FORMULA_ID:
            raise ContractViolationError("pas un profil de volatilité volatility_v1")
        bars = tuple(
            BarFeatures(int(m), _opt_float(s), _opt_float(lg), _opt_float(r), _opt_float(e), _opt_int(v))
            for m, s, lg, r, e, v in data["barres"]
        )
        periods = tuple(
            PeriodSummary(
                name=str(p["nom"]),
                start_ns=int(p["debut_ns"]),
                end_ns=int(p["fin_ns"]),
                expected_bars=int(p["barres_attendues"]),
                complete_bars=int(p["barres_completes"]),
                rv=_opt_float(p["rv"]),
                volume=int(p["volume"]),
                range_ticks=_opt_int(p["etendue_ticks"]),
                net_ticks=_opt_int(p["mouvement_net_ticks"]),
                efficiency=_opt_float(p["efficacite"]),
            )
            for p in data["periodes"]
        )
        return cls(
            instrument=str(data["instrument"]),
            symbol=str(data["contrat"]),
            trading_day=date.fromisoformat(str(data["journee"])),
            bar_seconds=int(data["barre_s"]),
            bars=bars,
            periods=periods,
        )


def _opt_float(value: Any) -> float | None:
    return None if value is None else float(value)


def _opt_int(value: Any) -> int | None:
    return None if value is None else int(value)


# ================================================================================== outputs
@dataclass(frozen=True, slots=True)
class Rank:
    """Where a feature stands among its reference values."""

    dimension: Dimension
    value: float | None
    rank: float | None
    """Percentile rank in [0, 1]: (values below + half the equal ones) / reference size."""
    label: str
    reference_values: int
    reference_sessions: int
    reason: str | None = None
    """Why the label is UNDETERMINED."""


@dataclass(frozen=True, slots=True)
class VolatilityState:
    """Everything known at the end of one bar (nothing after ``end_ns`` is used)."""

    symbol: str
    start_ns: int
    end_ns: int
    trading_day: date
    period: str | None
    complete: bool
    rv_short: float | None
    rv_long: float | None
    ratio: float | None
    efficiency: float | None
    net_ticks: int | None
    """Close minus the close ``short_bars`` bars earlier."""
    volume: int | None
    ranks: tuple[Rank, ...]
    chain: int
    """Contiguous complete bars ending with this one (the windows need ``long_bars + 1``)."""

    def label(self, dimension: Dimension) -> str:
        for rank in self.ranks:
            if rank.dimension is dimension:
                return rank.label
        return UNDETERMINED


@dataclass(frozen=True, slots=True)
class VolatilityEvent:
    event_id: str
    kind: VolatilityKind
    nature: Nature
    symbol: str
    at_ns: int
    """Source time from which the event is known: end of the last bar it rests on."""
    window: tuple[int, int]
    text: str
    """French statement, distances in ticks."""
    facts: tuple[MetricValue, ...]
    parameters: Mapping[str, float | int | str]
    quality: QualityStatus
    reasons: tuple[str, ...]
    sens: Sens | None = None
    """Way of the net move over the window (HAUSSE, BAISSE); None when it is nil."""
    validation: str = NOT_VALIDATED


@dataclass(frozen=True, slots=True)
class VolatilityStep:
    state: VolatilityState
    events: tuple[VolatilityEvent, ...]
    closed_day: DayProfile | None
    """Profile of the trading day that ended before this bar, if one did."""


@dataclass(slots=True)
class VolatilityTotals:
    bars: int = 0
    complete: int = 0
    breaks: int = 0
    """Continuity breaks: a hole before a bar or a bar with missing trades."""
    determined: Counter[Dimension] = field(default_factory=Counter)
    """Bars whose regime could be ranked, per dimension."""
    labels: Counter[tuple[Dimension, str]] = field(default_factory=Counter)
    events: Counter[VolatilityKind] = field(default_factory=Counter)
    history_sessions: int = 0
    """Previous sessions of the instrument available when the first day opened."""


# ================================================================================ accumulators
@dataclass(frozen=True, slots=True)
class _Period:
    name: str
    start_minute: int
    end_minute: int
    """Minutes from the start of the trading day ([start, end))."""


@dataclass(slots=True)
class _PeriodRun:
    period: _Period
    start_ns: int
    end_ns: int
    expected_bars: int
    complete_bars: int = 0
    changes: list[int] = field(default_factory=list)
    volume: int = 0
    high: int | None = None
    low: int | None = None
    first_open: int | None = None
    last_close: int | None = None
    path: int = 0
    previous_close: int | None = None
    first_bar_start: int | None = None
    last_bar_end: int | None = None
    holes: int = 0
    incomplete: int = 0


@dataclass(slots=True)
class _Pending:
    label: str
    count: int


@dataclass(slots=True)
class _Day:
    day: date
    start_ns: int
    periods: tuple[_Period, ...]
    reference: tuple[DayProfile, ...]
    by_minute: dict[Dimension, dict[int, list[float]]]
    """Reference values of each dimension per minute of the day."""
    days_by_minute: dict[Dimension, dict[int, set[int]]]
    """Which reference sessions (index in ``reference``) gave a value at that minute."""
    bars: list[BarFeatures] = field(default_factory=list)
    summaries: list[PeriodSummary] = field(default_factory=list)
    run: _PeriodRun | None = None


# ===================================================================================== engine
class SymbolVolatility:
    """Volatility and market regime v1 of ONE symbol, fed with its closed bars in source-time order."""

    def __init__(
        self,
        symbol: str,
        spec: InstrumentSpec,
        calendar: CmeCalendar,
        params: VolatilitySettings,
        *,
        display_timezone: str,
        close_grace_ns: int,
        history: Iterable[DayProfile] = (),
    ) -> None:
        if spec.tick_size is None:
            raise ContractViolationError(f"{symbol}: la volatilité se mesure sur un contrat à terme")
        self.symbol = symbol
        self.spec = spec
        self.calendar = calendar
        self.params = params
        self.display_timezone = display_timezone
        self.close_grace_ns = close_grace_ns
        self.history: dict[date, DayProfile] = {
            p.trading_day: p for p in history if p.instrument == spec.root
        }
        self.totals = VolatilityTotals()
        self._day: _Day | None = None
        self._closes: deque[int] = deque(maxlen=params.long_bars + 1)
        """Closes of the contiguous complete bars ending with the last one."""
        self._chain_starts: deque[int] = deque(maxlen=params.long_bars + 1)
        self._last_close: int | None = None
        self._last_start: int | None = None
        self._last_end: int | None = None
        self._bar_ns: int | None = None
        self._pending: dict[Dimension, _Pending] = {}
        self._announced: dict[Dimension, str] = {}
        self._expanding_directional = False
        self._rank = 0

    # ------------------------------------------------------------------ entry points
    def on_bar(self, bar: VolatilityBar) -> VolatilityStep:
        if bar.symbol != self.symbol:
            raise ContractViolationError(
                f"barre {bar.symbol} donnée au moteur de volatilité de {self.symbol}"
            )
        if self._last_start is not None and bar.start_ns <= self._last_start:
            raise ContractViolationError(f"{self.symbol}: barres hors de l'ordre du temps source")
        bar_ns = bar.end_ns - bar.start_ns
        if self._bar_ns is None:
            self._bar_ns = bar_ns
        elif bar_ns != self._bar_ns:
            raise ContractViolationError(f"{self.symbol}: barres de durées différentes")
        self._rank = 0
        events: list[VolatilityEvent] = []
        closed = None
        day = self.calendar.trading_day(bar.start_ns)
        if self._day is None or self._day.day != day:
            if self._day is not None:
                closed = self._close_day(events, at_ns=bar.end_ns)
            current = self._open_day(day)
        else:
            current = self._day
        gaps = bar.price_gaps()
        complete = not gaps
        hole = self._last_end is not None and bar.start_ns > self._last_end
        self.totals.bars += 1
        self.totals.complete += complete
        if hole or not complete:
            self.totals.breaks += 1
            self._closes.clear()
            self._chain_starts.clear()
            self._last_close = None
        minute = (bar.start_ns - current.start_ns) // NS_PER_MIN
        period = _period_of(current.periods, minute)
        events.extend(self._period_step(bar, current, period, complete, gaps, hole))
        close = None
        if complete:
            close = bar.close_ticks if bar.close_ticks is not None else self._last_close
            if close is not None:
                self._closes.append(close)
                self._chain_starts.append(bar.start_ns)
                self._last_close = close
        features = self._features(minute, complete, bar.volume)
        current.bars.append(features)
        net = self._net()
        ranks = tuple(self._ranked(current, period, minute, d, features.value(d)) for d in Dimension)
        for r in ranks:
            if r.rank is not None:
                self.totals.determined[r.dimension] += 1
            self.totals.labels[(r.dimension, r.label)] += 1
        state = VolatilityState(
            symbol=self.symbol,
            start_ns=bar.start_ns,
            end_ns=bar.end_ns,
            trading_day=day,
            period=None if period is None else period.name,
            complete=complete,
            rv_short=features.rv_short,
            rv_long=features.rv_long,
            ratio=features.ratio,
            efficiency=features.efficiency,
            net_ticks=net,
            volume=features.volume,
            ranks=ranks,
            chain=len(self._closes),
        )
        events.extend(self._regimes(bar, state))
        events.extend(self._unusual_volume(bar, state))
        self._last_start = bar.start_ns
        self._last_end = bar.end_ns if self._last_end is None else max(self._last_end, bar.end_ns)
        for event in events:
            self.totals.events[event.kind] += 1
        return VolatilityStep(state, tuple(events), closed)

    def finish(self) -> tuple[list[VolatilityEvent], DayProfile | None]:
        """End of the stream: the period under way and the day are summarised as far as recorded."""
        events: list[VolatilityEvent] = []
        closed = None
        if self._day is not None:
            end = self._last_end if self._last_end is not None else self._day.start_ns
            closed = self._close_day(events, at_ns=end, why="fin du flux avant la fin de la période")
            self._day = None
        for event in events:
            self.totals.events[event.kind] += 1
        return events, closed

    # ------------------------------------------------------------------ days and periods
    def _open_day(self, day: date) -> _Day:
        start = self.calendar.day_start(day)
        bar_s = (self._bar_ns or NS_PER_MIN) // NS_PER_S
        previous = sorted(
            (p for d, p in self.history.items() if d < day and p.bar_seconds == bar_s),
            key=lambda p: p.trading_day,
        )[-self.params.reference.sessions :]
        if self._day is None and not self.totals.history_sessions:
            self.totals.history_sessions = len(previous)
        by_minute: dict[Dimension, dict[int, list[float]]] = {d: {} for d in Dimension}
        days_by_minute: dict[Dimension, dict[int, set[int]]] = {d: {} for d in Dimension}
        for index, profile in enumerate(previous):
            for features in profile.bars:
                for dimension in Dimension:
                    value = features.value(dimension)
                    if value is not None:
                        by_minute[dimension].setdefault(features.minute, []).append(value)
                        days_by_minute[dimension].setdefault(features.minute, set()).add(index)
        current = _Day(
            day=day,
            start_ns=start,
            periods=self._periods(start),
            reference=tuple(previous),
            by_minute=by_minute,
            days_by_minute=days_by_minute,
        )
        self._day = current
        self._closes.clear()
        self._chain_starts.clear()
        self._last_close = None
        self._last_end = None
        self._pending.clear()
        self._announced.clear()
        self._expanding_directional = False
        return current

    def _periods(self, day_start_ns: int) -> tuple[_Period, ...]:
        local = ns_to_zone(day_start_ns, self.params.timezone)
        origin = local.hour * 60 + local.minute
        out: list[_Period] = []
        position = None
        for p in self.params.periods:
            begin, end = _minutes(p.start), _minutes(p.end)
            start = (begin - origin) % 1440 if position is None else position
            length = (end - begin) % 1440
            out.append(_Period(p.name, start, start + length))
            position = start + length
        return tuple(out)

    def _close_day(self, events: list[VolatilityEvent], *, at_ns: int, why: str | None = None) -> DayProfile:
        """``at_ns``: when the end of the day became known (end of the bar being read, or of the stream)."""
        current = self._day
        assert current is not None  # noqa: S101 - called with a day open
        if current.run is not None:
            events.extend(self._end_period(current, why, at_ns))
        profile = DayProfile(
            instrument=self.spec.root,
            symbol=self.symbol,
            trading_day=current.day,
            bar_seconds=(self._bar_ns or NS_PER_MIN) // NS_PER_S,
            bars=tuple(current.bars),
            periods=tuple(current.summaries),
        )
        known = self.history.get(current.day)
        if known is None or known.values <= profile.values:
            self.history[current.day] = profile
        return profile

    def _period_step(
        self,
        bar: VolatilityBar,
        current: _Day,
        period: _Period | None,
        complete: bool,
        gaps: Sequence[str],
        hole: bool,
    ) -> list[VolatilityEvent]:
        events: list[VolatilityEvent] = []
        run = current.run
        if run is not None and (period is None or run.period.name != period.name):
            # its last bars are missing: the end of the period is known with this bar only
            events.extend(self._end_period(current, None, bar.end_ns))
            run = None
        if period is None:
            return events
        if run is None:
            bar_ns = self._bar_ns or NS_PER_MIN
            start = current.start_ns + period.start_minute * NS_PER_MIN
            end = current.start_ns + period.end_minute * NS_PER_MIN
            run = current.run = _PeriodRun(period, start, end, (end - start) // bar_ns)
            run.first_bar_start = bar.start_ns
        if hole and run.last_bar_end is not None:
            run.holes += 1
            run.previous_close = None
        if not complete:
            run.incomplete += 1
            run.previous_close = None
        else:
            run.complete_bars += 1
            run.volume += bar.volume
            o, hi, lo, c = bar.open_ticks, bar.high_ticks, bar.low_ticks, bar.close_ticks
            if o is not None and hi is not None and lo is not None and c is not None:
                run.high = hi if run.high is None else max(run.high, hi)
                run.low = lo if run.low is None else min(run.low, lo)
                if run.first_open is None:
                    run.first_open = o
                    run.path += abs(c - o)
                elif run.previous_close is not None:
                    run.changes.append(c - run.previous_close)
                    run.path += abs(c - run.previous_close)
                run.last_close = c
                run.previous_close = c
        run.last_bar_end = bar.end_ns
        if bar.end_ns >= run.end_ns:
            events.extend(self._end_period(current, None, bar.end_ns))
        return events

    def _end_period(self, current: _Day, why: str | None, at_ns: int) -> list[VolatilityEvent]:
        """``at_ns``: when the end of the period became known (never before its last bar closed)."""
        run = current.run
        assert run is not None  # noqa: S101 - called with a period under way
        current.run = None
        rv = math.sqrt(sum(c * c for c in run.changes) / len(run.changes)) if run.changes else None
        net = None
        if run.first_open is not None and run.last_close is not None:
            net = run.last_close - run.first_open
        efficiency = None
        if net is not None and not run.holes and not run.incomplete:
            efficiency = abs(net) / run.path if run.path else 0.0
        summary = PeriodSummary(
            name=run.period.name,
            start_ns=run.start_ns,
            end_ns=run.end_ns,
            expected_bars=run.expected_bars,
            complete_bars=run.complete_bars,
            rv=rv,
            volume=run.volume,
            range_ticks=None if run.high is None or run.low is None else run.high - run.low,
            net_ticks=net,
            efficiency=efficiency,
        )
        current.summaries.append(summary)
        reasons: list[str] = []
        if run.first_bar_start is not None and run.first_bar_start > run.start_ns:
            reasons.append(
                f"première barre à {self._clock(run.first_bar_start)}, après le début de la période"
            )
        if run.holes:
            reasons.append(f"{run.holes} trou(s) de données")
        if run.incomplete:
            reasons.append(f"{run.incomplete} barre(s) aux transactions incomplètes")
        if run.last_bar_end is not None and run.last_bar_end < run.end_ns:
            reasons.append(
                why or f"dernière barre finie à {self._clock(run.last_bar_end)}, avant la fin de la période"
            )
        if not summary.complete and not reasons:
            reasons.append(f"{summary.complete_bars} barre(s) complète(s) sur {summary.expected_bars}")
        return [self._period_event(current, summary, at_ns, tuple(reasons))]

    def _period_event(
        self, current: _Day, summary: PeriodSummary, at: int, reasons: tuple[str, ...]
    ) -> VolatilityEvent:
        same = [
            p
            for profile in current.reference
            for p in profile.periods
            if p.name == summary.name and p.complete
        ]
        min_sessions = self.params.reference.min_sessions
        rv_rank = volume_rank = None
        if summary.complete and len(same) >= min_sessions:
            if summary.rv is not None:
                rv_rank = _percentile([p.rv for p in same if p.rv is not None], summary.rv)
            volume_rank = _percentile([float(p.volume) for p in same], float(summary.volume))
        parts = [f"période {summary.name} ({self._hhmm(summary.start_ns)}-{self._hhmm(summary.end_ns)})"]
        if summary.complete:
            parts.append(f"complète ({summary.complete_bars} barres)")
        else:
            parts.append(
                f"incomplète ({summary.complete_bars} barre(s) complète(s) sur {summary.expected_bars} : "
                f"{', '.join(reasons)})"
            )
        if summary.rv is not None:
            parts.append(
                f"volatilité réalisée {summary.rv:.2f} ticks par barre{_rank_text(rv_rank, len(same))}"
            )
        volume_word = "volume" if summary.complete else "volume des barres complètes"
        parts.append(f"{volume_word} {summary.volume}{_rank_text(volume_rank, len(same))}")
        if summary.range_ticks is not None:
            parts.append(f"étendue {summary.range_ticks} ticks")
        if summary.net_ticks is not None:
            efficiency = (
                "efficacité non définie (chemin interrompu)"
                if summary.efficiency is None
                else f"efficacité {summary.efficiency:.2f}"
            )
            parts.append(f"mouvement net {summary.net_ticks:+d} ticks, {efficiency}")
        if summary.complete and len(same) < min_sessions:
            parts.append(
                f"rang indisponible ({len(same)} période(s) complète(s) des séances précédentes, minimum "
                f"{min_sessions})"
            )
        values: list[tuple[str, float | int | None, Unit]] = [
            ("barres_completes", summary.complete_bars, Unit.COUNT),
            ("barres_attendues", summary.expected_bars, Unit.COUNT),
            ("volatilite_realisee_ticks", summary.rv, Unit.TICKS),
            ("volume", summary.volume, Unit.CONTRACTS),
            ("etendue_ticks", summary.range_ticks, Unit.TICKS),
            ("mouvement_net_ticks", summary.net_ticks, Unit.TICKS),
            ("efficacite", summary.efficiency, Unit.RATIO),
            ("rang_volatilite", rv_rank, Unit.RATIO),
            ("rang_volume", volume_rank, Unit.RATIO),
            ("periodes_de_reference", len(same), Unit.COUNT),
        ]
        facts = tuple(self._fact(at, name, value, unit) for name, value, unit in values if value is not None)
        return self._event(
            VolatilityKind.PERIODE,
            at,
            (summary.start_ns, at),
            " ; ".join(parts),
            facts,
            {"periode": summary.name, "periodes_minimum": min_sessions},
            quality=QualityStatus.OK if summary.complete else QualityStatus.DEGRADED,
            reasons=reasons if not summary.complete else (),
            sens=_sens(summary.net_ticks),
        )

    # ------------------------------------------------------------------ features
    def _features(self, minute: int, complete: bool, volume: int) -> BarFeatures:
        closes = list(self._closes)
        changes = [b - a for a, b in itertools.pairwise(closes)]
        short, long_ = self.params.short_bars, self.params.long_bars
        rv_short = _rms(changes[-short:]) if len(changes) >= short else None
        rv_long = _rms(changes[-long_:]) if len(changes) >= long_ else None
        ratio = None
        if rv_short is not None and rv_long is not None and rv_long > 0:
            ratio = rv_short / rv_long
        efficiency = None
        if len(changes) >= short:
            path = sum(abs(c) for c in changes[-short:])
            efficiency = abs(closes[-1] - closes[-1 - short]) / path if path else 0.0
        return BarFeatures(minute, rv_short, rv_long, ratio, efficiency, volume if complete else None)

    def _net(self) -> int | None:
        short = self.params.short_bars
        if len(self._closes) <= short:
            return None
        return self._closes[-1] - self._closes[-1 - short]

    def _ranked(
        self, current: _Day, period: _Period | None, minute: int, dimension: Dimension, value: float | None
    ) -> Rank:
        if period is None:
            return Rank(dimension, value, None, UNDETERMINED, 0, 0, "barre hors des périodes de la journée")
        if value is None:
            if dimension is Dimension.VOLUME:
                why = "barre incomplète : volume inconnu"
            elif dimension is Dimension.TENDANCE and len(self._closes) > self.params.long_bars:
                why = (
                    f"clôtures immobiles sur {self.params.long_bars} barres : rapport des volatilités non "
                    "défini (division par zéro)"
                )
            else:
                need = self.params.long_bars if dimension is Dimension.TENDANCE else self.params.short_bars
                why = f"{len(self._closes)} barre(s) contiguë(s) et complète(s), il en faut {need + 1}"
            return Rank(dimension, None, None, UNDETERMINED, 0, 0, why)
        lo = max(period.start_minute, minute - self.params.reference.minutes)
        hi = min(period.end_minute - 1, minute + self.params.reference.minutes)
        table, day_table = current.by_minute[dimension], current.days_by_minute[dimension]
        size = below = equal = 0
        days: set[int] = set()
        for m in range(lo, hi + 1):
            for v in table.get(m, ()):
                size += 1
                if v < value:
                    below += 1
                elif v == value:
                    equal += 1
            days.update(day_table.get(m, ()))
        sessions = len(days)
        need = self.params.reference.min_values
        if size < need:
            return Rank(
                dimension,
                value,
                None,
                UNDETERMINED,
                size,
                sessions,
                f"référence insuffisante : {size} valeur(s) aux mêmes heures sur {sessions} séance(s) "
                f"précédente(s), minimum {need}",
            )
        rank = (below + 0.5 * equal) / size
        q = self.params.quantiles
        low, high = (q.unusual_low, q.unusual_high) if dimension is Dimension.VOLUME else (q.low, q.high)
        names = LABELS[dimension]
        label = names[0] if rank < low else names[2] if rank > high else names[1]
        return Rank(dimension, value, rank, label, size, sessions)

    # ------------------------------------------------------------------ events
    def _regimes(self, bar: VolatilityBar, state: VolatilityState) -> list[VolatilityEvent]:
        events: list[VolatilityEvent] = []
        for rank in state.ranks:
            if rank.dimension is Dimension.VOLUME:
                continue
            if rank.label == UNDETERMINED:
                self._pending.pop(rank.dimension, None)
                continue
            pending = self._pending.get(rank.dimension)
            if pending is None or pending.label != rank.label:
                pending = self._pending[rank.dimension] = _Pending(rank.label, 0)
            pending.count += 1
            if (
                pending.count == self.params.confirm_bars
                and self._announced.get(rank.dimension) != rank.label
            ):
                self._announced[rank.dimension] = rank.label
                events.append(self._regime_event(bar, state, rank))
        both = (
            self._announced.get(Dimension.TENDANCE) == "EXPANSION"
            and self._announced.get(Dimension.DIRECTIONNALITE) == "DIRECTIONNEL"
        )
        if both and not self._expanding_directional:
            events.append(self._directional_expansion(bar, state))
        self._expanding_directional = both
        return events

    def _window(self, bar: VolatilityBar, bars: int) -> tuple[int, int]:
        starts = list(self._chain_starts)
        first = starts[-bars] if len(starts) >= bars else (starts[0] if starts else bar.start_ns)
        return first, bar.end_ns

    def _regime_event(self, bar: VolatilityBar, state: VolatilityState, rank: Rank) -> VolatilityEvent:
        kind = _REGIME_KINDS[(rank.dimension, rank.label)]
        confirm = self.params.confirm_bars
        assert rank.rank is not None  # noqa: S101 - ranked labels only
        assert rank.value is not None  # noqa: S101 - ranked labels only
        short = self.params.short_bars
        feature = {
            Dimension.VOLATILITE: f"volatilité réalisée sur {short} barres {rank.value:.2f} ticks",
            Dimension.TENDANCE: f"rapport des volatilités {self.params.short_bars}/{self.params.long_bars} "
            f"barres {rank.value:.2f}",
            Dimension.DIRECTIONNALITE: f"efficacité directionnelle sur {self.params.short_bars} barres "
            f"{rank.value:.2f}",
        }[rank.dimension]
        net = "" if state.net_ticks is None else f", mouvement net {state.net_ticks:+d} ticks"
        text = (
            f"{_KIND_FR[kind]} depuis {confirm} barre(s) : {feature}, "
            f"rang {rank.rank:.2f} parmi {rank.reference_values} valeurs aux mêmes heures de "
            f"{rank.reference_sessions} séance(s) précédente(s){net}"
        )
        bars = (
            self.params.long_bars + 1 if rank.dimension is Dimension.TENDANCE else self.params.short_bars + 1
        )
        return self._event(
            kind,
            bar.end_ns,
            self._window(bar, bars),
            text,
            self._rank_facts(bar.end_ns, state, rank),
            self._parameters(rank.dimension),
            sens=_sens(state.net_ticks),
        )

    def _directional_expansion(self, bar: VolatilityBar, state: VolatilityState) -> VolatilityEvent:
        trend = next(r for r in state.ranks if r.dimension is Dimension.TENDANCE)
        way = next(r for r in state.ranks if r.dimension is Dimension.DIRECTIONNALITE)
        ratio = "-" if state.ratio is None else f"{state.ratio:.2f}"
        efficiency = "-" if state.efficiency is None else f"{state.efficiency:.2f}"
        net = "" if state.net_ticks is None else f", mouvement net {state.net_ticks:+d} ticks"
        text = (
            f"expansion directionnelle : volatilité en expansion (rapport {ratio}) et marché directionnel "
            f"(efficacité {efficiency}), régimes confirmés{net}"
        )
        facts = self._rank_facts(bar.end_ns, state, trend) + self._rank_facts(bar.end_ns, state, way)
        return self._event(
            VolatilityKind.EXPANSION_DIRECTIONNELLE,
            bar.end_ns,
            self._window(bar, self.params.long_bars + 1),
            text,
            facts,
            {**self._parameters(Dimension.TENDANCE), **self._parameters(Dimension.DIRECTIONNALITE)},
            sens=_sens(state.net_ticks),
        )

    def _unusual_volume(self, bar: VolatilityBar, state: VolatilityState) -> list[VolatilityEvent]:
        rank = next(r for r in state.ranks if r.dimension is Dimension.VOLUME)
        if rank.label not in ("FAIBLE", "ELEVE"):
            return []
        assert rank.rank is not None  # noqa: S101 - ranked labels only
        kind = VolatilityKind.VOLUME_ELEVE if rank.label == "ELEVE" else VolatilityKind.VOLUME_FAIBLE
        word = "élevé" if rank.label == "ELEVE" else "faible"
        o, c = bar.open_ticks, bar.close_ticks
        move = None if o is None or c is None else c - o
        way = "" if move is None else f", barre {move:+d} ticks de l'ouverture à la clôture"
        text = (
            f"volume inhabituellement {word} : {state.volume} contrats, rang {rank.rank:.3f} parmi "
            f"{rank.reference_values} barres aux mêmes heures de {rank.reference_sessions} séance(s) "
            f"précédente(s){way}"
        )
        facts = self._rank_facts(bar.end_ns, state, rank)
        if move is not None:
            facts += (self._fact(bar.end_ns, "ouverture_cloture_ticks", move, Unit.TICKS),)
        return [
            self._event(
                kind,
                bar.end_ns,
                (bar.start_ns, bar.end_ns),
                text,
                facts,
                self._parameters(Dimension.VOLUME),
                sens=_sens(move),
            )
        ]

    def _parameters(self, dimension: Dimension) -> dict[str, float | int | str]:
        q = self.params.quantiles
        out: dict[str, float | int | str] = {
            "reference_seances": self.params.reference.sessions,
            "reference_minutes": self.params.reference.minutes,
            "reference_valeurs_minimum": self.params.reference.min_values,
        }
        if dimension is Dimension.VOLUME:
            out |= {"quantile_inhabituel_bas": q.unusual_low, "quantile_inhabituel_haut": q.unusual_high}
        else:
            out |= {
                "quantile_bas": q.low,
                "quantile_haut": q.high,
                "barres_confirmation": self.params.confirm_bars,
            }
            out["barres_courtes"] = self.params.short_bars
            if dimension is Dimension.TENDANCE:
                out["barres_longues"] = self.params.long_bars
        return out

    def _rank_facts(self, at: int, state: VolatilityState, rank: Rank) -> tuple[MetricValue, ...]:
        name = rank.dimension.value
        units = {
            Dimension.VOLATILITE: Unit.TICKS,
            Dimension.TENDANCE: Unit.RATIO,
            Dimension.DIRECTIONNALITE: Unit.RATIO,
            Dimension.VOLUME: Unit.CONTRACTS,
        }
        values: list[tuple[str, float | int | None, Unit]] = [
            (f"{name}_valeur", rank.value, units[rank.dimension]),
            (f"{name}_rang", rank.rank, Unit.RATIO),
            (f"{name}_valeurs_de_reference", rank.reference_values, Unit.COUNT),
            (f"{name}_seances_de_reference", rank.reference_sessions, Unit.COUNT),
        ]
        if rank.dimension is not Dimension.VOLUME and state.net_ticks is not None:
            values.append(("mouvement_net_ticks", state.net_ticks, Unit.TICKS))
        return tuple(self._fact(at, n, v, u) for n, v, u in values if v is not None)

    def _fact(self, at: int, name: str, value: float | int, unit: Unit) -> MetricValue:
        return MetricValue(
            name=name,
            value=value,
            unit=unit,
            provenance=Provenance.INTERNALLY_CALCULATED,
            source=Source.FLUXES,
            ts_computed_ns=at + self.close_grace_ns,
            ts_event_ns=at,
            formula_id=FORMULA_ID,
            input_refs=(f"barres {self.symbol} jusqu'à {format_ns_iso(at)}",),
            quality=QualityStatus.OK,
        )

    def _clock(self, ts_ns: int) -> str:
        return f"{ns_to_zone(ts_ns, self.display_timezone):%H:%M:%S}"

    def _hhmm(self, ts_ns: int) -> str:
        return f"{ns_to_zone(ts_ns, self.display_timezone):%H:%M}"

    def _event(
        self,
        kind: VolatilityKind,
        at: int,
        window: tuple[int, int],
        text: str,
        facts: tuple[MetricValue, ...],
        parameters: Mapping[str, float | int | str],
        *,
        quality: QualityStatus = QualityStatus.OK,
        reasons: tuple[str, ...] = (),
        sens: Sens | None = None,
    ) -> VolatilityEvent:
        self._rank += 1
        stamp = ns_to_zone(at, "UTC")
        return VolatilityEvent(
            event_id=f"{self.symbol}-{stamp:%Y%m%dT%H%M%S}Z-{_CODES[kind]}-{self._rank}",
            kind=kind,
            nature=Nature.FAIT_OBSERVE,
            symbol=self.symbol,
            at_ns=at,
            window=window,
            text=text,
            facts=facts,
            parameters=MappingProxyType(dict(parameters)),
            quality=quality,
            reasons=reasons,
            sens=sens,
        )


# ==================================================================================== helpers
def _minutes(hhmm: str) -> int:
    t = clock_time.fromisoformat(hhmm)
    return t.hour * 60 + t.minute


def _period_of(periods: Sequence[_Period], minute: int) -> _Period | None:
    for period in periods:
        if period.start_minute <= minute < period.end_minute:
            return period
    return None


def _rms(changes: Sequence[int]) -> float:
    return math.sqrt(sum(c * c for c in changes) / len(changes))


def _percentile(sample: Sequence[float], value: float) -> float:
    """(values below + half the equal ones) / size: 0.5 for a value equal to all of them."""
    ordered = sorted(sample)
    below = bisect.bisect_left(ordered, value)
    equal = bisect.bisect_right(ordered, value) - below
    return (below + 0.5 * equal) / len(ordered)


def _rank_text(rank: float | None, sessions: int) -> str:
    return "" if rank is None else f" (rang {rank:.2f} parmi {sessions} séance(s) précédente(s))"


def _sens(move: int | None) -> Sens | None:
    if not move:
        return None
    return Sens.HAUSSE if move > 0 else Sens.BAISSE


class VolatilityEngine:
    """One ``SymbolVolatility`` per symbol, created on its first bar with its instrument's history."""

    def __init__(
        self,
        calendar: CmeCalendar,
        params: VolatilitySettings,
        *,
        display_timezone: str,
        close_grace_ns: int,
        history: Callable[[str], Iterable[DayProfile]] | None = None,
    ) -> None:
        """``history``: the stored day profiles of an instrument root (ES, MES)."""
        self.calendar = calendar
        self.params = params
        self.display_timezone = display_timezone
        self.close_grace_ns = close_grace_ns
        self.history = history
        self.engines: dict[str, SymbolVolatility] = {}

    def on_bar(self, bar: VolatilityBar, spec: InstrumentSpec) -> VolatilityStep:
        engine = self.engines.get(bar.symbol)
        if engine is None:
            engine = self.engines[bar.symbol] = SymbolVolatility(
                bar.symbol,
                spec,
                self.calendar,
                self.params,
                display_timezone=self.display_timezone,
                close_grace_ns=self.close_grace_ns,
                history=self.history(spec.root) if self.history is not None else (),
            )
        return engine.on_bar(bar)

    def finish(self) -> list[tuple[list[VolatilityEvent], DayProfile | None]]:
        return [self.engines[symbol].finish() for symbol in sorted(self.engines)]
