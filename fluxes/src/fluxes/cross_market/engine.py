"""Cross-market mapping v1 (spec 4.7): the relation between the FederGEX underlyings (SPX, SPY) and the
ES/MES futures, measured, never assumed (docs/formulas/cross_market_v1.md).

* A pair: a NEW FederGEX response (freshness FRAIS: its content changed) of the regular session gives its
  spot S at the provider's snapshot time T (``timestamp``). For each ES symbol followed, it is paired with
  the last trade at or before T - lag (source time of the exchange), when that trade is at most
  ``es_max_age`` old and its bar complete. Both times come from outside the PC: its clock never enters.
* The relation: ratio R = ES / S (the futures price is the index carried to expiry: multiplicative) and
  basis B = ES - S in ES points, per channel and per ES symbol (a roll starts a new series).
* The window: the pairs of the last ``window`` minutes (snapshot times, [t - window, t)). With n >= 1/q
  pairs, k = floor(q n) are set aside at each end: the ratio interval [R(k+1), R(n-k)] keeps the central
  1 - 2q of them; fewer pairs: NON_MESURE.
* A level L of the channel is never copied onto ES: its zone is [L x R_low, L x R_high] widened outward to
  the symbol's tick grid, centre L x R_median on the grid, uncertainty the half-width. REJETE when the
  uncertainty exceeds half the spacing of the provider's strikes around L, in ES points: the zone could
  then belong to the neighbouring strike.
* Diagnostics, reported, never applied: coverage one step ahead (each new pair against the window before
  it, nominal (n - 2k - 1) / (n + 1)), error of the centre, dispersion of the basis for each candidate lag,
  direct SPY / SPX ratio of snapshots close in provider time.

Pure: time is an input, no clock is read.
"""

from __future__ import annotations

import bisect
import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from itertools import pairwise
from statistics import median
from typing import Final
from zoneinfo import ZoneInfo

from fluxes.config.models import CrossMarketSettings
from fluxes.contracts.options import OptionsExposureSnapshot
from fluxes.core.instruments import InstrumentSpec
from fluxes.core.time import NS_PER_MS, NS_PER_S, datetime_to_ns, ns_to_zone
from fluxes.normalization.federgex_monitor import Freshness, MonitorSettings, SnapshotObservation
from fluxes.options.inputs import number
from fluxes.orderflow.bars import FlowBar

FORMULA_ID: Final = "cross_market_v1"
VALIDATION: Final = "NON VALIDÉ STATISTIQUEMENT"
MINUTE_NS: Final = 60 * NS_PER_S
SPX: Final = "SPX"
SPY: Final = "SPY"
SPOT: Final = "spot"
SPOT_METRIC: Final = "underlying.spot"
LEVELS: Final = (
    ("zero_gamma", "gamma.zero_gamma"),
    ("majeur_positif", "gamma.major_positive_vol"),
    ("majeur_negatif", "gamma.major_negative_vol"),
)
LABELS: Final = {
    SPOT: "spot",
    "zero_gamma": "zéro gamma",
    "majeur_positif": "niveau gamma positif majeur",
    "majeur_negatif": "niveau gamma négatif majeur",
}
OK: Final = "OK"
REJECTED: Final = "REJETE"
NOT_MEASURED: Final = "NON_MESURE"
STATUSES: Final = (OK, REJECTED, NOT_MEASURED)
UNDETERMINED: Final = "INDETERMINE"
ABOVE: Final = "AU_DESSUS"
INSIDE: Final = "DANS_LA_ZONE"
BELOW: Final = "AU_DESSOUS"
CONTEXT_NAMES: Final = (
    "intermarche_correspondance",
    "intermarche_es_zero_gamma",
    "intermarche_es_majeur_positif",
    "intermarche_es_majeur_negatif",
)
KEEP_NS: Final = 10 * MINUTE_NS
"""ES trades and incomplete bars kept per symbol: far more than a bar plus the receipt delay of a response."""
NO_TRADE: Final = "aucune transaction ES avant l'heure visée"
OLD_TRADE: Final = "dernière transaction ES trop ancienne à l'heure visée"
BROKEN_BAR: Final = "barre ES incomplète à l'heure visée"
NO_BAR: Final = "symbole ES sans barre close"
LATE: Final = "réponse lue après la clôture de sa journée"
_USABLE: Final = frozenset({Freshness.FRAIS, Freshness.INCHANGE})
_EPS: Final = 1e-9

Context = tuple[tuple[str, str], ...]


def context_values() -> dict[str, frozenset[str]]:
    """Every known value each condition of ``CONTEXT_NAMES`` can take (INDETERMINE aside)."""
    return {
        CONTEXT_NAMES[0]: frozenset(STATUSES),
        **{name: frozenset({ABOVE, INSIDE, BELOW}) for name in CONTEXT_NAMES[1:]},
    }


def absent_context() -> Context:
    """The conditions when nothing can be said (engine stopped, no response of the context channel...)."""
    return ((CONTEXT_NAMES[0], NOT_MEASURED), *((name, UNDETERMINED) for name in CONTEXT_NAMES[1:]))


def _fr(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def min_pairs(quantile: float) -> int:
    """Pairs needed for at least one to be set aside at each end of the interval: n >= 1 / q."""
    return math.ceil(1.0 / quantile - _EPS)


def strike_spacing(strikes: Sequence[float], level: float) -> float | None:
    """Spacing of the provider's strikes around ``level`` (channel unit): the gap between the two strikes
    around it; on a strike, the smaller gap beside it. None outside the strikes (no grid there)."""
    if len(strikes) < 2 or level < strikes[0] or level > strikes[-1]:
        return None
    i = bisect.bisect_left(strikes, level)
    if strikes[i] != level:
        return strikes[i] - strikes[i - 1]
    gaps = [strikes[j + 1] - strikes[j] for j in (i - 1, i) if j >= 0 and j + 1 < len(strikes)]
    return min(gaps)


def tick_of(spec: InstrumentSpec) -> float:
    if spec.tick_size is None:
        raise ValueError(f"{spec.root} : pas de grille de cotation")
    return float(spec.tick_size)


# ======================================================================================= records
@dataclass(frozen=True, slots=True)
class Level:
    """A price of the channel given by the provider (its spot or one of its levels)."""

    name: str
    value: float | None
    reason: str | None
    """Why there is no value."""
    spacing: float | None
    """Spacing of the provider's strikes around the value (channel unit); None outside the strikes."""


@dataclass(frozen=True, slots=True)
class Response:
    """What one usable FederGEX response brings to the mapping."""

    channel: str
    recv_ns: int
    provider_ns: int | None
    fresh: bool
    """FRAIS: its content changed. Only those make pairs (an unchanged spot has no new time)."""
    spot: Level
    levels: tuple[Level, ...]
    ref: str | None


@dataclass(frozen=True, slots=True)
class Estimate:
    """The ratio ES / channel over one window."""

    pairs: int
    set_aside: int
    """k: pairs set aside at each end of the interval."""
    low: float
    median: float
    high: float
    basis: float
    """Median basis ES - channel of the window's pairs, ES points."""

    @property
    def nominal(self) -> float:
        """Probability that the ratio of a NEW pair falls inside, were the pairs exchangeable."""
        return (self.pairs - 2 * self.set_aside - 1) / (self.pairs + 1)


def estimate(ratios: Sequence[float], bases: Sequence[float], quantile: float) -> Estimate | None:
    n = len(ratios)
    k = math.floor(quantile * n + _EPS)
    if k < 1:
        return None
    ordered = sorted(ratios)
    return Estimate(n, k, ordered[k], float(median(ordered)), ordered[n - 1 - k], float(median(bases)))


@dataclass(frozen=True, slots=True)
class Mapped:
    """A price of the channel carried onto the ES grid of one symbol: never a copy of it."""

    name: str
    value: float | None
    tick: float
    low_ticks: int | None
    centre_ticks: int | None
    high_ticks: int | None
    uncertainty: float | None
    """Half-width of value x [low, high], ES points."""
    limit: float | None
    """Half the strike spacing around the value, in ES points (spacing x median ratio / 2)."""
    status: str
    reason: str | None

    def price(self, ticks: int | None) -> float | None:
        return None if ticks is None else ticks * self.tick


def map_level(level: Level, est: Estimate | None, tick: float, missing: str) -> Mapped:
    """``missing``: why there is no estimate, shown when ``est`` is None."""
    value = level.value
    if value is None:
        why = level.reason or "valeur absente"
        return Mapped(level.name, None, tick, None, None, None, None, None, NOT_MEASURED, why)
    if est is None:
        return Mapped(level.name, value, tick, None, None, None, None, None, NOT_MEASURED, missing)
    low, high = value * est.low, value * est.high
    uncertainty = (high - low) / 2
    grid = (math.floor(low / tick + _EPS), round(value * est.median / tick), math.ceil(high / tick - _EPS))
    if level.spacing is None:
        why = "hors des strikes fournis : aucun écart entre strikes autour de lui"
        return Mapped(level.name, value, tick, *grid, uncertainty, None, NOT_MEASURED, why)
    limit = level.spacing * est.median / 2
    if uncertainty > limit:
        why = (
            f"incertitude {_fr(uncertainty)} > {_fr(limit)} point(s) ES, moitié de l'écart de "
            f"{_fr(level.spacing)} entre les strikes autour de lui"
        )
        return Mapped(level.name, value, tick, *grid, uncertainty, limit, REJECTED, why)
    return Mapped(level.name, value, tick, *grid, uncertainty, limit, OK, None)


def position(price_ticks: int | None, mapped: Mapped) -> str:
    """Where an ES price stands against a mapped zone; INDETERMINE unless the mapping is OK."""
    low, high = mapped.low_ticks, mapped.high_ticks
    if price_ticks is None or mapped.status != OK or low is None or high is None:
        return UNDETERMINED
    if price_ticks > high:
        return ABOVE
    if price_ticks < low:
        return BELOW
    return INSIDE


@dataclass(frozen=True, slots=True)
class Pair:
    """One new response of a channel and the ES price of one symbol at its snapshot time."""

    response: Response
    symbol: str
    provider_ns: int
    spot: float
    target_ns: int
    """Snapshot time - lag: the ES time sought."""
    es_ns: int
    """Source time of the ES trade used (at or before ``target_ns``)."""
    es_ticks: int
    es_price: float
    by_lag: tuple[float | None, ...]
    """Basis at each candidate lag (settings order); None where no usable ES trade."""
    covered: bool | None
    """One step ahead: was the ES price inside the zone of the spot given by the window BEFORE this pair?
    None when that window gave no interval."""
    nominal: float | None
    """Nominal coverage of that window."""
    centre_error_ticks: int | None

    @property
    def ratio(self) -> float:
        return self.es_price / self.spot

    @property
    def basis(self) -> float:
        return self.es_price - self.spot

    @property
    def es_age_ms(self) -> float:
        return (self.target_ns - self.es_ns) / NS_PER_MS


@dataclass(frozen=True, slots=True)
class CrossMinute:
    """One minute of the regular session for one channel and one ES symbol."""

    channel: str
    symbol: str
    day: date
    start_ns: int
    pairs: int
    """Pairs whose snapshot time is in the minute."""
    basis: float | None
    """Median basis of those pairs, ES points."""
    window_pairs: int
    estimate: Estimate | None
    """The window ending with the minute (snapshot times before its end)."""
    spot: Mapped
    """The spot of the window's last pair, mapped by that window."""
    levels: tuple[Mapped, ...]
    """The levels of that same response, mapped by that window."""
    response_ref: str | None
    """Raw archive record of that response (its justifying data)."""

    @property
    def status(self) -> str:
        return self.spot.status


@dataclass(frozen=True, slots=True)
class LagDispersion:
    lag_s: float
    steps: int
    """Successive pairs (at most the maximum age apart) where both bases exist at this lag."""
    dispersion: float | None
    """Median absolute difference of successive bases, ES points."""


def _successive(pairs: Sequence[Pair], k: int, max_step_ns: int) -> list[float]:
    out: list[float] = []
    for a, b in pairwise(pairs):
        x, y = a.by_lag[k], b.by_lag[k]
        if x is not None and y is not None and b.provider_ns - a.provider_ns <= max_step_ns:
            out.append(abs(y - x))
    return out


def lag_dispersions(
    pairs: Sequence[Pair], lags_s: Sequence[float], max_step_ns: int
) -> tuple[LagDispersion, ...]:
    out: list[LagDispersion] = []
    for k, lag in enumerate(lags_s):
        diffs = _successive(pairs, k, max_step_ns)
        out.append(LagDispersion(lag, len(diffs), float(median(diffs)) if diffs else None))
    return tuple(out)


@dataclass(frozen=True, slots=True)
class CrossDay:
    """One session of one channel and one ES symbol, closed."""

    channel: str
    symbol: str
    day: date
    fresh: int
    """New responses of the session offered to this symbol."""
    pairs: tuple[Pair, ...]
    skipped: tuple[tuple[str, int], ...]
    """Offered responses left without a pair, by reason."""
    minutes: tuple[CrossMinute, ...]
    lags: tuple[LagDispersion, ...]
    lag_s: float
    """The configured lag."""

    @property
    def best_lag(self) -> LagDispersion | None:
        """The lag of smallest dispersion (the smallest lag in absolute value on a tie)."""
        ranked = [(d.dispersion, abs(d.lag_s), d.lag_s, d) for d in self.lags if d.dispersion is not None]
        return min(ranked, key=lambda r: r[:3])[3] if ranked else None

    @property
    def configured(self) -> LagDispersion | None:
        return next((d for d in self.lags if d.lag_s == self.lag_s), None)

    def coverage(self) -> tuple[int, int, float | None]:
        """Pairs inside the previous window's zone, pairs evaluated, mean nominal coverage."""
        nominals = [p.nominal for p in self.pairs if p.covered is not None and p.nominal is not None]
        inside = sum(1 for p in self.pairs if p.covered and p.nominal is not None)
        return inside, len(nominals), sum(nominals) / len(nominals) if nominals else None

    def statuses(self) -> Counter[str]:
        return Counter(minute.status for minute in self.minutes)


@dataclass(frozen=True, slots=True)
class SpySpxDay:
    """Direct SPY / SPX ratio of one session: new snapshots of both close in provider time."""

    day: date
    max_gap_ms: float
    """Largest gap between the snapshot times of a matched SPY and SPX pair (settings)."""
    spx_points: int
    spy_points: int
    ratios: tuple[float, ...]
    """SPY / SPX of each SPY snapshot matched with the nearest SPX one, in time order."""
    gaps_ms: tuple[float, ...]


@dataclass(slots=True)
class CrossStep:
    minutes: list[CrossMinute] = field(default_factory=list)
    days: list[CrossDay] = field(default_factory=list)
    spy_spx: list[SpySpxDay] = field(default_factory=list)
    context: Context = ()


# ======================================================================================= state
class _Trades:
    """Recent ES trades of one symbol by source time (a late trade is inserted in order)."""

    def __init__(self) -> None:
        self.times: list[int] = []
        self.ticks: list[int] = []
        self._check_at = 1024

    def add(self, ts_ns: int, price_ticks: int) -> None:
        if self.times and ts_ns < self.times[-1]:
            i = bisect.bisect_right(self.times, ts_ns)
            self.times.insert(i, ts_ns)
            self.ticks.insert(i, price_ticks)
        else:
            self.times.append(ts_ns)
            self.ticks.append(price_ticks)
        if len(self.times) >= self._check_at:  # amortised: the list doubles between two prunes
            cut = bisect.bisect_left(self.times, self.times[-1] - KEEP_NS)
            del self.times[:cut]
            del self.ticks[:cut]
            self._check_at = 2 * len(self.times) + 1024

    def last_at_or_before(self, ts_ns: int) -> tuple[int, int] | None:
        i = bisect.bisect_right(self.times, ts_ns) - 1
        return (self.times[i], self.ticks[i]) if i >= 0 else None


class _Gaps:
    """Periods of the incomplete bars of one symbol (some trades may be missing there)."""

    def __init__(self) -> None:
        self.starts: list[int] = []
        self.ends: list[int] = []

    def add(self, start_ns: int, end_ns: int) -> None:
        i = bisect.bisect_right(self.starts, start_ns)
        self.starts.insert(i, start_ns)
        self.ends.insert(i, end_ns)
        cut = bisect.bisect_left(self.ends, self.ends[-1] - KEEP_NS)
        if cut > 64:
            del self.starts[:cut]
            del self.ends[:cut]

    def covers(self, ts_ns: int) -> bool:
        i = bisect.bisect_right(self.starts, ts_ns) - 1
        return i >= 0 and ts_ns < self.ends[i]


@dataclass(slots=True)
class _Series:
    """The pairs of one channel and one ES symbol during one session."""

    channel: str
    symbol: str
    day: date
    session_end_ns: int
    times: list[int] = field(default_factory=list)
    pairs: list[Pair] = field(default_factory=list)
    fresh: int = 0
    skipped: Counter[str] = field(default_factory=Counter)
    minutes: list[CrossMinute] = field(default_factory=list)
    next_minute_ns: int | None = None
    """Start of the first minute not yet closed."""

    def add(self, pair: Pair) -> None:
        i = bisect.bisect_right(self.times, pair.provider_ns)
        self.times.insert(i, pair.provider_ns)
        self.pairs.insert(i, pair)
        if self.next_minute_ns is None:
            self.next_minute_ns = pair.provider_ns - pair.provider_ns % MINUTE_NS

    def between(self, start_ns: int, end_ns: int) -> list[Pair]:
        """Pairs whose snapshot time is in [start, end)."""
        return self.pairs[bisect.bisect_left(self.times, start_ns) : bisect.bisect_left(self.times, end_ns)]


class _SpySpx:
    """New SPX and SPY snapshots of the session under way, matched when it ends."""

    def __init__(self, max_gap_ns: int, zone: str) -> None:
        self.max_gap_ns = max_gap_ns
        self.zone = zone
        self.day: date | None = None
        self.times: dict[str, list[int]] = {SPX: [], SPY: []}
        self.spots: dict[str, list[float]] = {SPX: [], SPY: []}

    def add(self, channel: str, provider_ns: int, spot: float) -> list[SpySpxDay]:
        if channel not in self.times:
            return []
        day = ns_to_zone(provider_ns, self.zone).date()
        out = self.close() if self.day is not None and day != self.day else []
        self.day = day
        times, spots = self.times[channel], self.spots[channel]
        i = bisect.bisect_right(times, provider_ns)
        times.insert(i, provider_ns)
        spots.insert(i, spot)
        return out

    def _nearest(self, ts_ns: int) -> int | None:
        times = self.times[SPX]
        i = bisect.bisect_left(times, ts_ns)
        near = [j for j in (i - 1, i) if 0 <= j < len(times)]
        return min(near, key=lambda j: (abs(times[j] - ts_ns), j), default=None)

    def close(self) -> list[SpySpxDay]:
        day, spx, spy = self.day, self.times[SPX], self.times[SPY]
        out: list[SpySpxDay] = []
        if day is not None and spx and spy:
            ratios: list[float] = []
            gaps: list[float] = []
            for t, spot in zip(spy, self.spots[SPY], strict=True):
                j = self._nearest(t)
                if j is not None and abs(spx[j] - t) <= self.max_gap_ns:
                    ratios.append(spot / self.spots[SPX][j])
                    gaps.append(abs(spx[j] - t) / NS_PER_MS)
            out.append(
                SpySpxDay(day, self.max_gap_ns / NS_PER_MS, len(spx), len(spy), tuple(ratios), tuple(gaps))
            )
        self.day = None
        self.times = {SPX: [], SPY: []}
        self.spots = {SPX: [], SPY: []}
        return out


# ======================================================================================= engine
class CrossMarketEngine:
    """Feed it the ES trades (``on_trade``), the FederGEX observations (``on_observation``) and the closed
    ES bars (``on_bar``), in the order the information was known; ``finish`` at the end of the stream."""

    def __init__(self, settings: CrossMarketSettings, monitor: MonitorSettings) -> None:
        self.settings = settings
        self.monitor = monitor
        self.lag_ns = round(settings.lag_seconds * NS_PER_S)
        self.lags_ns = tuple(round(lag * NS_PER_S) for lag in settings.lag_candidates_seconds)
        self.max_age_ns = round(settings.es_max_age_seconds * NS_PER_S)
        self.window_ns = settings.window_minutes * MINUTE_NS
        self.after_ns = max(0, -min(self.lags_ns), -self.lag_ns)
        """ES time needed after a snapshot time before its pair is made (negative lags look after it)."""
        self.slack_ns = monitor.max_age_ns + self.after_ns + NS_PER_S
        """A minute (a session) is closed this long after its end: every usable response of it is then
        read (at most the maximum age old at receipt) and paired; 1 s more for the clocks' offset."""
        self.min_pairs = min_pairs(settings.quantile)
        self.context_names = CONTEXT_NAMES
        self.trades: dict[str, _Trades] = {}
        self.gaps: dict[str, _Gaps] = {}
        self.ticks: dict[str, float] = {}
        self.last_end: dict[str, int] = {}
        self.pending: dict[str, list[tuple[int, Response]]] = {}
        self.series: dict[tuple[str, str], _Series] = {}
        self.closed: set[tuple[str, str, date]] = set()
        self.last_usable: dict[str, Response] = {}
        self.skipped: Counter[tuple[str, str]] = Counter()
        """Responses that made no pair at all, by channel and reason."""
        self.fresh: Counter[str] = Counter()
        """New responses of the session with a usable spot, by channel."""
        self.spy_spx = _SpySpx(round(settings.spy_spx_max_gap_seconds * NS_PER_S), monitor.session_timezone)

    # ------------------------------------------------------------------ inputs
    def on_trade(self, symbol: str, ts_ns: int, price_ticks: int) -> None:
        trades = self.trades.get(symbol)
        if trades is None:
            trades = self.trades[symbol] = _Trades()
        trades.add(ts_ns, price_ticks)

    def on_observation(self, obs: SnapshotObservation) -> CrossStep:
        step = CrossStep()
        channel, snapshot = obs.channel, obs.snapshot
        if obs.freshness not in _USABLE or snapshot is None:
            self.skipped[(channel, f"réponse {obs.freshness.value}")] += 1
            self.last_usable.pop(channel, None)  # its last word is not usable: no context from before it
            return step
        response = self._response(obs, snapshot)
        self.last_usable[channel] = response
        provider_ns, spot = response.provider_ns, response.spot.value
        if not response.fresh:
            why = "réponse INCHANGE : même contenu, son spot n'a pas d'heure nouvelle"
        elif provider_ns is None:
            why = "heure du snapshot absente"
        elif not self.monitor.in_session(provider_ns):
            why = "heure du snapshot hors séance"
        elif spot is None or spot <= 0:
            why = "spot absent"
        else:
            why = ""
        if why or provider_ns is None or spot is None:
            self.skipped[(channel, why)] += 1
            return step
        self.fresh[channel] += 1
        step.spy_spx.extend(self.spy_spx.add(channel, provider_ns, spot))
        if not self.trades:
            self.skipped[(channel, "aucune transaction ES reçue")] += 1
            return step
        for symbol in sorted(self.trades):
            self.pending.setdefault(symbol, []).append((provider_ns, response))
        return step

    def on_bar(self, bar: FlowBar, spec: InstrumentSpec) -> CrossStep:
        """A closed ES bar: the pairs it completes, the minutes and sessions it closes, its context."""
        step = CrossStep()
        symbol = bar.symbol
        self.ticks[symbol] = tick_of(spec)
        self.last_end[symbol] = max(self.last_end.get(symbol, bar.end_ns), bar.end_ns)
        if bar.price_gaps():
            gaps = self.gaps.get(symbol)
            if gaps is None:
                gaps = self.gaps[symbol] = _Gaps()
            gaps.add(bar.start_ns, bar.end_ns)
        self._resolve(symbol, bar.end_ns, step)
        for key in sorted(k for k in self.series if k[1] == symbol):
            series = self.series[key]
            self._close_minutes(series, bar.end_ns - self.slack_ns, step)
            if bar.end_ns >= series.session_end_ns + self.slack_ns:
                self._close_minutes(series, series.session_end_ns, step)
                self._close_day(series, step)
        step.context = self.context(bar)
        return step

    def finish(self) -> CrossStep:
        """End of the stream: every waiting response is paired with what was received, the sessions
        under way are closed as far as the ES stream went."""
        step = CrossStep()
        for symbol in sorted(self.pending):
            self._resolve(symbol, None, step)
        for key in sorted(self.series):
            series = self.series[key]
            end = min(series.session_end_ns, self.last_end.get(series.symbol, series.session_end_ns))
            self._close_minutes(series, end, step)
            self._close_day(series, step)
        step.spy_spx.extend(self.spy_spx.close())
        return step

    # ------------------------------------------------------------------ context
    def context(self, bar: FlowBar) -> Context:
        """Conditions at the end of ``bar``: the mapping of the context channel's spot (OK, REJETE,
        NON_MESURE), then where the bar's close stands against its mapped levels. Only from the last
        response of that channel, when it is usable (FRAIS or INCHANGE) and was received at most the
        maximum age before the end of the bar (PC clock), within the regular session."""
        names = self.context_names
        missing = absent_context()
        tick = self.ticks.get(bar.symbol)
        response = self.last_usable.get(self.settings.context_channel)
        if (
            tick is None
            or response is None
            or not self.monitor.in_session(bar.end_ns - 1)
            or response.recv_ns < bar.end_ns - self.monitor.max_age_ns
        ):
            return missing
        series = self.series.get((self.settings.context_channel, bar.symbol))
        window = series.between(bar.end_ns - self.window_ns, bar.end_ns) if series is not None else []
        est, why = self._estimate(window)
        spot = map_level(response.spot, est, tick, why)
        levels = [map_level(level, est, tick, why) for level in response.levels]
        positions = (position(bar.close_ticks, mapped) for mapped in levels)
        return ((names[0], spot.status), *zip(names[1:], positions, strict=True))

    # ------------------------------------------------------------------ internals
    def _response(self, obs: SnapshotObservation, snapshot: OptionsExposureSnapshot) -> Response:
        strikes = [s.strike for s in snapshot.strikes]

        def level(name: str, metric: str) -> Level:
            value, why = number(snapshot.metrics, metric)
            return Level(name, value, why, None if value is None else strike_spacing(strikes, value))

        return Response(
            channel=obs.channel,
            recv_ns=obs.ts_recv_ns,
            provider_ns=snapshot.header.ts_source_ns,
            fresh=obs.freshness is Freshness.FRAIS,
            spot=level(SPOT, SPOT_METRIC),
            levels=tuple(level(name, metric) for name, metric in LEVELS),
            ref=snapshot.header.raw_ref,
        )

    def _estimate(self, window: Sequence[Pair]) -> tuple[Estimate | None, str]:
        found = estimate([p.ratio for p in window], [p.basis for p in window], self.settings.quantile)
        why = (
            f"{len(window)} paire(s) dans la fenêtre de {self.settings.window_minutes} min, il en faut au "
            f"moins {self.min_pairs}"
        )
        return found, why

    def _day(self, ts_ns: int) -> date:
        return ns_to_zone(ts_ns, self.monitor.session_timezone).date()

    def _session_end(self, day: date) -> int:
        zone = ZoneInfo(self.monitor.session_timezone)
        return datetime_to_ns(datetime.combine(day, self.monitor.session_end, tzinfo=zone))

    def _trade_at(self, symbol: str, target_ns: int) -> tuple[tuple[int, int] | None, str]:
        trades = self.trades.get(symbol)
        found = trades.last_at_or_before(target_ns) if trades is not None else None
        if found is None:
            return None, NO_TRADE
        if target_ns - found[0] > self.max_age_ns:
            return None, OLD_TRADE
        gaps = self.gaps.get(symbol)
        if gaps is not None and (gaps.covers(target_ns) or gaps.covers(found[0])):
            return None, BROKEN_BAR
        return found, ""

    def _resolve(self, symbol: str, now_ns: int | None, step: CrossStep) -> None:
        """Pair the waiting responses whose ES time is past (all of them when ``now_ns`` is None)."""
        queue = self.pending.get(symbol)
        if not queue:
            return
        waiting: list[tuple[int, Response]] = []
        for provider_ns, response in queue:
            if now_ns is not None and provider_ns + self.after_ns > now_ns:
                waiting.append((provider_ns, response))
            else:
                self._pair(symbol, provider_ns, response, step)
        self.pending[symbol] = waiting

    def _series_of(self, channel: str, symbol: str, day: date, step: CrossStep) -> _Series | None:
        if (channel, symbol, day) in self.closed:
            return None
        series = self.series.get((channel, symbol))
        if series is not None and series.day != day:
            end = min(series.session_end_ns, self.last_end.get(symbol, series.session_end_ns))
            self._close_minutes(series, end, step)
            self._close_day(series, step)
            series = None
        if series is None:
            series = self.series[(channel, symbol)] = _Series(channel, symbol, day, self._session_end(day))
        return series

    def _pair(self, symbol: str, provider_ns: int, response: Response, step: CrossStep) -> None:
        spot = response.spot.value
        if spot is None:  # never waiting: refused by on_observation
            return
        series = self._series_of(response.channel, symbol, self._day(provider_ns), step)
        if series is None:
            self.skipped[(response.channel, LATE)] += 1
            return
        series.fresh += 1
        tick = self.ticks.get(symbol)
        if tick is None:
            series.skipped[NO_BAR] += 1
            return
        target = provider_ns - self.lag_ns
        found, why = self._trade_at(symbol, target)
        if found is None:
            series.skipped[why] += 1
            return
        es_ns, es_ticks = found
        by_lag: list[float | None] = []
        for lag in self.lags_ns:
            at, _ = self._trade_at(symbol, provider_ns - lag)
            by_lag.append(None if at is None else at[1] * tick - spot)
        est, _ = self._estimate(series.between(provider_ns - self.window_ns, provider_ns))
        covered: bool | None = None
        error: int | None = None
        if est is not None:
            zone = map_level(response.spot, est, tick, "")
            if zone.low_ticks is not None and zone.high_ticks is not None and zone.centre_ticks is not None:
                covered = zone.low_ticks <= es_ticks <= zone.high_ticks
                error = abs(es_ticks - zone.centre_ticks)
        series.add(
            Pair(
                response=response,
                symbol=symbol,
                provider_ns=provider_ns,
                spot=spot,
                target_ns=target,
                es_ns=es_ns,
                es_ticks=es_ticks,
                es_price=es_ticks * tick,
                by_lag=tuple(by_lag),
                covered=covered,
                nominal=None if est is None else est.nominal,
                centre_error_ticks=error,
            )
        )

    def _close_minutes(self, series: _Series, until_ns: int, step: CrossStep) -> None:
        """Close the minutes of ``series`` that end at or before ``until_ns`` (never after the session)."""
        last = min(until_ns, series.session_end_ns)
        while series.next_minute_ns is not None and series.next_minute_ns + MINUTE_NS <= last:
            minute = self._minute(series, series.next_minute_ns)
            series.minutes.append(minute)
            step.minutes.append(minute)
            series.next_minute_ns += MINUTE_NS

    def _minute(self, series: _Series, start_ns: int) -> CrossMinute:
        end = start_ns + MINUTE_NS
        inside = series.between(start_ns, end)
        window = series.between(end - self.window_ns, end)
        est, why = self._estimate(window)
        tick = self.ticks.get(series.symbol, 1.0)
        ref: str | None = None
        if window:
            last = window[-1].response
            ref = last.ref
            spot = map_level(last.spot, est, tick, why)
            levels = tuple(map_level(level, est, tick, why) for level in last.levels)
        else:
            none = "aucune paire dans la fenêtre"
            spot = Mapped(SPOT, None, tick, None, None, None, None, None, NOT_MEASURED, none)
            levels = ()
        return CrossMinute(
            channel=series.channel,
            symbol=series.symbol,
            day=series.day,
            start_ns=start_ns,
            pairs=len(inside),
            basis=float(median(p.basis for p in inside)) if inside else None,
            window_pairs=len(window),
            estimate=est,
            spot=spot,
            levels=levels,
            response_ref=ref,
        )

    def _close_day(self, series: _Series, step: CrossStep) -> None:
        step.days.append(
            CrossDay(
                channel=series.channel,
                symbol=series.symbol,
                day=series.day,
                fresh=series.fresh,
                pairs=tuple(series.pairs),
                skipped=tuple(sorted(series.skipped.items())),
                minutes=tuple(series.minutes),
                lags=lag_dispersions(
                    series.pairs, self.settings.lag_candidates_seconds, self.monitor.max_age_ns
                ),
                lag_s=self.settings.lag_seconds,
            )
        )
        self.closed.add((series.channel, series.symbol, series.day))
        del self.series[(series.channel, series.symbol)]
