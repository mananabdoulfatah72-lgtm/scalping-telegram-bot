"""Phase 4 of the research directive: conditions alone, by two and by three, sorted by source (ES, order
flow, SPX, SPY), tested with the placebos of the event studies over the WHOLE family, and the leads sorted in
three levels (docs/formulas/interactions_v1.md).

* The conjunctions are chosen on their support only (bars where they hold and where they do not, sessions
  that carry them): never on their results, so the choice cannot fabricate a finding. When more are
  supported than the run can test, each family of sources A to H gets an equal share, two pairs for one
  triplet, the most frequent first; the rest are counted and listed as not yet tested.
* Each conjunction is a literal of the event studies (``event_stats.run``, unchanged), run by blocks of
  literals with the same draws; the corrections are then made over the whole family: Benjamini-Hochberg,
  Westfall-Young max-T (the largest standardised statistic of the family, draw by draw) and the count of
  hypotheses above their 95th centile.
* Levels, fixed before any data: level 2 (promising) needs a positive net on non-overlapping trades, 20 of
  them over 4 sessions, a stable sign, a profit factor of 1.3, a hold on the neighbouring horizon, the
  same-hour placebo and the family-wise correction; level 1 (exploratory) needs a positive net, 8 trades
  over 3 sessions and one of the two placebos before correction. A conjunction must also beat each of its
  parts alone. Level 3 (validated) only comes from the frozen protocol on the sessions after a freeze.

Read only: nothing is validated, frozen or written to the engines. No order is ever sent.
"""

from __future__ import annotations

import bisect
import math
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import Final

import numpy as np
from numpy.typing import NDArray

from fluxes.discovery import event_stats
from fluxes.discovery.dataset import Literal, Observations
from fluxes.discovery.event_stats import EventResult, EventSettings, Hypothesis, NullFamily
from fluxes.discovery.flow_dimensions import AMPLITUDE, SIGNED, DimensionRow, Variable
from fluxes.discovery.flow_stats import benjamini_hochberg
from fluxes.discovery.laboratory import (
    CONFIGURATIONS,
    SPX_EVENTS,
    SPY_EVENTS,
    _fit,
    _predict,
    horizon_seconds,
    spaced_rows,
)
from fluxes.intelligence.fusion import STREAM_SOURCES
from fluxes.validation.confluences import EventCondition, StateCondition, is_options_source

FORMULA_ID: Final = "interactions_v1"
LEVEL: Final = event_stats.LEVEL

ES: Final = "ES"
OF: Final = "OF"
SPX: Final = "SPX"
SPY: Final = "SPY"
CONF: Final = "CONF"
SOURCE_OF_FAMILY: Final = {
    "temps": ES,
    "structure": ES,
    "volatilite": ES,
    "autre": ES,
    "orderflow": OF,
    "options": SPX,
    "intermarche": SPX,
    SPX_EVENTS: SPX,
    SPY_EVENTS: SPY,
    CONFIGURATIONS: CONF,
}
"""The options states come from the context channel of the options engines (SPX by default)."""
FAMILY_SETS: Final[tuple[tuple[str, frozenset[str]], ...]] = (
    ("A", frozenset({ES})),
    ("B", frozenset({ES, OF})),
    ("C", frozenset({ES, SPX})),
    ("D", frozenset({ES, SPY})),
    ("E", frozenset({ES, SPX, SPY})),
    ("F", frozenset({ES, OF, SPX})),
    ("G", frozenset({ES, OF, SPY})),
    ("H", frozenset({ES, OF, SPX, SPY})),
)
FAMILY_TEXT: Final = {
    "A": "ES seul",
    "B": "ES + order flow",
    "C": "ES + SPX",
    "D": "ES + SPY",
    "E": "ES + SPX + SPY",
    "F": "ES + order flow + SPX",
    "G": "ES + order flow + SPY",
    "H": "ES + order flow + SPX + SPY",
    CONF: "configurations A à F",
}
CONJUNCTION: Final = "conjonction"
MEASURE_PREFIX: Final = "mesure_"
HIGH: Final = "HAUT"
LOW: Final = "BAS"

# levels, fixed before any data (interactions_v1, section 5)
L2_TRADES: Final = 20
L2_SESSIONS: Final = 4
L2_PROFIT_FACTOR: Final = 1.3
L2_SESSION_SHARE: Final = 2 / 3
L1_TRADES: Final = 8
L1_SESSIONS: Final = 3
L2_INCREMENT_Z: Final = 1.96
PAIRS_PER_TRIPLET: Final = 2
"""Inside a family, the choice takes two pairs for one triplet (support only), so triplets are tested too."""
FREEZE_MAX: Final = 5
"""At most this many candidates in a_geler.yaml (interactions_v1, section 12)."""
PROMISING: Final = "NIVEAU 2 - PROMETTEUSE (à valider)"
EXPLORATORY: Final = "NIVEAU 1 - PISTE EXPLORATOIRE"


def source(literal: Literal) -> str:
    return SOURCE_OF_FAMILY.get(literal.family, ES)


def family_set(sources: frozenset[str]) -> str:
    """The smallest family A to H holding these sources (CONF for a configuration A to F)."""
    if CONF in sources:
        return CONF
    for name, members in FAMILY_SETS:
        if sources <= members:
            return name
    return "H"


@dataclass(frozen=True, slots=True)
class InteractionSettings:
    min_bars: int = 20
    """Bars where a conjunction holds, and bars where it is known not to: at least this many."""
    min_sessions: int = 3
    """Sessions with at least one bar of the conjunction."""
    max_conjunctions: int = 8000
    """Pairs and triplets tested in one run (the supported ones beyond are counted, not tested)."""
    triplets: bool = True
    block: int = 400
    """Literals run together (memory only: the results do not depend on it)."""
    min_history: int = 120
    """Order-flow measures: earlier bars needed before a bar can be placed in its terciles."""
    same_hour_window: int = 900
    """Same hour on the other days: bars starting within this many seconds of the trade's clock time."""


@dataclass(frozen=True, slots=True)
class Conjunction:
    parts: tuple[int, ...]
    """Literals of the base observations (2 or 3)."""
    family: str
    bars: int
    sessions: int


@dataclass(frozen=True, slots=True)
class Support:
    """Supported conjunctions per family and size, and how many were tested."""

    family: str
    size: int
    supported: int
    tested: int


# ------------------------------------------------------------------------------------------- measures
def with_flow_measures(
    obs: Observations,
    rows: Sequence[DimensionRow],
    variables: Sequence[Variable],
    min_history: int,
) -> tuple[Observations, int, tuple[Variable, ...]]:
    """The order-flow measures of phase 2 as literals: for each tested variable, ``mesure_<name> = HAUT``
    (in the upper third of every EARLIER bar of the sessions, its own session included) and ``= BAS``
    (lower third). A bar without a measure, or with fewer than ``min_history`` earlier ones, is unknown:
    nothing is guessed. Returns the observations, the bars matched and the variables used."""
    by_start = {(r.day, r.start_ns): r for r in rows}
    matched = [by_start.get((row.facts.day, row.facts.bar_start_ns)) for row in obs.rows]
    found = sum(1 for r in matched if r is not None)
    used = tuple(v for v in variables if v.test in (SIGNED, AMPLITUDE))
    if not found or not used:
        return obs, found, ()
    n = len(obs.rows)
    literals: list[Literal] = []
    true_cols: list[NDArray[np.bool_]] = []
    known_cols: list[NDArray[np.bool_]] = []
    order = sorted(range(n), key=lambda i: (obs.rows[i].facts.day, obs.rows[i].facts.bar_start_ns))
    for variable in used:
        values = np.array(
            [r.values.get(variable.name, math.nan) if r is not None else math.nan for r in matched]
        )
        high = np.zeros(n, dtype=bool)
        low = np.zeros(n, dtype=bool)
        known = np.zeros(n, dtype=bool)
        history: list[float] = []
        for i in order:
            value = float(values[i])
            if not math.isfinite(value):
                continue
            if len(history) >= min_history:
                rank = bisect.bisect_left(history, value) / len(history)
                upper = bisect.bisect_right(history, value) / len(history)
                known[i] = True
                high[i] = rank >= 2 / 3
                low[i] = upper <= 1 / 3
            bisect.insort(history, value)
        if not known.any():
            continue
        dimension = MEASURE_PREFIX + variable.name
        for value_name, column in ((HIGH, high), (LOW, low)):
            literals.append(Literal(StateCondition(dimension, value_name), "orderflow", f"etat:{dimension}"))
            true_cols.append(column)
            known_cols.append(known)
    if not literals:
        return obs, found, ()
    out = replace(
        obs,
        literals=obs.literals + tuple(literals),
        true=np.column_stack([obs.true, *true_cols]),
        known=np.column_stack([obs.known, *known_cols]),
    )
    return out, found, used


# ------------------------------------------------------------------------------------------- support
def _session_counts(
    columns: NDArray[np.float64], obs: Observations, other: NDArray[np.float64]
) -> NDArray[np.int64]:
    """Sessions where both hold together at least once: per pair of columns of ``columns`` and ``other``."""
    carried = np.zeros((columns.shape[1], other.shape[1]), dtype=np.int64)
    for d in range(len(obs.days)):
        rows = obs.day_of_row == d
        carried += (columns[rows].T @ other[rows]) > 0.5
    return carried


def supported(obs: Observations, settings: InteractionSettings) -> list[Conjunction]:
    """Every pair (and triplet) of literals of different groups with enough support, and different from
    each of its parts (a conjunction that equals one of its parts adds nothing). Results are not read."""
    return candidates(obs, settings)[0]


def candidates(
    obs: Observations, settings: InteractionSettings, keep: int | None = None
) -> tuple[list[Conjunction], Counter[tuple[str, int]]]:
    """The supported conjunctions (as ``supported``) and their count per family and size. With ``keep``,
    only the ``keep`` most supported triplets of each family are kept (ties by their parts): ``select``
    never takes more from a family, so its choice is the same, without millions of triplets in memory."""
    true = obs.true.astype(np.float64)
    known = obs.known.astype(np.float64)
    count = true.T @ true
    both_known = known.T @ known
    sessions = _session_counts(true, obs, true)
    groups = [lit.group for lit in obs.literals]
    sources = [source(lit) for lit in obs.literals]
    singles = np.diag(count)
    out: list[Conjunction] = []
    totals: Counter[tuple[str, int]] = Counter()
    pairs: list[tuple[int, int]] = []
    k = len(obs.literals)
    for a in range(k):
        for b in range(a + 1, k):
            bars = count[a, b]
            if groups[a] == groups[b] or bars < settings.min_bars:
                continue
            if both_known[a, b] - bars < settings.min_bars or sessions[a, b] < settings.min_sessions:
                continue
            if bars >= singles[a] - 0.5 or bars >= singles[b] - 0.5:
                continue
            pairs.append((a, b))
            family = family_set(frozenset({sources[a], sources[b]}))
            out.append(Conjunction((a, b), family, int(bars), int(sessions[a, b])))
            totals[(family, 2)] += 1
    if not settings.triplets or not pairs:
        return out, totals
    names = sorted({name for name, _ in FAMILY_SETS} | {CONF})
    bit = {ES: 1, OF: 2, SPX: 4, SPY: 8, CONF: 16}
    code = np.array([bit[s] for s in sources], dtype=np.int64)
    family_of_code = np.array(
        [
            names.index(family_set(frozenset(s for s, v in bit.items() if c & v))) if c else 0
            for c in range(32)
        ],
        dtype=np.int64,
    )
    kept = np.zeros((0, 6), dtype=np.int64)  # a, b, c, bars, sessions, family
    found = np.zeros(len(names), dtype=np.int64)
    pair_ok = np.zeros((k, k), dtype=bool)
    for a, b in pairs:
        pair_ok[a, b] = pair_ok[b, a] = True
    group_id = np.unique(np.array(groups), return_inverse=True)[1]
    index = np.arange(k)
    for start in range(0, len(pairs), 512):
        chunk = pairs[start : start + 512]
        joint = np.column_stack([true[:, a] * true[:, b] for a, b in chunk])
        joint_known = np.column_stack([known[:, a] * known[:, b] for a, b in chunk])
        count3 = joint.T @ true
        known3 = joint_known.T @ known
        sessions3 = _session_counts(joint, obs, true)
        parts = []
        for row, (a, b) in enumerate(chunk):
            bars = count3[row]
            smallest = np.minimum(np.minimum(count[a], count[b]), count[a, b])
            mask = (
                (index > b)
                & (bars >= settings.min_bars)
                & (group_id != group_id[a])
                & (group_id != group_id[b])
                & pair_ok[a]
                & pair_ok[b]
                & (known3[row] - bars >= settings.min_bars)
                & (sessions3[row] >= settings.min_sessions)
                & (bars < smallest - 0.5)
            )
            c = np.flatnonzero(mask)
            if c.size:
                parts.append(
                    np.column_stack(
                        [
                            np.full(c.size, a),
                            np.full(c.size, b),
                            c,
                            np.rint(bars[c]).astype(np.int64),
                            sessions3[row, c],
                            family_of_code[code[a] | code[b] | code[c]],
                        ]
                    )
                )
        if not parts:
            continue
        fresh = np.vstack(parts)
        found += np.bincount(fresh[:, 5], minlength=len(names))
        kept = np.vstack([kept, fresh])
        if keep is not None:
            kept = _best(kept, keep)
    for name_index, n in enumerate(found.tolist()):
        if n:
            totals[(names[name_index], 3)] += n
    order = np.lexsort((kept[:, 2], kept[:, 1], kept[:, 0]))
    for a, b, c, bars3, carried, family_index in kept[order].tolist():
        out.append(Conjunction((a, b, c), names[family_index], bars3, carried))
    return out, totals


def _best(triplets: NDArray[np.int64], keep: int) -> NDArray[np.int64]:
    """The ``keep`` most supported triplets of each family (ties: smallest parts first)."""
    order = np.lexsort((triplets[:, 2], triplets[:, 1], triplets[:, 0], -triplets[:, 3], triplets[:, 5]))
    ranked = triplets[order]
    families = ranked[:, 5]
    first = np.searchsorted(families, families, side="left")
    rank = np.arange(len(ranked)) - first
    return ranked[rank < keep]


def _most_frequent(c: Conjunction) -> tuple[int, tuple[int, ...]]:
    return -c.bars, c.parts


def _interleaved(items: Sequence[Conjunction]) -> list[Conjunction]:
    """Pairs and triplets of one family, PAIRS_PER_TRIPLET pairs for one triplet, the most frequent first."""
    pairs = sorted((c for c in items if len(c.parts) == 2), key=_most_frequent)
    triplets = sorted((c for c in items if len(c.parts) == 3), key=_most_frequent)
    out: list[Conjunction] = []
    i = j = 0
    while i < len(pairs) or j < len(triplets):
        out += pairs[i : i + PAIRS_PER_TRIPLET]
        i += PAIRS_PER_TRIPLET
        if j < len(triplets):
            out.append(triplets[j])
            j += 1
    return out


def select(
    found: Sequence[Conjunction], cap: int, totals: Counter[tuple[str, int]] | None = None
) -> tuple[list[Conjunction], list[Support]]:
    """At most ``cap`` conjunctions: an equal share per family of sources, taken in turn; inside a family
    two pairs for one triplet, each the most frequent first (support only: the results are never read).
    ``totals``: the supported count per family and size when ``found`` was trimmed (``candidates`` with
    ``keep``)."""
    grouped: dict[str, list[Conjunction]] = {}
    for c in found:
        grouped.setdefault(c.family, []).append(c)
    buckets = {name: _interleaved(items) for name, items in grouped.items()}
    chosen: list[Conjunction] = []
    position = dict.fromkeys(buckets, 0)
    names = sorted(buckets)
    while len(chosen) < cap and any(position[n] < len(buckets[n]) for n in names):
        for name in names:
            if len(chosen) >= cap:
                break
            if position[name] < len(buckets[name]):
                chosen.append(buckets[name][position[name]])
                position[name] += 1
    tested = Counter((c.family, len(c.parts)) for c in chosen)
    total = totals if totals is not None else Counter((c.family, len(c.parts)) for c in found)
    table = [Support(f, s, total[(f, s)], tested[(f, s)]) for f, s in sorted(total)]
    chosen.sort(key=lambda c: (len(c.parts), c.parts))
    return chosen, table


def label(obs: Observations, parts: Sequence[int]) -> str:
    return " ET ".join(obs.literals[j].label for j in parts)


def derive(
    obs: Observations, chosen: Sequence[Conjunction]
) -> tuple[Observations, tuple[tuple[int, ...], ...]]:
    """The literals alone, then the conjunctions, as literals of one set of observations (and the parts of
    each literal: one index for a literal alone)."""
    literals = list(obs.literals)
    parts: list[tuple[int, ...]] = [(j,) for j in range(len(obs.literals))]
    true_cols = [obs.true]
    known_cols = [obs.known]
    for c in chosen:
        literals.append(
            Literal(StateCondition(CONJUNCTION, label(obs, c.parts)), c.family, f"conj:{len(parts)}")
        )
        parts.append(c.parts)
        true_cols.append(np.logical_and.reduce([obs.true[:, j] for j in c.parts])[:, None])
        known_cols.append(np.logical_and.reduce([obs.known[:, j] for j in c.parts])[:, None])
    out = replace(obs, literals=tuple(literals), true=np.hstack(true_cols), known=np.hstack(known_cols))
    return out, tuple(parts)


def literals_of(obs: Observations, index: Sequence[int]) -> Observations:
    return replace(
        obs,
        literals=tuple(obs.literals[j] for j in index),
        true=obs.true[:, list(index)],
        known=obs.known[:, list(index)],
    )


# ------------------------------------------------------------------------------------------- run
@dataclass(frozen=True, slots=True)
class EsTerms:
    """Converting a MES result into the same trade on ES (same ticks, ES costs): illustration only, ES at the
    risk stop of MES risks ten times the 250 $ of the policy."""

    tick_mes: float
    cost_mes: float
    tick_es: float
    cost_es: float

    def es(self, net_mes: float) -> float:
        return (net_mes + self.cost_mes) / self.tick_mes * self.tick_es - self.cost_es


@dataclass(frozen=True, slots=True)
class Trades:
    """The non-overlapping trades of one hypothesis (one position at a time: a signal during an open trade
    is skipped), in time order."""

    count: int
    sessions: int
    mean: float
    total: float
    total_es: float
    win_rate: float
    profit_factor: float
    max_drawdown: float
    mfe: float
    mae: float
    quartiles: tuple[float, float, float]
    by_session: tuple[tuple[date, int, float], ...]
    by_period: tuple[tuple[str, int, float], ...]
    positive_sessions: int
    rows: tuple[int, ...] = ()
    """Rows of the observations where the trades start."""
    without_best: float = math.nan
    """Net per trade without its best session (NaN with a single session)."""


@dataclass(frozen=True, slots=True)
class Lead:
    hypothesis: Hypothesis
    level: str
    trades: Trades
    best_part: float
    """Net mean of the best of its parts (conditions alone, and pairs inside a triplet), same side and
    horizon (NaN for a literal alone)."""
    increment: float
    """Net mean of its trades minus that of the trades of its best part WITHOUT it: what the added conditions
    bring (NaN for a literal alone)."""
    increment_z: float
    """``increment`` over its standard error (non-overlapping trades of both sides of the comparison)."""
    neighbour: float
    """Net mean at the neighbouring horizon(s), worst of them (NaN when none is eligible)."""
    missing: tuple[str, ...]
    """For a level 1: the conditions of level 2 it does not meet."""
    group: int = 0
    """Its group of leads taking exactly the same trades (same side, horizon and bars), numbered in the
    order of the leads."""
    variants: int = 1
    """Leads of its group."""
    same_hour: float = math.nan
    """Net per trade of the same side and horizon on the OTHER sessions, at the same clock time (within
    ``same_hour_window``), averaged over its trades: what the hour alone gave on the other days."""
    excess: float = math.nan
    """Its net per trade minus ``same_hour``."""
    ablation: float = math.nan
    """Weakest increment over the conjunctions with one of its conditions removed, the test of the frozen
    protocol (NaN for a literal alone)."""
    ablation_z: float = math.nan


@dataclass(frozen=True, slots=True)
class FamilySummary:
    family: str
    literals: int
    tested: int
    hour_low: int
    """Hypotheses at p <= 5 % at the same-hour placebo, before correction."""
    shift_low: int
    promising: int
    exploratory: int


@dataclass(frozen=True, slots=True)
class ModelRow:
    """Ridge on the literals alone of a family of sources, every session left out in turn (fixed penalty,
    nothing tuned): what it would have earned on the session it never saw."""

    family: str
    horizon: str
    features: int
    trades: int
    net: float
    by_session: tuple[float, ...]
    correlation: float


@dataclass(frozen=True, slots=True)
class InteractionResult:
    obs: Observations
    """Literals alone, then the conjunctions tested."""
    parts: tuple[tuple[int, ...], ...]
    base_literals: int
    support: tuple[Support, ...]
    hypotheses: tuple[Hypothesis, ...]
    shift: NullFamily | None
    swap: NullFamily | None
    leads: tuple[Lead, ...]
    families: tuple[FamilySummary, ...]
    models: tuple[ModelRow, ...]
    settings: EventSettings
    interaction_settings: InteractionSettings


def _combine(name: str, families: Sequence[NullFamily]) -> NullFamily | None:
    """One placebo over the whole family from its blocks (same draws in every block)."""
    if not families:
        return None
    draws = families[0].draws
    hits = np.sum([f.hits for f in families], axis=0)
    max_z: NDArray[np.float64] = np.vstack([f.max_z for f in families]).max(axis=0).astype(np.float64)
    observed = sum(f.observed_hits for f in families)
    extra = 0 if families[0].exact else 1
    global_p = (int((hits >= observed).sum()) + extra) / (draws + extra) if draws else math.nan
    return NullFamily(
        name=name,
        draws=draws,
        exact=families[0].exact,
        tested=sum(f.tested for f in families),
        observed_hits=observed,
        hits=hits.astype(np.int64),
        max_z=max_z,
        global_p=global_p,
        below_level=sum(f.below_level for f in families),
        fdr_retained=0,
        family_retained=0,
    )


def _family_p(family: NullFamily, z: float) -> float:
    if not math.isfinite(z) or not family.max_z.size:
        return math.nan
    extra = 0 if family.exact else 1
    at_least = int((family.max_z >= z - event_stats.TOLERANCE).sum())
    return (at_least + extra) / (family.max_z.size + extra)


def _corrected(
    hypotheses: list[Hypothesis], shift: NullFamily | None, swap: NullFamily | None
) -> tuple[list[Hypothesis], NullFamily | None, NullFamily | None]:
    """Benjamini-Hochberg and max-T over the whole family, then the verdicts (the rule of phase 3)."""
    q = benjamini_hochberg([h.p_value if math.isfinite(h.z) else math.nan for h in hypotheses])
    hour_q = benjamini_hochberg([h.hour_p if math.isfinite(h.hour_z) else math.nan for h in hypotheses])
    out = []
    for h, qv, hq in zip(hypotheses, q, hour_q, strict=True):
        if not h.tested or not math.isfinite(h.z) or shift is None:
            out.append(h)
            continue
        family_p = _family_p(shift, h.z)
        hour_family = _family_p(swap, h.hour_z) if swap is not None else math.nan
        verdict = (
            event_stats.BEYOND_FAMILY
            if family_p <= LEVEL
            else event_stats.BEYOND_FDR
            if qv <= LEVEL
            else event_stats.CHANCE
        )
        out.append(
            replace(h, q_value=qv, family_p=family_p, hour_q=hq, hour_family_p=hour_family, verdict=verdict)
        )
    if shift is not None:
        shift = replace(
            shift,
            fdr_retained=sum(1 for h in out if h.q_value <= LEVEL),
            family_retained=sum(1 for h in out if h.family_p <= LEVEL),
        )
    if swap is not None:
        swap = replace(
            swap,
            fdr_retained=sum(1 for h in out if h.hour_q <= LEVEL),
            family_retained=sum(1 for h in out if h.hour_family_p <= LEVEL),
        )
    return out, shift, swap


def trades(
    obs: Observations,
    literal: int,
    horizon: int,
    side: int,
    periods: Sequence[tuple[str, int]],
    es: EsTerms | None,
) -> Trades:
    starts = np.array([r.facts.bar_start_ns for r in obs.rows], dtype=np.int64)
    mask = obs.true[:, literal] & obs.eligible[:, horizon]
    rows = spaced_rows(starts, obs.day_of_row, mask, horizon_seconds(obs.horizons[horizon]))
    nets = obs.net[rows, horizon, side]
    keep = np.isfinite(nets)
    rows, nets = rows[keep], nets[keep]
    if not nets.size:
        nan = math.nan
        return Trades(0, 0, nan, 0.0, nan, nan, nan, nan, nan, nan, (nan, nan, nan), (), (), 0)
    gains = float(nets[nets > 0].sum())
    losses = float(-nets[nets < 0].sum())
    curve = np.cumsum(nets)
    drawdown = float(np.max(np.maximum.accumulate(np.r_[0.0, curve])[1:] - curve)) if curve.size else 0.0
    by_session = []
    for d, day in enumerate(obs.days):
        here = obs.day_of_row[rows] == d
        if here.any():
            by_session.append((day, int(here.sum()), float(nets[here].sum())))
    by_period = []
    for name, column in periods:
        here = obs.true[rows, column]
        if here.any():
            by_period.append((name, int(here.sum()), float(nets[here].mean())))
    q25, median, q75 = (float(v) for v in np.quantile(nets, (0.25, 0.5, 0.75)))
    without_best = math.nan
    if len(by_session) > 1:
        _, best_count, best_total = max(by_session, key=lambda item: item[2])
        without_best = (float(nets.sum()) - best_total) / (nets.size - best_count)
    return Trades(
        count=int(nets.size),
        sessions=len(by_session),
        mean=float(nets.mean()),
        total=float(nets.sum()),
        total_es=float(sum(es.es(float(v)) for v in nets)) if es is not None else math.nan,
        win_rate=float((nets > 0).mean()),
        profit_factor=gains / losses if losses > 0 else math.inf if gains > 0 else math.nan,
        max_drawdown=drawdown,
        mfe=float(np.nanmean(obs.favourable[rows, horizon, side])) if rows.size else math.nan,
        mae=float(np.nanmean(obs.adverse[rows, horizon, side])) if rows.size else math.nan,
        quartiles=(q25, median, q75),
        by_session=tuple(by_session),
        by_period=tuple(by_period),
        positive_sessions=sum(1 for _, _, total in by_session if total > 0),
        rows=tuple(int(r) for r in rows.tolist()),
        without_best=without_best,
    )


def _level(
    h: Hypothesis, t: Trades, increment: float, increment_z: float, neighbour: float, combined: bool
) -> tuple[str, tuple[str, ...]]:
    """The level of a tested hypothesis (rules of interactions_v1, section 5, fixed before any data)."""
    beats_parts = not combined or increment > 0
    if not (h.net_mean > 0 and t.mean > 0 and t.count >= L1_TRADES and t.sessions >= L1_SESSIONS):
        return "", ()
    if not (h.p_value <= LEVEL or h.hour_p <= LEVEL) or not beats_parts:
        return "", ()
    missing = []
    if t.count < L2_TRADES:
        missing.append(f"moins de {L2_TRADES} trades sans chevauchement")
    if t.sessions < L2_SESSIONS:
        missing.append(f"moins de {L2_SESSIONS} séances")
    if t.positive_sessions < math.ceil(L2_SESSION_SHARE * t.sessions) or h.sign_stable is not True:
        missing.append("instable d'une séance à l'autre")
    if not t.profit_factor >= L2_PROFIT_FACTOR:
        missing.append(f"facteur de profit sous {L2_PROFIT_FACTOR}".replace(".", ","))
    if not neighbour > 0:
        missing.append("ne tient pas à l'horizon voisin")
    if not h.hour_p <= LEVEL:
        missing.append("l'heure seule peut l'expliquer")
    if not h.family_p <= LEVEL:
        missing.append("ne passe pas la correction sur toute la famille")
    if combined and not increment_z >= L2_INCREMENT_Z:
        missing.append("n'apporte pas assez à sa meilleure partie")
    return (EXPLORATORY, tuple(missing)) if missing else (PROMISING, ())


def _periods(obs: Observations) -> list[tuple[str, int]]:
    return [
        (lit.condition.label.split(" = ")[-1], j)
        for j, lit in enumerate(obs.literals)
        if lit.dimension == "periode"
    ]


def _sub_parts(parts: tuple[int, ...]) -> list[tuple[int, ...]]:
    """The conditions alone and, for a triplet, its pairs."""
    out: list[tuple[int, ...]] = [(p,) for p in parts]
    if len(parts) == 3:
        a, b, c = parts
        out += [(a, b), (a, c), (b, c)]
    return out


def _increment(obs: Observations, literal: int, part: int, horizon: int, side: int) -> tuple[float, float]:
    """Trades of the conjunction against the trades of its part where the conjunction does not hold."""
    return _increment_mask(obs, literal, obs.true[:, part], horizon, side)


def _increment_mask(
    obs: Observations, literal: int, part: NDArray[np.bool_], horizon: int, side: int
) -> tuple[float, float]:
    """``_increment`` against any set of bars (``part``): increment and its Welch z."""
    starts = np.array([r.facts.bar_start_ns for r in obs.rows], dtype=np.int64)
    seconds = horizon_seconds(obs.horizons[horizon])
    eligible = obs.eligible[:, horizon]
    inside = spaced_rows(starts, obs.day_of_row, obs.true[:, literal] & eligible, seconds)
    outside = spaced_rows(starts, obs.day_of_row, part & ~obs.true[:, literal] & eligible, seconds)
    a = obs.net[inside, horizon, side]
    b = obs.net[outside, horizon, side]
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if a.size < 2 or b.size < 2:
        return math.nan, math.nan
    increment = float(a.mean() - b.mean())
    error = math.sqrt(float(a.var(ddof=1)) / a.size + float(b.var(ddof=1)) / b.size)
    return increment, increment / error if error > 0 else math.nan


def _ablation(
    obs: Observations, literal: int, own: tuple[int, ...], horizon: int, side: int
) -> tuple[float, float]:
    """The weakest increment of a conjunction over each conjunction left when one of its conditions is
    removed (for a pair: each condition alone), as the frozen protocol tests it; NaN when one cannot be
    measured or for a literal alone."""
    if len(own) < 2:
        return math.nan, math.nan
    worst = (math.inf, math.nan)
    for drop in range(len(own)):
        rest = [obs.true[:, p] for k, p in enumerate(own) if k != drop]
        increment, z = _increment_mask(obs, literal, np.logical_and.reduce(rest), horizon, side)
        if not math.isfinite(increment):
            return math.nan, math.nan
        if increment < worst[0]:
            worst = (increment, z)
    return worst


def _same_hour(
    obs: Observations, rows: Sequence[int], horizon: int, side: int, slots: NDArray[np.int64], window: int
) -> float:
    """Net per trade of the same side and horizon on the other sessions, at the clock time of each trade
    (within ``window`` seconds), averaged over the trades that have such bars."""
    nets = obs.net[:, horizon, side]
    usable = obs.eligible[:, horizon] & np.isfinite(nets)
    means = []
    for r in rows:
        near = usable & (obs.day_of_row != obs.day_of_row[r]) & (np.abs(slots - slots[r]) <= window)
        if near.any():
            means.append(float(nets[near].mean()))
    return float(np.mean(means)) if means else math.nan


def classify(
    obs: Observations,
    parts: Sequence[tuple[int, ...]],
    hypotheses: Sequence[Hypothesis],
    es: EsTerms | None,
    slots: NDArray[np.int64] | None = None,
    window: int = 900,
) -> list[Lead]:
    """Levels 1 and 2 (the rest is counted, not listed), with their group of identical trades, the same
    hour on the other days (when ``slots`` gives the clock time of each bar) and the ablation test."""
    by_key = {(h.literal, h.horizon, h.side): h for h in hypotheses}
    index = {p: j for j, p in enumerate(parts)}
    periods = _periods(obs)
    leads = []
    for h in hypotheses:
        if not h.tested or not h.net_mean > 0 or not (h.p_value <= LEVEL or h.hour_p <= LEVEL):
            continue
        t = trades(obs, h.literal, h.horizon, h.side, periods, es)
        best, increment, increment_z = math.nan, math.nan, math.nan
        own = parts[h.literal]
        if len(own) > 1:
            subs = [index[sub] for sub in _sub_parts(own) if sub in index]
            alone = [(by_key.get((sub, h.horizon, h.side)), sub) for sub in subs]
            scored = [(a.net_mean, sub) for a, sub in alone if a is not None and math.isfinite(a.net_mean)]
            if scored:
                best, sub = max(scored)
                increment, increment_z = _increment(obs, h.literal, sub, h.horizon, h.side)
        near = [by_key.get((h.literal, n, h.side)) for n in (h.horizon - 1, h.horizon + 1)]
        near_means = [x.net_mean for x in near if x is not None and x.bars > 0 and math.isfinite(x.net_mean)]
        neighbour = min(near_means) if near_means else math.nan
        level, missing = _level(h, t, increment, increment_z, neighbour, len(own) > 1)
        if level:
            same = math.nan if slots is None else _same_hour(obs, t.rows, h.horizon, h.side, slots, window)
            ablation, ablation_z = _ablation(obs, h.literal, own, h.horizon, h.side)
            leads.append(
                Lead(
                    h,
                    level,
                    t,
                    best,
                    increment,
                    increment_z,
                    neighbour,
                    missing,
                    same_hour=same,
                    excess=t.mean - same if math.isfinite(same) else math.nan,
                    ablation=ablation,
                    ablation_z=ablation_z,
                )
            )
    leads.sort(
        key=lambda lead: (
            lead.level != PROMISING,
            -lead.hypothesis.net_low if math.isfinite(lead.hypothesis.net_low) else math.inf,
        )
    )
    keys = [(x.hypothesis.horizon, x.hypothesis.side, x.trades.rows) for x in leads]
    sizes = Counter(keys)
    numbers: dict[tuple[int, int, tuple[int, ...]], int] = {}
    return [
        replace(x, group=numbers.setdefault(key, len(numbers) + 1), variants=sizes[key])
        for x, key in zip(leads, keys, strict=True)
    ]


def models(obs: Observations, horizons: Sequence[int]) -> list[ModelRow]:
    """Ridge on the literals ALONE of each family A to H (session left out in turn, penalty fixed): take the
    side the model expects positive, on the session it never saw; the gain of a family is read against A."""
    out = []
    for name, members in FAMILY_SETS:
        columns = [
            j for j, lit in enumerate(obs.literals) if source(lit) in members and lit.dimension != CONJUNCTION
        ]
        x = obs.true[:, columns].astype(np.float64)
        for h in horizons:
            eligible = obs.eligible[:, h]
            per_session = []
            taken = 0
            predicted: list[float] = []
            realised: list[float] = []
            for d in range(len(obs.days)):
                train = eligible & (obs.day_of_row != d)
                test = eligible & (obs.day_of_row == d)
                if not test.any() or train.sum() < 2:
                    per_session.append(math.nan)
                    continue
                buy = _predict(_fit(x[train], obs.net[train, h, 0]), x[test])
                sell = _predict(_fit(x[train], obs.net[train, h, 1]), x[test])
                take_buy = (buy > 0) & (buy >= sell)
                take_sell = (sell > 0) & (sell > buy)
                nets = np.concatenate([obs.net[test, h, 0][take_buy], obs.net[test, h, 1][take_sell]])
                taken += int(nets.size)
                per_session.append(float(nets.sum()))
                predicted += buy.tolist()
                realised += obs.net[test, h, 0].tolist()
            correlation = (
                float(np.corrcoef(predicted, realised)[0, 1])
                if len(predicted) > 2 and np.std(predicted) > 1e-12 and np.std(realised) > 1e-12
                else math.nan
            )
            out.append(
                ModelRow(
                    name,
                    obs.horizons[h],
                    len(columns),
                    taken,
                    float(np.nansum(per_session)),
                    tuple(per_session),
                    correlation,
                )
            )
    return out


def freeze_shortlist(result: InteractionResult) -> list[Lead]:
    """Candidates for a_geler.yaml, rule fixed before any run with it (interactions_v1, section 12): a lead
    of level 1 or 2 whose conditions a confluence can name, at the same-hour placebo p <= 5 %, each of its
    conditions bringing something (ablation > 0), positive without its best session and above the other
    sessions at the same hour; one per group of identical trades, in the order of the leads. The caller
    still checks each against the vocabulary of the freeze and keeps the first FREEZE_MAX."""
    out: list[Lead] = []
    taken: set[int] = set()
    for lead in result.leads:
        h, t = lead.hypothesis, lead.trades
        if lead.group in taken or not h.hour_p <= LEVEL:
            continue
        own = result.parts[h.literal]
        if not all(_nameable(result.obs.literals[p]) for p in own):
            continue
        if len(own) > 1 and not lead.ablation > 0:
            continue
        if not (t.without_best > 0 and lead.excess > 0):
            continue
        taken.add(lead.group)
        out.append(lead)
    return out


def _nameable(literal: Literal) -> bool:
    """A condition a confluence can name: a state (never a research measure of phase 2), an event of the ES
    stream or of the options engines (never a configuration A to F, judged by its own command)."""
    condition = literal.condition
    if isinstance(condition, StateCondition):
        return not condition.dimension.startswith(MEASURE_PREFIX) and condition.dimension != CONJUNCTION
    return isinstance(condition, EventCondition) and (
        condition.source in STREAM_SOURCES or is_options_source(condition.source)
    )


def _told(progress: Callable[[str, int, int], None], block: str) -> Callable[[str, int, int], None]:
    def told(name: str, done: int, total: int) -> None:
        progress(f"{block}, {name}", done, total)

    return told


def run(
    obs: Observations,
    settings: EventSettings,
    interaction: InteractionSettings,
    stop_ticks: int | None = None,
    es: EsTerms | None = None,
    progress: Callable[[str, int, int], None] | None = None,
) -> InteractionResult:
    """Everything of phase 4 on the observations of the event studies (and the order-flow measures)."""
    found, totals = candidates(obs, interaction, keep=interaction.max_conjunctions)
    chosen, support = select(found, interaction.max_conjunctions, totals)
    derived, parts = derive(obs, chosen)
    k = len(derived.literals)
    hypotheses: list[Hypothesis] = []
    shifts: list[NullFamily] = []
    swaps: list[NullFamily] = []
    blocks = list(range(0, k, interaction.block))
    for b, start in enumerate(blocks):
        index = list(range(start, min(k, start + interaction.block)))
        told = None if progress is None else _told(progress, f"bloc {b + 1}/{len(blocks)}")
        result: EventResult = event_stats.run(literals_of(derived, index), settings, stop_ticks, told)
        for h in result.hypotheses:
            hypotheses.append(replace(h, number=len(hypotheses) + 1, literal=index[h.literal]))
        if result.shift is not None:
            shifts.append(result.shift)
        if result.swap is not None:
            swaps.append(result.swap)
    shift = _combine(event_stats.SHIFT, shifts)
    swap = _combine(event_stats.SWAP, swaps)
    hypotheses, shift, swap = _corrected(hypotheses, shift, swap)
    slots = event_stats.time_slots(derived, settings.timezone)
    leads = classify(derived, parts, hypotheses, es, slots, interaction.same_hour_window)
    families = []
    for name in [n for n, _ in FAMILY_SETS] + [CONF]:
        members = [
            j
            for j, lit in enumerate(derived.literals)
            if (lit.family if lit.dimension == CONJUNCTION else family_set(frozenset({source(lit)}))) == name
        ]
        chosen_set = set(members)
        tested = [h for h in hypotheses if h.literal in chosen_set and h.tested]
        families.append(
            FamilySummary(
                name,
                len(members),
                len(tested),
                sum(1 for h in tested if h.hour_p <= LEVEL),
                sum(1 for h in tested if h.p_value <= LEVEL),
                sum(1 for lead in leads if lead.level == PROMISING and lead.hypothesis.literal in chosen_set),
                sum(
                    1 for lead in leads if lead.level == EXPLORATORY and lead.hypothesis.literal in chosen_set
                ),
            )
        )
    return InteractionResult(
        obs=derived,
        parts=parts,
        base_literals=len(obs.literals),
        support=tuple(support),
        hypotheses=tuple(hypotheses),
        shift=shift,
        swap=swap,
        leads=tuple(leads),
        families=tuple(families),
        models=tuple(models(obs, range(len(obs.horizons)))),
        settings=settings,
        interaction_settings=interaction,
    )
