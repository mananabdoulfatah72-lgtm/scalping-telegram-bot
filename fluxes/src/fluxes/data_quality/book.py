"""Structural validity of a displayed order book (crossed, locked, unordered, one-sided)."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise

from fluxes.contracts.market_data import BookLevel, BookSnapshot
from fluxes.contracts.quality import QualityAssessment
from fluxes.core.enums import QualityStatus


def _strictly(levels: Sequence[BookLevel], descending: bool) -> bool:
    prices = [level.price_ticks for level in levels]
    pairs = pairwise(prices)
    return all(a > b for a, b in pairs) if descending else all(a < b for a, b in pairs)


def book_problems(bids: Sequence[BookLevel], asks: Sequence[BookLevel]) -> tuple[list[str], list[str]]:
    """Return (invalidating problems, degrading problems)."""
    invalid: list[str] = []
    degraded: list[str] = []
    if not _strictly(bids, descending=True):
        invalid.append("bid levels not strictly decreasing (duplicate or unordered prices)")
    if not _strictly(asks, descending=False):
        invalid.append("ask levels not strictly increasing (duplicate or unordered prices)")
    if bids and asks:
        best_bid, best_ask = bids[0].price_ticks, asks[0].price_ticks
        if best_bid > best_ask:
            invalid.append(f"crossed book: best bid {best_bid} > best ask {best_ask} (ticks)")
        elif best_bid == best_ask:
            degraded.append(f"locked book at {best_bid} ticks (stale side or transient state)")
    elif bids or asks:
        degraded.append("one-sided book")
    else:
        invalid.append("empty book")
    return invalid, degraded


def assess_book(feed_id: str, snapshot: BookSnapshot, now_ns: int) -> QualityAssessment:
    invalid, degraded = book_problems(snapshot.bids, snapshot.asks)
    if invalid:
        return QualityAssessment(feed_id, QualityStatus.INVALID, now_ns, tuple(invalid + degraded))
    if degraded:
        return QualityAssessment(feed_id, QualityStatus.DEGRADED, now_ns, tuple(degraded))
    return QualityAssessment(feed_id, QualityStatus.OK, now_ns)
