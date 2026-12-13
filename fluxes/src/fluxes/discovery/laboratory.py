"""Quantitative laboratory of FLUXES (docs/formulas/laboratoire_v1.md).

From "the events FLUXES detected" to "what the recorded sessions teach about ES after them", on the fusion
tables of the replays (one row per bar, point in time), with the results of the position traded (MES). Every
result is EXPLORATOIRE - NON VALIDÉ, except what a session never used to find it confirms (walk-forward),
and even then nothing is validated before the protocol of the confluences (freeze, then later sessions).

* Options events as literals: the events of the FederGEX channels received during a bar (SPX, SPY), present
  when seen; known absent only on the bars where the SPX context is fresh (``options_fraicheur`` OK; SPY is
  collected by the same process, the same polls: assumed covered then, said in every report).
* Event studies: per event, side and horizon (30 s to the end of the session), the net result (mean, median,
  quartiles, share of winners), the move before costs in ticks, the excursions, against the bars without the
  event (all of them, and within the same period of the day), the standard error clustered by session, the
  signals counted without overlap (one at a time per session over the horizon).
* Information: mutual information between each literal and the outcome (bought wins, sold wins, neither),
  Miller-Madow corrected (bits).
* Regimes: each event within each value of the regime dimensions, against the bars of the same value without
  the event.
* Walk-forward: the combinations the search finds on the first k sessions, measured on session k + 1, never
  seen by it.
* Models: ridge regressions of the net result (penalty fixed in advance), one session left out at a time, on
  the ES variables alone, then with SPX, then with SPX and SPY: do the options data predict better out of
  sample? The horizons never pass the end of a session: leaving a whole session out leaves no overlap.
* Hypotheses: PROMETTEUSE (exploratoire), NEGATIVE, INDISTINCTE or INEVALUABLE, each with its reasons.
* Research configurations A to F, as the configurations engine reads them (given by the command): their
  trigger alone, the configuration met, met and not blocked by the contradictions, and at least one met per
  side, described like events (results, stops reached, regimes, signals given together).
* Sign changes of the net exposures (transitions.py): are the two events of one exposure two states, or the
  two sides of one transition of sign? Their alternation, how long a new sign held, and groups of bars
  (change, net change, round trip, confirmed state, sign of the minute) described like events, never
  searched and never frozen.

Pure: no clock, no file.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import Final

import numpy as np
from numpy.typing import NDArray

from fluxes.config.models import DiscoverySettings
from fluxes.discovery.dataset import SIDES, Literal, Observations, Split
from fluxes.discovery.descriptive import (
    Description,
    Effect,
    describe_sessions,
    descriptive_settings,
    effects,
    restricted,
)
from fluxes.discovery.search import RuleStats, holds, search, t975
from fluxes.discovery.transitions import SignFamily, derive
from fluxes.validation.confluences import EventCondition, options_event_test, row_view

SPX_EVENTS: Final = "evenements SPX"
SPY_EVENTS: Final = "evenements SPY"
ES_FAMILIES: Final = frozenset({"temps", "orderflow", "structure", "volatilite", "autre"})
SPX_FAMILIES: Final = frozenset({"options", "intermarche", SPX_EVENTS})
MODELS: Final = (
    ("ES seul", ES_FAMILIES),
    ("ES + SPX", ES_FAMILIES | SPX_FAMILIES),
    ("ES + SPX + SPY", ES_FAMILIES | SPX_FAMILIES | {SPY_EVENTS}),
)
CONFIGURATIONS: Final = "configurations"
"""Family (and source of the union) of the literals of the research configurations A to F."""
TRIGGER: Final = "DECLENCHEUR"
MET: Final = "DECLENCHEE"
FREE: Final = "DECLENCHEE_NON_BLOQUEE"
ANY: Final = "AU_MOINS_UNE_DECLENCHEE"
PROMISING: Final = "PROMETTEUSE (exploratoire)"
NEGATIVE: Final = "NEGATIVE"
NEUTRAL: Final = "INDISTINCTE"
IMPOSSIBLE: Final = "INEVALUABLE"
_LN2: Final = math.log(2.0)


def clustered_mean(
    values: NDArray[np.float64], day_of: NDArray[np.int64]
) -> tuple[float | None, float | None, int]:
    """Mean, its standard error clustered by session (the bars of one session are not independent: CR1),
    never below the conventional error s / sqrt(n) (with few sessions a clustered error can fall near zero by
    chance: the larger of the two), and the sessions; no error with fewer than two sessions."""
    if not values.size:
        return None, None, 0
    mean = float(values.mean())
    days, inverse = np.unique(day_of, return_inverse=True)
    g = int(days.size)
    if g < 2:
        return mean, None, g
    n = float(values.size)
    sums = np.bincount(inverse, weights=values - mean, minlength=g)
    clustered = float((sums * sums).sum()) * g / (g - 1) / n**2
    conventional = float(((values - mean) ** 2).sum()) / (n - 1) / n
    return mean, math.sqrt(max(clustered, conventional)), g


def interval(mean: float | None, error: float | None, sessions: int) -> tuple[float | None, float | None]:
    """95 % interval of a mean whose error is clustered by session (Student, sessions - 1 freedom)."""
    factor = t975(sessions - 1)
    if mean is None or error is None or factor is None:
        return None, None
    return mean - factor * error, mean + factor * error


# ------------------------------------------------------------------------------------------- options events
def with_options_events(obs: Observations) -> tuple[Observations, frozenset[int]]:
    """``obs`` with one literal per options event met (source, kind, sens), and the indices of those. Each
    is TRUE, FALSE or UNKNOWN exactly as a confluence frozen under v2 reads it (``options_event_test``):
    seen on data of quality OK during the bar; known absent only when the options context of the context
    channel was fresh at the bar's close."""
    seen: set[tuple[str, str, str]] = set()
    for row in obs.rows:
        for token in row.facts.options_events:
            text, _, quality = token.partition(" (")
            source, _, rest = text.partition("/")
            kind, _, sens = rest.partition("/")
            if source and kind and not quality:
                seen.add((source, kind, sens))
    keys = sorted(seen)
    if not keys:
        return obs, frozenset()
    added = tuple(
        Literal(
            EventCondition(source, kind, None if sens in ("", "-") else sens),
            SPY_EVENTS if source.endswith(" SPY") else SPX_EVENTS,
            f"evenement:{source}/{kind}",
        )
        for source, kind, sens in keys
    )
    true = np.zeros((len(obs.rows), len(keys)), dtype=bool)
    known = np.zeros_like(true)
    views = [row_view(row) for row in obs.rows]
    for j, literal in enumerate(added):
        condition = literal.condition
        if not isinstance(condition, EventCondition):  # pragma: no cover - built just above
            continue
        for i, view in enumerate(views):
            state = options_event_test(condition, view)
            if state is not None:
                known[i, j] = True
                true[i, j] = state
    first = len(obs.literals)
    extended = replace(
        obs,
        literals=obs.literals + added,
        true=np.hstack([obs.true, true]),
        known=np.hstack([obs.known, known]),
    )
    return extended, frozenset(range(first, first + len(keys)))


# ------------------------------------------------------------------------------------------- configurations
BarKey = tuple[str, int]
"""(symbol, start of the bar in ns): one bar of the fusion table."""


@dataclass(frozen=True, slots=True)
class ConfigurationMarks:
    """What one research configuration (A to F) did for one side on the bars it reads, as the configurations
    engine reads it (``fluxes configurations evaluer``: same triggers, context, confirmations and
    invalidations)."""

    name: str
    side: str
    """ACHAT or VENTE."""
    rows: frozenset[BarKey]
    """The bars it reads (its signal, its fingerprint, one contract a day): elsewhere it is unknown."""
    triggered: frozenset[BarKey]
    """A trigger of the side seen, whatever the stage."""
    unseen: frozenset[BarKey]
    """No trigger of the side seen, but one could not have been: a matching event on degraded data, its
    engine stopped or the data its kind needs incomplete (as an event literal: unknown, never absent)."""
    met: frozenset[BarKey]
    """Stage DECLENCHEE: context, confirmations and absence of invalidation known and met."""
    unknown: frozenset[BarKey]
    """A trigger seen, but whether the configuration is met is unknown (a state or an absence unknown)."""
    blocked: frozenset[BarKey]
    """Met, and blocked by the contradictions engine (measured apart by the configurations)."""


def with_configurations(
    obs: Observations, marks: Sequence[ConfigurationMarks]
) -> tuple[Observations, frozenset[int]]:
    """``obs`` with, per configuration and side, its trigger alone, the configuration met, met and not
    blocked; per side, at least one configuration met (each bar once: the union, without double counting).
    Known only on the bars the configuration reads, and never where whether it is met is unknown."""
    if not marks:
        return obs, frozenset()
    keys = [(r.facts.symbol, r.facts.bar_start_ns) for r in obs.rows]
    n = len(keys)

    def column(where: frozenset[BarKey]) -> NDArray[np.bool_]:
        return np.fromiter((k in where for k in keys), dtype=bool, count=n)

    added: list[Literal] = []
    trues: list[NDArray[np.bool_]] = []
    knowns: list[NDArray[np.bool_]] = []
    union: dict[str, tuple[NDArray[np.bool_], NDArray[np.bool_]]] = {}
    for m in marks:
        read = column(m.rows)
        seen = read & ~column(m.unseen)
        met, unknown = column(m.met) & read, column(m.unknown) & read
        decided = seen & ~unknown
        for kind, true, known in (
            (TRIGGER, column(m.triggered) & read, seen),
            (MET, met, decided),
            (FREE, met & ~column(m.blocked), decided),
        ):
            source = f"configuration {m.name}"
            added.append(
                Literal(EventCondition(source, kind, m.side), CONFIGURATIONS, f"configuration:{m.name}")
            )
            trues.append(true)
            knowns.append(known)
        if read.any():
            seen, everywhere = union.get(m.side, (np.zeros(n, dtype=bool), np.ones(n, dtype=bool)))
            union[m.side] = (seen | met, everywhere & decided)
    for side, (true, known) in sorted(union.items()):
        added.append(Literal(EventCondition(CONFIGURATIONS, ANY, side), CONFIGURATIONS, "configuration:*"))
        trues.append(true)
        knowns.append(known | true)
    first = len(obs.literals)
    extended = replace(
        obs,
        literals=obs.literals + tuple(added),
        true=np.hstack([obs.true, np.column_stack(trues)]),
        known=np.hstack([obs.known, np.column_stack(knowns)]),
    )
    return extended, frozenset(range(first, first + len(added)))


@dataclass(frozen=True, slots=True)
class Together:
    """Configurations met on the same bar, one side: the signals a trader would see at once."""

    side: str
    bars: int
    """Bars where at least one configuration of the side is met."""
    shared: int
    """Of them, bars where two or more are met (one position, several signals)."""
    opposite: int
    """Of them, bars where a configuration of the other side is met too."""
    pairs: tuple[tuple[str, str, int], ...]
    """(configuration, configuration, bars where both are met), the largest first."""


def together(obs: Observations) -> tuple[Together, ...]:
    met = [
        (j, lit.condition)
        for j, lit in enumerate(obs.literals)
        if lit.family == CONFIGURATIONS
        and isinstance(lit.condition, EventCondition)
        and lit.condition.kind == MET
    ]
    sides = sorted({c.sens or "" for _, c in met})
    out: list[Together] = []
    for side in sides:
        mine = [(j, c.source) for j, c in met if c.sens == side]
        others = [j for j, c in met if c.sens != side]
        block = obs.true[:, [j for j, _ in mine]]
        count = block.sum(axis=1)
        any_mine = count > 0
        other = obs.true[:, others].any(axis=1) if others else np.zeros(len(obs.rows), dtype=bool)
        pairs = [
            (
                a.removeprefix("configuration "),
                b.removeprefix("configuration "),
                int((obs.true[:, i] & obs.true[:, k]).sum()),
            )
            for (i, a), (k, b) in itertools.combinations(mine, 2)
        ]
        out.append(
            Together(
                side,
                int(any_mine.sum()),
                int((count > 1).sum()),
                int((any_mine & other).sum()),
                tuple(sorted((p for p in pairs if p[2]), key=lambda p: -p[2])),
            )
        )
    return tuple(out)


def horizon_seconds(name: str) -> int | None:
    """``30 s``, ``5 min``, ``1 h``; None for the end of the session (or a name not understood)."""
    number, _, unit = name.partition(" ")
    factor = {"s": 1, "min": 60, "h": 3600}.get(unit)
    if factor is None or not number.isdigit():
        return None
    return int(number) * factor


def is_event(literal: Literal) -> bool:
    return literal.dimension is None


# ------------------------------------------------------------------------------------------- reference
@dataclass(frozen=True, slots=True)
class Reference:
    """Every bar retained, with no condition, at one horizon: what buying or selling gave on these sessions
    (their drift). An event brings something only where it does better than its own bars without it."""

    horizon: int
    n: int
    buy: float | None
    sell: float | None
    move_ticks: float | None
    """Mean move before costs, in ticks, in the buying direction."""
    falling_days: int
    """Sessions whose mean move at this horizon is negative."""
    days: int


def references(obs: Observations) -> tuple[Reference, ...]:
    """One :class:`Reference` per horizon of ``obs`` (the bars with a complete result)."""
    out: list[Reference] = []
    for h in range(len(obs.horizons)):
        eligible = obs.eligible[:, h]
        moves = obs.move[eligible, h]
        day_of = obs.day_of_row[eligible]
        known = ~np.isnan(moves)
        falling = days = 0
        for day in np.unique(day_of[known]):
            days += 1
            falling += int(moves[known & (day_of == day)].mean() < 0)
        buy, sell = obs.net[eligible, h, 0], obs.net[eligible, h, 1]
        out.append(
            Reference(
                horizon=h,
                n=int(eligible.sum()),
                buy=float(buy.mean()) if buy.size else None,
                sell=float(sell.mean()) if sell.size else None,
                move_ticks=float(moves[known].mean()) if known.any() else None,
                falling_days=falling,
                days=days,
            )
        )
    return tuple(out)


# ------------------------------------------------------------------------------------------- event studies
@dataclass(frozen=True, slots=True)
class EventStudy:
    literal: int
    side: int
    horizon: int
    """Index in the horizons of the event studies."""
    n: int
    """Bars with the event and a complete result."""
    independent: int
    """Of them, without overlap: one at a time per session over the horizon (one a session at its end)."""
    days: int
    mean: float | None
    """Net result of one contract of the position (MES), costs and risk stop included, in dollars."""
    error: float | None
    """Standard error of ``mean``, clustered by session."""
    low: float | None
    """95 % interval of ``mean`` (Student, sessions - 1 freedom)."""
    high: float | None
    median: float | None
    q25: float | None
    q75: float | None
    win_rate: float | None
    spaced_mean: float | None
    """Mean net result of the signals counted without overlap only (no held position counted twice)."""
    spaced_win_rate: float | None
    gross_ticks: float | None
    """Mean move in ticks in the side's direction, before costs."""
    favourable: float | None
    """Median best excursion in ticks within the horizon (MFE)."""
    adverse: float | None
    """Median worst excursion in ticks within the horizon (MAE)."""
    stopped: int | None
    """Bars whose worst excursion reaches the risk stop: their result is the capped loss (None: no stop)."""
    effect: Effect
    """Against the bars where the event is known absent (same sums as the search)."""
    same_period: float | None
    """Difference with the bars without the event of the SAME period of the day, weighted by the event's
    bars in each period: the hour of the day taken out."""


def spaced_rows(
    starts: NDArray[np.int64], day_of: NDArray[np.int64], mask: NDArray[np.bool_], s: int | None
) -> NDArray[np.int64]:
    """The rows of ``mask`` taken one at a time per session: the first, then the first that starts once the
    horizon of the one taken before has passed; the first of each session for the end of the session."""
    rows = np.flatnonzero(mask).astype(np.int64)
    if s is None:
        _, first = np.unique(day_of[rows], return_index=True)
        return rows[first]
    kept: list[int] = []
    day, free = -1, 0
    for i in rows.tolist():
        if day_of[i] != day:
            day, free = int(day_of[i]), int(starts[i])
        if starts[i] >= free:
            kept.append(i)
            free = int(starts[i]) + s * 1_000_000_000
    return np.array(kept, dtype=np.int64)


def same_period_difference(
    obs: Observations, h: int, s: int, groups: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Per literal: the difference PRESENTE - ABSENTE within each stratum (``groups``: one-hot, rows x
    strata), weighted by the bars of PRESENTE in it, over the strata with both groups; NaN when none."""
    e = obs.eligible[:, h].astype(np.float64)
    y = obs.net[:, h, s] * e
    t = obs.true.astype(np.float64)
    a = obs.known.astype(np.float64) - t
    n_p = (t * e[:, None]).T @ groups
    s_p = (t * y[:, None]).T @ groups
    n_a = (a * e[:, None]).T @ groups
    s_a = (a * y[:, None]).T @ groups
    with np.errstate(divide="ignore", invalid="ignore"):
        both = (n_p > 0.5) & (n_a > 0.5)
        gap = np.where(both, s_p / n_p - s_a / n_a, 0.0)
        weight = np.where(both, n_p, 0.0)
        total = weight.sum(axis=1)
        out: NDArray[np.float64] = np.where(total > 0, (gap * weight).sum(axis=1) / total, np.nan)
    return out


def strata(obs: Observations, dimension: str) -> NDArray[np.float64]:
    """One-hot of the values of ``dimension`` (rows x values): TRUE where the row has that value."""
    columns = [j for j, lit in enumerate(obs.literals) if lit.dimension == dimension]
    return obs.true[:, columns].astype(np.float64) if columns else np.zeros((len(obs.rows), 0))


def _quantiles(values: NDArray[np.float64]) -> tuple[float | None, float | None, float | None]:
    if not values.size:
        return None, None, None
    q25, median, q75 = np.quantile(values, (0.25, 0.5, 0.75))
    return float(median), float(q25), float(q75)


def _median(values: NDArray[np.float64]) -> float | None:
    known = values[~np.isnan(values)]
    return float(np.median(known)) if known.size else None


def event_studies(
    obs: Observations, settings: DiscoverySettings, stop_ticks: int | None = None
) -> tuple[EventStudy, ...]:
    """Every event literal of ``obs`` (its horizons: those of the event studies), each side and horizon;
    ``stop_ticks``: the risk stop of the position, to count the results it capped."""
    rows = np.arange(len(obs.rows), dtype=np.int64)
    found = {(e.literal, e.side, e.horizon): e for e in effects(obs, rows, settings)}
    starts = np.array([r.facts.bar_start_ns for r in obs.rows], dtype=np.int64)
    periods = strata(obs, "periode")
    out: list[EventStudy] = []
    events = [j for j, lit in enumerate(obs.literals) if is_event(lit)]
    for h, name in enumerate(obs.horizons):
        seconds = horizon_seconds(name)
        eligible = obs.eligible[:, h]
        for s in range(len(SIDES)):
            same = same_period_difference(obs, h, s, periods) if periods.shape[1] else None
            sign = 1.0 if s == 0 else -1.0
            for j in events:
                mask = obs.true[:, j] & eligible
                values = obs.net[mask, h, s]
                mean, error, days = clustered_mean(values, obs.day_of_row[mask])
                low, high = interval(mean, error, days)
                median, q25, q75 = _quantiles(values)
                spaced = obs.net[spaced_rows(starts, obs.day_of_row, mask, seconds), h, s]
                moves = obs.move[mask, h] * sign
                moves = moves[~np.isnan(moves)]
                out.append(
                    EventStudy(
                        literal=j,
                        side=s,
                        horizon=h,
                        n=int(mask.sum()),
                        independent=int(spaced.size),
                        days=days,
                        mean=mean,
                        error=error,
                        low=low,
                        high=high,
                        median=median,
                        q25=q25,
                        q75=q75,
                        win_rate=float((values > 0).mean()) if values.size else None,
                        spaced_mean=float(spaced.mean()) if spaced.size else None,
                        spaced_win_rate=float((spaced > 0).mean()) if spaced.size else None,
                        gross_ticks=float(moves.mean()) if moves.size else None,
                        favourable=_median(obs.favourable[mask, h, s]),
                        adverse=_median(obs.adverse[mask, h, s]),
                        stopped=None
                        if stop_ticks is None
                        else int((obs.adverse[mask, h, s] >= stop_ticks).sum()),
                        effect=found[(j, s, h)],
                        same_period=None if same is None or np.isnan(same[j]) else float(same[j]),
                    )
                )
    return tuple(out)


# ------------------------------------------------------------------------------------------- information
@dataclass(frozen=True, slots=True)
class Information:
    literal: int
    horizon: int
    bars: int
    """Bars where the literal is known and the result complete."""
    present: int
    bits: float
    """Mutual information with the outcome (bought wins, sold wins, neither), Miller-Madow corrected, >= 0."""


def information(obs: Observations) -> tuple[Information, ...]:
    t = obs.true.astype(np.float64)
    a = obs.known.astype(np.float64) - t
    out: list[Information] = []
    for h in range(len(obs.horizons)):
        e = obs.eligible[:, h]
        classes = (
            e & (obs.net[:, h, 0] > 0),
            e & (obs.net[:, h, 1] > 0),
            e & (obs.net[:, h, 0] <= 0) & (obs.net[:, h, 1] <= 0),
        )
        present = np.stack([t.T @ c.astype(np.float64) for c in classes], axis=1)  # literals x 3
        absent = np.stack([a.T @ c.astype(np.float64) for c in classes], axis=1)
        n = present.sum(axis=1) + absent.sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            p_t = present.sum(axis=1) / n
            p_o = (present + absent) / n[:, None]
            bits = np.zeros(len(n))
            for cells, share in ((present, p_t), (absent, 1.0 - p_t)):
                joint = cells / n[:, None]
                term = np.where(joint > 0, joint * np.log2(joint / (share[:, None] * p_o)), 0.0)
                bits += term.sum(axis=1)
            used = (p_o > 0).sum(axis=1)
            bits -= np.where(n > 0, (used - 1) / (2.0 * n * _LN2), 0.0)
        for j in range(len(obs.literals)):
            if n[j] < 1:
                continue
            out.append(Information(j, h, int(n[j]), int(present[j].sum()), max(0.0, float(bits[j]))))
    return tuple(out)


# ------------------------------------------------------------------------------------------- regimes
@dataclass(frozen=True, slots=True)
class RegimeCell:
    literal: int
    """The event."""
    regime: int
    """The literal of state (a value of a regime dimension)."""
    side: int
    horizon: int
    n: int
    days: int
    mean: float | None
    control_n: int
    """Bars of the same regime value where the event is known absent."""
    control_mean: float | None


def regimes(obs: Observations, dimensions: Sequence[str]) -> tuple[RegimeCell, ...]:
    events = [j for j, lit in enumerate(obs.literals) if is_event(lit) and obs.true[:, j].any()]
    states = [j for j, lit in enumerate(obs.literals) if lit.dimension in dimensions]
    if not events or not states:
        return ()
    t = obs.true[:, events].astype(np.float64)
    a = obs.known[:, events].astype(np.float64) - t
    r = obs.true[:, states].astype(np.float64)
    days = (obs.day_of_row[:, None] == np.arange(len(obs.days))[None, :]).astype(np.float64)
    out: list[RegimeCell] = []
    for h in range(len(obs.horizons)):
        e = obs.eligible[:, h].astype(np.float64)
        te, ae = t * e[:, None], a * e[:, None]
        n = te.T @ r
        cn = ae.T @ r
        present_days = (np.einsum("ne,nr,nd->erd", te, r, days) > 0.5).sum(axis=2)
        for s in range(len(SIDES)):
            y = obs.net[:, h, s] * e
            sums = (te * y[:, None]).T @ r
            control = (ae * y[:, None]).T @ r
            for x, j in enumerate(events):
                for z, k in enumerate(states):
                    if n[x, z] < 0.5:
                        continue
                    out.append(
                        RegimeCell(
                            literal=j,
                            regime=k,
                            side=s,
                            horizon=h,
                            n=round(float(n[x, z])),
                            days=int(present_days[x, z]),
                            mean=float(sums[x, z] / n[x, z]),
                            control_n=round(float(cn[x, z])),
                            control_mean=float(control[x, z] / cn[x, z]) if cn[x, z] > 0.5 else None,
                        )
                    )
    return tuple(out)


# ------------------------------------------------------------------------------------------- walk-forward
@dataclass(frozen=True, slots=True)
class Forward:
    """A combination found on ``searched`` only, then measured on ``tested``, a later session."""

    searched: tuple[date, ...]
    tested: date
    stats: RuleStats
    n: int
    mean: float | None
    absent_n: int
    absent_mean: float | None


def walk_forward(obs: Observations, settings: DiscoverySettings) -> tuple[Forward, ...]:
    loose = descriptive_settings(settings)
    start = max(2, loose.min_present_days)
    out: list[Forward] = []
    for k in range(start, len(obs.days)):
        searched, tested = obs.days[:k], obs.days[k]
        result = search(obs, searched, loose)
        here = np.flatnonzero(obs.day_of_row == k).astype(np.int64)
        for stats in result.retained:
            rule = stats.rule
            held = holds(obs, here, rule)
            known = np.ones(here.size, dtype=bool)
            for literal in rule.literals:
                known &= obs.known[here, literal]
            eligible = obs.eligible[here, rule.horizon]
            values = obs.net[here, rule.horizon, rule.side]
            present, absent = values[held & eligible], values[known & ~held & eligible]
            out.append(
                Forward(
                    tuple(searched),
                    tested,
                    stats,
                    int(present.size),
                    float(present.mean()) if present.size else None,
                    int(absent.size),
                    float(absent.mean()) if absent.size else None,
                )
            )
    return tuple(out)


# ------------------------------------------------------------------------------------------- models
@dataclass(frozen=True, slots=True)
class Fold:
    model: str
    horizon: int
    tested: date
    train_bars: int
    test_bars: int
    features: int
    correlation: float | None
    """Between the predicted and the realised net result of a purchase, on the session left out."""
    taken: int
    """Bars of the session left out where a side is predicted positive after costs (taken: the better one)."""
    taken_mean: float | None
    buy_mean: float
    """Every bar of the session left out bought: what the market gave (no model)."""
    sell_mean: float


@dataclass(frozen=True, slots=True)
class Weight:
    model: str
    horizon: int
    literal: int
    weight: float
    """Standardised coefficient of the fit on every session (purchase): its weight in the prediction."""


def _columns(obs: Observations, families: frozenset[str]) -> list[int]:
    return [j for j, lit in enumerate(obs.literals) if lit.family in families]


def _fit(
    x: NDArray[np.float64], y: NDArray[np.float64]
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.bool_], NDArray[np.float64], float]:
    """Ridge on standardised columns, penalty = the bars of the fit (fixed in advance, never tuned)."""
    mean = x.mean(axis=0)
    scale = x.std(axis=0)
    keep = scale > 1e-12
    z = (x[:, keep] - mean[keep]) / scale[keep]
    centre = float(y.mean())
    gram = z.T @ z + float(len(y)) * np.eye(int(keep.sum()))
    beta = np.linalg.solve(gram, z.T @ (y - centre)) if keep.any() else np.zeros(0)
    return mean, scale, keep, beta, centre


def _predict(
    model: tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.bool_], NDArray[np.float64], float],
    x: NDArray[np.float64],
) -> NDArray[np.float64]:
    mean, scale, keep, beta, centre = model
    if not keep.any():
        return np.full(len(x), centre)
    out: NDArray[np.float64] = centre + ((x[:, keep] - mean[keep]) / scale[keep]) @ beta
    return out


def _correlation(a: NDArray[np.float64], b: NDArray[np.float64]) -> float | None:
    if a.size < 3 or a.std() < 1e-12 or b.std() < 1e-12:
        return None
    return float(np.corrcoef(a, b)[0, 1])


def models(obs: Observations) -> tuple[tuple[Fold, ...], tuple[Weight, ...]]:
    folds: list[Fold] = []
    weights: list[Weight] = []
    for name, families in MODELS:
        columns = _columns(obs, families)
        x_all = obs.true[:, columns].astype(np.float64)
        for h in range(len(obs.horizons)):
            eligible = obs.eligible[:, h]
            for d, day in enumerate(obs.days):
                train = eligible & (obs.day_of_row != d)
                test = eligible & (obs.day_of_row == d)
                if not test.any() or train.sum() < 2:
                    continue
                bought = _fit(x_all[train], obs.net[train, h, 0])
                sold = _fit(x_all[train], obs.net[train, h, 1])
                buy_hat = _predict(bought, x_all[test])
                sell_hat = _predict(sold, x_all[test])
                buy, sell = obs.net[test, h, 0], obs.net[test, h, 1]
                take_buy = (buy_hat > 0) & (buy_hat >= sell_hat)
                take_sell = (sell_hat > 0) & (sell_hat > buy_hat)
                realised = np.concatenate([buy[take_buy], sell[take_sell]])
                folds.append(
                    Fold(
                        model=name,
                        horizon=h,
                        tested=day,
                        train_bars=int(train.sum()),
                        test_bars=int(test.sum()),
                        features=int(bought[2].sum()),
                        correlation=_correlation(buy_hat, buy),
                        taken=int(realised.size),
                        taken_mean=float(realised.mean()) if realised.size else None,
                        buy_mean=float(buy.mean()),
                        sell_mean=float(sell.mean()),
                    )
                )
            if eligible.sum() >= 2:
                _, _, keep, beta, _ = _fit(x_all[eligible], obs.net[eligible, h, 0])
                kept = [c for c, k in zip(columns, keep.tolist(), strict=True) if k]
                weights += [Weight(name, h, j, float(b)) for j, b in zip(kept, beta.tolist(), strict=True)]
    return tuple(folds), tuple(weights)


# ------------------------------------------------------------------------------------------- hypotheses
@dataclass(frozen=True, slots=True)
class Hypothesis:
    """One literal alone, one side, one horizon: what the sessions say of it so far."""

    literal: int
    side: int
    horizon: int
    """Index in the horizons of the search."""
    status: str
    reasons: tuple[str, ...]
    beyond_chance: bool | None = None
    """PROMETTEUSE only: its score above the best score of chance (95th percentile of the placebo draws, every
    rule of one or two literals): the correction for the many hypotheses tried; None when not measured."""
    score: float | None = None
    """The score of its effect (None for an INEVALUABLE): to rank the hypotheses."""


def _money(value: float | None) -> str:
    return "-" if value is None else f"{value:+.2f} $".replace(".", ",")


def _number(value: float) -> str:
    return f"{value:.2f}".replace(".", ",")


def classify(
    effects_: Sequence[Effect],
    same_period: dict[tuple[int, int, int], float | None],
    settings: DiscoverySettings,
    chance_best: float | None = None,
    periods: frozenset[int] = frozenset(),
) -> tuple[Hypothesis, ...]:
    """PROMETTEUSE (exploratory) only when every condition holds; NEGATIVE when its mirror holds (worse
    within the same period too: an event met only at an hour when buying loses is not negative); else
    INDISTINCTE; INEVALUABLE when the sample cannot say (never a verdict of profit). ``chance_best``: the best
    score of chance (placebo), against which a PROMETTEUSE is marked. ``periods``: the literals of the period
    of the day, for which the comparison within the same period has no object (they are the period)."""
    d = settings.descriptive
    out: list[Hypothesis] = []
    for e in effects_:
        key = (e.literal, e.side, e.horizon)
        short: list[str] = []
        if e.present_n < d.min_present:
            short.append(f"{e.present_n} barre(s) avec, {d.min_present} au moins")
        if e.present_days < d.min_present_days:
            short.append(f"{e.present_days} séance(s) avec, {d.min_present_days} au moins")
        if e.absent_n < d.min_compared:
            short.append(f"{e.absent_n} barre(s) sans, {d.min_compared} au moins")
        if not short and e.score is None:
            short.append("erreur non estimable (moins de deux séances comparables)")
        if short:
            out.append(Hypothesis(e.literal, e.side, e.horizon, IMPOSSIBLE, tuple(short)))
            continue
        if e.score is None or e.present_mean is None or e.difference is None:  # given the checks above
            continue
        same = same_period.get(key)
        stable = math.ceil(d.stable_share * e.compared_days)
        unstable = math.floor((1.0 - d.stable_share) * e.compared_days)
        checks = [
            (e.present_mean > 0, f"net moyen {_money(e.present_mean)} après coûts"),
            (e.difference > 0, f"écart avec les barres sans {_money(e.difference)}"),
            (
                e.score >= d.promising_score,
                f"score {_number(e.score)} (seuil {d.promising_score:g})".replace(".", ","),
            ),
            (
                e.literal in periods or (same is not None and same > 0),
                "même période : sans objet (la période elle-même)"
                if e.literal in periods
                else f"écart dans la même période {_money(same)}",
            ),
            (
                e.compared_days >= 2 and e.better_days >= stable,
                f"meilleure sur {e.better_days} séance(s) sur {e.compared_days} (au moins {stable})",
            ),
        ]
        looks_negative = (
            e.present_mean < 0
            and e.difference < 0
            and e.score <= -d.promising_score
            and e.compared_days >= 2
            and e.better_days <= unstable
        )
        worse_within = e.literal in periods or (same is not None and same < 0)
        mirror = looks_negative and worse_within
        if all(ok for ok, _ in checks):
            reasons = tuple(t for _, t in checks)
            beyond = None if chance_best is None else e.score > chance_best
            if chance_best is not None:
                reasons += (
                    f"score {'au-dessus' if beyond else 'pas au-dessus'} du meilleur score du hasard "
                    f"({_number(chance_best)}, 95e centile du placebo)",
                )
            out.append(Hypothesis(e.literal, e.side, e.horizon, PROMISING, reasons, beyond, e.score))
        elif mirror:
            reasons = (
                f"net moyen {_money(e.present_mean)} après coûts",
                f"écart avec les barres sans {_money(e.difference)}",
                f"score {_number(e.score)}",
                "même période : sans objet (la période elle-même)"
                if e.literal in periods
                else f"écart dans la même période {_money(same)}",
                f"meilleure sur {e.better_days} séance(s) sur {e.compared_days} seulement",
            )
            out.append(Hypothesis(e.literal, e.side, e.horizon, NEGATIVE, reasons, score=e.score))
        else:
            missed = tuple(t for ok, t in checks if not ok)
            if looks_negative:  # every check of NEGATIVE but the same period
                missed += (
                    "négative en apparence, mais l'écart dans la même période n'est pas mesurable"
                    if same is None
                    else f"négative en apparence, mais pas pire dans la même période ({_money(same)}) : "
                    "l'heure de la journée explique l'écart",
                )
            out.append(Hypothesis(e.literal, e.side, e.horizon, NEUTRAL, missed, score=e.score))
    return tuple(out)


# ------------------------------------------------------------------------------------------- all of it
@dataclass(frozen=True, slots=True)
class Laboratory:
    description: Description
    """Coverage, alignment, effects (horizons of the search), combinations, dependencies, placebo."""
    outside: frozenset[int]
    """The options events (literals the validated search v1 does not read)."""
    studied: Observations
    """Restricted to the horizons of the event studies."""
    missing_event_horizons: tuple[str, ...]
    studies: tuple[EventStudy, ...]
    information: tuple[Information, ...]
    """Horizons of the search."""
    regimes: tuple[RegimeCell, ...]
    forward: tuple[Forward, ...]
    folds: tuple[Fold, ...]
    weights: tuple[Weight, ...]
    hypotheses: tuple[Hypothesis, ...]
    configurations: frozenset[int] = frozenset()
    """The literals of the research configurations A to F (part of ``outside``)."""
    together: tuple[Together, ...] = ()
    stop_ticks: int | None = None
    references: tuple[Reference, ...] = ()
    """Horizons of the event studies: every bar, no condition."""
    sign_families: tuple[SignFamily, ...] = ()
    """The confirmed sign changes of the net exposures (transitions.py), per source and exposure."""
    transition_obs: Observations | None = None
    """The groups of the sign changes, horizons of the event studies (never searched, never frozen)."""
    transitions: tuple[EventStudy, ...] = ()
    """The event studies of ``transition_obs``."""


def run(
    base: Observations,
    split: Split,
    settings: DiscoverySettings,
    marks: Sequence[ConfigurationMarks] = (),
    stop_ticks: int | None = None,
    context_channel: str | None = None,
) -> Laboratory:
    """Everything of the laboratory on ``base``; ``marks``: the research configurations as their engine read
    them; ``stop_ticks``: the risk stop of the position judged; ``context_channel``: the options context
    channel of the fusion table (its minute signs are compared with the sign changes)."""
    obs, options = with_options_events(base)
    obs, configured = with_configurations(obs, marks)
    outside = options | configured
    description = describe_sessions(obs, split, settings, outside)
    d = settings.descriptive
    present = [h for h in d.event_horizons if h in obs.horizons]
    studied = restricted(obs, present)
    described = description.described
    same: dict[tuple[int, int, int], float | None] = {}
    periods = strata(described, "periode")
    if periods.shape[1]:
        for h in range(len(described.horizons)):
            for s in range(len(SIDES)):
                values = same_period_difference(described, h, s, periods)
                for j in range(len(described.literals)):
                    same[(j, s, h)] = None if np.isnan(values[j]) else float(values[j])
    folds, weights = models(described) if described.horizons else ((), ())
    transition_obs, families = derive(studied, context_channel) if present else (None, ())
    return Laboratory(
        description=description,
        outside=outside,
        studied=studied,
        missing_event_horizons=tuple(h for h in d.event_horizons if h not in obs.horizons),
        studies=event_studies(studied, settings, stop_ticks) if present else (),
        information=information(described),
        regimes=regimes(described, d.regimes),
        forward=walk_forward(described, settings) if described.horizons else (),
        folds=folds,
        weights=weights,
        hypotheses=classify(
            description.effects,
            same,
            settings,
            description.placebo.best_high if description.placebo is not None else None,
            frozenset(j for j, lit in enumerate(described.literals) if lit.dimension == "periode"),
        ),
        configurations=configured,
        together=together(obs),
        stop_ticks=stop_ticks,
        references=references(studied) if present else (),
        sign_families=families,
        transition_obs=transition_obs if families else None,
        transitions=event_studies(transition_obs, settings, stop_ticks)
        if transition_obs is not None and families
        else (),
    )
