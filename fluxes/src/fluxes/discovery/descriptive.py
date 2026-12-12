"""Descriptive exploration of the discovery engine v1 (docs/formulas/decouverte_v1.md §10).

What the sessions already recorded say, before the validated search can run (it needs ten sessions of
exploration and ten of validation). Every result here is EXPLORATOIRE - NON VALIDÉ: nothing is validated,
frozen or written to the library, and no threshold of the validated search is lowered (the descriptive
thresholds only say what is large enough to be described).

* Availability: per literal, the bars where it is known and TRUE, and each threshold of the validated search
  that keeps it out, named with its value; per dimension of state, how often it is INDETERMINE or
  INDISPONIBLE, per session; the other families on the bars where one is unknown (an unknown state never
  takes a bar or another literal away: only the rules that contain it are unknown on that bar).
* Alignment: each bar known after its close, the bars in time order, one convention of costs and entry, the
  families met on the same bar (the guarantees of the construction are listed by the report).
* Effects of each literal alone, per side and horizon, after costs (the position traded): PRESENTE against
  ABSENTE, the standard error clustered by session, the sessions where it did better.
* Combinations of one or two literals: the exhaustive search of the discovery (``search``) with the
  descriptive thresholds, on every session; never sent to a validation.
* Dependencies: the correlation (phi) of two literals on the bars where both are known; near duplicates.
* Placebo: the same search with the results shifted in time within each session, the conditions kept: how
  many combinations "beat their groups" by chance alone.

Reading every session, the description sees what the validated search keeps apart: an hypothesis taken from
it is judged on the sessions AFTER its freeze only (fluxes confluences geler), never on these. Pure: no clock,
no file.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import Final

import numpy as np
from numpy.typing import NDArray

from fluxes.config.models import DiscoverySettings
from fluxes.discovery.dataset import SIDES, Observations, Split, state_family
from fluxes.discovery.search import (
    RuleStats,
    SearchResult,
    floored_variance,
    holds,
    rows_of,
    search,
    student_scale,
)
from fluxes.intelligence.fusion import UNKNOWN_VALUES

NON_VALIDATED: Final = "EXPLORATOIRE - NON VALIDÉ"
NEVER_KNOWN: Final = "JAMAIS_CONNU"
NEVER_TRUE: Final = "JAMAIS_VRAI"
MIN_PRESENT: Final = "MIN_PRESENT"
MIN_PRESENT_DAYS: Final = "MIN_PRESENT_DAYS"
OUTSIDE_V1: Final = "HORS_V1"
"""Not a literal of the validated search v1 (the options events: described by the laboratory only)."""
BLOCKS: Final = (MIN_PRESENT_DAYS, MIN_PRESENT, NEVER_TRUE, NEVER_KNOWN, OUTSIDE_V1)
NEAR_DUPLICATE: Final = 0.9
"""Two literals whose phi reaches this say almost the same thing: combining them adds nothing."""
_MIN_VARIANCE: Final = 1e-9


# ------------------------------------------------------------------------------------------- availability
@dataclass(frozen=True, slots=True)
class Availability:
    literal: int
    """Index in ``Observations.literals``."""
    known: int
    """Bars where it is TRUE or FALSE (every session)."""
    true: int
    days: int
    """Sessions where it is TRUE at least once."""
    explored_true: int
    """Bars where it is TRUE in the sessions of exploration of the validated search."""
    explored_days: int
    blocked: tuple[str, ...]
    """Thresholds of the validated search it does not reach (codes of ``BLOCKS``); empty: usable."""
    described: bool
    """TRUE often enough, over every session, to be described (descriptive thresholds)."""


@dataclass(frozen=True, slots=True)
class FamilyAvailability:
    family: str
    literals: int
    known_mean: float
    """Mean over its literals of the share of bars where the literal is known."""
    known_min: float
    known_max: float
    usable: int
    """Literals the validated search could use (no threshold missed)."""
    described: int
    blocked: Mapping[str, int]
    """Per threshold: its literals that miss it."""
    only: Mapping[str, int]
    """Per threshold: its literals that miss it and no other (the threshold that alone blocks them)."""


def availability(
    obs: Observations, split: Split, settings: DiscoverySettings, outside: frozenset[int] = frozenset()
) -> tuple[Availability, ...]:
    """``outside``: literals the validated search does not read (``OUTSIDE_V1``)."""
    explored = rows_of(obs, split.exploration)
    explored_days = obs.day_of_row[explored]
    descriptive = settings.descriptive
    out: list[Availability] = []
    for j in range(len(obs.literals)):
        true_all = obs.true[:, j]
        known = int(obs.known[:, j].sum())
        true = int(true_all.sum())
        days = int(np.unique(obs.day_of_row[true_all]).size)
        true_explored = obs.true[explored, j]
        e_true = int(true_explored.sum())
        e_days = int(np.unique(explored_days[true_explored]).size)
        blocked: list[str] = []
        if known == 0:
            blocked.append(NEVER_KNOWN)
        elif true == 0:
            blocked.append(NEVER_TRUE)
        if e_true < settings.min_present:
            blocked.append(MIN_PRESENT)
        if e_days < settings.min_present_days:
            blocked.append(MIN_PRESENT_DAYS)
        if j in outside:
            blocked.append(OUTSIDE_V1)
        described = true >= descriptive.min_present and days >= descriptive.min_present_days
        out.append(Availability(j, known, true, days, e_true, e_days, tuple(blocked), described))
    return tuple(out)


def families(obs: Observations, items: Sequence[Availability]) -> tuple[FamilyAvailability, ...]:
    rows = max(1, len(obs.rows))
    out: list[FamilyAvailability] = []
    for family in sorted({literal.family for literal in obs.literals}):
        mine = [a for a in items if obs.literals[a.literal].family == family]
        shares = [a.known / rows for a in mine]
        blocked = Counter(code for a in mine for code in a.blocked)
        only = Counter(a.blocked[0] for a in mine if len(a.blocked) == 1)
        out.append(
            FamilyAvailability(
                family,
                len(mine),
                sum(shares) / len(shares),
                min(shares),
                max(shares),
                sum(1 for a in mine if not a.blocked),
                sum(1 for a in mine if a.described),
                {code: blocked[code] for code in BLOCKS if blocked[code]},
                {code: only[code] for code in BLOCKS if only[code]},
            )
        )
    return tuple(out)


# ------------------------------------------------------------------------------------------- unknown values
@dataclass(frozen=True, slots=True)
class DimensionAudit:
    dimension: str
    family: str
    values: int
    """Distinct known values (each a literal)."""
    known: int
    undetermined: int
    """INDETERMINE: the engine could not decide (history or data not enough yet)."""
    unavailable: int
    """INDISPONIBLE: the input was missing (no fresh data)."""
    missing: int
    """The dimension absent from the row (engine not running, column empty)."""
    by_day: tuple[float, ...]
    """Share of the bars of each session (``Observations.days``) where it is known."""


def dimensions(obs: Observations) -> tuple[DimensionAudit, ...]:
    views = [dict(row.facts.conditions) for row in obs.rows]
    names = sorted({name for view in views for name in view})
    day_count = np.bincount(obs.day_of_row, minlength=len(obs.days)).astype(np.float64)
    out: list[DimensionAudit] = []
    for name in names:
        counts: Counter[str] = Counter()
        values: set[str] = set()
        known_by_day = np.zeros(len(obs.days))
        for i, view in enumerate(views):
            value = view.get(name) or ""
            if not value:
                counts["missing"] += 1
            elif value == "INDETERMINE":
                counts["undetermined"] += 1
            elif value in UNKNOWN_VALUES:
                counts["unavailable"] += 1
            else:
                counts["known"] += 1
                values.add(value)
                known_by_day[obs.day_of_row[i]] += 1
        with np.errstate(divide="ignore", invalid="ignore"):
            shares = np.where(day_count > 0, known_by_day / day_count, 0.0)
        out.append(
            DimensionAudit(
                name,
                state_family(name),
                len(values),
                counts["known"],
                counts["undetermined"],
                counts["unavailable"],
                counts["missing"],
                tuple(float(x) for x in shares),
            )
        )
    return tuple(out)


@dataclass(frozen=True, slots=True)
class CrossKnown:
    """On the bars where every literal of ``family`` is unknown, how often the literals of the other families
    are known, against every bar: an unknown family never hides the others (only its own rules)."""

    family: str
    bars: int
    others: tuple[tuple[str, float | None, float], ...]
    """(family, share known on those bars, share known on every bar)."""


def cross_known(obs: Observations) -> tuple[CrossKnown, ...]:
    names = sorted({literal.family for literal in obs.literals})
    columns = {f: [j for j, lit in enumerate(obs.literals) if lit.family == f] for f in names}
    out: list[CrossKnown] = []
    for family in names:
        unknown = ~obs.known[:, columns[family]].any(axis=1)
        bars = int(unknown.sum())
        others = []
        for other in names:
            if other == family:
                continue
            block = obs.known[:, columns[other]]
            on = float(block[unknown].mean()) if bars else None
            others.append((other, on, float(block.mean())))
        out.append(CrossKnown(family, bars, tuple(others)))
    return tuple(out)


# ------------------------------------------------------------------------------------------- alignment
@dataclass(frozen=True, slots=True)
class Alignment:
    bars: int
    spacing_s: float | None
    """Most frequent step between two bars of one session (the bar duration when none is missing)."""
    lag_min_s: float | None
    """Known minus start of the bar, in seconds (the bar duration plus its grace period)."""
    lag_median_s: float | None
    lag_max_s: float | None
    early: int
    """Bars known before the end of their bar: must be 0."""
    disorder: int
    """Bars of one session not after the bar before (start or known time): must be 0."""
    conventions: int
    """Conventions of costs and entry among the bars: must be 1."""
    coverage: tuple[tuple[str, float], ...]
    """Per family: share of the bars where at least one of its literals is known."""
    together: float
    """Share of the bars where every family has at least one literal known: the data met on one bar."""


def alignment(obs: Observations) -> Alignment:
    starts = np.array([r.facts.bar_start_ns for r in obs.rows], dtype=np.int64)
    known = np.array([r.facts.known_ns for r in obs.rows], dtype=np.int64)
    same_day = np.diff(obs.day_of_row) == 0
    steps = np.diff(starts)[same_day]
    positive = steps[steps > 0]
    spacing = Counter(positive.tolist()).most_common(1)[0][0] / 1e9 if positive.size else None
    lag = (known - starts) / 1e9
    early = int((lag < spacing).sum()) if spacing is not None else 0
    disorder = int((steps <= 0).sum() + (np.diff(known)[same_day] < 0).sum())
    names = sorted({literal.family for literal in obs.literals})
    rows = max(1, len(obs.rows))
    columns = {f: [j for j, lit in enumerate(obs.literals) if lit.family == f] for f in names}
    any_known = {f: obs.known[:, columns[f]].any(axis=1) for f in names}
    together = np.ones(len(obs.rows), dtype=bool)
    for mask in any_known.values():
        together &= mask
    return Alignment(
        bars=len(obs.rows),
        spacing_s=spacing,
        lag_min_s=float(lag.min()) if lag.size else None,
        lag_median_s=float(np.median(lag)) if lag.size else None,
        lag_max_s=float(lag.max()) if lag.size else None,
        early=early,
        disorder=disorder,
        conventions=len({r.facts.costs for r in obs.rows}),
        coverage=tuple((f, float(any_known[f].sum()) / rows) for f in names),
        together=float(together.sum()) / rows,
    )


# ------------------------------------------------------------------------------------------- effects
@dataclass(frozen=True, slots=True)
class Effect:
    """One literal alone, one side, one horizon, over the sessions described."""

    literal: int
    side: int
    horizon: int
    present_n: int
    present_days: int
    present_mean: float | None
    absent_n: int
    absent_mean: float | None
    difference: float | None
    score: float | None
    """Difference over its standard error clustered by session: it ranks, it never proves."""
    better_days: int
    """Sessions where PRESENTE did better than ABSENTE (of those with both)."""
    compared_days: int
    described: bool
    """Large enough to be described (descriptive thresholds)."""


def effects(obs: Observations, rows: NDArray[np.int64], settings: DiscoverySettings) -> tuple[Effect, ...]:
    """Every literal alone, PRESENTE (TRUE) against ABSENTE (known FALSE), the result complete, per side and
    horizon; the same sums and the same clustered error as the search (its rules of one literal)."""
    descriptive = settings.descriptive
    m = len(obs.literals)
    if rows.size == 0 or m == 0:
        return ()
    day_of = obs.day_of_row[rows]
    days = np.unique(day_of)
    onehot = (day_of[:, None] == days[None, :]).astype(np.float64)
    t = obs.true[rows].astype(np.float64)
    k = obs.known[rows].astype(np.float64)
    out: list[Effect] = []
    for h in range(len(obs.horizons)):
        e = obs.eligible[rows, h].astype(np.float64)
        n_present_d = onehot.T @ (t * e[:, None])  # sessions x literals
        n_known_d = onehot.T @ (k * e[:, None])
        n_absent_d = n_known_d - n_present_d
        clusters = (n_known_d > 0.5).sum(axis=0)
        present_days = (n_present_d > 0.5).sum(axis=0)
        n_p, n_a = n_present_d.sum(axis=0), n_absent_d.sum(axis=0)
        both = (n_present_d > 0.5) & (n_absent_d > 0.5)
        scale = student_scale(both.sum(axis=0).astype(np.float64))
        for s in range(len(SIDES)):
            y = obs.net[rows, h, s] * e
            s_present_d = onehot.T @ (t * y[:, None])
            s_absent_d = onehot.T @ (k * y[:, None]) - s_present_d
            q_present = (t * (y * y)[:, None]).sum(axis=0)
            q_absent = (k * (y * y)[:, None]).sum(axis=0) - q_present
            with np.errstate(divide="ignore", invalid="ignore"):
                mp = s_present_d.sum(axis=0) / n_p
                ma = s_absent_d.sum(axis=0) / n_a
                residual = (s_present_d - mp * n_present_d) / n_p - (s_absent_d - ma * n_absent_d) / n_a
                clustered = (residual * residual).sum(axis=0) * clusters / (clusters - 1)
                variance = floored_variance(clustered, n_p, mp, q_present, n_a, ma, q_absent)
                difference = mp - ma
                score = difference / np.sqrt(variance) * scale
                day_p = s_present_d / n_present_d
                day_a = s_absent_d / n_absent_d
            better = (both & (day_p > day_a)).sum(axis=0)
            for j in range(m):
                has_p, has_a = n_p[j] > 0.5, n_a[j] > 0.5
                scored = has_p and has_a and clusters[j] >= 2 and variance[j] > _MIN_VARIANCE
                out.append(
                    Effect(
                        literal=j,
                        side=s,
                        horizon=h,
                        present_n=round(float(n_p[j])),
                        present_days=int(present_days[j]),
                        present_mean=float(mp[j]) if has_p else None,
                        absent_n=round(float(n_a[j])),
                        absent_mean=float(ma[j]) if has_a else None,
                        difference=float(difference[j]) if has_p and has_a else None,
                        score=float(score[j]) if scored and np.isfinite(score[j]) else None,
                        better_days=int(better[j]),
                        compared_days=int(both[:, j].sum()),
                        described=bool(
                            n_p[j] >= descriptive.min_present
                            and present_days[j] >= descriptive.min_present_days
                            and n_a[j] >= descriptive.min_compared
                        ),
                    )
                )
    return tuple(out)


# ------------------------------------------------------------------------------------------- combinations
@dataclass(frozen=True, slots=True)
class DayCell:
    day: date
    present_n: int
    present_mean: float | None
    absent_mean: float | None


@dataclass(frozen=True, slots=True)
class Combination:
    """A rule the descriptive search kept (one or two literals): NON VALIDATED, never sent anywhere."""

    stats: RuleStats
    by_day: tuple[DayCell, ...]
    better_days: int
    compared_days: int


def combinations(obs: Observations, rows: NDArray[np.int64], result: SearchResult) -> tuple[Combination, ...]:
    day_of = obs.day_of_row[rows]
    out: list[Combination] = []
    for stats in result.retained:
        rule = stats.rule
        held = holds(obs, rows, rule)
        known = np.ones(rows.size, dtype=bool)
        for literal in rule.literals:
            known &= obs.known[rows, literal]
        eligible = obs.eligible[rows, rule.horizon]
        values = obs.net[rows, rule.horizon, rule.side]
        cells: list[DayCell] = []
        better = compared = 0
        for index in np.unique(day_of):
            here = (day_of == index) & eligible
            present, absent = values[here & held], values[here & known & ~held]
            p_mean = float(present.mean()) if present.size else None
            a_mean = float(absent.mean()) if absent.size else None
            cells.append(DayCell(obs.days[int(index)], int(present.size), p_mean, a_mean))
            if p_mean is not None and a_mean is not None:
                compared += 1
                better += int(p_mean > a_mean)
        out.append(Combination(stats, tuple(cells), better, compared))
    return tuple(out)


# ------------------------------------------------------------------------------------------- dependencies
@dataclass(frozen=True, slots=True)
class Dependency:
    first: int
    second: int
    bars: int
    """Bars where both are known."""
    both: int
    """Bars where both are TRUE."""
    phi: float


def dependencies(obs: Observations, rows: NDArray[np.int64], min_bars: int) -> tuple[Dependency, ...]:
    """phi of every two literals of different groups, on the bars where both are known, strongest first."""
    t = obs.true[rows].astype(np.float64)
    k = obs.known[rows].astype(np.float64)
    n = k.T @ k
    n11 = t.T @ t
    first_true = t.T @ k  # [i, j]: i TRUE, j known
    second_true = k.T @ t  # [i, j]: i known, j TRUE
    with np.errstate(divide="ignore", invalid="ignore"):
        denominator = np.sqrt(first_true * (n - first_true) * second_true * (n - second_true))
        phi = (n * n11 - first_true * second_true) / denominator
    groups = [literal.group for literal in obs.literals]
    out: list[Dependency] = []
    m = len(groups)
    for i in range(m):
        for j in range(i + 1, m):
            if groups[i] == groups[j] or n[i, j] < min_bars or not np.isfinite(phi[i, j]):
                continue
            out.append(Dependency(i, j, int(n[i, j]), int(n11[i, j]), float(phi[i, j])))
    return tuple(sorted(out, key=lambda d: (-abs(d.phi), d.first, d.second)))


# ------------------------------------------------------------------------------------------- placebo
@dataclass(frozen=True, slots=True)
class Placebo:
    """The descriptive search with the results shifted in time within each session (each session by its own
    draw, between a quarter and three quarters of its bars), the conditions kept: chance alone."""

    beating: tuple[int, ...]
    best: tuple[float | None, ...]
    observed_beating: int
    observed_best: float | None

    @property
    def draws(self) -> int:
        return len(self.beating)

    @property
    def beating_median(self) -> float | None:
        return _quantile([float(b) for b in self.beating], 0.5)

    @property
    def beating_high(self) -> float | None:
        return _quantile([float(b) for b in self.beating], 0.95)

    @property
    def best_median(self) -> float | None:
        return _quantile([b for b in self.best if b is not None], 0.5)

    @property
    def best_high(self) -> float | None:
        return _quantile([b for b in self.best if b is not None], 0.95)

    @property
    def above_chance(self) -> bool:
        """More combinations beating their groups than 95 % of the placebo draws AND a best score above 95 %
        of theirs: only then does the description show more than chance (still not validated)."""
        high, best_high = self.beating_high, self.best_high
        if not self.beating or high is None or self.observed_best is None:
            return False
        return self.observed_beating > high and (best_high is None or self.observed_best > best_high)


def _quantile(values: Sequence[float], q: float) -> float | None:
    return float(np.quantile(np.array(values), q)) if values else None


def shifted(obs: Observations, rng: np.random.Generator) -> Observations:
    """``obs`` with its results moved in time within each session; conditions, days and bars kept."""
    order = np.arange(len(obs.rows))
    for index in np.unique(obs.day_of_row):
        where = np.flatnonzero(obs.day_of_row == index)
        n = where.size
        if n < 4:
            continue
        step = int(rng.integers(n // 4, 3 * n // 4 + 1))
        order[where] = where[(np.arange(n) + step) % n]
    return replace(
        obs,
        eligible=obs.eligible[order],
        net=obs.net[order],
        move=obs.move[order],
        favourable=obs.favourable[order],
        adverse=obs.adverse[order],
    )


def placebo(
    obs: Observations, days: Sequence[date], settings: DiscoverySettings, observed: SearchResult
) -> Placebo:
    rng = np.random.default_rng(settings.seed)
    beating: list[int] = []
    best: list[float | None] = []
    for _ in range(settings.descriptive.placebo_draws):
        result = search(shifted(obs, rng), days, settings)
        beating.append(result.beating)
        best.append(max((s.score for s in result.retained), default=None))
    return Placebo(
        tuple(beating),
        tuple(best),
        observed.beating,
        max((s.score for s in observed.retained), default=None),
    )


# ------------------------------------------------------------------------------------------- all of it
@dataclass(frozen=True, slots=True)
class Description:
    obs: Observations
    """The observations of every horizon (availability, alignment)."""
    described: Observations
    """The same, restricted to the horizons described."""
    split: Split
    """The split of the validated search (what it would explore), for the reasons it cannot run."""
    missing_horizons: tuple[str, ...]
    """Horizons asked by the descriptive settings that the tables do not have."""
    availability: tuple[Availability, ...]
    families: tuple[FamilyAvailability, ...]
    dimensions: tuple[DimensionAudit, ...]
    cross: tuple[CrossKnown, ...]
    alignment: Alignment
    effects: tuple[Effect, ...]
    search: SearchResult | None
    """None when no horizon can be described."""
    combinations: tuple[Combination, ...]
    dependencies: tuple[Dependency, ...]
    placebo: Placebo | None


def descriptive_settings(settings: DiscoverySettings) -> DiscoverySettings:
    """The search's conventions with the descriptive thresholds (to describe: never to validate)."""
    d = settings.descriptive
    return settings.model_copy(
        update={
            "min_present": d.min_present,
            "min_present_days": d.min_present_days,
            "min_compared": d.min_compared,
            "max_candidates": d.max_candidates,
        }
    )


def restricted(obs: Observations, horizons: Sequence[str]) -> Observations:
    index = [obs.horizons.index(h) for h in horizons]
    return replace(
        obs,
        horizons=tuple(horizons),
        eligible=obs.eligible[:, index],
        net=obs.net[:, index, :],
        move=obs.move[:, index],
        favourable=obs.favourable[:, index, :],
        adverse=obs.adverse[:, index, :],
    )


def describe_sessions(
    obs: Observations, split: Split, settings: DiscoverySettings, outside: frozenset[int] = frozenset()
) -> Description:
    """Everything the report shows, on every session of ``obs``."""
    wanted = settings.descriptive.horizons
    present = [h for h in wanted if h in obs.horizons]
    missing = tuple(h for h in wanted if h not in obs.horizons)
    items = availability(obs, split, settings, outside)
    described = restricted(obs, present)
    rows = np.arange(len(obs.rows), dtype=np.int64)
    loose = descriptive_settings(settings)
    found: SearchResult | None = None
    combos: tuple[Combination, ...] = ()
    chance: Placebo | None = None
    if present:
        found = search(described, obs.days, loose)
        combos = combinations(described, rows, found)
        chance = placebo(described, obs.days, loose, found)
    return Description(
        obs=obs,
        described=described,
        split=split,
        missing_horizons=missing,
        availability=items,
        families=families(obs, items),
        dimensions=dimensions(obs),
        cross=cross_known(obs),
        alignment=alignment(obs),
        effects=effects(described, rows, settings) if present else (),
        search=found,
        combinations=combos,
        dependencies=dependencies(obs, rows, settings.descriptive.min_dependency_bars),
        placebo=chance,
    )
