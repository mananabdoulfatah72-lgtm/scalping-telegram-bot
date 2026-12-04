"""Displayed order book aggregated by price (market by price), in integer ticks.

It is built from incremental level changes (the absolute displayed size at one price; 0 removes
the level) and checked against snapshots of the platform's own aggregated book, which also
re-synchronise it. It never claims more than it was given:

* ``levels(side, depth)`` returns the levels it knows, best first, possibly fewer than asked;
* until a first snapshot, and after any loss (sequence gap, reconnection, platform disconnected),
  ``synced`` is False and ``unsynced_reason`` says why: the book is then NOT usable;
* a snapshot only rewrites the price window it covers (from the best price to its last level);
  a side with fewer levels than requested is complete, so anything else on that side goes.

It also knows WHICH prices it knows: every price of a snapshot window and every price an increment
set, since the start or the last loss. A level that a snapshot shows at a price never received
(static since before the start, deeper than every window so far) is a limit of a reconstruction
from increments, not a lost message: the difference says so.

Displayed liquidity is never guaranteed liquidity.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from fluxes.contracts.market_data import BookLevel
from fluxes.core.enums import BookSide
from fluxes.data_quality.book import book_problems

Level = tuple[int, int]
"""(price in ticks, displayed size in contracts)."""


@dataclass(frozen=True, slots=True)
class LevelDifference:
    """First level where the reconstructed book and the platform's snapshot disagree."""

    side: BookSide
    index: int
    """0 = best price of the side."""
    rebuilt: Level | None
    platform: Level | None


@dataclass(frozen=True, slots=True)
class SnapshotCheck:
    was_synced: bool
    """The book claimed to be synchronised before this snapshot (only then is a comparison a test)."""
    difference: LevelDifference | None
    never_received: bool = False
    """The snapshot shows, at the differing level, a price the book had never received."""

    @property
    def agreed(self) -> bool:
        return self.difference is None


class PriceBook:
    def __init__(self) -> None:
        self._sides: dict[BookSide, dict[int, int]] = {BookSide.BID: {}, BookSide.ASK: {}}
        self.synced = False
        self.unsynced_reason: str | None = "aucun instantané du carnet reçu"
        self._known_edge: dict[BookSide, int | None] = {BookSide.BID: None, BookSide.ASK: None}
        """Deepest price of the snapshot windows: every price from there to the best is known."""
        self._touched: dict[BookSide, set[int]] = {BookSide.BID: set(), BookSide.ASK: set()}
        """Prices set by an increment (known wherever they are)."""
        self._all_known: dict[BookSide, bool] = {BookSide.BID: False, BookSide.ASK: False}
        """A full book or a complete side was received: every price of the side is known."""

    # ------------------------------------------------------------------ changes
    def apply(self, side: BookSide, price_ticks: int, size: int) -> int:
        """Set the displayed size at one price (``size`` 0 removes the level); returns the change."""
        if size < 0:
            raise ValueError(f"negative displayed size {size}")
        book = self._sides[side]
        old = book.get(price_ticks, 0)
        if size:
            book[price_ticks] = size
        else:
            book.pop(price_ticks, None)
        self._touched[side].add(price_ticks)
        return size - old

    def invalidate(self, reason: str) -> None:
        """The book may have missed changes: unusable until the next snapshot, and no price is known."""
        self.synced = False
        self.unsynced_reason = reason
        for side in (BookSide.BID, BookSide.ASK):
            self._known_edge[side] = None
            self._touched[side].clear()
            self._all_known[side] = False

    def replace(self, bids: Sequence[Level], asks: Sequence[Level]) -> None:
        """Full book pushed by the platform (every level): replaces everything."""
        for side, levels in ((BookSide.BID, bids), (BookSide.ASK, asks)):
            self._sides[side] = dict(levels)
            self._all_known[side] = True
        self.synced = True
        self.unsynced_reason = None

    def known(self, side: BookSide, price_ticks: int) -> bool:
        """Has the book received this price (in a snapshot window or an increment) since the last loss?"""
        if self._all_known[side] or price_ticks in self._touched[side]:
            return True
        edge = self._known_edge[side]
        if edge is None:
            return False
        return price_ticks >= edge if side is BookSide.BID else price_ticks <= edge

    def check_and_sync(self, bids: Sequence[Level], asks: Sequence[Level], requested: int) -> SnapshotCheck:
        """Compare with a snapshot of the platform's book (best first, at most ``requested`` levels per
        side), then align the window the snapshot covers on it."""
        was_synced = self.synced
        difference: LevelDifference | None = None
        never_received = False
        for side, snapshot in ((BookSide.BID, bids), (BookSide.ASK, asks)):
            complete = len(snapshot) < requested
            rebuilt = self.levels(side) if complete else self.levels(side, len(snapshot))
            if difference is None:
                difference = _first_difference(side, rebuilt, snapshot)
                if difference is not None and difference.platform is not None:
                    never_received = not self.known(side, difference.platform[0])
            self._align(side, snapshot, complete=complete)
        self.synced = True
        self.unsynced_reason = None
        return SnapshotCheck(was_synced, difference, never_received)

    def _align(self, side: BookSide, snapshot: Sequence[Level], *, complete: bool) -> None:
        book = self._sides[side]
        if complete:
            book.clear()
            self._all_known[side] = True
        elif snapshot:
            worst = snapshot[-1][0]
            covered = [p for p in book if (p >= worst if side is BookSide.BID else p <= worst)]
            for price in covered:
                del book[price]
            edge = self._known_edge[side]
            if edge is None:
                self._known_edge[side] = worst
            else:
                self._known_edge[side] = min(edge, worst) if side is BookSide.BID else max(edge, worst)
        book.update(snapshot)

    # ------------------------------------------------------------------ reading
    def levels(self, side: BookSide, depth: int | None = None) -> list[Level]:
        """Known levels of one side, best price first (at most ``depth``)."""
        book = self._sides[side]
        prices = sorted(book, reverse=side is BookSide.BID)
        if depth is not None:
            prices = prices[:depth]
        return [(price, book[price]) for price in prices]

    def depth(self, side: BookSide) -> int:
        return len(self._sides[side])

    def size(self, side: BookSide, price_ticks: int) -> int:
        """Displayed size at one price (0 when the book holds no level there)."""
        return self._sides[side].get(price_ticks, 0)

    def problems(self, depth: int) -> tuple[list[str], list[str]]:
        """(invalidating, degrading) structural problems of the top ``depth`` levels (crossed, locked...)."""
        bids = [BookLevel(p, s) for p, s in self.levels(BookSide.BID, depth)]
        asks = [BookLevel(p, s) for p, s in self.levels(BookSide.ASK, depth)]
        return book_problems(bids, asks)


def _first_difference(
    side: BookSide, rebuilt: Sequence[Level], platform: Sequence[Level]
) -> LevelDifference | None:
    for index in range(max(len(rebuilt), len(platform))):
        mine = rebuilt[index] if index < len(rebuilt) else None
        theirs = platform[index] if index < len(platform) else None
        if mine != theirs:
            return LevelDifference(side, index, mine, theirs)
    return None
