"""Future results of an observation, per holding horizon, after costs (docs/formulas/resultats_futurs_v1.md).

An observation is a moment when FLUXES knew something: an engine event, or simply the close of a bar
of the regular session (the reference every configuration has to beat). From that moment, the trades
the order flow engine put into its bars give, for each horizon of ``config/horizons.yaml``:

* the entry: the first trade at or after the moment the information was known plus the reaction time;
* the exit: the last trade before entry + horizon, or before the end of the regular session;
* the move (exit - entry) and the highest and lowest prices traded in between;
* the net result of buying and of selling one contract, after commission and slippage, with the same
  cost model for every horizon (spec 5.4).

Nothing is filled in: a window not covered by contiguous complete bars gives no result, only the reason.
No result crosses the end of the regular session (no overnight position, spec 5.3). The results are
computed once the trading day of the observation is over, from data that came after the observation
only for the outcome itself: the observation never sees them. Pure: time is an input, no clock is read.
"""

from __future__ import annotations

import bisect
from array import array
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import Final, Protocol

from fluxes.config.models import CostSettings, HorizonSettings
from fluxes.core.calendar import CmeCalendar
from fluxes.core.errors import ConfigurationError, ContractViolationError
from fluxes.core.instruments import InstrumentSpec
from fluxes.core.time import NS_PER_S

FORMULA_ID: Final = "resultats_futurs_v1"
CENT: Final = Decimal("0.01")
REFERENCE: Final = "barre"
"""Source of the reference observations: the close of every bar of the regular session."""


class OutcomeStatus(StrEnum):
    COMPLET = "COMPLET"
    """Entry and exit found, the whole window covered by contiguous complete bars."""
    INCOMPLET = "INCOMPLET"
    """Data missing somewhere in the window (hole, incomplete bar, recording stopped): no value."""
    HORS_SEANCE = "HORS_SEANCE"
    """Known outside the regular session, or the horizon would carry the position past its end."""


@dataclass(frozen=True, slots=True)
class Horizon:
    family: str
    """A (scalping), B (intraday) or C (day trading): spec 5.1 to 5.3."""
    label: str
    seconds: int | None
    """Holding time from the entry; None: until the end of the regular session."""

    @property
    def name(self) -> str:
        if self.seconds is None:
            return "fin de séance"
        if self.seconds % 3600 == 0:
            return f"{self.seconds // 3600} h"
        if self.seconds % 60 == 0:
            return f"{self.seconds // 60} min"
        return f"{self.seconds} s"


def horizons_from(settings: HorizonSettings) -> tuple[Horizon, ...]:
    out: list[Horizon] = []
    for family in sorted(settings.families):
        spec = settings.families[family]
        out.extend(Horizon(family, spec.label, s) for s in spec.seconds)
        if spec.to_session_end:
            out.append(Horizon(family, spec.label, None))
    return tuple(out)


@dataclass(frozen=True, slots=True)
class CostAssumption:
    """What a round trip of one contract costs, the same for every horizon (spec 5.4)."""

    instrument: str
    """Root of the contract (ES, MES): results of instruments with different costs are never mixed."""
    model_id: str
    commission_usd: Decimal
    """Round turn, one contract."""
    slippage_ticks: Decimal
    """Per side."""
    tick_value_usd: Decimal
    order_type: str
    reaction_ns: int

    def net_usd(self, move_ticks: int) -> Decimal:
        """Net result of a position that gained ``move_ticks`` before costs."""
        ticks = Decimal(move_ticks) - 2 * self.slippage_ticks
        return (ticks * self.tick_value_usd - self.commission_usd).quantize(CENT)


def cost_assumption(costs: CostSettings, horizons: HorizonSettings, spec: InstrumentSpec) -> CostAssumption:
    model_id = costs.reference_model
    model = costs.models[model_id]
    commission = model.commission_round_turn_usd.get(spec.root)
    if commission is None:
        raise ConfigurationError(
            f"config/costs.yaml : commission aller-retour inconnue pour {spec.root} dans le modèle {model_id}"
        )
    if spec.tick_value_usd is None:
        raise ConfigurationError(f"{spec.root} : valeur du tick inconnue (config/instruments.yaml)")
    return CostAssumption(
        instrument=spec.root,
        model_id=model_id,
        commission_usd=commission,
        slippage_ticks=model.slippage_ticks_per_side[horizons.order_type],
        tick_value_usd=spec.tick_value_usd,
        order_type=horizons.order_type,
        reaction_ns=round(horizons.reaction_seconds * NS_PER_S),
    )


@dataclass(frozen=True, slots=True)
class Observation:
    observation_id: str
    source: str
    """Engine that produced it (``orderflow``, ``structure``) or ``REFERENCE`` for every bar."""
    kind: str
    sens: str | None
    symbol: str
    known_ns: int
    """Source time from which the information was available: end of its bar plus the grace period."""
    quality: str
    context: tuple[tuple[str, str], ...] = ()
    """Conditions known at that moment, as (dimension, value): period of the day, volatility regimes,
    market structure... from the bars ended by then only (never from what followed)."""


@dataclass(frozen=True, slots=True)
class Outcome:
    observation: Observation
    horizon: Horizon
    costs: CostAssumption
    """The assumption the net results were computed with (also given when there is no result)."""
    status: OutcomeStatus
    reason: str | None = None
    entry_ns: int | None = None
    entry_ticks: int | None = None
    exit_ns: int | None = None
    exit_ticks: int | None = None
    up_ticks: int | None = None
    """Highest price traded from the entry to the exit, minus the entry price (>= 0)."""
    down_ticks: int | None = None
    """Entry price minus the lowest price traded from the entry to the exit (>= 0)."""
    net_buy_usd: Decimal | None = None
    net_sell_usd: Decimal | None = None

    def __post_init__(self) -> None:
        values = (
            self.entry_ns,
            self.entry_ticks,
            self.exit_ns,
            self.exit_ticks,
            self.up_ticks,
            self.down_ticks,
            self.net_buy_usd,
            self.net_sell_usd,
        )
        if self.status is OutcomeStatus.COMPLET:
            if any(v is None for v in values) or self.reason is not None:
                raise ContractViolationError("un résultat complet porte toutes ses valeurs et aucune raison")
        elif any(v is not None for v in values) or not self.reason:
            raise ContractViolationError(
                "un résultat non calculé ne porte aucune valeur, seulement sa raison"
            )

    @property
    def move_ticks(self) -> int | None:
        if self.exit_ticks is None or self.entry_ticks is None:
            return None
        return self.exit_ticks - self.entry_ticks


class CoverageBar(Protocol):
    """What the collector needs from a closed bar."""

    @property
    def symbol(self) -> str: ...
    @property
    def start_ns(self) -> int: ...
    @property
    def end_ns(self) -> int: ...
    @property
    def late_trades_by_bar(self) -> Mapping[int, int]: ...
    def price_gaps(self) -> list[str]: ...


# --------------------------------------------------------------------------------------- price path
class PricePath:
    """Trades of one symbol and one trading day (regular session only): source time and price."""

    def __init__(self) -> None:
        self.times = array("q")
        self.prices = array("q")
        self._ordered = True

    def __len__(self) -> int:
        return len(self.times)

    def add(self, ts_ns: int, price_ticks: int) -> None:
        if self.times and ts_ns < self.times[-1]:
            self._ordered = False
        self.times.append(ts_ns)
        self.prices.append(price_ticks)

    def freeze(self) -> None:
        """Order by source time; trades at the same time keep their arrival order."""
        if self._ordered:
            return
        order = sorted(range(len(self.times)), key=self.times.__getitem__)
        self.times = array("q", (self.times[i] for i in order))
        self.prices = array("q", (self.prices[i] for i in order))
        self._ordered = True

    def first_at_or_after(self, ts_ns: int) -> int | None:
        i = bisect.bisect_left(self.times, ts_ns)
        return i if i < len(self.times) else None

    def last_before(self, ts_ns: int) -> int | None:
        i = bisect.bisect_left(self.times, ts_ns) - 1
        return i if i >= 0 else None


@dataclass(slots=True)
class _BarMark:
    start_ns: int
    end_ns: int
    gaps: list[str]


@dataclass(slots=True)
class _Day:
    symbol: str
    day: date
    rth: tuple[int, int]
    path: PricePath = field(default_factory=PricePath)
    bars: list[_BarMark] = field(default_factory=list)
    by_start: dict[int, _BarMark] = field(default_factory=dict)
    observations: list[Observation] = field(default_factory=list)

    def missing(self, start_ns: int, end_ns: int, clock: Callable[[int], str]) -> str | None:
        """Why [start, end) is not covered by contiguous complete bars; None when it is."""
        starts = [b.start_ns for b in self.bars]
        i = bisect.bisect_right(starts, start_ns) - 1
        if i < 0 or self.bars[i].end_ns <= start_ns:
            return self._outside(i, clock)
        previous_end: int | None = None
        while i < len(self.bars) and self.bars[i].start_ns < end_ns:
            bar = self.bars[i]
            if previous_end is not None and bar.start_ns > previous_end:
                return f"trou de données entre {clock(previous_end)} et {clock(bar.start_ns)}"
            if bar.gaps:
                return f"barre de {clock(bar.start_ns)} incomplète ({' ; '.join(bar.gaps)})"
            previous_end = bar.end_ns
            i += 1
        if previous_end is not None and previous_end < end_ns:
            return self._outside(i - 1, clock)
        return None

    def _outside(self, i: int, clock: Callable[[int], str]) -> str:
        """A time after bar ``i`` (-1: before the first) and before bar ``i + 1``, when neither covers it."""
        before = self.bars[i].end_ns if i >= 0 else None
        after = self.bars[i + 1].start_ns if i + 1 < len(self.bars) else None
        if before is not None and after is not None:
            return f"trou de données entre {clock(before)} et {clock(after)}"
        if before is not None:
            return f"aucune barre après {clock(before)}"
        if after is not None:
            return f"aucune barre avant {clock(after)}"
        return "aucune barre enregistrée ce jour-là"


# ------------------------------------------------------------------------------------------ collector
class OutcomeCollector:
    """Gathers the trades, the bars and the observations of a stream, then gives the results of each
    observation once its trading day is over (``on_bar`` of a later day, or ``finish``)."""

    def __init__(
        self,
        calendar: CmeCalendar,
        horizons: Sequence[Horizon],
        costs: Callable[[str], CostAssumption],
        *,
        clock: Callable[[int], str],
    ) -> None:
        """``costs``: the cost assumption of a symbol; ``clock``: how a time is written in a reason."""
        self.calendar = calendar
        self.horizons = tuple(horizons)
        self._costs = costs
        self._clock = clock
        self._days: dict[tuple[str, date], _Day] = {}
        self._windows: dict[str, tuple[int, int, date]] = {}
        """Per symbol: the trading day of its last trade and that day's limits, to avoid recomputing
        them at every trade."""
        self.trades_kept = 0
        self.observations = 0

    def _day(self, symbol: str, ts_ns: int) -> _Day:
        day = self.calendar.trading_day(ts_ns)
        key = (symbol, day)
        found = self._days.get(key)
        if found is None:
            found = self._days[key] = _Day(symbol, day, self.calendar.rth_window(day))
        return found

    def on_trade(self, symbol: str, ts_ns: int, price_ticks: int) -> None:
        window = self._windows.get(symbol)
        if window is None or not window[0] <= ts_ns < window[1]:
            day = self.calendar.trading_day(ts_ns)
            following = self.calendar.day_start(day + timedelta(days=1))
            window = self._windows[symbol] = (self.calendar.day_start(day), following, day)
        day = window[2]
        holder = self._days.get((symbol, day))
        if holder is None:
            holder = self._days[(symbol, day)] = _Day(symbol, day, self.calendar.rth_window(day))
        if holder.rth[0] <= ts_ns < holder.rth[1]:
            holder.path.add(ts_ns, price_ticks)
            self.trades_kept += 1

    def on_bar(self, bar: CoverageBar) -> list[Outcome]:
        """Record the bar's coverage; returns the results of the symbol's earlier days, now over."""
        holder = self._day(bar.symbol, bar.start_ns)
        mark = _BarMark(bar.start_ns, bar.end_ns, list(bar.price_gaps()))
        holder.bars.append(mark)
        holder.by_start[bar.start_ns] = mark
        for start, count in bar.late_trades_by_bar.items():
            earlier = self._day(bar.symbol, start).by_start.get(start)
            if earlier is not None:
                earlier.gaps.append(f"{count} transaction(s) arrivée(s) après la clôture de la barre")
        out: list[Outcome] = []
        for key in sorted(k for k in self._days if k[0] == bar.symbol and k[1] < holder.day):
            out.extend(self._resolve(self._days.pop(key)))
        return out

    def observe(self, observation: Observation) -> None:
        self._day(observation.symbol, observation.known_ns).observations.append(observation)
        self.observations += 1

    def finish(self) -> list[Outcome]:
        out: list[Outcome] = []
        for key in sorted(self._days):
            out.extend(self._resolve(self._days.pop(key)))
        return out

    # ------------------------------------------------------------------ results
    def _resolve(self, holder: _Day) -> list[Outcome]:
        holder.path.freeze()
        out: list[Outcome] = []
        for observation in sorted(holder.observations, key=lambda o: (o.known_ns, o.observation_id)):
            costs = self._costs(observation.symbol)
            out.extend(self._outcome(holder, observation, h, costs) for h in self.horizons)
        return out

    def _outcome(self, holder: _Day, obs: Observation, horizon: Horizon, costs: CostAssumption) -> Outcome:
        rth_start, rth_end = holder.rth
        if not rth_start <= obs.known_ns < rth_end:
            return Outcome(
                obs, horizon, costs, OutcomeStatus.HORS_SEANCE, "connue hors de la séance régulière"
            )
        entry_ns = obs.known_ns + costs.reaction_ns
        if entry_ns >= rth_end:
            return Outcome(
                obs, horizon, costs, OutcomeStatus.HORS_SEANCE, "entrée après la fin de la séance régulière"
            )
        path = holder.path
        i = path.first_at_or_after(entry_ns)
        if i is None or path.times[i] >= rth_end:
            why = self._clock_missing(holder, entry_ns, rth_end) or (
                f"aucune transaction entre {self._clock(entry_ns)} et la fin de la séance régulière"
            )
            return Outcome(obs, horizon, costs, OutcomeStatus.INCOMPLET, why)
        entered = path.times[i]
        if horizon.seconds is None:
            exit_ns = rth_end
        else:
            exit_ns = entered + horizon.seconds * NS_PER_S
            if exit_ns > rth_end:
                return Outcome(
                    obs,
                    horizon,
                    costs,
                    OutcomeStatus.HORS_SEANCE,
                    f"l'horizon de {horizon.name} dépasse la fin de la séance régulière",
                )
        missing = self._clock_missing(holder, entry_ns, exit_ns)
        if missing is not None:
            return Outcome(obs, horizon, costs, OutcomeStatus.INCOMPLET, missing)
        j = path.last_before(exit_ns)
        if j is None or j < i:  # cannot happen: the entry trade itself is before the exit
            return Outcome(obs, horizon, costs, OutcomeStatus.INCOMPLET, "aucune transaction avant la sortie")
        window = path.prices[i : j + 1]
        entry, exit_ = path.prices[i], path.prices[j]
        move = exit_ - entry
        return Outcome(
            obs,
            horizon,
            costs,
            OutcomeStatus.COMPLET,
            entry_ns=entered,
            entry_ticks=entry,
            exit_ns=path.times[j],
            exit_ticks=exit_,
            up_ticks=max(window) - entry,
            down_ticks=entry - min(window),
            net_buy_usd=costs.net_usd(move),
            net_sell_usd=costs.net_usd(-move),
        )

    def _clock_missing(self, holder: _Day, start_ns: int, end_ns: int) -> str | None:
        return holder.missing(start_ns, end_ns, self._clock)


# -------------------------------------------------------------------------------------------- summary
@dataclass(slots=True)
class _Cell:
    total: int = 0
    statuses: dict[OutcomeStatus, int] = field(default_factory=dict)
    moves: list[int] = field(default_factory=list)
    ups: list[int] = field(default_factory=list)
    downs: list[int] = field(default_factory=list)
    net_buy: list[Decimal] = field(default_factory=list)
    net_sell: list[Decimal] = field(default_factory=list)

    def add(self, outcome: Outcome) -> bool:
        """Count the result; False when it has no value (only a reason)."""
        self.total += 1
        self.statuses[outcome.status] = self.statuses.get(outcome.status, 0) + 1
        move, up, down = outcome.move_ticks, outcome.up_ticks, outcome.down_ticks
        buy, sell = outcome.net_buy_usd, outcome.net_sell_usd
        if move is None or up is None or down is None or buy is None or sell is None:
            return False
        self.moves.append(move)
        self.ups.append(up)
        self.downs.append(down)
        self.net_buy.append(buy)
        self.net_sell.append(sell)
        return True


ALL: Final = "toutes"
"""Dimension and value of the whole group, whatever the context."""

GroupKey = tuple[str, str, str, str, str]
"""(instrument, source, kind, sens or "", quality of the observation). The reference is never split by
quality: the close of a bar carries no information of its own, whatever the bar's content; an event found
on degraded data is kept apart from the same event found on complete data."""


class OutcomeSummary:
    """Descriptive statistics of the results, per group of observations and per horizon. A description
    of the sample, never a validation (spec 10): no out-of-sample test, observations that overlap in
    time are not independent. One cost assumption per instrument: results computed with different fees
    or execution assumptions are never put side by side as if they were comparable (spec 5.4)."""

    def __init__(self, horizons: Sequence[Horizon]) -> None:
        self.horizons = tuple(horizons)
        self._cells: dict[tuple[GroupKey, Horizon], _Cell] = {}
        self.reasons: dict[str, int] = {}
        self.costs: dict[str, CostAssumption] = {}
        """Per instrument, the only cost assumption of its results."""
        self._split: dict[tuple[GroupKey, Horizon, str, str], _Cell] = {}
        """The same results split by each condition of their observation's context."""
        self._dimensions: dict[str, set[str]] = {}

    def add(self, outcome: Outcome) -> None:
        obs, costs = outcome.observation, outcome.costs
        known = self.costs.setdefault(costs.instrument, costs)
        if known != costs:
            raise ContractViolationError(
                f"{costs.instrument} : résultats calculés avec deux hypothèses de coûts différentes "
                f"({known} et {costs}) : jamais comparés dans une même synthèse"
            )
        quality = "" if obs.source == REFERENCE else obs.quality
        key: GroupKey = (costs.instrument, obs.source, obs.kind, obs.sens or "", quality)
        computed = self._cells.setdefault((key, outcome.horizon), _Cell()).add(outcome)
        for dimension, value in obs.context:
            self._dimensions.setdefault(dimension, set()).add(value)
            self._split.setdefault((key, outcome.horizon, dimension, value), _Cell()).add(outcome)
        if not computed and outcome.reason:
            label = _reason_family(outcome.reason)
            self.reasons[label] = self.reasons.get(label, 0) + 1

    def extend(self, outcomes: Iterable[Outcome]) -> None:
        for outcome in outcomes:
            self.add(outcome)

    @property
    def groups(self) -> list[GroupKey]:
        keys = {key for key, _ in self._cells}
        return sorted(keys, key=lambda k: (k[0], k[1] != REFERENCE, k))

    def cell(self, group: GroupKey, horizon: Horizon) -> _Cell | None:
        return self._cells.get((group, horizon))

    @property
    def conditions(self) -> list[tuple[str, str]]:
        """Every (dimension, value) met in the contexts: dimensions in the order they were first met,
        values in alphabetical order."""
        return [(d, v) for d, values in self._dimensions.items() for v in sorted(values)]

    def split_cell(self, group: GroupKey, horizon: Horizon, dimension: str, value: str) -> _Cell | None:
        """The results of ``group`` at ``horizon`` whose observation was made under that condition."""
        return self._split.get((group, horizon, dimension, value))


def _reason_family(reason: str) -> str:
    """The kind of reason, without its times: to count them."""
    for prefix in (
        "trou de données",
        "aucune barre après",
        "aucune barre avant",
        "aucune barre enregistrée",
        "aucune transaction entre",
        "connue hors de la séance régulière",
        "entrée après la fin de la séance régulière",
    ):
        if reason.startswith(prefix):
            return prefix
    if reason.startswith("barre de") and "incomplète" in reason:
        return "barre incomplète"
    if reason.startswith("l'horizon de"):
        return "horizon au-delà de la fin de la séance régulière"
    return reason
