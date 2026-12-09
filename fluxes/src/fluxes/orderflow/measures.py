"""Measures of the order-flow analysis taken from the raw content of a bar (docs/formulas/orderflow_v1.md,
sections 15 to 26). Pure functions: no threshold is applied here, nothing is estimated, no clock is read.

* per-second aggregates of the trade tape, and the window of a few seconds with the most aggressive
  volume of one side;
* aggressive runs: consecutive trades of one aggressor side, each close in time to the previous one,
  whose price never moves back; inside each run, the fastest crossing of price levels;
* displayed depth near the best price in each snapshot of the platform's book, and its variation;
* concentration of the displayed book: largest level, its share, Herfindahl index;
* volume profile of a session and its high and low volume zones.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from fluxes.orderflow.bars import BookSample, FootprintLevel, TradeTape
from fluxes.orderflow.book import Level

NS_PER_S = 1_000_000_000


# ------------------------------------------------------------------------------------- trade tape
@dataclass(frozen=True, slots=True)
class SecondFlow:
    """The trades of one source second, in contracts and ticks."""

    second: int
    """Unix second of the source time."""
    trades: int
    buy: int
    """Aggressive buy volume (buyers lifted the offer)."""
    sell: int
    unknown: int
    first: int
    """Price of the first trade received in the second."""
    last: int
    high: int
    low: int


def seconds(tape: TradeTape) -> list[SecondFlow]:
    """Per-second aggregates of a tape, by source second (trades in the order received)."""
    acc: dict[int, list[int]] = {}
    for ns, price, size, side in zip(tape.ns, tape.price, tape.size, tape.side, strict=True):
        second = ns // NS_PER_S
        row = acc.get(second)
        if row is None:
            row = acc[second] = [0, 0, 0, 0, price, price, price, price]
        row[0] += 1
        if side > 0:
            row[1] += size
        elif side < 0:
            row[2] += size
        else:
            row[3] += size
        row[5] = price
        row[6] = max(row[6], price)
        row[7] = min(row[7], price)
    return [SecondFlow(second, *row) for second, row in sorted(acc.items())]


@dataclass(frozen=True, slots=True)
class WindowPeak:
    """The window of consecutive seconds with the most aggressive volume of one side."""

    start_s: int
    """First Unix second of the window."""
    seconds: int
    volume: int
    """Aggressive volume of the side in the window."""
    opposite: int
    """Aggressive volume of the other side in the window."""
    trades: int
    first: int | None
    """First and last traded prices of the window (None: no trade)."""
    last: int | None


def strongest_window(
    flows: Sequence[SecondFlow], first_s: int, last_s: int, window: int, *, buyers: bool
) -> WindowPeak | None:
    """Among the windows of ``window`` consecutive seconds inside [first_s, last_s] (both included), the one
    with the most aggressive volume of one side (buyers or sellers), the earliest on a tie. None when the
    period is shorter than the window."""
    span = last_s - first_s + 1
    if window < 1 or span < window:
        return None
    mine = [0] * span
    other = [0] * span
    count = [0] * span
    by_second: dict[int, SecondFlow] = {}
    for flow in flows:
        if first_s <= flow.second <= last_s:
            i = flow.second - first_s
            mine[i] = flow.buy if buyers else flow.sell
            other[i] = flow.sell if buyers else flow.buy
            count[i] = flow.trades
            by_second[flow.second] = flow
    best_start, best = 0, -1
    current = sum(mine[:window])
    for start in range(span - window + 1):
        if start:
            current += mine[start + window - 1] - mine[start - 1]
        if current > best:
            best_start, best = start, current
    s0 = first_s + best_start
    inside = [by_second[s] for s in range(s0, s0 + window) if s in by_second]
    return WindowPeak(
        start_s=s0,
        seconds=window,
        volume=best,
        opposite=sum(other[best_start : best_start + window]),
        trades=sum(count[best_start : best_start + window]),
        first=inside[0].first if inside else None,
        last=inside[-1].last if inside else None,
    )


@dataclass(frozen=True, slots=True)
class Crossing:
    """The fastest crossing of price levels inside one aggressive run (see ``crossings``)."""

    side: int
    """1: aggressive buyers, -1: aggressive sellers."""
    start_ns: int
    end_ns: int
    from_ticks: int
    to_ticks: int
    trades: int
    volume: int
    instants: int
    """Distinct source times among its trades (one instant = one matching event of the exchange)."""
    run_start_ns: int
    run_end_ns: int
    run_from_ticks: int
    run_to_ticks: int
    run_trades: int
    run_volume: int

    @property
    def ticks(self) -> int:
        """Price levels crossed: ticks between the first and the last price of the segment."""
        return abs(self.to_ticks - self.from_ticks)

    @property
    def duration_ns(self) -> int:
        return self.end_ns - self.start_ns


def _runs(tape: TradeTape, gap_ns: int) -> Iterable[tuple[int, int]]:
    """[start, end) index ranges of the aggressive runs of a tape (trades in the order received)."""
    n = len(tape)
    start = 0
    for i in range(1, n + 1):
        if i < n:
            side = tape.side[i]
            gap = tape.ns[i] - tape.ns[i - 1]
            move = tape.price[i] - tape.price[i - 1]
            same = (
                side != 0
                and side == tape.side[i - 1]
                and 0 <= gap <= gap_ns
                and (move >= 0 if side > 0 else move <= 0)
            )
            if same:
                continue
        if tape.side[start] != 0:
            yield start, i
        start = i


def crossings(tape: TradeTape, gap_ns: int, max_ns: int) -> list[Crossing]:
    """For each aggressive run of the tape - consecutive trades of the same aggressor side, each at most
    ``gap_ns`` (source time) after the previous one, whose price never moves back - the segment lasting at
    most ``max_ns`` that crosses the most price levels (the earliest on a tie). Runs crossing no level are
    left out. A trade without aggressor side, or dated before the previous one, ends a run."""
    out: list[Crossing] = []
    ns, price, size = tape.ns, tape.price, tape.size
    for start, end in _runs(tape, gap_ns):
        if price[end - 1] == price[start]:
            continue
        best: tuple[int, int, int] | None = None  # (ticks, i, j)
        i = start
        for j in range(start, end):
            while ns[j] - ns[i] > max_ns:
                i += 1
            ticks = abs(price[j] - price[i])
            if best is None or ticks > best[0]:
                best = (ticks, i, j)
        if best is None or best[0] == 0:
            continue
        _, i, j = best
        out.append(
            Crossing(
                side=tape.side[start],
                start_ns=ns[i],
                end_ns=ns[j],
                from_ticks=price[i],
                to_ticks=price[j],
                trades=j - i + 1,
                volume=sum(size[i : j + 1]),
                instants=len(set(ns[i : j + 1])),
                run_start_ns=ns[start],
                run_end_ns=ns[end - 1],
                run_from_ticks=price[start],
                run_to_ticks=price[end - 1],
                run_trades=end - start,
                run_volume=sum(size[start:end]),
            )
        )
    return out


# ------------------------------------------------------------------------------------- displayed book
def near_depth(levels: Sequence[Level], *, bid: bool, near_ticks: int) -> int:
    """Displayed size of one side within ``near_ticks`` of its best price (best level first)."""
    if not levels:
        return 0
    best = levels[0][0]
    return sum(size for price, size in levels if (best - price if bid else price - best) < near_ticks)


@dataclass(frozen=True, slots=True)
class DepthStats:
    """Displayed depth near the best price of one side over the snapshots of a bar, in contracts."""

    samples: int
    mean: float
    minimum: int
    minimum_at_ns: int
    """Bridge time of the first snapshot showing the minimum."""
    maximum: int
    cv: float | None
    """Coefficient of variation: population standard deviation / mean (None when the mean is 0)."""


def depth_stats(samples: Sequence[BookSample], *, bid: bool, near_ticks: int) -> DepthStats | None:
    """Near-best depth of one side in each snapshot (an empty side counts 0: nothing was displayed)."""
    if not samples:
        return None
    values = [near_depth(s.bids if bid else s.asks, bid=bid, near_ticks=near_ticks) for s in samples]
    mean = sum(values) / len(values)
    low = min(values)
    at = samples[values.index(low)].t_bridge_ns
    cv = statistics.pstdev(values) / mean if mean > 0 else None
    return DepthStats(len(values), mean, low, at, max(values), cv)


def mean_imbalance(samples: Sequence[BookSample], levels: int) -> float | None:
    """Mean depth imbalance (bid - ask) / (bid + ask) over the ``levels`` best levels of both sides (fewer
    when a side holds fewer), over the snapshots whose both sides are displayed."""
    values = []
    for s in samples:
        k = min(levels, len(s.bids), len(s.asks))
        if k <= 0:
            continue
        b = sum(size for _, size in s.bids[:k])
        a = sum(size for _, size in s.asks[:k])
        values.append((b - a) / (b + a))
    return sum(values) / len(values) if values else None


@dataclass(frozen=True, slots=True)
class Concentration:
    """How concentrated the displayed liquidity of one side is (best ``levels`` levels)."""

    levels: int
    total: int
    price_ticks: int
    """Largest displayed level (the nearest to the best price on a tie)."""
    size: int
    share: float
    """size / total."""
    hhi: float
    """Herfindahl index: sum of the squared shares of the levels (1 / levels when all are equal, 1 when
    all the liquidity is at one level)."""
    distance_ticks: int
    """Ticks between the largest level and the best price of the side."""


def concentration(levels: Sequence[Level], *, bid: bool) -> Concentration | None:
    total = sum(size for _, size in levels)
    if not levels or total <= 0:
        return None
    index = max(range(len(levels)), key=lambda i: (levels[i][1], -i))
    price, size = levels[index]
    best = levels[0][0]
    return Concentration(
        levels=len(levels),
        total=total,
        price_ticks=price,
        size=size,
        share=size / total,
        hhi=sum((s / total) ** 2 for _, s in levels),
        distance_ticks=best - price if bid else price - best,
    )


# ------------------------------------------------------------------------------------- volume profile
@dataclass(frozen=True, slots=True)
class VolumeZone:
    low_ticks: int
    high_ticks: int
    volume: int

    @property
    def ticks(self) -> int:
        """Number of prices in the zone."""
        return self.high_ticks - self.low_ticks + 1


@dataclass(frozen=True, slots=True)
class ProfileZones:
    since_ns: int
    bars: int
    incomplete_bars: int
    """Bars of the session added with trades possibly missing (their known trades are counted)."""
    low_ticks: int
    high_ticks: int
    volume: int
    poc_ticks: int
    """Price with the most volume (the highest on a tie)."""
    median: float
    """Median volume of the traded prices of the session."""
    high: tuple[VolumeZone, ...]
    low: tuple[VolumeZone, ...]


class VolumeProfile:
    """Volume per price of the bars added since the last ``reset`` (one session)."""

    def __init__(self) -> None:
        self.volume: dict[int, int] = {}
        self.since_ns: int | None = None
        self.bars = 0
        self.incomplete = 0

    def reset(self, since_ns: int) -> None:
        self.volume = {}
        self.since_ns = since_ns
        self.bars = 0
        self.incomplete = 0

    def add(self, footprint: Iterable[FootprintLevel], *, complete: bool) -> None:
        for level in footprint:
            if level.volume:
                self.volume[level.price_ticks] = self.volume.get(level.price_ticks, 0) + level.volume
        self.bars += 1
        self.incomplete += not complete

    def zones(self, high_multiple: float, low_fraction: float, min_width: int) -> ProfileZones | None:
        """High volume zones: runs of at least ``min_width`` consecutive prices whose volume is at least
        ``high_multiple`` x the median volume of the traded prices. Low volume zones: runs of at least
        ``min_width`` consecutive prices whose volume is at most ``low_fraction`` x that median (untraded
        prices count 0), with a price traded at least the median on each side: a hollow between two more
        traded areas, never a tail of the profile."""
        if not self.volume or self.since_ns is None:
            return None
        low, high = min(self.volume), max(self.volume)
        median = float(statistics.median(self.volume.values()))
        values = [self.volume.get(p, 0) for p in range(low, high + 1)]
        heavy = _zones(values, low, min_width, lambda v: v >= high_multiple * median)
        hollow = [
            zone
            for zone in _zones(values, low, min_width, lambda v: v <= low_fraction * median)
            if any(values[p - low] >= median for p in range(low, zone.low_ticks))
            and any(values[p - low] >= median for p in range(zone.high_ticks + 1, high + 1))
        ]
        poc = max(self.volume, key=lambda p: (self.volume[p], p))
        return ProfileZones(
            since_ns=self.since_ns,
            bars=self.bars,
            incomplete_bars=self.incomplete,
            low_ticks=low,
            high_ticks=high,
            volume=sum(values),
            poc_ticks=poc,
            median=median,
            high=tuple(heavy),
            low=tuple(hollow),
        )


def _zones(
    values: Sequence[int], first: int, min_width: int, test: Callable[[int], bool]
) -> list[VolumeZone]:
    out = []
    start: int | None = None
    for i in range(len(values) + 1):
        inside = i < len(values) and test(values[i])
        if inside and start is None:
            start = i
        elif not inside and start is not None:
            if i - start >= min_width:
                out.append(VolumeZone(first + start, first + i - 1, sum(values[start:i])))
            start = None
    return out


def median_or_none(values: Iterable[float]) -> float | None:
    data = [v for v in values if not math.isnan(v)]
    return float(statistics.median(data)) if data else None
