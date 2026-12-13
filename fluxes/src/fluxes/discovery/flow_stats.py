"""Statistics of the order-flow dimensions (phase 2, docs/formulas/dimensions_orderflow_v1.md).

For every variable: distribution, persistence from one bar to the next, link with the future move of
the price (close to close, in ticks: a move, not a trade result) at several horizons. For the
reactions after imbalances (dimension 13) and the divergences (dimension 14): event studies. Every
test gets

* a 95 % interval from a block bootstrap over whole sessions (the bars of one session are never
  separated: their dependence is kept);
* a p-value from a placebo that shifts the variable circularly inside each session by more than the
  horizon (same values, same clustering, same autocorrelation, link with the future broken);
* the Benjamini-Hochberg correction over every test of the report;
* its power: the smallest effect it could detect, and the sessions it would need to detect the effect
  observed if that effect were real.

Every link with the future is also tested twice more (phase 3, controls):

* time of day removed: variable and target lose their mean at the same minutes of the OTHER sessions
  (leave one session out), so that a common intraday shape (more activity and larger moves at the open
  and the close) cannot make the link on its own;
* time of day and the bar itself removed: then also their least-squares line on the bar's own price
  activity (its move for a signed target, its path in ticks for an amplitude): what the variable adds
  beyond the price of its own bar.

Numpy only. Every test draws from its own generator seeded with (seed, test number): the report is
reproducible to the last digit.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from statistics import NormalDist
from typing import Final

import numpy as np
from numpy.typing import NDArray

from fluxes.discovery.flow_dimensions import AMPLITUDE, BY_NAME, SIGNED, VARIABLES, DimensionRow

FloatArray = NDArray[np.float64]

Z_POWER: Final = NormalDist().inv_cdf(0.975) + NormalDist().inv_cdf(0.80)
"""z(0.975) + z(0.80): two-sided test at 5 %, power 80 %."""
FDR_LEVEL: Final = 0.05
MIN_BOOTSTRAP_SESSIONS: Final = 2
"""Below two sessions carrying a test, resampling the sessions always returns the same one: no
interval (rather than a zero-width one that would look certain)."""
REACTION_SOURCES: Final = ("delta_ratio", "ofi_norm", "desequilibre_10")
DIVERGENCES: Final = ("divergence_delta_prix", "divergence_profondeur_prix")
PATH_CONTROL: Final = "trajet_ticks"
"""Control of an amplitude link: the path of the bar itself in ticks (its realised activity)."""
CONTROL_TEXT: Final[Mapping[str, str]] = {
    SIGNED: "mouvement de la barre (clôture - ouverture)",
    AMPLITUDE: f"trajet de la barre (`{PATH_CONTROL}`)",
}


@dataclass(frozen=True, slots=True)
class StatsSettings:
    bar_seconds: int
    bars_per_session: int
    horizons_bars: tuple[int, ...]
    """Future horizons, in bars (the first is usually the next bar)."""
    draws: int
    seed: int
    reaction_multiple: float
    """Event of dimension 13: |X| >= multiple x median of |X| over the ``baseline_bars`` previous bars."""
    baseline_bars: int
    hour_window: int = 2
    """Time-of-day profile: mean over the bars i - window .. i + window of the other sessions."""

    def horizon_label(self, bars: int) -> str:
        seconds = bars * self.bar_seconds
        if seconds % 3600 == 0:
            text = f"{seconds // 3600} h"
        elif seconds % 60 == 0:
            text = f"{seconds // 60} min"
        else:
            text = f"{seconds} s"
        return f"{text} (barre suivante)" if bars == 1 else text


# ----------------------------------------------------------------------------------------------- grid
@dataclass(frozen=True, slots=True)
class Grid:
    """The rows of one symbol on a regular grid: one line per session, one column per bar of the
    regular session (NaN where the bar is absent or the value not measured)."""

    symbol: str
    days: tuple[date, ...]
    close: FloatArray
    """Close of the bar in ticks, NaN when its trades are incomplete."""
    open: FloatArray
    values: Mapping[str, FloatArray]


def build_grids(rows: Iterable[DimensionRow], bars_per_session: int) -> list[Grid]:
    by_symbol: dict[str, dict[date, list[DimensionRow]]] = {}
    for row in rows:
        by_symbol.setdefault(row.symbol, {}).setdefault(row.day, []).append(row)
    grids = []
    for symbol in sorted(by_symbol):
        days = tuple(sorted(by_symbol[symbol]))
        shape = (len(days), bars_per_session)
        close = np.full(shape, np.nan)
        opening = np.full(shape, np.nan)
        values = {v.name: np.full(shape, np.nan) for v in VARIABLES}
        for s, day in enumerate(days):
            for row in by_symbol[symbol][day]:
                i = row.index
                if not 0 <= i < bars_per_session:
                    continue
                if row.prices_ok and row.close_ticks is not None and row.open_ticks is not None:
                    close[s, i] = row.close_ticks
                    opening[s, i] = row.open_ticks
                for name, value in row.values.items():
                    values[name][s, i] = value
        grids.append(Grid(symbol, days, close, opening, values))
    return grids


def forward_move(grid: Grid, horizon: int) -> FloatArray:
    """close[t + h] - close[t] inside each session, NaN when either close is unknown or t + h is past
    the end of the session."""
    out = np.full(grid.close.shape, np.nan)
    if horizon < grid.close.shape[1]:
        out[:, :-horizon] = grid.close[:, horizon:] - grid.close[:, :-horizon]
    return out


# ------------------------------------------------------------------------------------------ describe
@dataclass(frozen=True, slots=True)
class Distribution:
    name: str
    bars: int
    """Bars of the regular session read (rows)."""
    measured: int
    sessions: int
    """Sessions with at least one measured value."""
    mean: float
    sd: float
    quantiles: tuple[float, float, float, float, float]
    """5 %, 25 %, 50 %, 75 %, 95 %."""
    zero_share: float
    lag1: float
    """Correlation of the variable with itself one bar later, inside each session (NaN: too few pairs)."""
    lag1_pairs: int
    missing: tuple[tuple[str, int], ...]
    """Why the value is missing, most frequent first."""


def _pearson(x: FloatArray, y: FloatArray) -> tuple[float, int]:
    ok = np.isfinite(x) & np.isfinite(y)
    n = int(ok.sum())
    if n < 3:
        return math.nan, n
    a, b = x[ok], y[ok]
    if a.std() == 0 or b.std() == 0:
        return math.nan, n
    return float(np.corrcoef(a, b)[0, 1]), n


def describe(grid: Grid, rows: Sequence[DimensionRow]) -> list[Distribution]:
    out = []
    symbol_rows = [row for row in rows if row.symbol == grid.symbol]
    for variable in VARIABLES:
        values = grid.values[variable.name]
        finite = values[np.isfinite(values)]
        reasons = Counter(row.missing[variable.name] for row in symbol_rows if variable.name in row.missing)
        lag, pairs = _pearson(values[:, :-1].ravel(), values[:, 1:].ravel())
        if finite.size:
            q = np.quantile(finite, [0.05, 0.25, 0.5, 0.75, 0.95])
            quantiles = (float(q[0]), float(q[1]), float(q[2]), float(q[3]), float(q[4]))
            mean, sd = float(finite.mean()), float(finite.std(ddof=1)) if finite.size > 1 else math.nan
            zero = float((finite == 0).mean())
        else:
            quantiles = (math.nan, math.nan, math.nan, math.nan, math.nan)
            mean = sd = zero = math.nan
        out.append(
            Distribution(
                variable.name,
                len(symbol_rows),
                int(finite.size),
                int(np.isfinite(values).any(axis=1).sum()),
                mean,
                sd,
                quantiles,
                zero,
                lag,
                pairs,
                tuple(reasons.most_common()),
            )
        )
    return out


# ------------------------------------------------------------------------------------------- tests
def average_ranks(values: FloatArray) -> FloatArray:
    """Ranks (1 = smallest, ties averaged) of the finite values, NaN kept."""
    out = np.full(values.shape, np.nan)
    ok = np.isfinite(values)
    if not ok.any():
        return out
    unique, inverse, counts = np.unique(values[ok], return_inverse=True, return_counts=True)
    ends = np.cumsum(counts)
    mean_rank = ends - (counts - 1) / 2.0
    out[ok] = mean_rank[inverse]
    del unique
    return out


def shifted_sums(x: FloatArray, y: FloatArray, shifts: NDArray[np.int64]) -> FloatArray:
    """For each shift k, the sums over the pairs (x[t - k mod n], y[t]) where both are finite: columns
    n, sum x, sum y, sum x^2, sum y^2, sum xy."""
    n = x.shape[0]
    idx = (np.arange(n)[None, :] - shifts[:, None]) % n
    xs = x[idx]
    valid = np.isfinite(xs) & np.isfinite(y)[None, :]
    a = np.where(valid, xs, 0.0)
    b = np.where(valid, np.broadcast_to(y, xs.shape), 0.0)
    return np.stack(
        [
            valid.sum(axis=1),
            a.sum(axis=1),
            b.sum(axis=1),
            (a * a).sum(axis=1),
            (b * b).sum(axis=1),
            (a * b).sum(axis=1),
        ],
        axis=1,
    ).astype(np.float64)


def _corr(sums: FloatArray) -> FloatArray:
    n, sx, sy, sxx, syy, sxy = (sums[..., i] for i in range(6))
    with np.errstate(invalid="ignore", divide="ignore"):
        den = np.sqrt((n * sxx - sx * sx) * (n * syy - sy * sy))
        return np.where(den > 0, (n * sxy - sx * sy) / den, np.nan)


def _event_mean(sums: FloatArray) -> FloatArray:
    """x in {-1, 0, 1}: x^2 = |x|, so sum xy / sum x^2 is the mean signed reaction over the events."""
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(sums[..., 3] > 0, sums[..., 5] / sums[..., 3], np.nan)


@dataclass(frozen=True, slots=True)
class _Resampled:
    observed: float
    low: float
    high: float
    p_value: float
    placebo_sessions: int


def _resample(
    x: FloatArray,
    y: FloatArray,
    horizon: int,
    draws: int,
    rng: np.random.Generator,
    *,
    event: bool,
    placebo: bool = True,
) -> _Resampled:
    """Observed statistic, bootstrap interval over sessions and circular-shift placebo p-value."""
    statistic = _event_mean if event else _corr
    sessions, n = x.shape
    zero = np.zeros(1, dtype=np.int64)
    observed_sums = np.stack([shifted_sums(x[s], y[s], zero)[0] for s in range(sessions)])
    observed = float(statistic(observed_sums.sum(axis=0)))
    if math.isnan(observed) or draws <= 0:
        return _Resampled(observed, math.nan, math.nan, math.nan, 0)
    picks = rng.integers(0, sessions, size=(draws, sessions))  # drawn in every case: same p-values
    boot = statistic(observed_sums[picks].sum(axis=1))
    boot = boot[np.isfinite(boot)]
    carrying = int((observed_sums[:, 3 if event else 0] > 0).sum())  # sessions with events / with pairs
    low, high = (
        (float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975)))
        if boot.size and carrying >= MIN_BOOTSTRAP_SESSIONS
        else (math.nan, math.nan)
    )
    shifts = np.arange(horizon + 1, n - horizon, dtype=np.int64)
    if shifts.size == 0 or not placebo:
        return _Resampled(observed, low, high, math.nan, 0)
    null_sums = np.zeros((draws, 6))
    for s in range(sessions):
        table = shifted_sums(x[s], y[s], shifts)
        null_sums += table[rng.integers(0, shifts.size, size=draws)]
    null = statistic(null_sums)
    null = null[np.isfinite(null)]
    if not null.size:
        return _Resampled(observed, low, high, math.nan, sessions)
    p = (1 + int((np.abs(null) >= abs(observed) - 1e-12).sum())) / (1 + null.size)
    return _Resampled(observed, low, high, p, sessions)


@dataclass(frozen=True, slots=True)
class Controlled:
    """A link once a control is removed: same statistic, same bootstrap over sessions, same placebo, its
    own generator (seed, test number, control)."""

    rho: float
    low: float
    high: float
    p_value: float
    pairs: int
    q_value: float = math.nan


@dataclass(frozen=True, slots=True)
class LinkTest:
    """Rank correlation of a variable with the future move (signed) or its size (amplitude)."""

    number: int
    symbol: str
    variable: str
    dimension: int
    target: str
    horizon: int
    pairs: int
    sessions: int
    independent: float
    """pairs / horizon: the number of non-overlapping windows the pairs are worth."""
    rho: float
    low: float
    high: float
    p_value: float
    q_value: float = math.nan
    min_detectable: float = math.nan
    sessions_needed: int | None = None
    """Sessions in total that would detect |rho| at 80 % power if it were real (None: rho = 0)."""
    hour: Controlled | None = None
    """The link once the time of day is removed from the variable and the target."""
    partial: Controlled | None = None
    """The link once the time of day and the bar's own price activity are removed (None: the variable is
    that control itself)."""


@dataclass(frozen=True, slots=True)
class EventTest:
    number: int
    symbol: str
    family: str
    """REACTION (dimension 13) or DIVERGENCE (14)."""
    source: str
    horizon: int
    events: int
    independent: int
    """Events kept when each must start after the window of the one before (same session)."""
    sessions: int
    mean: float
    median: float
    hit_rate: float
    sd: float
    low: float
    high: float
    p_value: float
    q_value: float = math.nan
    min_detectable: float = math.nan
    sessions_needed: int | None = None


def _window_sums(values: FloatArray, window: int) -> FloatArray:
    """Per session, the sum over the bars i - window .. i + window of that session (clipped to it)."""
    n = values.shape[1]
    cumulated = np.concatenate([np.zeros((values.shape[0], 1)), np.cumsum(values, axis=1)], axis=1)
    i = np.arange(n)
    sums: FloatArray = cumulated[:, np.minimum(i + window + 1, n)] - cumulated[:, np.maximum(i - window, 0)]
    return sums


def hour_residual(values: FloatArray, window: int) -> FloatArray:
    """The values minus their mean at the same bars of the regular session (+/- ``window`` bars) in the
    OTHER sessions (leave one session out): what the time of day alone gives is removed, without reading
    the session itself. NaN where the value is unknown or no other session has one at that time."""
    finite = np.isfinite(values)
    total = _window_sums(np.where(finite, values, 0.0), window)
    count = _window_sums(finite.astype(np.float64), window)
    other_total = total.sum(axis=0, keepdims=True) - total
    other_count = count.sum(axis=0, keepdims=True) - count
    with np.errstate(invalid="ignore", divide="ignore"):
        profile = np.where(other_count > 0, other_total / other_count, np.nan)
    return np.where(finite, values - profile, np.nan)


def residualize(values: FloatArray, control: FloatArray) -> FloatArray:
    """The values minus their least-squares line on the control, fitted over the bars where both are
    known (all sessions together); NaN where either is unknown."""
    ok = np.isfinite(values) & np.isfinite(control)
    out = np.full(values.shape, np.nan)
    if ok.sum() < 3:
        return out
    c = control[ok] - control[ok].mean()
    v = values[ok] - values[ok].mean()
    spread = float((c * c).sum())
    slope = float((c * v).sum()) / spread if spread > 0 else 0.0
    out[ok] = v - slope * c
    return out


def _controlled(x: FloatArray, y: FloatArray, horizon: int, draws: int, seed: Sequence[int]) -> Controlled:
    result = _resample(x, y, horizon, draws, np.random.default_rng(list(seed)), event=False)
    pairs = int((np.isfinite(x) & np.isfinite(y)).sum())
    return Controlled(result.observed, result.low, result.high, result.p_value, pairs)


def _sessions_with(x: FloatArray, y: FloatArray) -> int:
    return int((np.isfinite(x) & np.isfinite(y) & (x != 0)).any(axis=1).sum())


def link_test(
    number: int, grid: Grid, name: str, target: str, horizon: int, settings: StatsSettings
) -> LinkTest:
    move = forward_move(grid, horizon)
    y = np.abs(move) if target == AMPLITUDE else move
    x = average_ranks(grid.values[name])
    yr = average_ranks(y)
    rng = np.random.default_rng([settings.seed, number])
    result = _resample(x, yr, horizon, settings.draws, rng, event=False)
    pairs = int((np.isfinite(x) & np.isfinite(yr)).sum())
    sessions = int((np.isfinite(x) & np.isfinite(yr)).any(axis=1).sum())
    independent = pairs / horizon
    minimum = math.tanh(Z_POWER / math.sqrt(independent - 3)) if independent > 3 else math.nan
    needed: int | None = None
    if math.isfinite(result.observed) and result.observed != 0 and sessions:
        windows = (Z_POWER / math.atanh(min(abs(result.observed), 0.999999))) ** 2 + 3
        needed = math.ceil(windows * horizon / (pairs / sessions))
    x_hour = hour_residual(x, settings.hour_window)
    y_hour = hour_residual(yr, settings.hour_window)
    hour = _controlled(x_hour, y_hour, horizon, settings.draws, (settings.seed, number, 1))
    partial = None
    if not (target == AMPLITUDE and name == PATH_CONTROL):
        own = grid.values[PATH_CONTROL] if target == AMPLITUDE else grid.close - grid.open
        own_hour = hour_residual(average_ranks(own), settings.hour_window)
        partial = _controlled(
            residualize(x_hour, own_hour),
            residualize(y_hour, own_hour),
            horizon,
            settings.draws,
            (settings.seed, number, 2),
        )
    return LinkTest(
        number,
        grid.symbol,
        name,
        BY_NAME[name].dimension,
        target,
        horizon,
        pairs,
        sessions,
        independent,
        result.observed,
        result.low,
        result.high,
        result.p_value,
        min_detectable=minimum,
        sessions_needed=needed,
        hour=hour,
        partial=partial,
    )


def reaction_signs(values: FloatArray, multiple: float, baseline: int) -> FloatArray:
    """Dimension 13: sign of X on the bars where |X| >= multiple x median |X| of the ``baseline``
    previous measured bars of the same session (none of the session's later bars is read), 0 on the
    other measured bars, NaN where X or its reference is not known."""
    out = np.full(values.shape, np.nan)
    for s in range(values.shape[0]):
        seen: list[float] = []
        for i in range(values.shape[1]):
            v = values[s, i]
            if not math.isfinite(v):
                continue
            if len(seen) >= baseline:
                reference = float(np.median(np.abs(seen[-baseline:])))
                out[s, i] = float(np.sign(v)) if reference > 0 and abs(v) >= multiple * reference else 0.0
            seen.append(v)
    return out


def _independent(signs: FloatArray, y: FloatArray, horizon: int) -> int:
    count = 0
    for s in range(signs.shape[0]):
        free_from = -1
        for i in np.flatnonzero(np.isfinite(signs[s]) & (signs[s] != 0) & np.isfinite(y[s])).tolist():
            if i >= free_from:
                count += 1
                free_from = i + horizon
    return count


def event_test(
    number: int,
    grid: Grid,
    family: str,
    source: str,
    signs: FloatArray,
    horizon: int,
    settings: StatsSettings,
) -> EventTest:
    move = forward_move(grid, horizon)
    rng = np.random.default_rng([settings.seed, number])
    result = _resample(signs, move, horizon, settings.draws, rng, event=True)
    hit = np.isfinite(signs) & (signs != 0) & np.isfinite(move)
    reactions = (signs * move)[hit]
    events = int(reactions.size)
    independent = _independent(signs, move, horizon)
    sessions = _sessions_with(signs, move)
    sd = float(reactions.std(ddof=1)) if events > 1 else math.nan
    minimum = Z_POWER * sd / math.sqrt(independent) if independent and math.isfinite(sd) else math.nan
    needed: int | None = None
    if events and math.isfinite(sd) and result.observed and math.isfinite(result.observed) and sessions:
        target = (Z_POWER * sd / abs(result.observed)) ** 2
        needed = math.ceil(target / (independent / sessions)) if independent else None
    return EventTest(
        number,
        grid.symbol,
        family,
        source,
        horizon,
        events,
        independent,
        sessions,
        result.observed,
        float(np.median(reactions)) if events else math.nan,
        float((reactions > 0).mean()) if events else math.nan,
        sd,
        result.low,
        result.high,
        result.p_value,
        min_detectable=minimum,
        sessions_needed=needed,
    )


def benjamini_hochberg(p_values: Sequence[float]) -> list[float]:
    """q-values of the Benjamini-Hochberg procedure (NaN p-values are not tests and stay NaN)."""
    indexed = [(p, i) for i, p in enumerate(p_values) if math.isfinite(p)]
    m = len(indexed)
    out = [math.nan] * len(p_values)
    running = 1.0
    for rank, (p, i) in reversed(list(enumerate(sorted(indexed), start=1))):
        running = min(running, p * m / rank)
        out[i] = running
    return out


@dataclass(frozen=True, slots=True)
class Contemporaneous:
    """Measurement check, not a hypothesis: rank correlation with the move of the same bar."""

    symbol: str
    variable: str
    rho: float
    low: float
    high: float
    pairs: int


@dataclass(slots=True)
class StatsResult:
    grids: list[Grid]
    distributions: dict[str, list[Distribution]] = field(default_factory=dict)
    links: list[LinkTest] = field(default_factory=list)
    events: list[EventTest] = field(default_factory=list)
    contemporaneous: list[Contemporaneous] = field(default_factory=list)

    @property
    def tests(self) -> int:
        return sum(math.isfinite(t.p_value) for t in self.links) + sum(
            math.isfinite(e.p_value) for e in self.events
        )


def run_statistics(rows: Sequence[DimensionRow], settings: StatsSettings) -> StatsResult:
    grids = build_grids(rows, settings.bars_per_session)
    result = StatsResult(grids)
    number = 0
    for grid in grids:
        result.distributions[grid.symbol] = describe(grid, rows)
        same_bar = grid.close - grid.open
        for variable in VARIABLES:
            if variable.test == SIGNED:
                rng = np.random.default_rng([settings.seed, 0])
                x = average_ranks(grid.values[variable.name])
                check = _resample(
                    x, average_ranks(same_bar), 0, settings.draws, rng, event=False, placebo=False
                )
                pairs = int((np.isfinite(x) & np.isfinite(same_bar)).sum())
                result.contemporaneous.append(
                    Contemporaneous(grid.symbol, variable.name, check.observed, check.low, check.high, pairs)
                )
            if variable.test not in (SIGNED, AMPLITUDE):
                continue
            for horizon in settings.horizons_bars:
                number += 1
                result.links.append(link_test(number, grid, variable.name, variable.test, horizon, settings))
        for source in REACTION_SOURCES:
            signs = reaction_signs(grid.values[source], settings.reaction_multiple, settings.baseline_bars)
            for horizon in settings.horizons_bars:
                number += 1
                result.events.append(event_test(number, grid, "REACTION", source, signs, horizon, settings))
        for source in DIVERGENCES:
            signs = grid.values[source]
            for horizon in settings.horizons_bars:
                number += 1
                result.events.append(event_test(number, grid, "DIVERGENCE", source, signs, horizon, settings))
    q = benjamini_hochberg([t.p_value for t in result.links] + [e.p_value for e in result.events])
    result.links = [_with_q(t, q[i]) for i, t in enumerate(result.links)]
    offset = len(result.links)
    result.events = [_with_q(e, q[offset + i]) for i, e in enumerate(result.events)]
    # Each control is its own family: the same hypotheses, tested again once the control is removed.
    hour_q = benjamini_hochberg([t.hour.p_value if t.hour else math.nan for t in result.links])
    partial_q = benjamini_hochberg([t.partial.p_value if t.partial else math.nan for t in result.links])
    result.links = [
        replace(
            t,
            hour=replace(t.hour, q_value=hour_q[i]) if t.hour else None,
            partial=replace(t.partial, q_value=partial_q[i]) if t.partial else None,
        )
        for i, t in enumerate(result.links)
    ]
    return result


def _with_q[T: (LinkTest, EventTest)](test: T, q: float) -> T:
    return replace(test, q_value=q)
