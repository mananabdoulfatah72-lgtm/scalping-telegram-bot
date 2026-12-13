"""Event studies of phase 3 of the research directive, with strengthened statistics
(docs/formulas/etudes_evenements_v1.md).

Hypotheses: every literal of the laboratory (a state of an engine, an event of the ES stream, an options event
of SPX or SPY, a research configuration A to F), each side (ACHAT, VENTE) and each horizon of the event
studies, on the laboratory's observations: the bars of the fusion tables (no replay), the result of one
contract of the position judged (MES) after its commission, its slippage and the risk stop.

The statistic of an hypothesis is its ÉCART: the mean net result of its bars (literal TRUE, result complete)
minus that of the bars where it is known absent (FALSE). It is the control group of the laboratory, the same
number as its ``Effect.difference``. Its distribution under chance comes from two placebos. Each draw
rearranges the results ONCE for EVERY hypothesis: their dependence is kept, and the corrections over the
family use the same draws.

* Shift within the session (the laboratory's placebo, with thousands of draws instead of twenty): the results
  of each session move circularly by a draw between a quarter and three quarters of its bars. The conditions,
  the clustering of the events and the autocorrelation of the results stay; only their alignment is broken.
* Sessions swapped at the same time of day: each session takes the results of another session at the same
  minute. Every permutation of the sessions is drawn up to eight sessions (an exact test, the sessions taken
  as exchangeable), random permutations beyond. What the time of day explains on its own survives this
  placebo: an écart that does not beat it may come from the hour, not from the literal.

One-sided p-values (each side is its own hypothesis). Benjamini-Hochberg q-values over the family. Family-wise
p-values of the max-T of Westfall and Young: each statistic standardised by the mean and spread of its own
placebo (estimated on the first draws), the maximum over the family in every draw. Calibration: how many
hypotheses chance alone brings above the 95th centile of their placebo, draw after draw, against how many the
data bring.

Also, per hypothesis: the session block bootstrap of the net mean and of the écart, the écart with each
session left out, the sessions where it beats its control, the écart within the same period of the day, the
counts without overlap, the excursions and the power.

Pure: no clock, no file. Numpy only. Every random draw comes from a generator seeded with the seed and the
number of its use: the report is reproducible to the last digit.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass, replace
from typing import Final

import numpy as np
from numpy.typing import NDArray

from fluxes.core.time import ns_to_zone
from fluxes.discovery.dataset import SIDES, Literal, Observations
from fluxes.discovery.flow_stats import Z_POWER, benjamini_hochberg
from fluxes.discovery.laboratory import (
    CONFIGURATIONS,
    SPX_EVENTS,
    SPY_EVENTS,
    horizon_seconds,
    same_period_difference,
    spaced_rows,
    strata,
)

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]
BoolArray = NDArray[np.bool_]
Progress = Callable[[str, int, int], None]
"""A placebo's name, the draws done and the draws to do: told as the draws go (display only)."""

FORMULA_ID: Final = "etudes_evenements_v1"
LEVEL: Final = 0.05
MIN_SESSIONS: Final = 2
"""Below two sessions carrying an hypothesis: no interval and no test (one session is one day, not a rule)."""
RESERVOIR: Final = 1000
"""First draws of a placebo kept to standardise each statistic and to set its 95th centile."""
TOLERANCE: Final = 1e-9
"""A draw equal to the observed statistic up to rounding counts as at least as large."""

SHIFT: Final = "décalage dans la séance"
SWAP: Final = "séances permutées à la même heure"

BEYOND_FAMILY: Final = "AU-DELÀ DU HASARD (contrôle d'ensemble)"
BEYOND_FDR: Final = "AU-DELÀ DU HASARD (FDR 5 %)"
CHANCE: Final = "NON DISTINGUÉE DU HASARD"
IMPOSSIBLE: Final = "INÉVALUABLE"
VERDICTS: Final = (BEYOND_FAMILY, BEYOND_FDR, CHANCE, IMPOSSIBLE)

NO_BAR: Final = "aucune barre avec un résultat complet"
NO_CONTROL: Final = "aucune barre où elle est connue absente (pas de témoin)"
ONE_SESSION: Final = "portée par une seule séance"
FLAT: Final = "placebo sans dispersion"


@dataclass(frozen=True, slots=True)
class EventSettings:
    draws: int
    """Draws of the shift placebo (and of the permutations of the sessions when they are too many to list)."""
    seed: int
    bootstrap: int = 1999
    """Draws of the session block bootstrap."""
    max_permutations: int = 40_320
    """Every permutation of the sessions up to this number (eight sessions), random ones beyond."""
    timezone: str = "America/New_York"
    """Zone of the time of day of the swap placebo."""
    batch: int = 32
    """Draws computed together (memory only: the results do not depend on it)."""


def kind(literal: Literal) -> str:
    """What a literal is, in the words of the reports."""
    if literal.dimension is not None:
        return f"état ({literal.family})"
    if literal.family == SPX_EVENTS:
        return "options SPX"
    if literal.family == SPY_EVENTS:
        return "options SPY"
    if literal.family == CONFIGURATIONS:
        return "configuration A à F"
    return f"événement ES ({literal.family})"


@dataclass(frozen=True, slots=True)
class Hypothesis:
    """One literal, one side, one horizon."""

    number: int
    literal: int
    side: int
    horizon: int
    bars: int
    """Bars with the literal and a complete result (raw count)."""
    independent: int
    """Of them, without overlap: one at a time per session over the horizon (the first of a session for its
    end)."""
    sessions: int
    """Sessions with at least one of its bars."""
    absent: int
    """Bars where it is known absent, result complete: the control group."""
    net_mean: float
    """Net result of one contract of the position judged, costs and risk stop included, in dollars."""
    net_median: float
    net_q25: float
    net_q75: float
    win_rate: float
    spaced_mean: float
    """Mean net result of the signals without overlap only."""
    spaced_win_rate: float
    gross_ticks: float
    """Mean move in ticks in the side's direction, before costs."""
    favourable: float
    """Median best excursion within the horizon, in ticks (MFE)."""
    adverse: float
    """Median worst excursion within the horizon, in ticks (MAE)."""
    stopped: int | None
    """Bars whose worst excursion reaches the risk stop (None: no stop)."""
    absent_mean: float
    difference: float
    """The écart: ``net_mean - absent_mean``."""
    same_period: float
    """The écart within each period of the day, weighted by the hypothesis' bars (NaN without periods)."""
    net_low: float
    net_high: float
    """95 % session block bootstrap of the net mean (NaN below two sessions)."""
    difference_low: float
    difference_high: float
    better_sessions: int
    """Sessions where its bars did better than the bars without it (of ``compared_sessions``)."""
    compared_sessions: int
    loso_low: float
    """Smallest écart with one session left out."""
    loso_high: float
    sign_stable: bool | None
    """The écart keeps its sign whichever session is left out (None: not judged)."""
    sd: float
    """Spread of the net results of its bars."""
    min_detectable: float
    """Smallest écart detectable at 5 % (two-sided) with 80 % power, from its signals without overlap."""
    sessions_needed: int | None
    """Sessions needed to detect the observed écart if it were real (it is probably inflated by selection)."""
    reason: str
    """Why it is not tested ("" when it is)."""
    p_value: float = math.nan
    q_value: float = math.nan
    family_p: float = math.nan
    z: float = math.nan
    """Observed statistic standardised by its own placebo (shift)."""
    hour_p: float = math.nan
    hour_q: float = math.nan
    hour_family_p: float = math.nan
    hour_z: float = math.nan
    """Observed statistic standardised by the same-hour placebo (NaN outside its family)."""
    verdict: str = IMPOSSIBLE

    @property
    def tested(self) -> bool:
        return not self.reason


@dataclass(frozen=True, slots=True)
class NullFamily:
    """One placebo over the whole family."""

    name: str
    draws: int
    exact: bool
    """Every permutation listed (the observed arrangement among them)."""
    tested: int
    """Hypotheses of the family with a spread under this placebo (the max-T and the counts use them)."""
    observed_hits: int
    """Hypotheses above the 95th centile of their own placebo (the rule of each draw)."""
    hits: IntArray
    """Per draw: the hypotheses above the 95th centile of their own placebo."""
    max_z: FloatArray
    """Per draw: the largest standardised statistic of the family."""
    global_p: float
    """Share of the draws with at least as many hypotheses above their 95th centile as the data."""
    below_level: int
    """Hypotheses of the family at p <= 5 %, before correction."""
    fdr_retained: int
    family_retained: int

    @property
    def resolution(self) -> float:
        """The smallest p-value these draws can give."""
        return 1.0 / self.draws if self.exact else 1.0 / (self.draws + 1)

    @property
    def draws_for_isolated_fdr(self) -> int:
        """Draws from which Benjamini-Hochberg could retain ONE hypothesis of the family alone."""
        return max(0, math.ceil(self.tested / LEVEL) - 1)

    @property
    def sessions_for_isolated_fdr(self) -> int:
        """Sessions whose permutations would be enough for that (the swap placebo, every permutation drawn):
        the smallest number whose factorial reaches ``tested / LEVEL``."""
        sessions = 1
        while math.factorial(sessions) < math.ceil(self.tested / LEVEL):
            sessions += 1
        return sessions

    def high_z(self) -> float:
        """95th centile of the largest standardised statistic: the bar of the control over the family."""
        finite = self.max_z[np.isfinite(self.max_z)]
        return float(np.quantile(finite, 1 - LEVEL)) if finite.size else math.nan


@dataclass(frozen=True, slots=True)
class EventResult:
    obs: Observations
    settings: EventSettings
    hypotheses: tuple[Hypothesis, ...]
    shift: NullFamily | None
    swap: NullFamily | None
    swap_note: str
    """Why the swap placebo could not run ("" when it ran)."""

    def literal(self, h: Hypothesis) -> Literal:
        return self.obs.literals[h.literal]

    @property
    def tested(self) -> tuple[Hypothesis, ...]:
        return tuple(h for h in self.hypotheses if h.tested)


# ------------------------------------------------------------------------------------------- statistic
@dataclass(frozen=True, slots=True)
class _Tensors:
    true: FloatArray
    """rows x literals."""
    known: FloatArray
    outcome: FloatArray
    """(rows + 1) x (horizons x sides + horizons): net x eligible, then eligible; the last row is empty (the
    result of a bar that has no counterpart in a draw)."""
    horizons: int


def _tensors(obs: Observations) -> _Tensors:
    n, horizons = obs.eligible.shape
    paired = horizons * len(SIDES)
    eligible = obs.eligible.astype(np.float64)
    outcome = np.zeros((n + 1, paired + horizons))
    outcome[:n, :paired] = (obs.net * eligible[:, :, None]).reshape(n, paired)
    outcome[:n, paired:] = eligible
    return _Tensors(obs.true.astype(np.float64), obs.known.astype(np.float64), outcome, horizons)


def differences(tensors: _Tensors, orders: IntArray) -> FloatArray:
    """Draws x hypotheses: the écart of every hypothesis when bar ``i`` takes the result of bar
    ``orders[draw, i]`` (the number of bars: no result). Hypotheses ordered by literal, horizon, side."""
    draws, n = orders.shape
    width = tensors.outcome.shape[1]
    paired = tensors.horizons * len(SIDES)
    stacked = tensors.outcome[orders].transpose(1, 0, 2).reshape(n, draws * width)
    present = (tensors.true.T @ stacked).reshape(-1, draws, width)
    known = (tensors.known.T @ stacked).reshape(-1, draws, width)
    shape = (present.shape[0], draws, tensors.horizons, len(SIDES))
    sum_present = present[:, :, :paired].reshape(shape)
    sum_known = known[:, :, :paired].reshape(shape)
    count_present = present[:, :, paired:][..., None]
    count_absent = known[:, :, paired:][..., None] - count_present
    with np.errstate(divide="ignore", invalid="ignore"):
        gap = sum_present / count_present - (sum_known - sum_present) / count_absent
    out = np.where((count_present > 0.5) & (count_absent > 0.5), gap, np.nan)
    return np.ascontiguousarray(out.transpose(1, 0, 2, 3).reshape(draws, -1))


# ------------------------------------------------------------------------------------------- draws
def sessions_of(obs: Observations) -> tuple[IntArray, IntArray]:
    """First row and number of rows of each session (the rows are grouped by session, in time order)."""
    day = obs.day_of_row
    if not day.size:
        return np.zeros(0, dtype=np.int64), np.zeros(0, dtype=np.int64)
    starts = np.flatnonzero(np.r_[True, day[1:] != day[:-1]]).astype(np.int64)
    sizes = np.diff(np.r_[starts, day.size]).astype(np.int64)
    return starts, sizes


def shift_steps(sizes: IntArray, rng: np.random.Generator, draws: int) -> IntArray:
    """Draws x sessions: the circular shift of each session, between a quarter and three quarters of its
    bars (0 for a session of fewer than four bars: it stays in place)."""
    steps = rng.integers(sizes // 4, 3 * sizes // 4 + 1, size=(draws, sizes.size)).astype(np.int64)
    out: IntArray = np.where(sizes[None, :] >= 4, steps, 0)
    return out


def shift_orders(starts: IntArray, sizes: IntArray, steps: IntArray) -> IntArray:
    """One arrangement per line of ``steps``: bar ``i`` of a session takes the result of the bar ``step``
    later in the same session, circularly."""
    orders = np.empty((steps.shape[0], int(sizes.sum())), dtype=np.int64)
    for d, (start, size) in enumerate(zip(starts.tolist(), sizes.tolist(), strict=True)):
        base = np.arange(size, dtype=np.int64)
        orders[:, start : start + size] = start + (base[None, :] + steps[:, d : d + 1]) % size
    return orders


def _shift_batches(obs: Observations, settings: EventSettings) -> Iterator[IntArray]:
    starts, sizes = sessions_of(obs)
    steps = shift_steps(sizes, np.random.default_rng([settings.seed, 1]), settings.draws)
    for start in range(0, settings.draws, settings.batch):
        yield shift_orders(starts, sizes, steps[start : start + settings.batch])


def time_slots(obs: Observations, timezone: str) -> IntArray:
    """Second of the day of the start of every bar, in ``timezone``."""
    out = np.empty(len(obs.rows), dtype=np.int64)
    for i, row in enumerate(obs.rows):
        local = ns_to_zone(row.facts.bar_start_ns, timezone)
        out[i] = local.hour * 3600 + local.minute * 60 + local.second
    return out


def swap_table(obs: Observations, slots: IntArray) -> tuple[IntArray, IntArray]:
    """Sessions x times of the day: the row of each session at each time (the number of rows where it has
    none), and the column of every row."""
    keys, column = np.unique(slots, return_inverse=True)
    table = np.full((len(obs.days), keys.size), len(obs.rows), dtype=np.int64)
    table[obs.day_of_row, column] = np.arange(len(obs.rows), dtype=np.int64)
    return table, column.astype(np.int64)


def permutations(sessions: int, settings: EventSettings) -> tuple[IntArray, bool]:
    """Every permutation of the sessions (True) when they are at most ``max_permutations``, else
    ``draws`` random ones (False)."""
    if math.factorial(sessions) <= settings.max_permutations:
        listed = np.array(list(itertools.permutations(range(sessions))), dtype=np.int64)
        return listed.reshape(-1, sessions), True
    rng = np.random.default_rng([settings.seed, 2])
    return np.array([rng.permutation(sessions) for _ in range(settings.draws)], dtype=np.int64), False


def _swap_batches(
    obs: Observations, table: IntArray, column: IntArray, perms: IntArray, batch: int
) -> Iterator[IntArray]:
    for start in range(0, perms.shape[0], batch):
        chunk = perms[start : start + batch]
        yield table[chunk[:, obs.day_of_row], column[None, :]]


# ------------------------------------------------------------------------------------------- placebo
@dataclass(frozen=True, slots=True)
class _Null:
    family: NullFamily
    p: FloatArray
    family_p: FloatArray
    z: FloatArray
    usable: BoolArray
    q: list[float]
    """Benjamini-Hochberg over the family of this placebo (nan outside it)."""


def _upper(reservoir: FloatArray, counts: IntArray) -> FloatArray:
    """Per column: the value that more than 5 % of the column's finite draws never exceed: a draw strictly
    above it is above the 95th centile of its placebo."""
    if not reservoir.shape[0]:
        return np.full(reservoir.shape[1], np.nan)
    ordered = np.sort(np.where(np.isfinite(reservoir), reservoir, -np.inf), axis=0)
    position = reservoir.shape[0] - 1 - np.floor(LEVEL * counts).astype(np.int64)
    values = ordered[np.clip(position, 0, reservoir.shape[0] - 1), np.arange(reservoir.shape[1])]
    out: FloatArray = np.where(counts > 0, values, np.nan)
    return out


def _null(
    name: str,
    tensors: _Tensors,
    batches: Iterable[IntArray],
    exact: bool,
    observed: FloatArray,
    candidate: BoolArray,
    total: int = 0,
    progress: Progress | None = None,
) -> _Null:
    """One placebo over the family: p-values, max-T and calibration, the draws read once. ``progress``
    hears the draws done out of ``total`` (display only)."""
    k = observed.size
    iterator = iter(batches)
    head: list[FloatArray] = []
    seen = 0
    for orders in iterator:
        block = differences(tensors, orders)
        head.append(block)
        seen += block.shape[0]
        if seen >= RESERVOIR:
            break
    reservoir = (np.vstack(head) if head else np.zeros((0, k)))[:RESERVOIR]
    finite = np.isfinite(reservoir)
    counts = finite.sum(axis=0).astype(np.int64)
    filled = np.where(finite, reservoir, 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        mean = filled.sum(axis=0) / counts
        # two passes: E[x^2] - E[x]^2 leaves a rounding residue (~1e-7 $) that a placebo without any
        # dispersion would pass off as spread
        filled -= mean
        filled[~finite] = 0.0
        spread = np.sqrt(np.einsum("ij,ij->j", filled, filled) / counts)
    threshold = _upper(reservoir, counts)
    known = candidate & np.isfinite(observed)
    usable = known & (counts >= 2) & np.isfinite(spread) & (spread > TOLERANCE)
    columns = np.flatnonzero(usable)
    with np.errstate(divide="ignore", invalid="ignore"):
        z_observed = np.where(usable, (observed - mean) / spread, np.nan)
    exceed = np.zeros(k)
    valid = np.zeros(k)
    hits: list[IntArray] = []
    maxima: list[FloatArray] = []
    rest = (differences(tensors, orders) for orders in iterator)
    done = 0
    for block in itertools.chain(head, rest):
        ok = np.isfinite(block)
        exceed += ((block >= observed - TOLERANCE) & ok).sum(axis=0)
        valid += ok.sum(axis=0)
        sub = np.where(ok[:, columns], block[:, columns], -np.inf)
        if columns.size:
            maxima.append(((sub - mean[columns]) / spread[columns]).max(axis=1))
        else:
            maxima.append(np.full(block.shape[0], -np.inf))
        hits.append((sub > threshold[columns]).sum(axis=1).astype(np.int64))
        done += block.shape[0]
        if progress is not None:
            progress(name, done, total)
    max_z = np.concatenate(maxima) if maxima else np.zeros(0)
    per_draw = np.concatenate(hits) if hits else np.zeros(0, dtype=np.int64)
    draws = int(max_z.size)
    extra = 0 if exact else 1
    with np.errstate(divide="ignore", invalid="ignore"):
        p = np.where(known & (valid > 0), (exceed + extra) / (valid + extra), np.nan)
    ordered = np.sort(max_z)
    family_p = np.full(k, np.nan)
    if columns.size and draws:
        at_least = draws - np.searchsorted(ordered, z_observed[columns] - TOLERANCE, side="left")
        family_p[columns] = (at_least + extra) / (draws + extra)
    observed_hits = int((observed[columns] > threshold[columns]).sum())
    global_p = (int((per_draw >= observed_hits).sum()) + extra) / (draws + extra) if draws else math.nan
    q = benjamini_hochberg([float(v) if usable[j] else math.nan for j, v in enumerate(p)])
    family = NullFamily(
        name=name,
        draws=draws,
        exact=exact,
        tested=int(columns.size),
        observed_hits=observed_hits,
        hits=per_draw,
        max_z=max_z,
        global_p=global_p,
        below_level=int((p[columns] <= LEVEL).sum()),
        fdr_retained=sum(1 for value in q if value <= LEVEL),
        family_retained=int((family_p[columns] <= LEVEL).sum()),
    )
    return _Null(family, p, family_p, z_observed, usable, q)


# ------------------------------------------------------------------------------------------- sessions
@dataclass(frozen=True, slots=True)
class _Sessions:
    """Sessions x hypotheses: sums and counts of the present and absent bars (result complete)."""

    sum_present: FloatArray
    count_present: FloatArray
    sum_absent: FloatArray
    count_absent: FloatArray


def _session_sums(obs: Observations) -> _Sessions:
    days = len(obs.days)
    onehot = (obs.day_of_row[:, None] == np.arange(days)[None, :]).astype(np.float64)
    true = obs.true.astype(np.float64)
    known = obs.known.astype(np.float64)
    eligible = obs.eligible.astype(np.float64)
    net = obs.net * eligible[:, :, None]
    sides = len(SIDES)

    def sums(mask: FloatArray) -> FloatArray:
        out: FloatArray = np.einsum("id,il,ihs->dlhs", onehot, mask, net, optimize=True)
        return out.reshape(days, -1)

    def counts(mask: FloatArray) -> FloatArray:
        out: FloatArray = np.einsum("id,il,ih->dlh", onehot, mask, eligible, optimize=True)
        return np.repeat(out[..., None], sides, axis=3).reshape(days, -1)

    sum_present, sum_known = sums(true), sums(known)
    count_present, count_known = counts(true), counts(known)
    return _Sessions(sum_present, count_present, sum_known - sum_present, count_known - count_present)


def _column_quantiles(values: FloatArray, q: Sequence[float]) -> FloatArray:
    """len(q) x columns: quantiles of the finite values of each column (linear), NaN below two values."""
    ordered = np.sort(values, axis=0)  # NaN last
    n = np.isfinite(values).sum(axis=0)
    out = np.full((len(q), values.shape[1]), np.nan)
    columns = np.arange(values.shape[1])
    for i, level in enumerate(q):
        position = (n - 1) * level
        low = np.floor(position).astype(np.int64)
        high = np.minimum(low + 1, np.maximum(n - 1, 0))
        weight = position - low
        low = np.clip(low, 0, values.shape[0] - 1)
        high = np.clip(high, 0, values.shape[0] - 1)
        value = ordered[low, columns] * (1 - weight) + ordered[high, columns] * weight
        out[i] = np.where(n >= 2, value, np.nan)
    return out


def _bootstrap(
    sessions: _Sessions, carrying: IntArray, settings: EventSettings
) -> tuple[FloatArray, FloatArray, FloatArray, FloatArray]:
    """95 % intervals of the net mean and of the écart, sessions resampled with replacement (their bars
    together), for the hypotheses carried by two sessions at least."""
    days, k = sessions.sum_present.shape
    out = np.full((4, k), np.nan)
    keep = np.flatnonzero(carrying >= MIN_SESSIONS)
    if days < MIN_SESSIONS or not keep.size or settings.bootstrap < 1:
        return out[0], out[1], out[2], out[3]
    rng = np.random.default_rng([settings.seed, 3])
    weights = rng.multinomial(days, np.full(days, 1.0 / days), size=settings.bootstrap).astype(np.float64)
    for start in range(0, keep.size, 256):
        j = keep[start : start + 256]
        n_p = weights @ sessions.count_present[:, j]
        n_a = weights @ sessions.count_absent[:, j]
        with np.errstate(divide="ignore", invalid="ignore"):
            net = np.where(n_p > 0.5, (weights @ sessions.sum_present[:, j]) / n_p, np.nan)
            absent = np.where(n_a > 0.5, (weights @ sessions.sum_absent[:, j]) / n_a, np.nan)
        out[0:2, j] = _column_quantiles(net, (0.025, 0.975))
        out[2:4, j] = _column_quantiles(net - absent, (0.025, 0.975))
    return out[0], out[1], out[2], out[3]


def _left_out(sessions: _Sessions) -> FloatArray:
    """Sessions x hypotheses: the écart once each session is left out."""
    sp, cp = sessions.sum_present, sessions.count_present
    sa, ca = sessions.sum_absent, sessions.count_absent
    rest_cp, rest_ca = cp.sum(axis=0) - cp, ca.sum(axis=0) - ca
    with np.errstate(divide="ignore", invalid="ignore"):
        gap = (sp.sum(axis=0) - sp) / rest_cp - (sa.sum(axis=0) - sa) / rest_ca
    out: FloatArray = np.where((rest_cp > 0.5) & (rest_ca > 0.5), gap, np.nan)
    return out


# ------------------------------------------------------------------------------------------- run
def _median(values: FloatArray) -> float:
    known = values[~np.isnan(values)]
    return float(np.median(known)) if known.size else math.nan


def _reason(bars: int, absent: int, sessions: int) -> str:
    if not bars:
        return NO_BAR
    if not absent:
        return NO_CONTROL
    if sessions < MIN_SESSIONS:
        return ONE_SESSION
    return ""


def run(
    obs: Observations,
    settings: EventSettings,
    stop_ticks: int | None = None,
    progress: Progress | None = None,
) -> EventResult:
    """Every hypothesis of ``obs`` (its literals, both sides, its horizons) with both placebos; ``progress``
    hears how far each placebo is (display only: the results do not depend on it)."""
    literals, horizons, sides = len(obs.literals), len(obs.horizons), len(SIDES)
    k = literals * horizons * sides
    tensors = _tensors(obs)
    identity = np.arange(len(obs.rows), dtype=np.int64)[None, :]
    observed = differences(tensors, identity)[0] if k else np.zeros(0)
    sessions = _session_sums(obs)
    carrying = (sessions.count_present > 0.5).sum(axis=0).astype(np.int64)
    count_present = sessions.count_present.sum(axis=0)
    count_absent = sessions.count_absent.sum(axis=0)
    reasons = [
        _reason(round(float(count_present[j])), round(float(count_absent[j])), int(carrying[j]))
        for j in range(k)
    ]
    candidate = np.array([not r for r in reasons], dtype=bool) & np.isfinite(observed)
    shift = (
        _null(
            SHIFT,
            tensors,
            _shift_batches(obs, settings),
            False,
            observed,
            candidate,
            settings.draws,
            progress,
        )
        if k
        else None
    )
    tested = shift.usable if shift is not None else np.zeros(k, dtype=bool)
    swap: _Null | None = None
    note = ""
    days = len(obs.days)
    if days < MIN_SESSIONS:
        note = "une seule séance : aucune autre séance dont prendre les résultats"
    elif k:
        table, column = swap_table(obs, time_slots(obs, settings.timezone))
        perms, exact = permutations(days, settings)
        batches = _swap_batches(obs, table, column, perms, settings.batch)
        swap = _null(SWAP, tensors, batches, exact, observed, tested, perms.shape[0], progress)
    hour_q = swap.q if swap is not None else [math.nan] * k
    net_low, net_high, gap_low, gap_high = _bootstrap(sessions, carrying, settings)
    loso = _left_out(sessions)
    with np.errstate(divide="ignore", invalid="ignore"):
        day_present = sessions.sum_present / sessions.count_present
        day_absent = sessions.sum_absent / sessions.count_absent
    both = (sessions.count_present > 0.5) & (sessions.count_absent > 0.5)
    better = (both & (day_present > day_absent)).sum(axis=0)
    compared = both.sum(axis=0)
    periods = strata(obs, "periode")
    same = np.full(k, np.nan)
    if periods.shape[1]:
        for h in range(horizons):
            for s in range(sides):
                same[np.arange(literals) * horizons * sides + h * sides + s] = same_period_difference(
                    obs, h, s, periods
                )
    starts = np.array([r.facts.bar_start_ns for r in obs.rows], dtype=np.int64)
    q = shift.q if shift is not None else [math.nan] * k
    out: list[Hypothesis] = []
    for literal in range(literals):
        holds = obs.true[:, literal]
        for h in range(horizons):
            mask = holds & obs.eligible[:, h]
            spaced = spaced_rows(starts, obs.day_of_row, mask, horizon_seconds(obs.horizons[h]))
            for s in range(sides):
                j = (literal * horizons + h) * sides + s
                values = obs.net[mask, h, s]
                n = int(values.size)
                kept = obs.net[spaced, h, s]
                moves = obs.move[mask, h] * (1.0 if s == 0 else -1.0)
                moves = moves[~np.isnan(moves)]
                median, q25, q75 = (
                    (float(v) for v in np.quantile(values, (0.5, 0.25, 0.75)))
                    if n
                    else (math.nan, math.nan, math.nan)
                )
                sd = float(values.std(ddof=1)) if n > 1 else math.nan
                independent = int(spaced.size)
                minimum = (
                    Z_POWER * sd / math.sqrt(independent) if independent and math.isfinite(sd) else math.nan
                )
                gap = float(observed[j])
                needed: int | None = None
                if independent and math.isfinite(sd) and math.isfinite(gap) and gap != 0 and carrying[j]:
                    signals = (Z_POWER * sd / abs(gap)) ** 2
                    needed = math.ceil(signals / (independent / int(carrying[j])))
                finite_loso = loso[:, j][np.isfinite(loso[:, j])]
                stable: bool | None = None
                if carrying[j] >= MIN_SESSIONS and math.isfinite(gap) and gap != 0 and finite_loso.size:
                    stable = bool(np.all(np.sign(finite_loso) == np.sign(gap)))
                reason = reasons[j]
                if not reason and not tested[j]:
                    reason = FLAT
                hypothesis = Hypothesis(
                    number=j + 1,
                    literal=literal,
                    side=s,
                    horizon=h,
                    bars=n,
                    independent=independent,
                    sessions=int(carrying[j]),
                    absent=round(float(count_absent[j])),
                    net_mean=float(values.mean()) if n else math.nan,
                    net_median=median,
                    net_q25=q25,
                    net_q75=q75,
                    win_rate=float((values > 0).mean()) if n else math.nan,
                    spaced_mean=float(kept.mean()) if kept.size else math.nan,
                    spaced_win_rate=float((kept > 0).mean()) if kept.size else math.nan,
                    gross_ticks=float(moves.mean()) if moves.size else math.nan,
                    favourable=_median(obs.favourable[mask, h, s]),
                    adverse=_median(obs.adverse[mask, h, s]),
                    stopped=None
                    if stop_ticks is None
                    else int((obs.adverse[mask, h, s] >= stop_ticks).sum()),
                    absent_mean=float(sessions.sum_absent[:, j].sum() / count_absent[j])
                    if count_absent[j] > 0.5
                    else math.nan,
                    difference=gap,
                    same_period=float(same[j]),
                    net_low=float(net_low[j]),
                    net_high=float(net_high[j]),
                    difference_low=float(gap_low[j]),
                    difference_high=float(gap_high[j]),
                    better_sessions=int(better[j]),
                    compared_sessions=int(compared[j]),
                    loso_low=float(finite_loso.min()) if finite_loso.size else math.nan,
                    loso_high=float(finite_loso.max()) if finite_loso.size else math.nan,
                    sign_stable=stable,
                    sd=sd,
                    min_detectable=minimum,
                    sessions_needed=needed,
                    reason=reason,
                )
                if not reason and shift is not None:
                    family_p = float(shift.family_p[j])
                    verdict = BEYOND_FAMILY if family_p <= LEVEL else BEYOND_FDR if q[j] <= LEVEL else CHANCE
                    hypothesis = replace(
                        hypothesis,
                        p_value=float(shift.p[j]),
                        q_value=q[j],
                        family_p=family_p,
                        z=float(shift.z[j]),
                        hour_p=float(swap.p[j]) if swap is not None else math.nan,
                        hour_q=hour_q[j],
                        hour_family_p=float(swap.family_p[j]) if swap is not None else math.nan,
                        hour_z=float(swap.z[j]) if swap is not None else math.nan,
                        verdict=verdict,
                    )
                out.append(hypothesis)
    return EventResult(
        obs=obs,
        settings=settings,
        hypotheses=tuple(out),
        shift=shift.family if shift is not None else None,
        swap=swap.family if swap is not None else None,
        swap_note=note,
    )
