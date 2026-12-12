"""Exhaustive search of the discovery engine v1 (docs/formulas/decouverte_v1.md §5).

Every rule of one or two literals of different groups, for both sides and every horizon, on the sessions given
(the exploration's only). For each rule, from sums per session (a few matrix products per session):

* PRESENTE: the bars where every literal of the rule is TRUE; ABSENTE: every literal known, not all TRUE;
  for a rule of two literals, SANS x: the literal x FALSE and the other TRUE (does x add anything to the
  other?);
* difference = mean of PRESENTE - mean of ABSENTE, in dollars per bar and contract, after costs;
* score = the difference divided by its standard error clustered by session (the bars of one session are not
  independent: overlapping results, shared conditions), never below the conventional error of two means
  (with few sessions a clustered error can fall near zero by chance: the larger of the two, as advised by
  Angrist and Pischke), then brought to the scale of a normal law at the 95 % point: times 1.96 / t975(the
  sessions compared - 1), Student's, so that a score of 2 says the same whatever the number of sessions (a
  session is compared when it has bars PRESENTE and bars ABSENTE; under two, no score);
* only a rule whose mean is positive after costs, and above ABSENTE and each SANS group, may be kept: better
  than its absence while still losing money is no trading hypothesis.

The score only ranks. It is never a p-value: thousands of rules were compared to find the best ones (selection
bias). Only the validation, on sessions the search never saw, tests the rules it sends there.
"""

from __future__ import annotations

import itertools
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import Final

import numpy as np
from numpy.typing import NDArray

from fluxes.config.models import DiscoverySettings
from fluxes.discovery.dataset import SIDES, Observations

Matrix = NDArray[np.float64]
_POOL_FACTOR: Final = 4
"""Rules kept per side and horizon before the redundancy check: this many times ``max_candidates``."""
_MIN_VARIANCE: Final = 1e-9
"""Below (dollars squared), the standard error is taken as unknown: a rule never ranks first by a zero."""
SCORE_METHOD: Final = "groupee_plancher_classique_student"
"""How the score is computed (module description): part of a run's identity, so that a run of an earlier
method (the clustered error alone) is never taken for one of this method."""
REGIME_DIMENSIONS: Final = ("periode", "volatilite", "directionnalite", "regime_structure", "options_gex_vol")
"""Contexts in which a kept rule is described (descriptive only: a context that matters is a rule of two
literals, judged like any other)."""
_SUMS: Final = (
    *("sp", "np", "sa", "na", "sc", "nc"),
    *("sp2", "spnp", "np2", "sa2", "sana", "na2", "spsa", "spna", "npsa", "npna"),
    *("qp", "qa", "present_days", "clusters", "compared"),
)
_T975: Final = (
    12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
    2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
    2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042,
)  # fmt: skip
"""Student's t, 97.5 % quantile, 1 to 30 degrees of freedom (the value of 30 beyond: conservative)."""
Z975: Final = 1.959964
"""The normal law's 97.5 % quantile."""


def t975(freedom: int) -> float | None:
    """The factor of a 95 % interval with ``freedom`` degrees of freedom (sessions - 1 for an error clustered
    by session: with few sessions the interval is wide, as it must be)."""
    if freedom < 1:
        return None
    return _T975[min(freedom, len(_T975)) - 1]


def student_scale(sessions: NDArray[np.float64]) -> NDArray[np.float64]:
    """1.96 / t975(sessions - 1) for each count of sessions compared: what brings a score to the scale of a
    normal law at the 95 % point (2 sessions: 0.15; 6: 0.76; 30: 0.96); NaN under two sessions."""
    table = np.array(_T975)
    freedom = np.clip(np.asarray(sessions, dtype=np.float64) - 1, 1, len(_T975)).astype(np.int64)
    out: NDArray[np.float64] = np.where(np.asarray(sessions) >= 2, Z975 / table[freedom - 1], np.nan)
    return out


def floored_variance(
    clustered: NDArray[np.float64],
    n_p: NDArray[np.float64],
    mean_p: NDArray[np.float64],
    squares_p: NDArray[np.float64],
    n_a: NDArray[np.float64],
    mean_a: NDArray[np.float64],
    squares_a: NDArray[np.float64],
) -> NDArray[np.float64]:
    """The variance of a difference of two means: the clustered one, never below the conventional one (each
    group's variance over its bars, the groups independent): with few sessions a clustered variance can fall
    near zero by chance."""
    conventional = _mean_variance(n_p, mean_p, squares_p) + _mean_variance(n_a, mean_a, squares_a)
    out: NDArray[np.float64] = np.fmax(clustered, conventional)
    return out


def _mean_variance(
    n: NDArray[np.float64], mean: NDArray[np.float64], squares: NDArray[np.float64]
) -> NDArray[np.float64]:
    """The conventional variance of a mean, s^2 / n, from the count, the mean and the sum of squares (NaN
    under two values)."""
    with np.errstate(divide="ignore", invalid="ignore"):
        spread = np.maximum(squares - n * mean * mean, 0.0) / (n - 1)
        out: NDArray[np.float64] = np.where(n > 1.5, spread / n, np.nan)
    return out


@dataclass(frozen=True, slots=True)
class Rule:
    literals: tuple[int, ...]
    """Indices in ``Observations.literals`` (one or two, sorted)."""
    side: int
    """Index in ``SIDES`` (ACHAT, VENTE)."""
    horizon: int
    """Index in ``Observations.horizons``."""


@dataclass(frozen=True, slots=True)
class Cell:
    """PRESENTE at one horizon or in one context, in the sessions searched: descriptive, never a test."""

    label: str
    n: int
    days: int
    mean: float | None


@dataclass(frozen=True, slots=True)
class RuleStats:
    rule: Rule
    present_n: int
    present_days: int
    present_mean: float
    absent_n: int
    absent_mean: float
    difference: float
    score: float
    without: tuple[tuple[int, int, float], ...]
    """Rules of two literals: (literal left out, bars, mean) of each group SANS that literal."""
    reference_mean: float
    """Every eligible bar of the sessions searched, same side and horizon: what the market gave."""
    favourable_median: float | None = None
    """Median best excursion of PRESENTE within the horizon, in ticks (the order of the extremes is not
    known)."""
    adverse_median: float | None = None
    by_horizon: tuple[Cell, ...] = ()
    by_regime: tuple[Cell, ...] = ()


@dataclass(frozen=True, slots=True)
class SearchResult:
    days: tuple[date, ...]
    literals_usable: int
    """Literals TRUE often enough in the sessions searched to make a rule (min_present, min_present_days)."""
    examined: int
    """Rules x sides x horizons compared."""
    judgeable: int
    """Of those, with every group large enough."""
    beating: int
    """Of those, positive after costs and better than ABSENTE and than each SANS group."""
    retained: tuple[RuleStats, ...]
    """The best, at most ``max_candidates``, without near duplicates: sent to the validation."""


class _Sums:
    """Sums over the sessions of the counts and results of every pair of literals, with what the standard
    error clustered by session needs."""

    __slots__ = ("values",)

    def __init__(self, m: int) -> None:
        self.values: dict[str, Matrix] = {name: np.zeros((m, m)) for name in _SUMS}

    def add(
        self,
        n_p: Matrix,
        n_k: Matrix,
        n_c: Matrix,
        s_p: Matrix,
        s_k: Matrix,
        s_c: Matrix,
        q_p: Matrix,
        q_k: Matrix,
    ) -> None:
        """One session: counts (n), sums (s) and sums of squares (q) of PRESENTE (p), known (k) and the
        literal of the column TRUE with the row's known (c)."""
        s_a, n_a = s_k - s_p, n_k - n_p
        terms = {
            "sp": s_p,
            "np": n_p,
            "sa": s_a,
            "na": n_a,
            "sc": s_c,
            "nc": n_c,
            "sp2": s_p * s_p,
            "spnp": s_p * n_p,
            "np2": n_p * n_p,
            "sa2": s_a * s_a,
            "sana": s_a * n_a,
            "na2": n_a * n_a,
            "spsa": s_p * s_a,
            "spna": s_p * n_a,
            "npsa": n_p * s_a,
            "npna": n_p * n_a,
            "qp": q_p,
            "qa": q_k - q_p,
            "present_days": (n_p > 0.5).astype(np.float64),
            "clusters": (n_k > 0.5).astype(np.float64),
            "compared": ((n_p > 0.5) & (n_a > 0.5)).astype(np.float64),
        }
        for name, value in terms.items():
            self.values[name] += value

    def __getitem__(self, name: str) -> Matrix:
        return self.values[name]


@dataclass(frozen=True, slots=True)
class _Table:
    present_mean: Matrix
    absent_mean: Matrix
    difference: Matrix
    score: Matrix
    without_first: tuple[Matrix, Matrix]
    """(bars, mean) of SANS the first literal of the pair (row index), the second TRUE."""
    without_second: tuple[Matrix, Matrix]
    judgeable: NDArray[np.bool_]
    beating: NDArray[np.bool_]


def _table(sums: _Sums, settings: DiscoverySettings, allowed: NDArray[np.bool_]) -> _Table:
    sp, n_p, sa, n_a = sums["sp"], sums["np"], sums["sa"], sums["na"]
    sc, nc, clusters = sums["sc"], sums["nc"], sums["clusters"]
    pair = ~np.eye(sp.shape[0], dtype=bool)
    with np.errstate(divide="ignore", invalid="ignore"):
        mp = sp / n_p
        ma = sa / n_a
        # delta method for a ratio of sums, the sums taken per session (clusters)
        var_p = (sums["sp2"] - 2 * mp * sums["spnp"] + mp * mp * sums["np2"]) / (n_p * n_p)
        var_a = (sums["sa2"] - 2 * ma * sums["sana"] + ma * ma * sums["na2"]) / (n_a * n_a)
        cov = (sums["spsa"] - ma * sums["spna"] - mp * sums["npsa"] + mp * ma * sums["npna"]) / (n_p * n_a)
        clustered = (var_p + var_a - 2 * cov) * clusters / (clusters - 1)
        variance = floored_variance(clustered, n_p, mp, sums["qp"], n_a, ma, sums["qa"])
        difference = mp - ma
        score = difference / np.sqrt(variance) * student_scale(sums["compared"])
        n_first = nc.T - n_p  # first literal FALSE, second TRUE
        m_first = (sc.T - sp) / n_first
        n_second = nc - n_p  # first literal TRUE, second FALSE
        m_second = (sc - sp) / n_second
        judgeable = (
            allowed
            & (n_p >= settings.min_present)
            & (sums["present_days"] >= settings.min_present_days)
            & (n_a >= settings.min_compared)
            & (clusters >= 2)
            & (variance > _MIN_VARIANCE)
            & np.isfinite(score)
            & (~pair | ((n_first >= settings.min_compared) & (n_second >= settings.min_compared)))
        )
        beating = judgeable & (mp > 0) & (difference > 0) & (~pair | ((mp > m_first) & (mp > m_second)))
    return _Table(mp, ma, difference, score, (n_first, m_first), (n_second, m_second), judgeable, beating)


def _day_bounds(day_of_row: NDArray[np.int64]) -> list[tuple[int, int]]:
    """[start, end) of the rows of each session (the rows are in time order)."""
    if day_of_row.size == 0:
        return []
    cuts = [0, *(np.flatnonzero(np.diff(day_of_row)) + 1).tolist(), int(day_of_row.size)]
    return list(itertools.pairwise(cuts))


def rows_of(obs: Observations, days: Sequence[date]) -> NDArray[np.int64]:
    """Indices of the rows of the sessions ``days``, in time order."""
    wanted = np.array([obs.days.index(day) for day in days], dtype=np.int64)
    return np.flatnonzero(np.isin(obs.day_of_row, wanted)).astype(np.int64)


def search(obs: Observations, days: Sequence[date], settings: DiscoverySettings) -> SearchResult:
    """Compare every rule on the sessions ``days`` (never any other): see the module's description."""
    rows = rows_of(obs, days)
    day_of = obs.day_of_row[rows]
    true_all = obs.true[rows]
    support = true_all.sum(axis=0)
    day_support = np.array(
        [np.unique(day_of[true_all[:, j]]).size for j in range(true_all.shape[1])], dtype=np.int64
    )
    usable = np.flatnonzero((support >= settings.min_present) & (day_support >= settings.min_present_days))
    m = int(usable.size)
    if m == 0:
        return SearchResult(tuple(days), 0, 0, 0, 0, ())
    t = true_all[:, usable].astype(np.float64)
    k = obs.known[rows][:, usable].astype(np.float64)
    groups = [obs.literals[j].group for j in usable]
    diagonal = np.eye(m, dtype=bool)
    same = np.array([[ga == gb for gb in groups] for ga in groups], dtype=bool)
    allowed = np.triu(np.ones((m, m), dtype=bool)) & (diagonal | ~same)
    if settings.max_conditions == 1:
        allowed &= diagonal
    bounds = _day_bounds(day_of)
    pool: list[tuple[float, int, int, int, int, RuleStats]] = []
    judgeable = beating = 0
    for h in range(len(obs.horizons)):
        e = obs.eligible[rows, h].astype(np.float64)
        y = obs.net[rows, h, :] * e[:, None]
        sums = [_Sums(m) for _ in SIDES]
        for a, b in bounds:
            td, kd, ed = t[a:b], k[a:b], e[a:b]
            te, ke = td * ed[:, None], kd * ed[:, None]
            n_p, n_k, n_c = td.T @ te, kd.T @ ke, td.T @ ke
            for s in range(len(SIDES)):
                yd = y[a:b, s][:, None]
                ty, y2 = td * yd, yd * yd
                sums[s].add(
                    n_p, n_k, n_c, ty.T @ td, (kd * yd).T @ kd, ty.T @ kd, (td * y2).T @ td, (kd * y2).T @ kd
                )
        eligible_n = float(e.sum())
        for s in range(len(SIDES)):
            table = _table(sums[s], settings, allowed)
            judgeable += int(table.judgeable.sum())
            beating += int(table.beating.sum())
            reference = float(y[:, s].sum()) / eligible_n if eligible_n else 0.0
            first, second = np.nonzero(table.beating)
            best = np.argsort(-table.score[first, second], kind="stable")
            for idx in best[: _POOL_FACTOR * settings.max_candidates]:
                i, j = int(first[idx]), int(second[idx])
                stats = _stats(table, sums[s], usable, i, j, h, s, reference)
                pool.append((stats.score, h, s, i, j, stats))
    retained = _select(obs, rows, pool, settings)
    examined = int(allowed.sum()) * len(SIDES) * len(obs.horizons)
    return SearchResult(tuple(days), m, examined, judgeable, beating, retained)


def _stats(
    table: _Table, sums: _Sums, usable: NDArray[np.intp], i: int, j: int, h: int, s: int, reference: float
) -> RuleStats:
    without: tuple[tuple[int, int, float], ...] = ()
    if i != j:
        without = (
            (int(usable[i]), int(table.without_first[0][i, j]), float(table.without_first[1][i, j])),
            (int(usable[j]), int(table.without_second[0][i, j]), float(table.without_second[1][i, j])),
        )
    return RuleStats(
        rule=Rule((int(usable[i]),) if i == j else (int(usable[i]), int(usable[j])), s, h),
        present_n=int(sums["np"][i, j]),
        present_days=int(sums["present_days"][i, j]),
        present_mean=float(table.present_mean[i, j]),
        absent_n=int(sums["na"][i, j]),
        absent_mean=float(table.absent_mean[i, j]),
        difference=float(table.difference[i, j]),
        score=float(table.score[i, j]),
        without=without,
        reference_mean=reference,
    )


def holds(obs: Observations, rows: NDArray[np.int64], rule: Rule) -> NDArray[np.bool_]:
    """The rows (of ``rows``) where every literal of ``rule`` is TRUE."""
    mask = np.ones(rows.size, dtype=bool)
    for literal in rule.literals:
        mask &= obs.true[rows, literal]
    return mask


def present_mask(obs: Observations, rows: NDArray[np.int64], rule: Rule) -> NDArray[np.bool_]:
    """The rows (of ``rows``) where every literal of ``rule`` is TRUE and its result is complete."""
    mask: NDArray[np.bool_] = holds(obs, rows, rule) & obs.eligible[rows, rule.horizon]
    return mask


def describe(
    obs: Observations, rows: NDArray[np.int64], rule: Rule
) -> tuple[tuple[Cell, ...], tuple[Cell, ...]]:
    """What the rule gave in the sessions ``rows``, at every horizon and in every context of
    ``REGIME_DIMENSIONS`` (descriptive only: where it was found, never a test)."""
    day_of = obs.day_of_row[rows]
    held = holds(obs, rows, rule)

    def cell(label: str, mask: NDArray[np.bool_], h: int) -> Cell:
        values = obs.net[rows, h, rule.side][mask]
        mean = float(values.mean()) if values.size else None
        return Cell(label, int(mask.sum()), int(np.unique(day_of[mask]).size), mean)

    by_horizon = tuple(cell(name, held & obs.eligible[rows, h], h) for h, name in enumerate(obs.horizons))
    present = held & obs.eligible[rows, rule.horizon]
    used = {obs.literals[i].dimension for i in rule.literals}
    by_regime = tuple(
        cell(literal.label, present & obs.true[rows, j], rule.horizon)
        for dimension in REGIME_DIMENSIONS
        if dimension not in used
        for j, literal in enumerate(obs.literals)
        if literal.dimension == dimension
    )
    return by_horizon, by_regime


def _select(
    obs: Observations,
    rows: NDArray[np.int64],
    pool: list[tuple[float, int, int, int, int, RuleStats]],
    settings: DiscoverySettings,
) -> tuple[RuleStats, ...]:
    """The best rules by score, skipping one that shares more than ``max_overlap`` of its bars with a rule
    already kept for the same side, whatever its horizon (the same finding twice is not two findings)."""
    kept: list[RuleStats] = []
    masks: dict[int, list[NDArray[np.bool_]]] = {}
    for _, h, s, _, _, stats in sorted(pool, key=lambda item: (-item[0], item[1], item[2], item[3], item[4])):
        if len(kept) >= settings.max_candidates:
            break
        mask = present_mask(obs, rows, stats.rule)
        same = masks.setdefault(s, [])
        if any(_jaccard(mask, other) > settings.max_overlap for other in same):
            continue
        same.append(mask)
        by_horizon, by_regime = describe(obs, rows, stats.rule)
        kept.append(
            replace(
                stats,
                favourable_median=_median(obs.favourable[rows, h, s][mask]),
                adverse_median=_median(obs.adverse[rows, h, s][mask]),
                by_horizon=by_horizon,
                by_regime=by_regime,
            )
        )
    return tuple(kept)


def _jaccard(a: NDArray[np.bool_], b: NDArray[np.bool_]) -> float:
    union = int((a | b).sum())
    return int((a & b).sum()) / union if union else 0.0


def _median(values: NDArray[np.float64]) -> float | None:
    known = values[~np.isnan(values)]
    return float(np.median(known)) if known.size else None
