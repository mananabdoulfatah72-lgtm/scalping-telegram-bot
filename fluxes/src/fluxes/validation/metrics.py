"""Statistics of a list of results (spec 5.4 and 10): a description of a sample, never a validation.

``describe`` summarises any values (moves in ticks, excursions); ``trade_stats`` the net results of
positions (win rate, average gain and loss, expectancy, profit factor); ``max_drawdown`` and
``longest_losing_streak`` a sequence of positions taken one after the other. Positions that overlap in
time are not independent: the standard error then understates the uncertainty, and a drawdown only means
something for positions that follow each other. Pure functions.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Description:
    n: int
    mean: float | None
    median: float | None
    std_error: float | None
    """Sample standard deviation / sqrt(n); None below two values."""
    positive: int
    negative: int

    @property
    def positive_share(self) -> float | None:
        return self.positive / self.n if self.n else None

    @property
    def negative_share(self) -> float | None:
        return self.negative / self.n if self.n else None


def describe(values: Sequence[int | float | Decimal]) -> Description:
    n = len(values)
    if not n:
        return Description(0, None, None, None, 0, 0)
    floats = [float(v) for v in values]
    std_error = statistics.stdev(floats) / math.sqrt(n) if n >= 2 else None
    return Description(
        n=n,
        mean=statistics.fmean(floats),
        median=float(statistics.median(floats)),
        std_error=std_error,
        positive=sum(v > 0 for v in values),
        negative=sum(v < 0 for v in values),
    )


@dataclass(frozen=True, slots=True)
class TradeStats:
    n: int
    wins: int
    losses: int
    """A result of exactly zero is neither."""
    total: Decimal
    expectancy: Decimal | None
    """Mean net result per position."""
    avg_win: Decimal | None
    avg_loss: Decimal | None
    """Mean of the losing results (negative)."""
    profit_factor: Decimal | None
    """Sum of gains / sum of losses (absolute); None without any loss: undefined, not infinite."""

    @property
    def win_rate(self) -> float | None:
        return self.wins / self.n if self.n else None


def _mean(values: Sequence[Decimal]) -> Decimal | None:
    return sum(values, Decimal(0)) / len(values) if values else None


def trade_stats(results: Sequence[Decimal]) -> TradeStats:
    gains = [r for r in results if r > 0]
    losses = [r for r in results if r < 0]
    lost = -sum(losses, Decimal(0))
    return TradeStats(
        n=len(results),
        wins=len(gains),
        losses=len(losses),
        total=sum(results, Decimal(0)),
        expectancy=_mean(results),
        avg_win=_mean(gains),
        avg_loss=_mean(losses),
        profit_factor=sum(gains, Decimal(0)) / lost if lost else None,
    )


def max_drawdown(results: Sequence[Decimal]) -> Decimal:
    """Largest fall of the running total from its highest point (>= 0), positions in the given order."""
    peak = running = worst = Decimal(0)
    for r in results:
        running += r
        peak = max(peak, running)
        worst = max(worst, peak - running)
    return worst


def longest_losing_streak(results: Sequence[Decimal]) -> int:
    longest = current = 0
    for r in results:
        current = current + 1 if r < 0 else 0
        longest = max(longest, current)
    return longest
