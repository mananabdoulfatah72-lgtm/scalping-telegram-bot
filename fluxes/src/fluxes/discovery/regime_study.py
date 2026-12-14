"""Regimes of the frozen confluences, a study apart from their judgment
(docs/formulas/regimes_confluences_v1.md).

Read only. The frozen confluences come from the register, which is never written; their conditions, side,
horizon, position, fingerprint and window are those of the freeze, and their verdict stays that of
``fluxes confluences evaluer``. This study asks other questions: in which regime of the market does each one
work, selling or buying, and does a side adapted to the regime help?

* Regime of a bar, known at its close: the t statistic of the drift of ES since the regular open, from the
  one-minute moves of the bars of the regular session that ended before the bar was known; HAUSSIER at
  t >= 1.96, BAISSIER at t <= -1.96, LATERAL between, INDETERMINE before 30 moves.
* Cells: each side in each regime; on every classified bar, the opposite side and the side adapted to the
  regime (buy when HAUSSIER, sell when BAISSIER, the frozen side when LATERAL). The frozen side on every
  classified bar is described, never tested here: its verdict is the protocol's.
* Groups, statistic, minimums and bootstrap by sessions: those of the frozen protocol, within the cell; and,
  because that bootstrap is too permissive with few sessions (a regime holds few), an exact test by session
  (signs of the session differences, randomized): a cell is validated only when both reject.
* Sessions of the freeze day or before, where the confluences were found: described, never tested
  (EXPLORATOIRE). The protocol's window (the first ``evaluation_days`` sessions after the freeze day): tested
  once complete, with Holm over every tested cell of every confluence. Later sessions: described only.
"""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from datetime import time as clock_time
from typing import Final
from zoneinfo import ZoneInfo

import numpy as np

from fluxes.config.models import ConfluenceSettings
from fluxes.core.time import datetime_to_ns
from fluxes.discovery.laboratory import horizon_seconds
from fluxes.intelligence.fusion import ACHAT, VENTE, FusionRow
from fluxes.multi_horizon.outcomes import OutcomeStatus
from fluxes.validation.confluences import (
    OK_QUALITY,
    Comparison,
    Frozen,
    GroupStats,
    RowView,
    _groups,
    _membership,
    compare_groups,
    group_stats,
    holm,
    one_contract,
    percentile_interval,
)

FORMULA_ID: Final = "regimes_confluences_v1"
HAUSSIER: Final = "HAUSSIER"
BAISSIER: Final = "BAISSIER"
LATERAL: Final = "LATERAL"
INDETERMINE: Final = "INDETERMINE"
REGIMES: Final = (BAISSIER, LATERAL, HAUSSIER)
EVERY: Final = "TOUS"
"""Every classified bar (INDETERMINE left out)."""
ADAPTED: Final = "ADAPTEE"
"""Buy when HAUSSIER, sell when BAISSIER, the frozen side when LATERAL."""
THRESHOLD: Final = 1.96
"""|t| of the drift since the open from which a session is said to trend (5 %, two-sided)."""
SENSITIVITY_THRESHOLD: Final = 1.0
"""A looser threshold, described only (never tested, never chosen)."""
MIN_STEPS: Final = 30
EXACT_MAX: Final = 16
"""Sessions up to which the test by session enumerates every pattern of signs (2^16); beyond, seeded draws."""
STEP_HORIZON: Final = "1 min"
MARGIN_NS: Final = 30 * 10**9
PERIOD: Final = "periode"
PERIODS: Final = ("OUVERTURE", "MATINEE", "MIDI", "APRES_MIDI", "CLOTURE")

ARCHIVE: Final = "découverte"
WINDOW: Final = "fenêtre"
LATER: Final = "après la fenêtre"

EXPLORATORY: Final = "EXPLORATOIRE"
PENDING: Final = "EN ATTENTE"
INSUFFICIENT: Final = "ÉCHANTILLON INSUFFISANT"
NOT_BETTER: Final = "NON SUPÉRIEURE"
VALIDATED: Final = "VALIDÉE PAR L'ÉTUDE"
NOT_TESTED: Final = "NON TESTÉE ICI"
DESCRIBED: Final = "DÉCRITE"

BEARISH_ONLY: Final = "spécialisée dans les marchés baissiers"
BULLISH_ONLY: Final = "spécialisée dans les marchés haussiers"
BOTH: Final = "exploitable dans les deux directions"
LATERAL_ONLY: Final = "avantage démontré seulement en marché latéral"
ONE_SIDE: Final = "avantage démontré dans un seul sens, dans plusieurs régimes"
POOLED_ONLY: Final = "avantage démontré seulement sur l'ensemble des régimes, dans aucun régime seul"
NONE: Final = "dépourvue d'avantage démontré"


# --------------------------------------------------------------------------------------------- regimes
@dataclass(frozen=True, slots=True)
class RegimeSettings:
    reaction_ns: int
    """Reaction time of the results (config/horizons.yaml): a move starts this long after its bar is known."""
    threshold: float = THRESHOLD
    min_steps: int = MIN_STEPS
    margin_ns: int = MARGIN_NS
    """Extra wait before a move counts, so that no part of it can follow the bar being classified."""
    step_horizon: str = STEP_HORIZON
    timezone: str = "America/New_York"
    open_time: clock_time = clock_time(9, 30)
    close_time: clock_time = clock_time(16, 0)
    """Regular session (config/sessions.yaml): only the moves of its bars count, from its open."""


def session_bounds(day: date, settings: RegimeSettings) -> tuple[int, int]:
    """Open and close of the regular session of ``day``, in UTC nanoseconds."""
    zone = ZoneInfo(settings.timezone)
    return (
        datetime_to_ns(datetime.combine(day, settings.open_time, zone)),
        datetime_to_ns(datetime.combine(day, settings.close_time, zone)),
    )


@dataclass(frozen=True, slots=True)
class BarRegime:
    label: str
    t: float
    """t statistic of the drift since the open (NaN when INDETERMINE)."""
    steps: int
    """One-minute moves it rests on."""


UNKNOWN: Final = BarRegime(INDETERMINE, math.nan, 0)


def drift_t(total: float, squares: float, n: int) -> float:
    """t statistic of the mean of ``n`` moves from their sum and the sum of their squares: the drift in
    standard errors; +-inf for identical nonzero moves, 0 for moves all zero."""
    mean = total / n
    variance = max(0.0, (squares - n * mean * mean) / (n - 1))
    if variance <= 1e-12:
        return 0.0 if total == 0 else math.copysign(math.inf, total)
    return total / math.sqrt(variance * n)


def regime_of(t: float, steps: int, settings: RegimeSettings, threshold: float | None = None) -> str:
    if steps < settings.min_steps or math.isnan(t):
        return INDETERMINE
    limit = settings.threshold if threshold is None else threshold
    if t >= limit:
        return HAUSSIER
    if t <= -limit:
        return BAISSIER
    return LATERAL


def _move(row: FusionRow, horizon: str) -> float | None:
    cell = row.futures.get(horizon)
    if cell is None or cell.status != OutcomeStatus.COMPLET.value or cell.move_ticks is None:
        return None
    return float(cell.move_ticks)


def label_regimes(
    rows: Sequence[FusionRow], chosen: Mapping[tuple[str, date], str], settings: RegimeSettings
) -> list[BarRegime]:
    """The regime of every row of the chosen contract of its day (others: INDETERMINE), from the one-minute
    moves of the bars of the same regular session that ended, with the margin, before the row was known."""
    seconds = horizon_seconds(settings.step_horizon)
    if seconds is None:
        raise ValueError(f"horizon du pas non compris : {settings.step_horizon}")
    lag = settings.reaction_ns + seconds * 10**9 + settings.margin_ns
    out = [UNKNOWN] * len(rows)
    sessions: dict[tuple[str, date], list[int]] = defaultdict(list)
    for i, row in enumerate(rows):
        f = row.facts
        if f.symbol == chosen.get((f.instrument, f.day)):
            sessions[(f.instrument, f.day)].append(i)
    for (_, day), members in sessions.items():
        start, end = session_bounds(day, settings)
        moves = sorted(
            (rows[j].facts.known_ns + lag, move)
            for j in members
            if start <= rows[j].facts.bar_start_ns < end
            and (move := _move(rows[j], settings.step_horizon)) is not None
        )
        k, total, squares, n = 0, 0.0, 0.0, 0
        for j in sorted(members, key=lambda m: rows[m].facts.known_ns):
            now = rows[j].facts.known_ns
            while k < len(moves) and moves[k][0] <= now:
                value = moves[k][1]
                total += value
                squares += value * value
                n += 1
                k += 1
            if n < settings.min_steps:
                out[j] = BarRegime(INDETERMINE, math.nan, n)
            else:
                t = drift_t(total, squares, n)
                out[j] = BarRegime(regime_of(t, n, settings), t, n)
    return out


# ----------------------------------------------------------------------------------------------- cells
@dataclass(frozen=True, slots=True)
class Entry:
    """An eligible bar of one frozen confluence: its regime (and the one of the looser threshold), the test of
    each condition, the results of buying and selling the frozen position, its period of the day."""

    day: date
    start_ns: int
    regime: str
    loose: str
    tests: tuple[bool | None, ...]
    buy: float
    sell: float
    period: str


@dataclass(frozen=True, slots=True)
class CellSpec:
    policy: str
    """VENTE, ACHAT or ADAPTEE."""
    regime: str
    """A regime of REGIMES, or TOUS."""
    tested: bool
    """In the study's family; False: the frozen side on every bar, whose verdict is the protocol's."""

    @property
    def key(self) -> str:
        return f"{self.policy}|{self.regime}"


def cell_specs(frozen_side: str) -> list[CellSpec]:
    """Both sides in each regime, then, on every classified bar, the frozen side (described), the opposite
    side and the adapted one: fixed before any data, the same for every confluence."""
    opposite = ACHAT if frozen_side == VENTE else VENTE
    out = [CellSpec(side, regime, True) for regime in REGIMES for side in (VENTE, ACHAT)]
    return [
        *out,
        CellSpec(frozen_side, EVERY, False),
        CellSpec(opposite, EVERY, True),
        CellSpec(ADAPTED, EVERY, True),
    ]


def side_for(policy: str, regime: str, frozen_side: str) -> str | None:
    """The side taken on a bar of ``regime`` (None: unknown regime, no position)."""
    if regime not in REGIMES:
        return None
    if policy != ADAPTED:
        return policy
    if regime == HAUSSIER:
        return ACHAT
    if regime == BAISSIER:
        return VENTE
    return frozen_side


@dataclass(frozen=True, slots=True)
class TradeStats:
    """The cell's bars taken one position at a time: a bar during an open trade of the same session is
    skipped (at the end of the session horizon, one trade per session)."""

    count: int
    wins: int
    mean: float
    total: float
    profit_factor: float
    max_drawdown: float
    """Largest fall of the cumulated net of the trades, in time order (dollars, positive)."""
    by_session: tuple[tuple[date, int, int, float], ...]
    """Session, bars of the cell, trades, their total net."""
    by_period: tuple[tuple[str, int, float], ...]
    """Period of the day, trades, their total net."""
    best_share: float
    """Share of the total net brought by the best session (NaN when the total is not positive)."""
    without_best: float
    """Net per trade without the trades of the best session (NaN with a single session)."""


def trade_stats(bars: Sequence[tuple[date, int, float, str]], horizon_s: int | None) -> TradeStats:
    by_day: dict[date, list[tuple[int, float, str]]] = defaultdict(list)
    for day, start, net, period in bars:
        by_day[day].append((start, net, period))
    trades: list[tuple[date, float, str]] = []
    sessions: list[tuple[date, int, int, float]] = []
    for day in sorted(by_day):
        ordered = sorted(by_day[day])
        picked: list[tuple[int, float, str]] = []
        if horizon_s is None:
            picked = ordered[:1]
        else:
            free = -1
            for start, net, period in ordered:
                if start >= free:
                    picked.append((start, net, period))
                    free = start + horizon_s * 10**9
        trades += [(day, net, period) for _, net, period in picked]
        sessions.append((day, len(ordered), len(picked), sum(net for _, net, _ in picked)))
    nets = [net for _, net, _ in trades]
    count, total = len(nets), sum(nets)
    gains = sum(x for x in nets if x > 0)
    losses = -sum(x for x in nets if x < 0)
    no_loss = math.inf if gains > 0 else math.nan
    profit_factor = gains / losses if losses > 0 else no_loss
    level = peak = drawdown = 0.0
    for x in nets:
        level += x
        peak = max(peak, level)
        drawdown = max(drawdown, peak - level)
    periods: dict[str, list[float]] = defaultdict(list)
    for _, net, period in trades:
        periods[period].append(net)
    order = [p for p in PERIODS if p in periods] + sorted(p for p in periods if p not in PERIODS)
    best_share = without_best = math.nan
    if sessions:
        _, _, best_count, best_total = max(sessions, key=lambda s: s[3])
        if total > 0:
            best_share = best_total / total
        if len(sessions) > 1 and count > best_count:
            without_best = (total - best_total) / (count - best_count)
    return TradeStats(
        count=count,
        wins=sum(1 for x in nets if x > 0),
        mean=total / count if count else math.nan,
        total=total,
        profit_factor=profit_factor,
        max_drawdown=drawdown,
        by_session=tuple(sessions),
        by_period=tuple((p, len(periods[p]), sum(periods[p])) for p in order),
        best_share=best_share,
        without_best=without_best,
    )


@dataclass(frozen=True, slots=True)
class CellResult:
    spec: CellSpec
    part: str
    sessions: int
    """Sessions of the part."""
    present: GroupStats
    comparisons: tuple[Comparison, ...]
    """Against the groups of the protocol (absente, sans <condition>), within the cell's regime and side."""
    win_rate: float
    """Share of the cell's bars with a positive net."""
    trades: TradeStats
    status: str
    reasons: tuple[str, ...]
    """Minimums of the protocol not met (an exploratory part says what a test would lack)."""
    sessions_needed: int | None
    """Further sessions to meet the minimums at the rates seen (0: met; None: never seen, cannot say)."""
    projected: int | None = None
    """Sessions a new window would need, from none, to meet the minimums at the rates seen (None: a group
    never seen)."""
    p_value: float | None = None
    """The larger of the two tests below, for the comparison where it is largest (intersection-union)."""
    p_bootstrap: float | None = None
    """The protocol's bootstrap by sessions, its largest p over the comparisons."""
    p_sessions: float | None = None
    """The exact test by session, its largest p over the comparisons."""
    adjusted_p: float | None = None
    interval: tuple[float, float] | None = None


def minimums(
    present: GroupStats, names: Sequence[str], groups: Sequence[GroupStats], settings: ConfluenceSettings
) -> tuple[str, ...]:
    """What the protocol requires before any test (config/confluences.yaml, unchanged)."""
    reasons: list[str] = []
    if present.n < settings.min_present:
        reasons.append(f"présente {present.n} fois (minimum {settings.min_present})")
    if present.days < settings.min_present_days:
        reasons.append(f"présente sur {present.days} séance(s) (minimum {settings.min_present_days})")
    for name, stats in zip(names, groups, strict=True):
        if stats.n < settings.min_compared:
            reasons.append(f"groupe {name} : {stats.n} barre(s) (minimum {settings.min_compared})")
    return tuple(reasons)


def sessions_needed(
    present: GroupStats,
    groups: Sequence[GroupStats],
    sessions: int,
    settings: ConfluenceSettings,
    *,
    from_none: bool = False,
) -> int | None:
    """Further sessions for every minimum at the rates of the part (0 when met; None when a missing one was
    never seen, or without session); ``from_none``: the sessions a new window would need, from none."""
    if sessions == 0:
        return None
    needs = [
        (present.n, settings.min_present),
        (present.days, settings.min_present_days),
        *[(g.n, settings.min_compared) for g in groups],
    ]
    out = 0
    for have, need in needs:
        if have >= need and not from_none:
            continue
        if have == 0:
            return None
        out = max(out, math.ceil((need if from_none else need - have) * sessions / have))
    return out


def bootstrap(
    present: GroupStats,
    groups: Sequence[GroupStats],
    present_sum: Sequence[float],
    present_n: Sequence[int],
    group_sum: Sequence[Sequence[float]],
    group_n: Sequence[Sequence[int]],
    replicates: int,
    seed: str,
) -> tuple[list[float], list[float]]:
    """The test of the frozen protocol (validation.confluences, unchanged there): sessions drawn with
    replacement; one-sided p of « not better » for each group, and the bootstrap means of the cell."""
    rng = random.Random(seed)  # noqa: S311 - statistics, reproducible by design
    observed: list[float] = []
    for stats in groups:
        if present.mean is None or stats.mean is None:
            raise ValueError("moyenne absente : les minimums d'échantillon devaient l'écarter")
        observed.append(present.mean - stats.mean)
    exceed = [0] * len(groups)
    means: list[float] = []
    count = len(present_n)
    for _ in range(replicates):
        drawn = Counter(rng.randrange(count) for _ in range(count))
        n_p = sum(present_n[i] * k for i, k in drawn.items())
        mean_p = sum(present_sum[i] * k for i, k in drawn.items()) / n_p if n_p else None
        if mean_p is not None:
            means.append(mean_p)
        for g in range(len(groups)):
            n_g = sum(group_n[g][i] * k for i, k in drawn.items())
            if mean_p is None or n_g == 0:
                exceed[g] += 1  # undefined draw: counted against the confluence (conservative)
                continue
            difference = mean_p - sum(group_sum[g][i] * k for i, k in drawn.items()) / n_g
            if difference - observed[g] >= observed[g]:
                exceed[g] += 1
    return [(1 + e) / (replicates + 1) for e in exceed], means


def sign_flip(
    present_sum: Sequence[float],
    present_n: Sequence[int],
    group_sum: Sequence[float],
    group_n: Sequence[int],
    replicates: int,
    seed: str,
) -> tuple[float, int]:
    """Exact test by session: in each session where both groups have bars, the difference of their means,
    weighted by the present bars; with no effect, each is as likely positive as negative. One-sided p of
    « not better » over every pattern of signs (seeded draws beyond EXACT_MAX sessions), and the sessions
    compared. Valid whatever their number; with k sessions, p is at least 1 / 2^k."""
    terms = [
        present_n[i] * (present_sum[i] / present_n[i] - group_sum[i] / group_n[i])
        for i in range(len(present_n))
        if present_n[i] and group_n[i]
    ]
    k = len(terms)
    if k == 0:
        return 1.0, 0
    x = np.array(terms, dtype=float)
    observed = float(x.sum())
    tolerance = 1e-9 * max(1.0, float(np.abs(x).sum()))
    if k <= EXACT_MAX:
        signs = 1 - 2 * ((np.arange(2**k)[:, None] >> np.arange(k)) & 1)
        stats = (signs * x).sum(axis=1)  # elementwise: no multithreaded library call
        return float(np.mean(stats >= observed - tolerance)), k
    rng = random.Random(seed)  # noqa: S311 - statistics, reproducible by design
    exceed = 0
    for _ in range(replicates):
        bits = rng.getrandbits(k)
        if sum(-v if (bits >> i) & 1 else v for i, v in enumerate(terms)) >= observed - tolerance:
            exceed += 1
    return (1 + exceed) / (replicates + 1), k


def sessions_for_validation(family: int, alpha: float) -> int:
    """Sessions compared below which a cell cannot be the first one validated: with k sessions the test by
    session cannot go under 1 / 2^k, and the first step of Holm's correction needs alpha / family (a later
    step allows more, once other cells are validated before it)."""
    return 0 if family <= 0 else math.ceil(math.log2(family / alpha))


@dataclass(frozen=True, slots=True)
class CellArrays:
    """Per session of the part, as the protocol builds them: sum and count of PRESENTE and of each
    comparison group (absente, then sans <condition>); and the PRESENTE bars (session, start, net, period)."""

    present_sum: list[float]
    present_n: list[int]
    group_sum: list[list[float]]
    group_n: list[list[int]]
    bars: list[tuple[date, int, float, str]]


def cell_arrays(
    frozen: Frozen, items: Sequence[Entry], spec: CellSpec, days: Sequence[date], *, loose: bool = False
) -> CellArrays:
    """The groups of the protocol within the cell: its regime (every classified bar for TOUS) and its side."""
    c = frozen.confluence
    index = {day: i for i, day in enumerate(days)}
    names = _groups(c.conditions)
    out = CellArrays(
        [0.0] * len(days),
        [0] * len(days),
        [[0.0] * len(days) for _ in names],
        [[0] * len(days) for _ in names],
        [],
    )
    for e in items:
        i = index.get(e.day)
        regime = e.loose if loose else e.regime
        if i is None or (spec.regime != EVERY and regime != spec.regime):
            continue
        side = side_for(spec.policy, regime, c.sens)
        membership = _membership(e.tests)
        if side is None or membership is None:
            continue
        value = e.buy if side == ACHAT else e.sell
        is_present, member = membership
        if is_present:
            out.present_sum[i] += value
            out.present_n[i] += 1
            out.bars.append((e.day, e.start_ns, value, e.period))
        for g, inside in enumerate(member):
            if inside:
                out.group_sum[g][i] += value
                out.group_n[g][i] += 1
    return out


def evaluate_cell(
    frozen: Frozen,
    items: Sequence[Entry],
    spec: CellSpec,
    days: Sequence[date],
    part: str,
    settings: ConfluenceSettings,
    *,
    status: str,
    test: bool = False,
    loose: bool = False,
) -> CellResult:
    """One cell on the sessions ``days``: the groups of the protocol within the cell's regime and side; the
    test only when ``test`` and the minimums are met (its status is then set by the family's Holm)."""
    c = frozen.confluence
    names = _groups(c.conditions)
    a = cell_arrays(frozen, items, spec, days, loose=loose)
    present = group_stats(a.present_sum, a.present_n)
    groups = [group_stats(a.group_sum[g], a.group_n[g]) for g in range(len(names))]
    reasons = minimums(present, names, groups, settings)
    p_values: list[float | None] = [None] * len(names)
    p_value = p_boot = p_sessions = None
    interval: tuple[float, float] | None = None
    if test and not reasons:
        seed = f"{settings.seed}|{frozen.seal}|{FORMULA_ID}|{spec.key}"
        computed, means = bootstrap(
            present,
            groups,
            a.present_sum,
            a.present_n,
            a.group_sum,
            a.group_n,
            settings.replicates,
            seed,
        )
        flips = [
            sign_flip(
                a.present_sum, a.present_n, a.group_sum[g], a.group_n[g], settings.replicates, f"{seed}|{g}"
            )[0]
            for g in range(len(names))
        ]
        p_values = [max(b, f) for b, f in zip(computed, flips, strict=True)]
        p_value, p_boot, p_sessions = max(computed + flips), max(computed), max(flips)
        interval = percentile_interval(means, settings.confidence)
    elif test:
        status = INSUFFICIENT
    comparisons = tuple(
        compare_groups(
            name, stats, present, p_values[g], a.present_sum, a.present_n, a.group_sum[g], a.group_n[g]
        )
        for g, (name, stats) in enumerate(zip(names, groups, strict=True))
    )
    return CellResult(
        spec=spec,
        part=part,
        sessions=len(days),
        present=present,
        comparisons=comparisons,
        win_rate=sum(1 for b in a.bars if b[2] > 0) / len(a.bars) if a.bars else math.nan,
        trades=trade_stats(a.bars, horizon_seconds(c.horizon)),
        status=status,
        reasons=reasons,
        sessions_needed=sessions_needed(present, groups, len(days), settings),
        projected=sessions_needed(present, groups, len(days), settings, from_none=True),
        p_value=p_value,
        p_bootstrap=p_boot,
        p_sessions=p_sessions,
        interval=interval,
    )


# ----------------------------------------------------------------------------------------------- study
@dataclass(frozen=True, slots=True)
class ConfluenceStudy:
    frozen: Frozen
    excluded: Mapping[str, int]
    """Bars of its instrument set aside, with the reason (as the protocol counts them)."""
    unknown_regime: int
    """Eligible bars without a regime (INDETERMINE): in no cell."""
    archive_days: tuple[date, ...]
    window_days: tuple[date, ...]
    later_days: tuple[date, ...]
    archive: tuple[CellResult, ...]
    window: tuple[CellResult, ...]
    later: tuple[CellResult, ...]
    sensitivity: tuple[CellResult, ...]
    """The frozen side in each regime of the looser threshold, on the discovery sessions (described)."""
    verdict: str
    verdict_reason: str


@dataclass(frozen=True, slots=True)
class RegimeStudy:
    settings: RegimeSettings
    studies: tuple[ConfluenceStudy, ...]
    by_day: tuple[tuple[str, date, Mapping[str, int], Mapping[str, int]], ...]
    """Instrument, session, bars per regime, bars per regime of the looser threshold."""
    family: int
    """Tested cells of every confluence: the size of the Holm correction."""
    left_out: tuple[date, ...]
    bars: tuple[tuple[str, date, int, BarRegime, str], ...] = ()
    """Instrument, session, start of the bar, its regime, its regime at the looser threshold."""


def entries(
    frozen: Frozen,
    views: Sequence[RowView],
    chosen: Mapping[tuple[str, date], str],
    regimes: Sequence[BarRegime],
    regime_settings: RegimeSettings,
    settings: ConfluenceSettings,
) -> tuple[list[Entry], Counter[str]]:
    """The bars of the confluence's instrument that the protocol would keep (its day aside), with what was
    set aside and why."""
    c = frozen.confluence
    excluded: Counter[str] = Counter()
    out: list[Entry] = []
    for view, regime in zip(views, regimes, strict=True):
        f = view.row.facts
        if f.instrument != c.instrument:
            continue
        if f.symbol != chosen[(f.instrument, f.day)]:
            excluded["autre contrat du même instrument le même jour"] += 1
        elif f.fingerprint != frozen.fingerprint:
            excluded["paramètres des moteurs différents de ceux du gel"] += 1
        elif settings.ok_bars_only and f.bar_quality != OK_QUALITY:
            excluded["barre de qualité autre que OK"] += 1
        else:
            cell = view.row.futures.get(c.horizon)
            buy = None if cell is None else frozen.result(cell, ACHAT)
            sell = None if cell is None else frozen.result(cell, VENTE)
            if buy is None or sell is None:
                excluded[f"résultat incomplet ou absent à {c.horizon}"] += 1
                continue
            loose = regime_of(regime.t, regime.steps, regime_settings, SENSITIVITY_THRESHOLD)
            out.append(
                Entry(
                    f.day,
                    f.bar_start_ns,
                    regime.label,
                    loose,
                    tuple(cond.test(view) for cond in c.conditions),
                    float(buy),
                    float(sell),
                    view.conditions.get(PERIOD, "?"),
                )
            )
    return out, excluded


def cell_name(spec: CellSpec) -> str:
    where = "toutes les barres classées" if spec.regime == EVERY else f"régime {spec.regime}"
    return f"{'ADAPTÉE' if spec.policy == ADAPTED else spec.policy} sur {where}"


def verdict(window: Sequence[CellResult], sessions: int, evaluation_days: int) -> tuple[str, str]:
    """The rule fixed before any data (regimes_confluences_v1, section 6), on the window only: a side
    validated in a regime at least; both sides validated, each in its regime, for both directions."""
    if sessions < evaluation_days:
        return NONE, (
            f"pas encore jugée : {sessions} séance(s) sur les {evaluation_days} de la fenêtre ; les "
            "séances de découverte décrivent, elles ne démontrent rien"
        )
    ok = [c.spec for c in window if c.status == VALIDATED]
    by_regime = [s for s in ok if s.regime in REGIMES]
    sides = {s.policy for s in by_regime}
    regimes = {s.regime for s in by_regime}
    names = "validées : " + ", ".join(cell_name(s) for s in ok)
    if {ACHAT, VENTE} <= sides:
        return BOTH, names
    if regimes == {BAISSIER}:
        return BEARISH_ONLY, names
    if regimes == {HAUSSIER}:
        return BULLISH_ONLY, names
    if regimes == {LATERAL}:
        return LATERAL_ONLY, names
    if regimes:
        return ONE_SIDE, names
    if ok:
        return POOLED_ONLY, names
    short = sum(1 for c in window if c.spec.tested and c.status == INSUFFICIENT)
    return NONE, f"aucune cellule validée sur la fenêtre ({short} à l'échantillon insuffisant)"


def run(
    register: Sequence[Frozen],
    rows: Sequence[FusionRow],
    settings: ConfluenceSettings,
    regime_settings: RegimeSettings,
    left_out: Sequence[date] = (),
) -> RegimeStudy:
    """The study of every frozen confluence; ``left_out``: discovery sessions set aside (a partial one)."""
    views = [RowView(r, dict(r.facts.conditions)) for r in rows]
    chosen = one_contract(rows)
    regimes = label_regimes(rows, chosen, regime_settings)
    counts: dict[tuple[str, date], Counter[str]] = defaultdict(Counter)
    loose_counts: dict[tuple[str, date], Counter[str]] = defaultdict(Counter)
    instruments = {f.confluence.instrument for f in register}
    bars: list[tuple[str, date, int, BarRegime, str]] = []
    for row, regime in zip(rows, regimes, strict=True):
        f = row.facts
        if f.instrument in instruments and f.symbol == chosen[(f.instrument, f.day)]:
            counts[(f.instrument, f.day)][regime.label] += 1
            loose = regime_of(regime.t, regime.steps, regime_settings, SENSITIVITY_THRESHOLD)
            loose_counts[(f.instrument, f.day)][loose] += 1
            bars.append((f.instrument, f.day, f.bar_start_ns, regime, loose))
    skipped = set(left_out)
    partial: list[ConfluenceStudy] = []
    for frozen in register:
        c = frozen.confluence
        items, excluded = entries(frozen, views, chosen, regimes, regime_settings, settings)
        days = sorted({e.day for e in items})
        archive = tuple(d for d in days if d <= frozen.frozen_day and d not in skipped)
        after = [d for d in days if d > frozen.frozen_day]
        window, later = tuple(after[: c.evaluation_days]), tuple(after[c.evaluation_days :])
        complete = len(window) >= c.evaluation_days
        specs = cell_specs(c.sens)

        def window_status(spec: CellSpec, done: bool = complete) -> str:
            if not done:
                return PENDING
            return NOT_TESTED if not spec.tested else NOT_BETTER

        partial.append(
            ConfluenceStudy(
                frozen=frozen,
                excluded=dict(excluded),
                unknown_regime=sum(1 for e in items if e.regime not in REGIMES),
                archive_days=archive,
                window_days=window,
                later_days=later,
                archive=tuple(
                    evaluate_cell(frozen, items, s, archive, ARCHIVE, settings, status=EXPLORATORY)
                    for s in specs
                ),
                window=tuple(
                    evaluate_cell(
                        frozen,
                        items,
                        s,
                        window,
                        WINDOW,
                        settings,
                        status=window_status(s),
                        test=complete and s.tested,
                    )
                    for s in specs
                ),
                later=tuple(
                    evaluate_cell(frozen, items, s, later, LATER, settings, status=DESCRIBED) for s in specs
                )
                if later
                else (),
                sensitivity=tuple(
                    evaluate_cell(
                        frozen,
                        items,
                        CellSpec(c.sens, regime, False),
                        archive,
                        ARCHIVE,
                        settings,
                        status=EXPLORATORY,
                        loose=True,
                    )
                    for regime in REGIMES
                ),
                verdict="",
                verdict_reason="",
            )
        )
    tested = [(i, j) for i, s in enumerate(partial) for j, cell in enumerate(s.window) if cell.spec.tested]
    adjusted = holm([1.0 if (p := partial[i].window[j].p_value) is None else p for i, j in tested])
    final = {(i, j): adj for (i, j), adj in zip(tested, adjusted, strict=True)}
    studies: list[ConfluenceStudy] = []
    for i, study in enumerate(partial):
        cells = []
        for j, cell in enumerate(study.window):
            adj = final.get((i, j))
            if cell.p_value is not None and adj is not None:
                status = VALIDATED if adj <= settings.alpha else NOT_BETTER
                cell = replace(cell, adjusted_p=adj, status=status)
            cells.append(cell)
        name, reason = verdict(cells, len(study.window_days), study.frozen.confluence.evaluation_days)
        studies.append(replace(study, window=tuple(cells), verdict=name, verdict_reason=reason))
    by_day = tuple(
        (instrument, day, dict(counts[(instrument, day)]), dict(loose_counts[(instrument, day)]))
        for instrument, day in sorted(counts)
    )
    return RegimeStudy(
        regime_settings, tuple(studies), by_day, len(tested), tuple(sorted(skipped)), tuple(sorted(bars))
    )
