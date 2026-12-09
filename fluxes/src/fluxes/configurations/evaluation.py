"""Evaluation of the configurations v1 (docs/formulas/configurations_v1.md, sections 5 to 7).

**Positions.** One contract of the spec's instrument (MES) per DECLENCHEE occurrence, in its direction,
entered as the future results of the fusion table enter (first trade at least the reaction time after the bar
is known, market order), one position at a time: an occurrence while a position of the spec is open is not
taken.
Result at each horizon, after costs (``CostAssumption`` of the instrument):

* the move in ticks of the signal's row (ES and MES: same index, same 0.25 point grid), with the costs of the
  position's instrument;
* the risk stop of the risk policy (``max_risk_per_trade_usd``, costs included): when the largest adverse
  excursion of the window reaches it, the position is out at the stop, whatever happened before or after
  (the order of the highs and lows is not known: the stop is assumed first, a pessimistic reading).

**Samples.** The sessions up to the day the spec was written (included) are described, never judged
(development sample). The first ``jours_evaluation`` sessions after it are judged; later ones are counted.

**Comparisons** (difference of the mean net result per position), each by bootstrap of the days:

* ``référence``: each position against the mean of every eligible bar of its day in its direction (a
  position taken at any close of the same session): only the timing within the day is credited;
* ``sans contexte``, when the spec has a context: the positions of the occurrences where the context is known
  false, the rest of the configuration met (what the context adds);
* ``contrôle <ID>``, when the spec names one: the positions of that spec on the same days.

One-sided p-value of "not better", the largest over the comparisons (intersection-union), corrected by
Holm's method over every judged horizon of every spec. Verdicts as for the confluences: never "profitable".
Pure: no clock is read; the draws come from a generator seeded by the settings and the spec's seal.
"""

from __future__ import annotations

import random
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Final

from fluxes.config.models import ConfigurationSettings
from fluxes.configurations.engine import Occurrence, Stage
from fluxes.configurations.spec import Spec, control_of
from fluxes.core.enums import Direction
from fluxes.core.errors import ContractViolationError
from fluxes.intelligence.fusion import FusionRow, FutureCell
from fluxes.multi_horizon.outcomes import CostAssumption, OutcomeStatus
from fluxes.validation.confluences import (
    Comparison,
    GroupStats,
    Verdict,
    compare_groups,
    group_stats,
    holm,
    percentile_interval,
)
from fluxes.validation.metrics import TradeStats, longest_losing_streak, max_drawdown, trade_stats

OK_QUALITY: Final = "OK"
REFERENCE: Final = "référence"
WITHOUT_CONTEXT: Final = "sans contexte"
DEVELOPMENT: Final = "développement"
JUDGED: Final = "hors échantillon"
AFTER: Final = "après l'écriture"


def risk_stop_ticks(costs: CostAssumption, max_risk_usd: Decimal) -> int:
    """The widest stop, in ticks from the entry, whose loss after costs stays within ``max_risk_usd``."""
    ticks = int((max_risk_usd + costs.net_usd(0)) / costs.tick_value_usd)
    while ticks > 0 and costs.net_usd(-ticks) < -max_risk_usd:
        ticks -= 1
    if ticks < 1:
        raise ContractViolationError(f"risque de {max_risk_usd} $ inférieur aux coûts d'une position")
    return ticks


@dataclass(frozen=True, slots=True)
class Outcome:
    net: Decimal
    stopped: bool
    favourable: int
    """Largest favourable excursion of the window, ticks (MFE)."""
    adverse: int
    """Largest adverse excursion of the window, ticks (MAE)."""


def outcome(
    cell: FutureCell, direction: Direction, costs: CostAssumption, stop_ticks: int | None
) -> Outcome | None:
    """The result of one position on the cell of its horizon; None when the cell has no value."""
    if cell.status != OutcomeStatus.COMPLET.value:
        return None
    if cell.move_ticks is None or cell.up_ticks is None or cell.down_ticks is None:
        return None
    if direction is Direction.LONG:
        gain, favourable, adverse = cell.move_ticks, cell.up_ticks, cell.down_ticks
    elif direction is Direction.SHORT:
        gain, favourable, adverse = -cell.move_ticks, cell.down_ticks, cell.up_ticks
    else:
        raise ContractViolationError("une position est un achat ou une vente")
    if stop_ticks is not None and adverse >= stop_ticks:
        return Outcome(costs.net_usd(-stop_ticks), True, favourable, adverse)
    return Outcome(costs.net_usd(gain), False, favourable, adverse)


@dataclass(frozen=True, slots=True)
class Position:
    occurrence: Occurrence
    horizon: str
    result: Outcome | None
    """None: the future result of its bar could not be computed (data missing)."""
    reference: Decimal | None
    """Mean result of every eligible bar of its day, in its direction, at the same horizon."""

    @property
    def day(self) -> date:
        return self.occurrence.facts.day


@dataclass(frozen=True, slots=True)
class Taken:
    positions: tuple[Position, ...]
    busy: int
    """Occurrences not taken because a position of the spec was open."""
    after_close: int
    """Occurrences whose horizon would pass the end of the regular session: never taken."""


class Market:
    """The eligible bars of the fusion table (one contract a day, quality OK, the spec's fingerprint) and the
    mean result of a position taken at any of them, per day, direction and horizon."""

    def __init__(
        self,
        rows: Sequence[FusionRow],
        chosen: Mapping[tuple[str, date], str],
        costs: CostAssumption,
        stop_ticks: int | None,
        settings: ConfigurationSettings,
    ) -> None:
        self.rows = rows
        self.chosen = chosen
        self.costs = costs
        self.stop_ticks = stop_ticks
        self.settings = settings
        self._reference: dict[tuple[str, str, str], dict[tuple[date, Direction], Decimal]] = {}
        self._rows: dict[tuple[str, str], list[FusionRow]] = {}

    def spec_rows(self, spec: Spec) -> list[FusionRow]:
        """The rows a spec reads: its signal's, written with its fingerprint, one contract a day."""
        key = (spec.signal, spec.fingerprint)
        cached = self._rows.get(key)
        if cached is None:
            cached = [
                r
                for r in self.rows
                if r.facts.instrument == spec.signal
                and r.facts.fingerprint == spec.fingerprint
                and r.facts.symbol == self.chosen.get((r.facts.instrument, r.facts.day))
            ]
            self._rows[key] = cached
        return cached

    def eligible(self, row: FusionRow) -> bool:
        return not self.settings.ok_bars_only or row.facts.bar_quality == OK_QUALITY

    def reference(self, spec: Spec, horizon: str) -> dict[tuple[date, Direction], Decimal]:
        key = (spec.signal, spec.fingerprint, horizon)
        cached = self._reference.get(key)
        if cached is not None:
            return cached
        sums: dict[tuple[date, Direction], list[Decimal]] = defaultdict(list)
        for row in self.spec_rows(spec):
            cell = row.futures.get(horizon)
            if cell is None or not self.eligible(row):
                continue
            for direction in (Direction.LONG, Direction.SHORT):
                result = outcome(cell, direction, self.costs, self.stop_ticks)
                if result is not None:
                    sums[(row.facts.day, direction)].append(result.net)
        out = {key: sum(values, Decimal(0)) / len(values) for key, values in sums.items()}
        self._reference[key] = out
        return out

    def days(self, spec: Spec, horizon: str) -> list[date]:
        """Sessions with at least one eligible bar with a result at ``horizon``."""
        return sorted({day for day, _ in self.reference(spec, horizon)})


def take(
    occurrences: Iterable[Occurrence],
    horizon: str,
    horizon_ns: int | None,
    reaction_ns: int,
    market: Market,
) -> Taken:
    """One position at a time per spec, in time order; ``horizon_ns`` None: until the end of the session."""
    positions: list[Position] = []
    busy = after_close = 0
    open_until: dict[tuple[str, date], float] = {}
    for occ in sorted(occurrences, key=lambda o: (o.facts.day, o.facts.symbol, o.facts.known_ns)):
        key = (occ.facts.symbol, occ.facts.day)
        if occ.facts.known_ns < open_until.get(key, float("-inf")):
            busy += 1
            continue
        cell = occ.row.futures.get(horizon)
        if cell is not None and cell.status == OutcomeStatus.HORS_SEANCE.value:
            after_close += 1
            continue
        open_until[key] = (
            float("inf") if horizon_ns is None else occ.facts.known_ns + reaction_ns + horizon_ns
        )
        result = None if cell is None else outcome(cell, occ.direction, market.costs, market.stop_ticks)
        reference = market.reference(occ.spec, horizon).get((occ.facts.day, occ.direction))
        positions.append(Position(occ, horizon, result, reference))
    return Taken(tuple(positions), busy, after_close)


# ------------------------------------------------------------------------------------------- description
@dataclass(frozen=True, slots=True)
class Description:
    sample: str
    horizon: str
    days: int
    """Sessions of the sample with eligible bars at this horizon."""
    taken: Taken
    stats: TradeStats
    drawdown: Decimal
    losing_streak: int
    stopped: int
    incomplete: int
    favourable: float | None
    adverse: float | None
    excess: float | None
    """Mean of (result - reference of its day and direction)."""
    long_n: int
    short_n: int
    not_blocked: TradeStats
    """Positions the contradictions engine does not block (measured apart: not part of the configuration)."""
    blocked: TradeStats


def describe(sample: str, horizon: str, days: int, taken: Taken) -> Description:
    done = [p for p in taken.positions if p.result is not None]
    nets = [p.result.net for p in done if p.result is not None]
    excess = [
        float(p.result.net - p.reference) for p in done if p.result is not None and p.reference is not None
    ]
    favourable = [p.result.favourable for p in done if p.result is not None]
    adverse = [p.result.adverse for p in done if p.result is not None]
    return Description(
        sample=sample,
        horizon=horizon,
        days=days,
        taken=taken,
        stats=trade_stats(nets),
        drawdown=max_drawdown(nets),
        losing_streak=longest_losing_streak(nets),
        stopped=sum(1 for p in done if p.result is not None and p.result.stopped),
        incomplete=len(taken.positions) - len(done),
        favourable=sum(favourable) / len(favourable) if favourable else None,
        adverse=sum(adverse) / len(adverse) if adverse else None,
        excess=sum(excess) / len(excess) if excess else None,
        long_n=sum(1 for p in done if p.occurrence.direction is Direction.LONG),
        short_n=sum(1 for p in done if p.occurrence.direction is Direction.SHORT),
        not_blocked=trade_stats(
            [p.result.net for p in done if p.result is not None and not p.occurrence.blocked]
        ),
        blocked=trade_stats([p.result.net for p in done if p.result is not None and p.occurrence.blocked]),
    )


# ------------------------------------------------------------------------------------------- judgement
@dataclass(frozen=True, slots=True)
class Judgement:
    spec: Spec
    horizon: str
    verdict: Verdict
    reasons: tuple[str, ...]
    days: tuple[date, ...]
    later_days: int
    positions: GroupStats
    interval: tuple[float, float] | None
    comparisons: tuple[Comparison, ...]
    p_value: float | None
    adjusted_p: float | None
    family: int


@dataclass(frozen=True, slots=True)
class _Daily:
    """Per judged day: the sums and counts of the bootstrap."""

    sums: list[float]
    counts: list[int]


def _daily(positions: Iterable[Position], index: Mapping[date, int], *, excess: bool = False) -> _Daily:
    sums = [0.0] * len(index)
    counts = [0] * len(index)
    for p in positions:
        i = index.get(p.day)
        if i is None or p.result is None:
            continue
        if excess and p.reference is None:
            continue
        value = p.result.net - (p.reference if excess and p.reference is not None else Decimal(0))
        sums[i] += float(value)
        counts[i] += 1
    return _Daily(sums, counts)


def judge(
    spec: Spec,
    horizon: str,
    days: Sequence[date],
    taken: Taken,
    groups: Sequence[tuple[str, Taken]],
    settings: ConfigurationSettings,
) -> Judgement:
    """The test of one judged horizon, before Holm's correction (``correct`` applies it). ``days``: the
    sessions after the spec was written with eligible bars; the first ``jours_evaluation`` are judged."""
    judged = list(days[: spec.evaluation_days])
    later = len(days) - len(judged)
    index = {day: i for i, day in enumerate(judged)}
    mine = _daily(taken.positions, index)
    excess = _daily(taken.positions, index, excess=True)
    others = [_daily(group.positions, index) for _, group in groups]
    names = [REFERENCE, *(name for name, _ in groups)]
    positions = group_stats(mine.sums, mine.counts)
    n_excess = sum(excess.counts)
    excess_mean = sum(excess.sums) / n_excess if n_excess else None
    reference = GroupStats(
        n_excess,
        sum(1 for k in excess.counts if k),
        None if excess_mean is None or positions.mean is None else positions.mean - excess_mean,
    )
    stats = [reference, *(group_stats(o.sums, o.counts) for o in others)]
    base = (spec, horizon, tuple(judged), later, positions)
    if len(judged) < spec.evaluation_days:
        why = (
            f"{len(judged)} séance(s) jugeable(s) après l'écriture sur les {spec.evaluation_days} "
            "fixées dans la fiche"
        )
        return _untested(base, Verdict.EN_ATTENTE, (why,), names, stats, mine, excess, others)
    reasons: list[str] = []
    if positions.n < settings.min_trades:
        reasons.append(f"{positions.n} position(s) (minimum {settings.min_trades})")
    if positions.days < settings.min_trade_days:
        reasons.append(f"positions sur {positions.days} séance(s) (minimum {settings.min_trade_days})")
    for name, group in zip(names[1:], stats[1:], strict=True):
        if group.n < settings.min_compared:
            reasons.append(f"groupe {name} : {group.n} position(s) (minimum {settings.min_compared})")
    if reasons:
        return _untested(
            base, Verdict.ECHANTILLON_INSUFFISANT, tuple(reasons), names, stats, mine, excess, others
        )
    if positions.mean is None or excess_mean is None or any(g.mean is None for g in stats[1:]):
        raise ContractViolationError("moyenne absente malgré les minimums d'échantillon")
    observed = [excess_mean, *(positions.mean - (g.mean or 0.0) for g in stats[1:])]
    rng = random.Random(f"{settings.seed}|{spec.seal}|{horizon}")  # noqa: S311 - reproducible by design
    exceed = [0] * len(names)
    means: list[float] = []
    count = len(judged)
    for _ in range(settings.replicates):
        drawn = Counter(rng.randrange(count) for _ in range(count))
        n = sum(mine.counts[i] * k for i, k in drawn.items())
        if n == 0:
            exceed = [e + 1 for e in exceed]  # undefined draw: counted against the spec (conservative)
            continue
        mean = sum(mine.sums[i] * k for i, k in drawn.items()) / n
        means.append(mean)
        n_ex = sum(excess.counts[i] * k for i, k in drawn.items())
        drawn_excess = sum(excess.sums[i] * k for i, k in drawn.items()) / n_ex if n_ex else None
        if drawn_excess is None or drawn_excess - observed[0] >= observed[0]:
            exceed[0] += 1
        for g, other in enumerate(others, start=1):
            n_g = sum(other.counts[i] * k for i, k in drawn.items())
            if n_g == 0:
                exceed[g] += 1
                continue
            difference = mean - sum(other.sums[i] * k for i, k in drawn.items()) / n_g
            if difference - observed[g] >= observed[g]:
                exceed[g] += 1
    p_values = [(1 + e) / (settings.replicates + 1) for e in exceed]
    return Judgement(
        spec,
        horizon,
        Verdict.NON_SUPERIEURE,
        (),
        tuple(judged),
        later,
        positions,
        percentile_interval(means, settings.confidence),
        _comparisons(names, stats, positions, p_values, mine, excess, others),
        max(p_values),
        None,
        0,
    )


def _comparisons(
    names: Sequence[str],
    stats: Sequence[GroupStats],
    positions: GroupStats,
    p_values: Sequence[float | None],
    mine: _Daily,
    excess: _Daily,
    others: Sequence[_Daily],
) -> tuple[Comparison, ...]:
    reference = stats[0]
    difference = None if positions.mean is None or reference.mean is None else positions.mean - reference.mean
    days = [i for i, k in enumerate(excess.counts) if k]
    # paired with the reference of each position's day: a day is better when its positions beat it on average
    out = [
        Comparison(
            names[0], reference, difference, p_values[0], len(days), sum(excess.sums[i] > 0 for i in days)
        )
    ]
    for name, group, p, other in zip(names[1:], stats[1:], p_values[1:], others, strict=True):
        out.append(
            compare_groups(name, group, positions, p, mine.sums, mine.counts, other.sums, other.counts)
        )
    return tuple(out)


def _untested(
    base: tuple[Spec, str, tuple[date, ...], int, GroupStats],
    verdict: Verdict,
    reasons: tuple[str, ...],
    names: Sequence[str],
    stats: Sequence[GroupStats],
    mine: _Daily,
    excess: _Daily,
    others: Sequence[_Daily],
) -> Judgement:
    spec, horizon, judged, later, positions = base
    comparisons = _comparisons(names, stats, positions, [None] * len(names), mine, excess, others)
    return Judgement(
        spec, horizon, verdict, reasons, judged, later, positions, None, comparisons, None, None, 0
    )


def correct(judgements: Sequence[Judgement], settings: ConfigurationSettings) -> list[Judgement]:
    """Holm's correction over every judged horizon of every spec (those not testable count as 1)."""
    tested = [j.p_value for j in judgements]
    adjusted = holm([1.0 if p is None else p for p in tested])
    out: list[Judgement] = []
    for j, p, adj in zip(judgements, tested, adjusted, strict=True):
        verdict = j.verdict
        if p is not None:
            verdict = Verdict.SUPERIEURE_HORS_ECHANTILLON if adj <= settings.alpha else Verdict.NON_SUPERIEURE
        out.append(
            Judgement(
                j.spec,
                j.horizon,
                verdict,
                j.reasons,
                j.days,
                j.later_days,
                j.positions,
                j.interval,
                j.comparisons,
                p,
                None if p is None else adj,
                len(judgements),
            )
        )
    return out


# ------------------------------------------------------------------------------------------------- run
@dataclass(frozen=True, slots=True)
class SpecResult:
    spec: Spec
    bars: int
    """Rows read (its signal, its fingerprint, one contract a day)."""
    sessions: int
    occurrences: tuple[Occurrence, ...]
    stages: Mapping[str, Counter[Stage]]
    """Occurrences by stage: up to the day it was written, and after it."""
    descriptions: tuple[Description, ...]
    judgements: tuple[Judgement, ...]


def split(spec: Spec, days: Sequence[date]) -> tuple[list[date], list[date]]:
    """(development days: up to the day it was written, included; days after it)."""
    return [d for d in days if d <= spec.written], [d for d in days if d > spec.written]


def evaluate(
    specs: Sequence[Spec],
    found: Mapping[str, Sequence[Occurrence]],
    horizons: Mapping[str, int | None],
    reaction_ns: int,
    markets: Mapping[str, Market],
    settings: ConfigurationSettings,
) -> list[SpecResult]:
    """Describe every spec on every horizon, judge its judged horizons, correct the tests together.
    ``found``: the occurrences of each spec (by its name); ``horizons``: name -> duration in ns (None: end of
    the session); ``markets``: per instrument of position, its costs and risk stop. The control of a spec is
    the last version of it written on or before the spec (``control_of``)."""
    partial: list[tuple[Spec, dict[str, Counter[Stage]], list[Description], list[Judgement]]] = []
    for spec in specs:
        mine = found.get(spec.name, ())
        market = markets[spec.instrument]
        stages: dict[str, Counter[Stage]] = {DEVELOPMENT: Counter(), AFTER: Counter()}
        for occ in mine:
            stages[DEVELOPMENT if occ.facts.day <= spec.written else AFTER][occ.stage] += 1
        taken_ones = [o for o in mine if o.stage is Stage.DECLENCHEE and market.eligible(o.row)]
        descriptions: list[Description] = []
        judgements: list[Judgement] = []
        for horizon, duration in horizons.items():
            development, after = split(spec, market.days(spec, horizon))
            judged = after[: spec.evaluation_days]
            for sample, days in ((DEVELOPMENT, development), (JUDGED, judged)):
                inside = set(days)
                taken = take(
                    (o for o in taken_ones if o.facts.day in inside), horizon, duration, reaction_ns, market
                )
                descriptions.append(describe(sample, horizon, len(days), taken))
            if horizon not in spec.horizons:
                continue
            groups: list[tuple[str, Taken]] = []
            if any(block.context or block.recent for block in spec.blocks):
                without = (o for o in mine if o.without_context and market.eligible(o.row))
                groups.append((WITHOUT_CONTEXT, take(without, horizon, duration, reaction_ns, market)))
            control = control_of(spec, specs)
            if control is not None:
                theirs = found.get(control.name, ())
                own = markets[control.instrument]
                chosen = (o for o in theirs if o.stage is Stage.DECLENCHEE and own.eligible(o.row))
                groups.append((f"contrôle {control.name}", take(chosen, horizon, duration, reaction_ns, own)))
            all_taken = take(taken_ones, horizon, duration, reaction_ns, market)
            judgements.append(judge(spec, horizon, after, all_taken, groups, settings))
        partial.append((spec, stages, descriptions, judgements))
    corrected = iter(correct([j for _, _, _, js in partial for j in js], settings))
    return [
        SpecResult(
            spec,
            len(markets[spec.instrument].spec_rows(spec)),
            len({r.facts.day for r in markets[spec.instrument].spec_rows(spec)}),
            tuple(found.get(spec.name, ())),
            stages,
            tuple(descriptions),
            tuple(next(corrected) for _ in judgements),
        )
        for spec, stages, descriptions, judgements in partial
    ]
