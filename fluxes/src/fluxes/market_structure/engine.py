"""Market Structure v1 (spec 4.5) on the closed order-flow bars of one futures symbol (ES / MES).

Rules, units and limits: docs/formulas/market_structure_v1.md (``FORMULA_ID``). Parameters:
config/market_structure.yaml (starting values, NOT statistically validated: every event says so).

Bars come in source-time order, so a replay gives the live results. Per bar, the engine updates:

* the levels of the trading day: regular-session (RTH) open, session high and low, overnight high and
  low, opening ranges, session VWAP with its volume-weighted standard deviation and bands, and the
  gap of the close to the VWAP;
* the levels of the previous session (RTH high, low, last price), from the day summaries this engine
  produces at the end of each trading day: absent, they are UNAVAILABLE, never guessed;
* swings (fractal pivots, confirmed ``pivot_bars`` bars later), their label against the previous
  swing (higher / lower / equal), the structure state, Break of Structure and Market Structure
  Shift on a close beyond the last swing;
* breakouts of the reference levels on a close beyond them, then their follow-up: held, false
  breakout (a close back inside within ``confirm_bars`` closes) or undetermined;
* consolidations, bar range expansion, session range against the previous sessions, and the
  directional / rotational regime (efficiency ratio of the closes).

Only prices and sizes matter here: a bar is complete when none of its trades is missing (a trade whose
aggressor side was not provided still has its price). A level is COMPLETE only when the bars it rests
on are complete and cover its whole window without a hole; otherwise PARTIAL (saying what is missing)
or UNAVAILABLE. What rests on consecutive bars (swings, structure, breakout follow-ups, consolidation,
regime) restarts after a hole or an incomplete bar. The engine never reads the clock.
"""

from __future__ import annotations

import itertools
import math
import statistics
from collections import Counter, deque
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import StrEnum
from types import MappingProxyType
from typing import Any, Final, Protocol

from fluxes.config.models import MarketStructureSettings
from fluxes.contracts.events import NOT_VALIDATED, Nature, Sens
from fluxes.core.calendar import CmeCalendar
from fluxes.core.enums import Provenance, QualityStatus, Source
from fluxes.core.errors import ContractViolationError
from fluxes.core.instruments import InstrumentSpec
from fluxes.core.metrics import MetricValue
from fluxes.core.time import NS_PER_S, format_ns_iso, ns_to_zone
from fluxes.core.units import Unit

FORMULA_ID: Final = "market_structure_v1"
"""Every computed value references docs/formulas/market_structure_v1.md."""
NS_PER_MIN: Final = 60 * NS_PER_S


# ===================================================================================== inputs
class PriceVolume(Protocol):
    @property
    def price_ticks(self) -> int: ...

    @property
    def volume(self) -> int: ...


class StructureBar(Protocol):
    """What the engine reads from a closed bar (``fluxes.orderflow.bars.FlowBar`` provides it)."""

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
    def footprint(self) -> Sequence[PriceVolume]: ...

    def price_gaps(self) -> list[str]:
        """Why some trades of the bar may be missing (empty: none is)."""
        ...


# ================================================================================== results
class Coverage(StrEnum):
    COMPLETE = "COMPLETE"
    PARTIAL = "PARTIAL"
    """The value exists but rests on an incomplete window: ``note`` says what is missing."""
    UNAVAILABLE = "UNAVAILABLE"


class Segment(StrEnum):
    NUIT = "NUIT"
    """Overnight: from the start of the trading day to the regular open."""
    SEANCE = "SEANCE"
    """Regular trading hours (09:30-16:00 New York)."""
    APRES_SEANCE = "APRES_SEANCE"
    """After the regular close, until the daily maintenance."""


class Trend(StrEnum):
    HAUSSIERE = "HAUSSIERE"
    BAISSIERE = "BAISSIERE"
    INDETERMINEE = "INDETERMINEE"


class Regime(StrEnum):
    DIRECTIONNEL = "DIRECTIONNEL"
    ROTATIONNEL = "ROTATIONNEL"
    INTERMEDIAIRE = "INTERMEDIAIRE"
    INDISPONIBLE = "INDISPONIBLE"


class StructureKind(StrEnum):
    NIVEAU = "NIVEAU"
    """Levels became known: previous session, overnight and regular open, opening ranges."""
    SOMMET = "SOMMET"
    CREUX = "CREUX"
    BOS = "BOS"
    MSS = "MSS"
    CASSURE = "CASSURE"
    SORTIE_CONSOLIDATION = "SORTIE_CONSOLIDATION"
    CASSURE_TENUE = "CASSURE_TENUE"
    FAUSSE_CASSURE = "FAUSSE_CASSURE"
    CASSURE_INDETERMINEE = "CASSURE_INDETERMINEE"
    CONSOLIDATION = "CONSOLIDATION"
    EXPANSION_BARRE = "EXPANSION_BARRE"
    EXPANSION_SEANCE = "EXPANSION_SEANCE"
    REGIME = "REGIME"


_CODES: Final[Mapping[StructureKind, str]] = MappingProxyType(  # events of one bar (follow-ups: origin id)
    {
        StructureKind.NIVEAU: "NIV",
        StructureKind.SOMMET: "SOM",
        StructureKind.CREUX: "CRX",
        StructureKind.BOS: "BOS",
        StructureKind.MSS: "MSS",
        StructureKind.CASSURE: "CAS",
        StructureKind.SORTIE_CONSOLIDATION: "SCO",
        StructureKind.CONSOLIDATION: "CON",
        StructureKind.EXPANSION_BARRE: "EXB",
        StructureKind.EXPANSION_SEANCE: "EXS",
        StructureKind.REGIME: "REG",
    }
)
OPEN_KEY: Final = "seance.ouverture"


@dataclass(frozen=True, slots=True)
class Level:
    key: str
    """Stable identifier, e.g. ``seance.ouverture``, ``veille.haut``, ``or15.bas``."""
    label: str
    """French name, e.g. « plus haut de la veille »."""
    price_ticks: int | None
    coverage: Coverage
    at_ns: int | None = None
    """Start of the bar where this price was traded."""
    note: str | None = None
    """What is missing (PARTIAL) or why there is no value (UNAVAILABLE)."""

    def __post_init__(self) -> None:
        if (self.price_ticks is None) != (self.coverage is Coverage.UNAVAILABLE):
            raise ContractViolationError(f"{self.key}: a level has a price unless it is UNAVAILABLE")
        if self.coverage is not Coverage.COMPLETE and not self.note:
            raise ContractViolationError(f"{self.key}: a {self.coverage} level must say why")

    @property
    def usable(self) -> bool:
        return self.price_ticks is not None


@dataclass(frozen=True, slots=True)
class Swing:
    kind: StructureKind
    """SOMMET (swing high) or CREUX (swing low)."""
    price_ticks: int
    bar_start_ns: int
    """Bar where the extreme was traded."""
    confirmed_ns: int
    """End of the bar that confirmed it (``pivot_bars`` bars later): known from then on."""
    label: str | None
    """Against the previous swing of the same kind in the trading day: HH / LH / EH (highs),
    HL / LL / EL (lows); None for the first one."""


@dataclass(frozen=True, slots=True)
class Zone:
    """A consolidation: fixed once detected, until a close leaves it."""

    high_ticks: int
    low_ticks: int
    start_ns: int
    detected_ns: int
    reference_ticks: float


@dataclass(frozen=True, slots=True)
class StructureEvent:
    event_id: str
    kind: StructureKind
    nature: Nature
    symbol: str
    at_ns: int
    """Source time from which the event is known: end of the last bar it rests on."""
    window: tuple[int, int]
    text: str
    """French statement, prices in points."""
    facts: tuple[MetricValue, ...]
    parameters: Mapping[str, float | int]
    quality: QualityStatus
    reasons: tuple[str, ...]
    level_ticks: int | None = None
    refers_to: str | None = None
    sens: Sens | None = None
    """Way of the break or of the move (HAUSSE, BAISSE); None when the fact has no direction."""
    validation: str = NOT_VALIDATED


@dataclass(frozen=True, slots=True)
class DaySummary:
    """What a trading day leaves to the next ones: previous-session levels and the session range."""

    symbol: str
    trading_day: date
    rth_open: Level
    rth_high: Level
    rth_low: Level
    rth_last: Level
    """Last traded price of the regular session (not the exchange settlement price)."""
    overnight_high: Level
    overnight_low: Level

    @property
    def levels(self) -> tuple[Level, ...]:
        return (
            self.rth_open,
            self.rth_high,
            self.rth_low,
            self.rth_last,
            self.overnight_high,
            self.overnight_low,
        )

    @property
    def rth_range_ticks(self) -> int | None:
        """Regular-session range, only when both extremes are complete."""
        high, low = self.rth_high, self.rth_low
        if high.coverage is not Coverage.COMPLETE or low.coverage is not Coverage.COMPLETE:
            return None
        if high.price_ticks is None or low.price_ticks is None:
            return None
        return high.price_ticks - low.price_ticks

    @property
    def complete_levels(self) -> int:
        return sum(level.coverage is Coverage.COMPLETE for level in self.levels)

    def to_dict(self) -> dict[str, Any]:
        return {
            "formule": FORMULA_ID,
            "symbole": self.symbol,
            "journee": self.trading_day.isoformat(),
            "niveaux": [
                {
                    "cle": level.key,
                    "libelle": level.label,
                    "prix_ticks": level.price_ticks,
                    "couverture": level.coverage.value,
                    "heure_ns": level.at_ns,
                    "heure_utc": None if level.at_ns is None else format_ns_iso(level.at_ns),
                    "note": level.note,
                }
                for level in self.levels
            ],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DaySummary:
        if data.get("formule") != FORMULA_ID:
            raise ContractViolationError(f"résumé de journée d'une autre formule : {data.get('formule')!r}")
        levels: dict[str, Level] = {}
        for item in data["niveaux"]:
            price, at = item.get("prix_ticks"), item.get("heure_ns")
            level = Level(
                key=str(item["cle"]),
                label=str(item["libelle"]),
                price_ticks=None if price is None else int(price),
                coverage=Coverage(item["couverture"]),
                at_ns=None if at is None else int(at),
                note=None if item.get("note") is None else str(item["note"]),
            )
            levels[level.key] = level
        return cls(
            symbol=str(data["symbole"]),
            trading_day=date.fromisoformat(str(data["journee"])),
            rth_open=levels[OPEN_KEY],
            rth_high=levels["seance.haut"],
            rth_low=levels["seance.bas"],
            rth_last=levels["seance.dernier"],
            overnight_high=levels["nuit.haut"],
            overnight_low=levels["nuit.bas"],
        )


@dataclass(frozen=True, slots=True)
class StructureState:
    """Everything known at the end of one bar (point in time: nothing after ``end_ns`` is used)."""

    symbol: str
    start_ns: int
    end_ns: int
    trading_day: date
    segment: Segment
    complete: bool
    """No trade of the bar is missing."""
    close_ticks: int | None
    """Close of a complete bar with trades (None otherwise)."""
    levels: tuple[Level, ...]
    vwap_ticks: float | None
    vwap_sigma_ticks: float | None
    vwap_bands: tuple[tuple[float, float, float], ...]
    """(k, VWAP - k sigma, VWAP + k sigma) in ticks, for each ``bands_sigma``."""
    vwap_coverage: Coverage
    vwap_note: str | None
    close_vwap_gap_ticks: float | None
    close_vwap_gap_sigma: float | None
    trend: Trend
    last_high: Swing | None
    last_low: Swing | None
    consolidation: Zone | None
    reference_range_ticks: float | None
    efficiency_ratio: float | None
    regime: Regime
    session_range_ratio: float | None
    """Regular-session range so far / median range of the previous complete sessions."""


@dataclass(frozen=True, slots=True)
class StructureStep:
    state: StructureState
    events: tuple[StructureEvent, ...]
    closed_day: DaySummary | None
    """Summary of the trading day that ended before this bar, if one did."""


@dataclass(slots=True)
class StructureTotals:
    bars: int = 0
    complete: int = 0
    """Bars with no missing trade."""
    traded: int = 0
    """Complete bars with at least one trade (the ones swings, breaks and regimes are read on)."""
    breaks: int = 0
    """Continuity breaks: a hole before a bar or a bar with missing trades."""
    resets: int = 0
    """Breaks that reset a structure, a consolidation or a breakout follow-up already under way."""
    events: Counter[StructureKind] = field(default_factory=Counter)


# ================================================================================ accumulators
@dataclass(slots=True)
class _Span:
    """Bars seen inside one window: where they start, whether they join, their prices."""

    start_ns: int
    end_ns: int
    first_ns: int | None = None
    last_end_ns: int | None = None
    holes: int = 0
    incomplete: int = 0
    straddling: int = 0
    high: int | None = None
    high_at: int | None = None
    low: int | None = None
    low_at: int | None = None
    open: int | None = None
    open_at: int | None = None
    last: int | None = None
    last_at: int | None = None
    tail_holes: int = 0
    """Holes after the bar of the last trade: a later trade may be missing."""
    tail_incomplete: int = 0
    """Incomplete bars from the bar of the last trade on (that one included)."""
    tail_straddling: int = 0

    def add(self, bar: StructureBar, complete: bool) -> bool:
        """Count the bar if it overlaps the window; returns whether it does."""
        if bar.end_ns <= self.start_ns or bar.start_ns >= self.end_ns:
            return False
        straddles = bar.start_ns < self.start_ns or bar.end_ns > self.end_ns
        hole = self.last_end_ns is not None and bar.start_ns > self.last_end_ns
        if self.first_ns is None:
            self.first_ns = bar.start_ns
        self.holes += hole
        self.straddling += straddles
        self.incomplete += not complete
        self.last_end_ns = bar.end_ns if self.last_end_ns is None else max(self.last_end_ns, bar.end_ns)
        if bar.high_ticks is not None and (self.high is None or bar.high_ticks > self.high):
            self.high, self.high_at = bar.high_ticks, bar.start_ns
        if bar.low_ticks is not None and (self.low is None or bar.low_ticks < self.low):
            self.low, self.low_at = bar.low_ticks, bar.start_ns
        if self.open is None and bar.open_ticks is not None:
            self.open, self.open_at = bar.open_ticks, bar.start_ns
        if bar.close_ticks is not None:
            # What came before this bar cannot change the last price: only this bar and the next ones.
            self.last, self.last_at = bar.close_ticks, bar.start_ns
            self.tail_holes = self.tail_incomplete = self.tail_straddling = 0
        else:
            self.tail_holes += hole
        self.tail_incomplete += not complete
        self.tail_straddling += straddles
        return True

    def missing(self, until_ns: int, clock: Callable[[int], str]) -> list[str]:
        """What keeps [window start, min(until, window end)) from being fully covered."""
        if self.first_ns is None:
            return ["aucune barre enregistrée dans la fenêtre"]
        out = []
        if self.first_ns > self.start_ns:
            out.append(f"enregistrement commencé à {clock(self.first_ns)}")
        if self.holes:
            out.append(f"{self.holes} trou(s) entre les barres")
        if self.incomplete:
            out.append(f"{self.incomplete} barre(s) aux transactions incomplètes")
        if self.straddling:
            out.append(f"{self.straddling} barre(s) à cheval sur la fenêtre")
        end = min(until_ns, self.end_ns)
        if self.last_end_ns is not None and self.last_end_ns < end:
            out.append(f"aucune barre après {clock(self.last_end_ns)}")
        return out

    def missing_after_last(self, until_ns: int, clock: Callable[[int], str]) -> list[str]:
        """What may hide a trade later than ``last``: only the bars from the one of the last trade on
        count, so a recording started after the open leaves the last price complete."""
        if self.first_ns is None:
            return ["aucune barre enregistrée dans la fenêtre"]
        out = []
        if self.tail_holes:
            out.append(f"{self.tail_holes} trou(s) après la dernière transaction")
        if self.tail_incomplete:
            out.append(
                f"{self.tail_incomplete} barre(s) aux transactions incomplètes depuis la dernière transaction"
            )
        if self.tail_straddling:
            out.append(f"{self.tail_straddling} barre(s) à cheval sur la fin de la fenêtre")
        end = min(until_ns, self.end_ns)
        if self.last_end_ns is not None and self.last_end_ns < end:
            out.append(f"aucune barre après {clock(self.last_end_ns)}")
        return out

    def level(
        self,
        key: str,
        label: str,
        value: int | None,
        at: int | None,
        until_ns: int,
        clock: Callable[[int], str],
        *,
        last: bool = False,
    ) -> Level:
        missing = self.missing_after_last(until_ns, clock) if last else self.missing(until_ns, clock)
        if value is None:
            note = "; ".join(missing) or "aucune transaction dans la fenêtre"
            return Level(key, label, None, Coverage.UNAVAILABLE, note=note)
        if missing:
            return Level(key, label, value, Coverage.PARTIAL, at, "; ".join(missing))
        return Level(key, label, value, Coverage.COMPLETE, at)


@dataclass(slots=True)
class _Vwap:
    """Volume-weighted mean and standard deviation of every traded price of the window (footprint),
    from exact integer sums."""

    span: _Span
    volume: int = 0
    pv: int = 0
    p2v: int = 0

    def add(self, bar: StructureBar, complete: bool) -> None:
        if not self.span.add(bar, complete):
            return
        for level in bar.footprint:
            v, p = level.volume, level.price_ticks
            self.volume += v
            self.pv += p * v
            self.p2v += p * p * v

    def value(self) -> float | None:
        return self.pv / self.volume if self.volume else None

    def sigma(self) -> float | None:
        if not self.volume:
            return None
        variance = (self.p2v * self.volume - self.pv * self.pv) / (self.volume * self.volume)
        return math.sqrt(max(0.0, variance))


@dataclass(frozen=True, slots=True)
class _BarView:
    """A complete bar with trades."""

    start_ns: int
    end_ns: int
    open: int
    high: int
    low: int
    close: int


@dataclass(slots=True)
class _Pending:
    """A breakout under follow-up."""

    event_id: str
    labels: str
    keys: tuple[str, ...]
    price_ticks: int
    direction: int
    """+1: up (close above the level), -1: down."""
    bars_left: int
    start_ns: int
    quality: QualityStatus
    reasons: tuple[str, ...]


@dataclass(slots=True)
class _Day:
    day: date
    rth: _Span
    overnight: _Span
    vwap: _Vwap
    opening: dict[int, _Span]
    previous: tuple[Level, Level, Level]
    previous_ranges: tuple[int, ...]
    open_level: Level | None = None
    reported_open: bool = False
    reported_overnight: bool = False
    reported_opening: set[int] = field(default_factory=set)
    reported_expansion: bool = False
    highs: list[Swing] = field(default_factory=list)
    lows: list[Swing] = field(default_factory=list)


# ===================================================================================== engine
class SymbolStructure:
    """Market structure v1 of ONE symbol, fed with its closed bars in source-time order."""

    def __init__(
        self,
        symbol: str,
        spec: InstrumentSpec,
        calendar: CmeCalendar,
        params: MarketStructureSettings,
        *,
        display_timezone: str,
        close_grace_ns: int,
        history: Iterable[DaySummary] = (),
    ) -> None:
        if spec.tick_size is None:
            raise ContractViolationError(f"{symbol}: la structure de marché porte sur un contrat à terme")
        self.symbol = symbol
        self.spec = spec
        self.calendar = calendar
        self.params = params
        self.display_timezone = display_timezone
        self.close_grace_ns = close_grace_ns
        self.history: dict[date, DaySummary] = {s.trading_day: s for s in history if s.symbol == symbol}
        self.totals = StructureTotals()
        self._day: _Day | None = None
        self._pivot: deque[_BarView] = deque(maxlen=2 * params.swings.pivot_bars + 1)
        self._window: deque[_BarView] = deque(maxlen=params.consolidation.bars)
        self._ranges: deque[tuple[int, int]] = deque(maxlen=params.reference_bars + params.consolidation.bars)
        """(bar start, true range in ticks) of the recent complete bars with trades."""
        self._closes: deque[tuple[int, int, float | None]] = deque(maxlen=params.regime.window_bars + 1)
        """(bar start, close, session VWAP at that close) of the recent consecutive complete bars."""
        self._previous: _BarView | None = None
        """Last complete bar with trades since the last continuity break."""
        self._last_start: int | None = None
        self._last_end: int | None = None
        self._trend = Trend.INDETERMINEE
        self._reset: str | None = None
        """Why the structure was last reset during the day (continuity break), until the next break."""
        self._high_broken = True
        self._low_broken = True
        self._zone: Zone | None = None
        self._pending: list[_Pending] = []
        self._regime = Regime.INDISPONIBLE
        self._efficiency: float | None = None
        self._rank = 0

    # ------------------------------------------------------------------ entry points
    def on_bar(self, bar: StructureBar) -> StructureStep:
        if bar.symbol != self.symbol:
            raise ContractViolationError(f"barre {bar.symbol} donnée au moteur de structure de {self.symbol}")
        if self._last_start is not None and bar.start_ns <= self._last_start:
            raise ContractViolationError(f"{self.symbol}: barres hors de l'ordre du temps source")
        self._rank = 0
        events: list[StructureEvent] = []
        closed = None
        day = self.calendar.trading_day(bar.start_ns)
        if self._day is None or self._day.day != day:
            if self._day is not None:
                until = self._last_end if self._last_end is not None else bar.start_ns
                closed = self._close_day(events, until)
            current = self._open_day(day)
            events.append(self._levels_event(bar, "niveaux de la veille", current.previous))
        else:
            current = self._day
        gaps = bar.price_gaps()
        complete = not gaps
        hole = self._last_end is not None and bar.start_ns > self._last_end
        o, hi, lo, c = bar.open_ticks, bar.high_ticks, bar.low_ticks, bar.close_ticks
        view = None
        if complete and o is not None and hi is not None and lo is not None and c is not None:
            view = _BarView(bar.start_ns, bar.end_ns, o, hi, lo, c)
        self.totals.bars += 1
        self.totals.complete += complete
        self.totals.traded += view is not None

        if hole or not complete:
            events.extend(self._break_chain(bar, hole, gaps))
        elif view is not None:
            events.extend(self._follow(bar, view))
        self._accumulate(bar, complete, current)
        events.extend(self._levels_known(bar, current))
        reference = self._reference(bar.start_ns)
        if view is not None:
            previous = self._previous
            events.extend(self._breaks(bar, view, current))
            if previous is not None:
                events.extend(self._breakouts(bar, view, previous, current))
            events.extend(self._expansion(bar, view, previous, reference))
            self._ranges.append((view.start_ns, self._true_range(view, previous)))
            events.extend(self._swings(bar, view, current))
            events.extend(self._consolidation(bar, view))
            events.extend(self._regime_step(bar, view, current))
            self._previous = view
        events.extend(self._session_expansion(bar, current))
        self._last_start = bar.start_ns
        self._last_end = bar.end_ns if self._last_end is None else max(self._last_end, bar.end_ns)
        for event in events:
            self.totals.events[event.kind] += 1
        return StructureStep(self._state(bar, view, current, reference), tuple(events), closed)

    def finish(self) -> tuple[list[StructureEvent], DaySummary | None]:
        """End of the stream: breakouts still followed are undetermined; the last day is summarised
        (as far as it was recorded)."""
        events: list[StructureEvent] = []
        closed = None
        if self._day is not None and self._last_end is not None:
            closed = self._close_day(events, self._last_end, "fin du flux avant la fin du suivi")
            self._day = None
        for event in events:
            self.totals.events[event.kind] += 1
        return events, closed

    # ------------------------------------------------------------------ days
    def _open_day(self, day: date) -> _Day:
        rth_start, rth_end = self.calendar.rth_window(day)
        on_start, on_end = self.calendar.overnight_window(day)
        current = _Day(
            day=day,
            rth=_Span(rth_start, rth_end),
            overnight=_Span(on_start, on_end),
            vwap=_Vwap(_Span(rth_start, rth_end)),
            opening={
                m: _Span(rth_start, rth_start + m * NS_PER_MIN) for m in self.params.opening_range_minutes
            },
            previous=self._previous_levels(day),
            previous_ranges=self._previous_ranges(day),
        )
        self._day = current
        self._pivot.clear()
        self._window.clear()
        self._ranges.clear()
        self._closes.clear()
        self._previous = None
        self._last_end = None
        self._trend = Trend.INDETERMINEE
        self._reset = None
        self._high_broken = self._low_broken = True
        self._zone = None
        self._regime = Regime.INDISPONIBLE
        self._efficiency = None
        return current

    def _previous_levels(self, day: date) -> tuple[Level, Level, Level]:
        names = (
            ("veille.haut", "plus haut de la veille"),
            ("veille.bas", "plus bas de la veille"),
            ("veille.dernier", "dernier prix de la veille"),
        )
        before = [d for d in self.history if d < day]
        if not before:
            why = "aucune séance précédente enregistrée pour ce contrat"
            high, low, last = (Level(k, label, None, Coverage.UNAVAILABLE, note=why) for k, label in names)
            return high, low, last
        summary = self.history[max(before)]
        skipped = _weekdays_between(summary.trading_day, day)
        source = f"séance du {summary.trading_day.isoformat()}"
        extra = (
            f"{source} : {skipped} jour(s) ouvré(s) sans séance enregistrée depuis (jour férié ou séance non "
            "enregistrée)"
            if skipped
            else None
        )
        out = []
        for level, (key, label) in zip(
            (summary.rth_high, summary.rth_low, summary.rth_last), names, strict=True
        ):
            notes = [n for n in (None if level.note is None else f"{source} : {level.note}", extra) if n]
            if level.price_ticks is None:
                out.append(Level(key, label, None, Coverage.UNAVAILABLE, note="; ".join(notes) or source))
            elif notes:
                out.append(
                    Level(key, label, level.price_ticks, Coverage.PARTIAL, level.at_ns, "; ".join(notes))
                )
            else:
                out.append(Level(key, label, level.price_ticks, Coverage.COMPLETE, level.at_ns))
        return out[0], out[1], out[2]

    def _previous_ranges(self, day: date) -> tuple[int, ...]:
        ranges = [
            r for d in sorted(self.history) if d < day and (r := self.history[d].rth_range_ticks) is not None
        ]
        return tuple(ranges[-self.params.range_expansion.day_history :])

    def _close_day(
        self, events: list[StructureEvent], until_ns: int, why: str = "fin de la journée de trading"
    ) -> DaySummary:
        current = self._day
        assert current is not None  # noqa: S101 - called with a day open
        for pending in self._pending:
            events.append(self._undetermined(pending, until_ns, why))
        self._pending.clear()
        rth, clock = current.rth, self._clock
        overnight_high, overnight_low = self._overnight_levels(current)
        summary = DaySummary(
            symbol=self.symbol,
            trading_day=current.day,
            rth_open=self._open_level(current),
            rth_high=rth.level(
                "seance.haut", "plus haut de la séance", rth.high, rth.high_at, rth.end_ns, clock
            ),
            rth_low=rth.level("seance.bas", "plus bas de la séance", rth.low, rth.low_at, rth.end_ns, clock),
            rth_last=rth.level(
                "seance.dernier",
                "dernier prix de la séance",
                rth.last,
                rth.last_at,
                rth.end_ns,
                clock,
                last=True,
            ),
            overnight_high=overnight_high,
            overnight_low=overnight_low,
        )
        self.history[current.day] = summary
        return summary

    def _open_level(self, current: _Day) -> Level:
        if current.open_level is not None:
            return current.open_level
        if current.rth.first_ns is None:
            why = "aucune barre de la séance régulière enregistrée"
        else:
            why = "aucune transaction enregistrée pendant la séance régulière"
        return Level(OPEN_KEY, "ouverture de la séance", None, Coverage.UNAVAILABLE, note=why)

    def _segment(self, ts_ns: int, current: _Day) -> Segment:
        if ts_ns < current.rth.start_ns:
            return Segment.NUIT
        return Segment.SEANCE if ts_ns < current.rth.end_ns else Segment.APRES_SEANCE

    # ------------------------------------------------------------------ continuity
    def _break_chain(self, bar: StructureBar, hole: bool, gaps: list[str]) -> list[StructureEvent]:
        """A hole before the bar, or trades missing from it: what rests on consecutive bars restarts."""
        self.totals.breaks += 1
        if hole and self._last_end is not None:
            why = f"trou de données entre {self._clock(self._last_end)} et {self._clock(bar.start_ns)}"
        else:
            why = f"barre de {self._clock(bar.start_ns)} aux transactions incomplètes ({'; '.join(gaps)})"
        events = [self._undetermined(pending, bar.end_ns, why) for pending in self._pending]
        under_way = bool(
            self._pending
            or self._zone is not None
            or self._trend is not Trend.INDETERMINEE
            or not (self._high_broken and self._low_broken)
        )
        if under_way:
            self.totals.resets += 1
            self._reset = why
        self._pending.clear()
        self._pivot.clear()
        self._window.clear()
        self._closes.clear()
        self._previous = None
        self._zone = None
        self._trend = Trend.INDETERMINEE
        self._high_broken = self._low_broken = True
        self._regime = Regime.INDISPONIBLE
        self._efficiency = None
        return events

    # ------------------------------------------------------------------ levels
    def _accumulate(self, bar: StructureBar, complete: bool, current: _Day) -> None:
        current.overnight.add(bar, complete)
        current.rth.add(bar, complete)
        current.vwap.add(bar, complete)
        for span in current.opening.values():
            span.add(bar, complete)
        rth = current.rth
        if current.open_level is not None or rth.first_ns is None:
            return
        label = "ouverture de la séance"
        if rth.first_ns > rth.start_ns:
            why = f"enregistrement de la séance commencé à {self._clock(rth.first_ns)}, après l'ouverture"
            current.open_level = Level(OPEN_KEY, label, None, Coverage.UNAVAILABLE, note=why)
        elif rth.first_ns < rth.start_ns:
            why = "première barre à cheval sur l'ouverture"
            current.open_level = Level(OPEN_KEY, label, None, Coverage.UNAVAILABLE, note=why)
        elif rth.open is not None:
            missing = rth.missing(bar.end_ns, self._clock)
            coverage = Coverage.PARTIAL if missing else Coverage.COMPLETE
            note = "; ".join(missing) or None
            current.open_level = Level(OPEN_KEY, label, rth.open, coverage, rth.open_at, note)

    def _overnight_levels(self, current: _Day) -> tuple[Level, Level]:
        on, clock = current.overnight, self._clock
        return (
            on.level("nuit.haut", "plus haut de la nuit", on.high, on.high_at, on.end_ns, clock),
            on.level("nuit.bas", "plus bas de la nuit", on.low, on.low_at, on.end_ns, clock),
        )

    def _opening_levels(self, minutes: int, span: _Span) -> tuple[Level, Level]:
        name, clock = f"opening range {minutes} min", self._clock
        return (
            span.level(f"or{minutes}.haut", f"haut de l'{name}", span.high, span.high_at, span.end_ns, clock),
            span.level(f"or{minutes}.bas", f"bas de l'{name}", span.low, span.low_at, span.end_ns, clock),
        )

    def _levels_known(self, bar: StructureBar, current: _Day) -> list[StructureEvent]:
        rth = current.rth
        in_session = rth.start_ns <= bar.start_ns < rth.end_ns
        out = []
        levels: list[Level] = []
        titles = []
        if not current.reported_overnight and bar.start_ns >= rth.start_ns:
            current.reported_overnight = True
            if in_session:
                levels.extend(self._overnight_levels(current))
                titles.append("niveaux de la nuit")
        if not current.reported_open and current.open_level is not None:
            current.reported_open = True
            if in_session:
                levels.append(current.open_level)
                titles.append("ouverture de la séance")
        if levels:
            out.append(self._levels_event(bar, " et ".join(titles), levels))
        done = [
            m
            for m, span in current.opening.items()
            if m not in current.reported_opening and bar.end_ns >= span.end_ns
        ]
        if done:
            current.reported_opening.update(done)
            if in_session:
                ranges = [level for m in done for level in self._opening_levels(m, current.opening[m])]
                title = f"opening range{'s' if len(done) > 1 else ''} de {_join([str(m) for m in done])} min"
                out.append(self._levels_event(bar, title, ranges))
        return out

    def _reference_levels(self, current: _Day, at_ns: int) -> list[Level]:
        """Levels a close can break at ``at_ns``: each one known before that time."""
        levels: list[Level] = list(current.previous[:2])
        if at_ns >= current.rth.start_ns:
            levels.extend(self._overnight_levels(current))
        for minutes, span in current.opening.items():
            if minutes in current.reported_opening and span.end_ns <= at_ns:
                levels.extend(self._opening_levels(minutes, span))
        if self._zone is not None:
            z = self._zone
            levels.append(
                Level("consolidation.haut", "haut de la consolidation", z.high_ticks, Coverage.COMPLETE)
            )
            levels.append(
                Level("consolidation.bas", "bas de la consolidation", z.low_ticks, Coverage.COMPLETE)
            )
        return [level for level in levels if level.usable]

    # ------------------------------------------------------------------ swings and structure
    def _swings(self, bar: StructureBar, view: _BarView, current: _Day) -> list[StructureEvent]:
        self._pivot.append(view)
        if len(self._pivot) < (self._pivot.maxlen or 0):
            return []
        k = self.params.swings.pivot_bars
        bars = list(self._pivot)
        middle, before, after = bars[k], bars[:k], bars[k + 1 :]
        out = []
        if all(middle.high > b.high for b in before) and all(middle.high >= b.high for b in after):
            out.append(self._swing(bar, StructureKind.SOMMET, middle, current))
        if all(middle.low < b.low for b in before) and all(middle.low <= b.low for b in after):
            out.append(self._swing(bar, StructureKind.CREUX, middle, current))
        return out

    def _swing(
        self, bar: StructureBar, kind: StructureKind, middle: _BarView, current: _Day
    ) -> StructureEvent:
        high = kind is StructureKind.SOMMET
        price = middle.high if high else middle.low
        series = current.highs if high else current.lows
        label = None
        if series:
            prior = series[-1].price_ticks
            if high:
                label = "HH" if price > prior else "LH" if price < prior else "EH"
            else:
                label = "HL" if price > prior else "LL" if price < prior else "EL"
        series.append(Swing(kind, price, middle.start_ns, bar.end_ns, label))
        if high:
            self._high_broken = False
        else:
            self._low_broken = False
        name = "sommet" if high else "creux"
        relation = _LABELS_FR[label] if label else "premier de la journée"
        k = self.params.swings.pivot_bars
        text = (
            f"{name} à {self._px(price)} (barre de {self._hhmm(middle.start_ns)}), confirmé par {k} barre(s) "
            f"complète(s) de part et d'autre : {relation} ; structure {_TREND_FR[self._trend]}"
        )
        facts = (self._fact(bar, f"prix_{name}", self._points(price), Unit.INDEX_POINTS),)
        window = (middle.start_ns, bar.end_ns)
        return self._event(bar, kind, text, facts, {"pivot_bars": k}, window=window, level=price)

    def _breaks(self, bar: StructureBar, view: _BarView, current: _Day) -> list[StructureEvent]:
        high = current.highs[-1] if current.highs and not self._high_broken else None
        low = current.lows[-1] if current.lows and not self._low_broken else None
        if high is not None and view.close > high.price_ticks:
            self._high_broken = True
            return [self._break_event(bar, view, high, up=True)]
        if low is not None and view.close < low.price_ticks:
            self._low_broken = True
            return [self._break_event(bar, view, low, up=False)]
        return []

    def _break_event(self, bar: StructureBar, view: _BarView, swing: Swing, *, up: bool) -> StructureEvent:
        before = self._trend
        after = Trend.HAUSSIERE if up else Trend.BAISSIERE
        shift = before not in (Trend.INDETERMINEE, after)
        self._trend = after
        if shift:
            meaning = f"changement de structure : {_TREND_FR[before]} -> {_TREND_FR[after]}"
        elif before is Trend.INDETERMINEE:
            first = (
                f"première cassure depuis la remise à zéro de la structure ({self._reset})"
                if self._reset
                else "première cassure de la journée"
            )
            meaning = f"{first} : structure {_TREND_FR[after]}"
            self._reset = None
        else:
            meaning = f"continuation de la structure {_TREND_FR[after]}"
        name = "MARKET STRUCTURE SHIFT" if shift else "BREAK OF STRUCTURE"
        side = "haussier" if up else "baissier"
        where = "au-dessus du dernier sommet" if up else "sous le dernier creux"
        text = (
            f"{name} {side} : clôture {self._px(view.close)} {where} {self._px(swing.price_ticks)} "
            f"(barre de {self._hhmm(swing.bar_start_ns)}) ; {meaning}"
        )
        facts = (
            self._fact(bar, "cloture", self._points(view.close), Unit.INDEX_POINTS),
            self._fact(bar, "niveau_casse", self._points(swing.price_ticks), Unit.INDEX_POINTS),
            self._fact(bar, "depassement", abs(view.close - swing.price_ticks), Unit.TICKS),
        )
        return self._event(
            bar,
            StructureKind.MSS if shift else StructureKind.BOS,
            text,
            facts,
            {"pivot_bars": self.params.swings.pivot_bars},
            window=(swing.bar_start_ns, bar.end_ns),
            level=swing.price_ticks,
            sens=Sens.HAUSSE if up else Sens.BAISSE,
        )

    # ------------------------------------------------------------------ breakouts
    def _breakouts(
        self, bar: StructureBar, view: _BarView, previous: _BarView, current: _Day
    ) -> list[StructureEvent]:
        groups: dict[tuple[int, int], list[Level]] = {}
        for level in self._reference_levels(current, bar.start_ns):
            price = level.price_ticks
            assert price is not None  # noqa: S101 - usable levels only
            if previous.close <= price < view.close:
                groups.setdefault((price, 1), []).append(level)
            elif previous.close >= price > view.close:
                groups.setdefault((price, -1), []).append(level)
        confirm = self.params.breakout.confirm_bars
        out = []
        for (price, direction), levels in sorted(groups.items()):
            keys = tuple(level.key for level in levels)
            if any(p.direction == direction and set(p.keys) & set(keys) for p in self._pending):
                continue
            labels = _join([level.label for level in levels])
            partial = tuple(
                f"{level.label} : {level.note}" for level in levels if level.coverage is not Coverage.COMPLETE
            )
            exit_zone = any(key.startswith("consolidation.") for key in keys)
            if exit_zone:
                self._zone = None
                self._window.clear()
            what = "sortie de consolidation" if exit_zone else "cassure"
            way, where = ("haussière", "au-dessus du") if direction > 0 else ("baissière", "sous le")
            text = (
                f"{what} {way} : clôture {self._px(view.close)} {where} {labels} ({self._px(price)}), "
                f"clôture précédente {self._px(previous.close)} ; suivie sur {confirm} clôture(s)"
            )
            facts = (
                self._fact(bar, "cloture", self._points(view.close), Unit.INDEX_POINTS),
                self._fact(bar, "cloture_precedente", self._points(previous.close), Unit.INDEX_POINTS),
                self._fact(bar, "niveau", self._points(price), Unit.INDEX_POINTS),
            )
            quality = QualityStatus.DEGRADED if partial else QualityStatus.OK
            event = self._event(
                bar,
                StructureKind.SORTIE_CONSOLIDATION if exit_zone else StructureKind.CASSURE,
                text,
                facts,
                {"confirm_bars": confirm},
                window=(previous.start_ns, bar.end_ns),
                level=price,
                quality=quality,
                reasons=partial,
                sens=_direction_sens(direction),
            )
            out.append(event)
            self._pending.append(
                _Pending(
                    event.event_id, labels, keys, price, direction, confirm, bar.start_ns, quality, partial
                )
            )
        return out

    def _follow(self, bar: StructureBar, view: _BarView) -> list[StructureEvent]:
        out: list[StructureEvent] = []
        still: list[_Pending] = []
        confirm = self.params.breakout.confirm_bars
        for pending in self._pending:
            up = pending.direction > 0
            back = view.close <= pending.price_ticks if up else view.close >= pending.price_ticks
            pending.bars_left -= 1
            if back:
                side = "sous le" if up else "au-dessus du"
                text = (
                    f"fausse cassure : suite de {pending.event_id}, clôture {self._px(view.close)} revenue "
                    f"{side} {pending.labels} ({self._px(pending.price_ticks)}) ou à son niveau, à la "
                    f"clôture n° {confirm - pending.bars_left} sur {confirm}"
                )
                out.append(self._follow_event(bar, view, pending, StructureKind.FAUSSE_CASSURE, text))
            elif pending.bars_left == 0:
                text = (
                    f"cassure tenue : suite de {pending.event_id}, aucune des {confirm} clôture(s) suivantes "
                    f"revenue de l'autre côté du {pending.labels} ({self._px(pending.price_ticks)})"
                )
                out.append(self._follow_event(bar, view, pending, StructureKind.CASSURE_TENUE, text))
            else:
                still.append(pending)
        self._pending = still
        return out

    def _follow_event(
        self, bar: StructureBar, view: _BarView, pending: _Pending, kind: StructureKind, text: str
    ) -> StructureEvent:
        facts = (
            self._fact(bar, "cloture", self._points(view.close), Unit.INDEX_POINTS),
            self._fact(bar, "niveau", self._points(pending.price_ticks), Unit.INDEX_POINTS),
        )
        return self._event(
            bar,
            kind,
            text,
            facts,
            {"confirm_bars": self.params.breakout.confirm_bars},
            window=(pending.start_ns, bar.end_ns),
            level=pending.price_ticks,
            quality=pending.quality,
            reasons=pending.reasons,
            refers_to=pending.event_id,
            sens=_direction_sens(pending.direction),
        )

    def _undetermined(self, pending: _Pending, end_ns: int, why: str) -> StructureEvent:
        return StructureEvent(
            event_id=f"{pending.event_id}-SUIVI",
            kind=StructureKind.CASSURE_INDETERMINEE,
            nature=Nature.FAIT_OBSERVE,
            symbol=self.symbol,
            at_ns=end_ns,
            window=(pending.start_ns, end_ns),
            text=f"suivi de {pending.event_id} ({pending.labels}) indéterminé : {why}",
            facts=(),
            parameters=MappingProxyType({"confirm_bars": self.params.breakout.confirm_bars}),
            quality=QualityStatus.DEGRADED,
            reasons=(*pending.reasons, why),
            level_ticks=pending.price_ticks,
            refers_to=pending.event_id,
            sens=_direction_sens(pending.direction),
        )

    # ------------------------------------------------------------------ ranges
    @staticmethod
    def _true_range(view: _BarView, previous: _BarView | None) -> int:
        if previous is None:
            return view.high - view.low
        return max(view.high, previous.close) - min(view.low, previous.close)

    def _reference(self, before_ns: int) -> float | None:
        """Median true range of the ``reference_bars`` complete bars with trades before ``before_ns``."""
        n = self.params.reference_bars
        ranges = [r for start, r in self._ranges if start < before_ns][-n:]
        return float(statistics.median(ranges)) if len(ranges) == n else None

    def _expansion(
        self, bar: StructureBar, view: _BarView, previous: _BarView | None, reference: float | None
    ) -> list[StructureEvent]:
        if reference is None or reference <= 0:
            return []
        true_range = self._true_range(view, previous)
        ratio = true_range / reference
        p = self.params.range_expansion
        if ratio < p.bar_multiple:
            return []
        if view.close == view.open:
            way = "sans direction"
        else:
            way = "haussière" if view.close > view.open else "baissière"
        text = (
            f"expansion de range : étendue vraie {true_range} ticks = {ratio:.1f} x l'étendue de référence "
            f"({reference:g} ticks, médiane des {self.params.reference_bars} barres complètes précédentes) ; "
            f"barre {way} (ouverture {self._px(view.open)}, clôture {self._px(view.close)})"
        )
        facts = (
            self._fact(bar, "etendue_vraie", true_range, Unit.TICKS),
            self._fact(bar, "etendue_reference", reference, Unit.TICKS),
            self._fact(bar, "rapport", round(ratio, 4), Unit.RATIO),
        )
        params = {"bar_multiple": p.bar_multiple, "reference_bars": self.params.reference_bars}
        sens = None if view.close == view.open else _direction_sens(view.close - view.open)
        return [
            self._event(bar, StructureKind.EXPANSION_BARRE, text, facts, params, level=view.close, sens=sens)
        ]

    def _session_expansion(self, bar: StructureBar, current: _Day) -> list[StructureEvent]:
        rth = current.rth
        p = self.params.range_expansion
        in_session = rth.start_ns <= bar.start_ns < rth.end_ns
        if current.reported_expansion or not in_session or rth.high is None or rth.low is None:
            return []
        history = current.previous_ranges
        if len(history) < p.day_min_history:
            return []
        median = float(statistics.median(history))
        running = rth.high - rth.low
        if median <= 0 or running < p.day_multiple * median:
            return []
        current.reported_expansion = True
        missing = tuple(rth.missing(bar.end_ns, self._clock))
        new_high, new_low = rth.high_at == bar.start_ns, rth.low_at == bar.start_ns
        sens = None if new_high == new_low else Sens.HAUSSE if new_high else Sens.BAISSE
        text = (
            f"expansion de la séance : étendue {running} ticks depuis l'ouverture = {running / median:.2f} x "
            f"la médiane des {len(history)} séances précédentes complètes ({median:g} ticks)"
        )
        facts = (
            self._fact(bar, "etendue_seance", running, Unit.TICKS),
            self._fact(bar, "mediane_seances_precedentes", median, Unit.TICKS),
            self._fact(bar, "seances_comparees", len(history), Unit.COUNT),
        )
        params = {
            "day_multiple": p.day_multiple,
            "day_history": p.day_history,
            "day_min_history": p.day_min_history,
        }
        return [
            self._event(
                bar,
                StructureKind.EXPANSION_SEANCE,
                text,
                facts,
                params,
                window=(rth.start_ns, bar.end_ns),
                quality=QualityStatus.DEGRADED if missing else QualityStatus.OK,
                reasons=missing,
                sens=sens,
            )
        ]

    # ------------------------------------------------------------------ consolidation
    def _consolidation(self, bar: StructureBar, view: _BarView) -> list[StructureEvent]:
        self._window.append(view)
        n = self.params.consolidation.bars
        if self._zone is not None or len(self._window) < n:
            return []
        start = self._window[0].start_ns
        reference = self._reference(start)
        if reference is None or reference <= 0:
            return []
        high = max(b.high for b in self._window)
        low = min(b.low for b in self._window)
        height = high - low
        limit = self.params.consolidation.max_range_ref
        if height > limit * reference:
            return []
        self._zone = Zone(high, low, start, bar.end_ns, reference)
        text = (
            f"consolidation : {n} barres complètes consécutives depuis {self._hhmm(start)} entre "
            f"{self._px(low)} et {self._px(high)}, hauteur {height} ticks = {height / reference:.2f} x "
            f"l'étendue de référence ({reference:g} ticks, médiane des {self.params.reference_bars} barres "
            "précédentes)"
        )
        facts = (
            self._fact(bar, "haut_zone", self._points(high), Unit.INDEX_POINTS),
            self._fact(bar, "bas_zone", self._points(low), Unit.INDEX_POINTS),
            self._fact(bar, "hauteur", height, Unit.TICKS),
            self._fact(bar, "etendue_reference", reference, Unit.TICKS),
        )
        params = {"bars": n, "max_range_ref": limit, "reference_bars": self.params.reference_bars}
        return [
            self._event(bar, StructureKind.CONSOLIDATION, text, facts, params, window=(start, bar.end_ns))
        ]

    # ------------------------------------------------------------------ regime
    def _regime_step(self, bar: StructureBar, view: _BarView, current: _Day) -> list[StructureEvent]:
        self._closes.append((view.start_ns, view.close, current.vwap.value()))
        p = self.params.regime
        if len(self._closes) < p.window_bars + 1:
            return []
        closes = [c for _, c, _ in self._closes]
        path = sum(abs(b - a) for a, b in itertools.pairwise(closes))
        net = abs(closes[-1] - closes[0])
        if path == 0:
            self._efficiency = None
            regime = Regime.INDISPONIBLE
        else:
            self._efficiency = net / path
            if self._efficiency >= p.directional_min_er:
                regime = Regime.DIRECTIONNEL
            elif self._efficiency <= p.rotational_max_er:
                regime = Regime.ROTATIONNEL
            else:
                regime = Regime.INTERMEDIAIRE
        if regime is self._regime:
            return []
        before, self._regime = self._regime, regime
        crosses = self._vwap_crosses()
        ratio = "non défini (aucun mouvement)" if self._efficiency is None else f"{self._efficiency:.2f}"
        text = (
            f"régime {_REGIME_FR[regime]} (avant : {_REGIME_FR[before]}) : rendement d'efficacité des "
            f"clôtures sur {p.window_bars} barres {ratio} (déplacement net {net} ticks pour un trajet de "
            f"{path} ticks)" + ("" if crosses is None else f" ; {crosses} croisement(s) de la VWAP de séance")
        )
        facts = [
            self._fact(bar, "deplacement_net", net, Unit.TICKS),
            self._fact(bar, "trajet", path, Unit.TICKS),
        ]
        if self._efficiency is not None:
            facts.append(self._fact(bar, "rendement_efficacite", round(self._efficiency, 4), Unit.RATIO))
        if crosses is not None:
            facts.append(self._fact(bar, "croisements_vwap", crosses, Unit.COUNT))
        params = {
            "window_bars": p.window_bars,
            "directional_min_er": p.directional_min_er,
            "rotational_max_er": p.rotational_max_er,
        }
        window = (self._closes[0][0], bar.end_ns)
        return [self._event(bar, StructureKind.REGIME, text, tuple(facts), params, window=window)]

    def _vwap_crosses(self) -> int | None:
        """Changes of side of the close against the session VWAP over the window (None if the VWAP
        did not exist at every close)."""
        sides = []
        for _, close, vwap in self._closes:
            if vwap is None:
                return None
            if close != vwap:
                sides.append(close > vwap)
        return sum(1 for a, b in itertools.pairwise(sides) if a != b)

    # ------------------------------------------------------------------ state
    def _state(
        self, bar: StructureBar, view: _BarView | None, current: _Day, reference: float | None
    ) -> StructureState:
        rth, clock = current.rth, self._clock
        segment = self._segment(bar.start_ns, current)
        levels: list[Level] = []
        if current.open_level is not None:
            levels.append(current.open_level)
        if rth.first_ns is not None:
            levels.append(
                rth.level("seance.haut", "plus haut de la séance", rth.high, rth.high_at, bar.end_ns, clock)
            )
            levels.append(
                rth.level("seance.bas", "plus bas de la séance", rth.low, rth.low_at, bar.end_ns, clock)
            )
        levels.extend(current.previous)
        if bar.start_ns >= rth.start_ns:
            levels.extend(self._overnight_levels(current))
        for minutes in sorted(current.reported_opening):
            levels.extend(self._opening_levels(minutes, current.opening[minutes]))
        vwap, sigma = current.vwap.value(), current.vwap.sigma()
        missing = current.vwap.span.missing(bar.end_ns, clock)
        vwap_note: str | None
        if vwap is None:
            vwap_coverage = Coverage.UNAVAILABLE
            if bar.start_ns < rth.start_ns:
                vwap_note = "séance régulière pas encore ouverte"
            else:
                vwap_note = "; ".join(missing) or "aucune transaction de la séance régulière"
        elif missing:
            vwap_coverage, vwap_note = Coverage.PARTIAL, "; ".join(missing)
        else:
            vwap_coverage, vwap_note = Coverage.COMPLETE, None
        bands: tuple[tuple[float, float, float], ...] = ()
        if vwap is not None and sigma is not None:
            bands = tuple((k, vwap - k * sigma, vwap + k * sigma) for k in self.params.vwap.bands_sigma)
        gap = gap_sigma = None
        if vwap is not None and view is not None and segment is Segment.SEANCE:
            gap = view.close - vwap
            gap_sigma = gap / sigma if sigma else None
        ratio = None
        history = current.previous_ranges
        enough = len(history) >= self.params.range_expansion.day_min_history
        if rth.high is not None and rth.low is not None and enough:
            median = float(statistics.median(history))
            ratio = (rth.high - rth.low) / median if median > 0 else None
        return StructureState(
            symbol=self.symbol,
            start_ns=bar.start_ns,
            end_ns=bar.end_ns,
            trading_day=current.day,
            segment=segment,
            complete=not bar.price_gaps(),
            close_ticks=None if view is None else view.close,
            levels=tuple(levels),
            vwap_ticks=vwap,
            vwap_sigma_ticks=sigma,
            vwap_bands=bands,
            vwap_coverage=vwap_coverage,
            vwap_note=vwap_note,
            close_vwap_gap_ticks=gap,
            close_vwap_gap_sigma=gap_sigma,
            trend=self._trend,
            last_high=current.highs[-1] if current.highs else None,
            last_low=current.lows[-1] if current.lows else None,
            consolidation=self._zone,
            reference_range_ticks=reference,
            efficiency_ratio=self._efficiency,
            regime=self._regime,
            session_range_ratio=ratio,
        )

    # ------------------------------------------------------------------ helpers
    def _levels_event(self, bar: StructureBar, what: str, levels: Sequence[Level]) -> StructureEvent:
        parts: list[str] = []
        reasons: list[str] = []
        facts: list[MetricValue] = []
        unavailable: dict[str, list[str]] = {}
        for level in levels:
            if level.price_ticks is None:
                unavailable.setdefault(level.note or "", []).append(level.label)
                continue
            part = f"{level.label} {self._px(level.price_ticks)}"
            if level.coverage is Coverage.PARTIAL:
                part += f" (partiel : {level.note})"
                reasons.append(f"{level.label} : {level.note}")
            parts.append(part)
            facts.append(self._fact(bar, level.key, self._points(level.price_ticks), Unit.INDEX_POINTS))
        for note, labels in unavailable.items():
            plural = "s" if len(labels) > 1 else ""
            parts.append(f"{_join(labels)} indisponible{plural} ({note})")
            reasons.append(f"{_join(labels)} : {note}")
        return self._event(
            bar,
            StructureKind.NIVEAU,
            f"{what} : " + " ; ".join(parts),
            tuple(facts),
            {},
            quality=QualityStatus.DEGRADED if reasons else QualityStatus.OK,
            reasons=tuple(reasons),
        )

    def _event(
        self,
        bar: StructureBar,
        kind: StructureKind,
        text: str,
        facts: tuple[MetricValue, ...],
        parameters: Mapping[str, float | int],
        *,
        window: tuple[int, int] | None = None,
        level: int | None = None,
        quality: QualityStatus = QualityStatus.OK,
        reasons: tuple[str, ...] = (),
        refers_to: str | None = None,
        sens: Sens | None = None,
    ) -> StructureEvent:
        if refers_to is not None:
            event_id = f"{refers_to}-SUIVI"
        else:
            self._rank += 1
            stamp = ns_to_zone(bar.start_ns, "UTC")
            event_id = f"{self.symbol}-{stamp:%Y%m%dT%H%M%S}Z-{_CODES[kind]}-{self._rank}"
        return StructureEvent(
            event_id=event_id,
            kind=kind,
            nature=Nature.FAIT_OBSERVE,
            symbol=self.symbol,
            at_ns=bar.end_ns,
            window=window or (bar.start_ns, bar.end_ns),
            text=text,
            facts=facts,
            parameters=MappingProxyType(dict(parameters)),
            quality=quality,
            reasons=reasons,
            level_ticks=level,
            refers_to=refers_to,
            sens=sens,
        )

    def _fact(self, bar: StructureBar, name: str, value: float | int, unit: Unit) -> MetricValue:
        return MetricValue(
            name=name,
            value=value,
            unit=unit,
            provenance=Provenance.INTERNALLY_CALCULATED,
            source=Source.FLUXES,
            ts_computed_ns=bar.end_ns + self.close_grace_ns,
            ts_event_ns=bar.end_ns,
            formula_id=FORMULA_ID,
            input_refs=(f"barre {self.symbol} {format_ns_iso(bar.start_ns)}",),
            quality=QualityStatus.OK,
        )

    def _px(self, ticks: int) -> str:
        return f"{self.spec.ticks_to_price(ticks):.2f}"

    def _points(self, ticks: int) -> float:
        return float(self.spec.ticks_to_price(ticks))

    def _clock(self, ts_ns: int) -> str:
        return f"{ns_to_zone(ts_ns, self.display_timezone):%H:%M:%S}"

    def _hhmm(self, ts_ns: int) -> str:
        return f"{ns_to_zone(ts_ns, self.display_timezone):%H:%M}"


_TREND_FR: Final[Mapping[Trend, str]] = MappingProxyType(
    {Trend.HAUSSIERE: "haussière", Trend.BAISSIERE: "baissière", Trend.INDETERMINEE: "indéterminée"}
)
_REGIME_FR: Final[Mapping[Regime, str]] = MappingProxyType(
    {
        Regime.DIRECTIONNEL: "directionnel",
        Regime.ROTATIONNEL: "rotationnel",
        Regime.INTERMEDIAIRE: "intermédiaire",
        Regime.INDISPONIBLE: "indisponible",
    }
)
_LABELS_FR: Final[Mapping[str, str]] = MappingProxyType(
    {
        "HH": "plus haut que le sommet précédent (HH)",
        "LH": "plus bas que le sommet précédent (LH)",
        "EH": "égal au sommet précédent (EH)",
        "HL": "plus haut que le creux précédent (HL)",
        "LL": "plus bas que le creux précédent (LL)",
        "EL": "égal au creux précédent (EL)",
    }
)


def _direction_sens(direction: int) -> Sens:
    return Sens.HAUSSE if direction > 0 else Sens.BAISSE


def _join(items: Sequence[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " et " + items[-1]


def _weekdays_between(earlier: date, later: date) -> int:
    """Weekdays strictly between two dates (the exchange holidays are not known to FLUXES)."""
    count = 0
    day = earlier + timedelta(days=1)
    while day < later:
        count += day.weekday() < 5
        day += timedelta(days=1)
    return count


class MarketStructure:
    """One ``SymbolStructure`` per symbol, created on its first bar with that symbol's history."""

    def __init__(
        self,
        calendar: CmeCalendar,
        params: MarketStructureSettings,
        *,
        display_timezone: str,
        close_grace_ns: int,
        history: Callable[[str], Iterable[DaySummary]] | None = None,
    ) -> None:
        self.calendar = calendar
        self.params = params
        self.display_timezone = display_timezone
        self.close_grace_ns = close_grace_ns
        self.history = history
        self.engines: dict[str, SymbolStructure] = {}

    def on_bar(self, bar: StructureBar, spec: InstrumentSpec) -> StructureStep:
        engine = self.engines.get(bar.symbol)
        if engine is None:
            engine = self.engines[bar.symbol] = SymbolStructure(
                bar.symbol,
                spec,
                self.calendar,
                self.params,
                display_timezone=self.display_timezone,
                close_grace_ns=self.close_grace_ns,
                history=self.history(bar.symbol) if self.history is not None else (),
            )
        return engine.on_bar(bar)

    def finish(self) -> list[tuple[list[StructureEvent], DaySummary | None]]:
        return [self.engines[symbol].finish() for symbol in sorted(self.engines)]
