"""Order-flow bars: what was traded during a fixed period, how, and the displayed book around it.

Formulas (contracts; prices in ticks of the instrument):

* ask volume = volume of trades whose aggressor is a BUYER (they lifted the offer);
* bid volume = volume of trades whose aggressor is a SELLER (they hit the bid);
* unknown volume = volume whose aggressor side the platform did not provide: it is counted in the
  volume, never in the delta, and the bar says so;
* delta = ask volume - bid volume; cumulative delta (CVD) = sum of the deltas of the closed bars of
  the trading day, from the first bar seen that day;
* footprint = the same split per traded price; point of control (POC) = the price with the largest
  volume (on a tie, the highest price);
* displayed liquidity = sum of the displayed sizes of the best ``k`` levels of a side; depth
  imbalance = (bid liquidity - ask liquidity) / (bid + ask), over the same number ``k`` of levels on
  both sides (``k`` is reported: never more levels than the book really holds);
* liquidity added / removed = sum of the positive / negative changes of displayed size carried by
  the book increments while the book is synchronised. A removal mixes cancellations and executions:
  the increments do not say which;
* per price (``level_flow``, synchronised book only): the same changes counted while the price was
  within ``book_near_ticks`` of the best price of its side (best bid / ask of the last quote), and
  the largest displayed size seen at that price during the bar (before and after each change, and
  when a trade was received there), whatever its distance.

Kept as received, for the analysis (never estimated):

* ``tape``: every trade of the bar that has a usable source time, in the order received (source time,
  price, size, aggressor provided by the platform);
* ``book_samples``: every snapshot of the platform's aggregated book (``mbp``) received during the bar,
  with the bridge time of its message;
* ``book_updates``: book increments received per source second and side (synchronised book or not);
* ``ofi``: order-flow imbalance at the best prices (Cont, Kukanov & Stoikov, 2014) summed over the quote
  updates of the bar, each against the quote received just before it (None when no quote update had a
  known previous quote), with the change of the mid-price over the same quotes (``mid_change_half_ticks``).

A bar's CONTENT is complete when every trade of its period is in it, with its aggressor side
(``content_gaps``); its book flow is complete when, besides, every book increment of the bar was
applied to a synchronised book that agreed with every platform snapshot compared (``book_gaps``).
"""

from __future__ import annotations

from array import array
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Final

from fluxes.core.enums import AggressorSide, BookSide, DataMode, QualityStatus
from fluxes.orderflow.book import Level, LevelDifference

_SEVERITY: Final[Mapping[QualityStatus, int]] = MappingProxyType(
    {
        QualityStatus.OK: 0,
        QualityStatus.DEGRADED: 1,
        QualityStatus.STALE: 2,
        QualityStatus.UNKNOWN: 3,
        QualityStatus.INVALID: 4,
        QualityStatus.DISCONNECTED: 5,
    }
)


_BROKEN: Final = frozenset(
    {QualityStatus.STALE, QualityStatus.UNKNOWN, QualityStatus.INVALID, QualityStatus.DISCONNECTED}
)


def worse(a: QualityStatus, b: QualityStatus) -> QualityStatus:
    return a if _SEVERITY[a] >= _SEVERITY[b] else b


@dataclass(frozen=True, slots=True)
class FootprintLevel:
    price_ticks: int
    bid_volume: int
    ask_volume: int
    unknown_volume: int
    bid_trades: int = 0
    """Number of trades whose aggressor is a seller (they hit the bid) at this price."""
    ask_trades: int = 0
    """Number of trades whose aggressor is a buyer (they lifted the offer) at this price."""

    @property
    def volume(self) -> int:
        return self.bid_volume + self.ask_volume + self.unknown_volume

    @property
    def delta(self) -> int:
        return self.ask_volume - self.bid_volume


@dataclass(frozen=True, slots=True)
class LevelFlow:
    """Displayed book at one price during a bar (synchronised book only), in contracts."""

    added: int
    """Positive changes of displayed size while the price was near the best of its side."""
    removed: int
    """Negative changes (absolute value) while the price was near the best of its side."""
    max_displayed: int
    """Largest displayed size seen at this price during the bar, whatever its distance."""


SIDE_CODES: Final[Mapping[AggressorSide, int]] = MappingProxyType(
    {AggressorSide.BUY: 1, AggressorSide.SELL: -1, AggressorSide.UNKNOWN: 0}
)
"""Aggressor of a trade in a ``TradeTape``: 1 buyer, -1 seller, 0 not provided by the platform."""


@dataclass(frozen=True, slots=True)
class TradeTape:
    """The trades of a bar that carry a usable source time, in the order received. Read-only arrays:
    source time (ns), price (ticks), size (contracts), aggressor (``SIDE_CODES``)."""

    ns: array[int]
    price: array[int]
    size: array[int]
    side: array[int]

    def __len__(self) -> int:
        return len(self.ns)


def empty_tape() -> TradeTape:
    return TradeTape(array("q"), array("q"), array("q"), array("b"))


@dataclass(frozen=True, slots=True)
class BookSample:
    """One snapshot of the platform's aggregated book (``mbp``), best levels first."""

    t_bridge_ns: int
    """Bridge clock of the snapshot message (the platform does not date the snapshot itself)."""
    bids: tuple[Level, ...]
    asks: tuple[Level, ...]


Quote = tuple[int, int, int, int]
"""(best bid, bid size, best ask, ask size): prices in ticks, sizes in contracts."""


def ofi_term(previous: Quote, current: Quote) -> int:
    """Order-flow imbalance of one quote update (Cont, Kukanov & Stoikov, 2014, eq. 2), in contracts:
    e = 1{Pb >= Pb'} qb - 1{Pb <= Pb'} qb' - 1{Pa <= Pa'} qa + 1{Pa >= Pa'} qa' (' : previous quote).
    Positive: the bid strengthened or the ask weakened."""
    pb0, qb0, pa0, qa0 = previous
    pb, qb, pa, qa = current
    term = 0
    if pb >= pb0:
        term += qb
    if pb <= pb0:
        term -= qb0
    if pa <= pa0:
        term -= qa
    if pa >= pa0:
        term += qa0
    return term


@dataclass(frozen=True, slots=True)
class BookView:
    """The reconstructed displayed book at one instant (best levels first). When ``usable`` is False
    the levels are empty and ``reason`` says why: nothing is shown that the book does not hold."""

    usable: bool
    reason: str | None
    bids: tuple[Level, ...] = ()
    asks: tuple[Level, ...] = ()
    problems: tuple[str, ...] = ()

    @property
    def spread_ticks(self) -> int | None:
        if not (self.bids and self.asks):
            return None
        return self.asks[0][0] - self.bids[0][0]

    def imbalance(self, levels: int) -> tuple[float, int] | None:
        """(depth imbalance, number of levels used per side), or None when a side is empty."""
        return imbalance(self.bids, self.asks, levels)


def imbalance(bids: tuple[Level, ...], asks: tuple[Level, ...], levels: int) -> tuple[float, int] | None:
    k = min(levels, len(bids), len(asks))
    if k <= 0:
        return None
    bid_size = sum(size for _, size in bids[:k])
    ask_size = sum(size for _, size in asks[:k])
    return (bid_size - ask_size) / (bid_size + ask_size), k


@dataclass(frozen=True, slots=True)
class FlowBar:
    symbol: str
    data_mode: DataMode
    start_ns: int
    end_ns: int
    trading_day: str
    open_ticks: int | None
    high_ticks: int | None
    low_ticks: int | None
    close_ticks: int | None
    trades: int
    volume: int
    buy_volume: int
    sell_volume: int
    unknown_volume: int
    cvd: int
    """Cumulative delta of the trading day at the end of this bar."""
    cvd_since_ns: int
    """Start of the bar from which ``cvd`` is summed (first bar seen in the trading day)."""
    max_trades_per_second: int
    footprint: tuple[FootprintLevel, ...]
    """Price descending."""
    book_end: BookView
    """Displayed book at the first message after the end of the bar (or when the bar was closed)."""
    snapshots: int
    snapshots_compared: int
    snapshots_agreed: int
    first_difference: LevelDifference | None
    mean_imbalance: float | None
    """Mean depth imbalance of the platform's snapshots received during the bar."""
    mean_spread_ticks: float | None
    liquidity_added: Mapping[BookSide, int]
    liquidity_removed: Mapping[BookSide, int]
    lost_messages: int
    late_trades: int
    excluded_trades: Mapping[str, int]
    trades_without_source_time: int
    max_silence_ns: int
    max_excess_delay_ns: int | None
    min_clock_gap_ns: int | None
    """Smallest (bridge clock - trade source time) of the bar: latency + local clock offset."""
    status: QualityStatus
    reasons: tuple[str, ...]
    partial: str | None
    """Why the bar does not cover its whole period, None when it does."""
    level_flow: Mapping[tuple[BookSide, int], LevelFlow] = field(default_factory=lambda: MappingProxyType({}))
    book_gaps: int = 0
    """Book increments and trades received while the book was not synchronised (no book flow)."""
    near_unknown: int = 0
    """Book increments received while the best price of their side was unknown (no quote yet)."""
    interruptions: int = 0
    """Bridge stopped, new bridge session or platform connection not « Connected » during the bar."""
    late_trades_by_bar: Mapping[int, int] = field(default_factory=lambda: MappingProxyType({}))
    """Trades received during this bar that belonged to an earlier, already closed bar (its start ->
    count): that earlier bar was published without them."""
    tape: TradeTape = field(default_factory=empty_tape)
    book_samples: tuple[BookSample, ...] = ()
    book_updates: Mapping[tuple[int, BookSide], int] = field(default_factory=lambda: MappingProxyType({}))
    """(source second, side) -> book increments received (synchronised book or not)."""
    book_updates_untimed: int = 0
    """Book increments received during the bar without a usable source time."""
    quote_updates: int = 0
    ofi: int | None = None
    """Sum of ``ofi_term`` over the quote updates of the bar whose previous quote was known."""
    ofi_terms: int = 0
    mean_best_depth: float | None = None
    """Mean of (bid size + ask size) / 2 at the best prices over the complete quote updates of the bar."""
    mid_change_half_ticks: int | None = None
    """Change of the mid-price summed over the same quote updates as ``ofi`` (each against the quote just
    before it), in half-ticks: change of best bid + best ask, in ticks. None when ``ofi`` is None."""

    @property
    def delta(self) -> int:
        return self.buy_volume - self.sell_volume

    def content_gaps(self) -> list[str]:
        """Why some trades of the bar's period may be missing or lack their side (empty: complete).
        Delays and silences are not gaps: the trades are in the bar."""
        return self._gaps(side=True)

    def price_gaps(self) -> list[str]:
        """Why some trades of the bar's period may be missing (empty: every trade, hence every traded
        price and size, is in the bar). Unlike ``content_gaps``, a trade whose aggressor side the
        platform did not provide is not a gap here: its price and size are known."""
        return self._gaps(side=False)

    def _gaps(self, *, side: bool) -> list[str]:
        gaps = []
        if self.partial:
            gaps.append(f"barre partielle ({self.partial})")
        if self.status in _BROKEN:
            gaps.append(f"qualité {self.status.value}")
        if self.lost_messages:
            gaps.append(f"{self.lost_messages} message(s) perdu(s)")
        if self.interruptions:
            gaps.append("passerelle ou connexion interrompue")
        if side and self.unknown_volume:
            gaps.append(f"côté agresseur non fourni pour {self.unknown_volume} contrat(s)")
        if self.excluded_trades:
            gaps.append(f"{sum(self.excluded_trades.values())} transaction(s) écartée(s)")
        if self.trades_without_source_time:
            gaps.append(f"{self.trades_without_source_time} transaction(s) sans heure source")
        return gaps

    def book_flow_gaps(self) -> list[str]:
        """Why the book flow of the bar is incomplete (empty: complete). Includes ``content_gaps``:
        the flow is set against the trades."""
        gaps = self.content_gaps()
        if self.book_gaps:
            gaps.append(f"{self.book_gaps} incrément(s) ou transaction(s) reçu(s) sans carnet synchronisé")
        if self.near_unknown:
            gaps.append(f"{self.near_unknown} incrément(s) reçu(s) sans meilleur prix connu")
        if self.snapshots_agreed < self.snapshots_compared:
            gaps.append("carnet reconstruit différent d'un instantané de Quantower")
        return gaps

    @property
    def poc_ticks(self) -> int | None:
        if not self.footprint:
            return None
        return max(self.footprint, key=lambda lv: (lv.volume, lv.price_ticks)).price_ticks


@dataclass(slots=True)
class BarBuilder:
    start_ns: int
    end_ns: int
    trading_day: str
    partial_start: str | None = None
    open_ticks: int | None = None
    high_ticks: int | None = None
    low_ticks: int | None = None
    close_ticks: int | None = None
    trades: int = 0
    volume: int = 0
    buy_volume: int = 0
    sell_volume: int = 0
    unknown_volume: int = 0
    per_second: Counter[int] = field(default_factory=Counter)
    footprint: dict[int, list[int]] = field(default_factory=dict)
    book_end: BookView | None = None
    snapshots: int = 0
    snapshots_compared: int = 0
    snapshots_agreed: int = 0
    first_difference: LevelDifference | None = None
    imbalance_sum: float = 0.0
    imbalance_n: int = 0
    spread_sum: int = 0
    spread_n: int = 0
    added: dict[BookSide, int] = field(default_factory=lambda: {BookSide.BID: 0, BookSide.ASK: 0})
    removed: dict[BookSide, int] = field(default_factory=lambda: {BookSide.BID: 0, BookSide.ASK: 0})
    level_flow: dict[tuple[BookSide, int], list[int]] = field(default_factory=dict)
    """(side, price) -> [added near the best, removed near the best, largest displayed size]."""
    book_gaps: int = 0
    near_unknown: int = 0
    interruptions: int = 0
    lost_messages: int = 0
    late_trades: int = 0
    late_for: Counter[int] = field(default_factory=Counter)
    excluded: Counter[str] = field(default_factory=Counter)
    without_source_time: int = 0
    max_silence_ns: int = 0
    max_excess_ns: int | None = None
    delayed_trades: int = 0
    min_clock_gap_ns: int | None = None
    notes: dict[str, QualityStatus] = field(default_factory=dict)
    """Quality problems seen during the bar (text -> status), in the order they appeared."""
    tape_ns: array[int] = field(default_factory=lambda: array("q"))
    tape_price: array[int] = field(default_factory=lambda: array("q"))
    tape_size: array[int] = field(default_factory=lambda: array("q"))
    tape_side: array[int] = field(default_factory=lambda: array("b"))
    samples: list[BookSample] = field(default_factory=list)
    updates: Counter[tuple[int, BookSide]] = field(default_factory=Counter)
    updates_untimed: int = 0
    quotes: int = 0
    ofi: int = 0
    ofi_terms: int = 0
    depth_sum: int = 0
    depth_n: int = 0
    mid_change2: int = 0

    def note(self, text: str, status: QualityStatus = QualityStatus.DEGRADED) -> None:
        self.notes[text] = worse(self.notes.get(text, status), status)

    def add_trade(
        self, price: int, size: int, side: AggressorSide, second: int | None, source_ns: int | None = None
    ) -> None:
        if source_ns is not None:
            self.tape_ns.append(source_ns)
            self.tape_price.append(price)
            self.tape_size.append(size)
            self.tape_side.append(SIDE_CODES[side])
        if self.open_ticks is None:
            self.open_ticks = price
        if self.high_ticks is None or price > self.high_ticks:
            self.high_ticks = price
        if self.low_ticks is None or price < self.low_ticks:
            self.low_ticks = price
        self.close_ticks = price
        self.trades += 1
        self.volume += size
        level = self.footprint.setdefault(price, [0, 0, 0, 0, 0])
        if side is AggressorSide.BUY:
            self.buy_volume += size
            level[1] += size
            level[4] += 1
        elif side is AggressorSide.SELL:
            self.sell_volume += size
            level[0] += size
            level[3] += 1
        else:
            self.unknown_volume += size
            level[2] += size
        if second is not None:
            self.per_second[second] += 1

    def book_change(self, side: BookSide, price: int, old: int, new: int, *, near: bool) -> None:
        """One increment applied to a synchronised book: displayed size ``old`` -> ``new``."""
        change = new - old
        if change > 0:
            self.added[side] += change
        elif change < 0:
            self.removed[side] -= change
        flow = self.level_flow.get((side, price))
        if flow is None:
            flow = self.level_flow[(side, price)] = [0, 0, max(old, new)]
        elif old > flow[2] or new > flow[2]:
            flow[2] = max(old, new)
        if near:
            if change > 0:
                flow[0] += change
            else:
                flow[1] -= change

    def displayed_at_trade(self, side: BookSide, price: int, displayed: int) -> None:
        """Displayed size at the price of a trade (passive side, synchronised book) when it was received."""
        flow = self.level_flow.get((side, price))
        if flow is None:
            self.level_flow[(side, price)] = [0, 0, displayed]
        elif displayed > flow[2]:
            flow[2] = displayed

    def book_update(self, side: BookSide, source_ns: int | None) -> None:
        """One book increment received during the bar (counted whatever the state of the book)."""
        if source_ns is None:
            self.updates_untimed += 1
        else:
            self.updates[(source_ns // 1_000_000_000, side)] += 1

    def quote(self, previous: Quote | None, current: Quote) -> None:
        """One quote update with all four values; ``previous``: the quote just before it, when known."""
        self.quotes += 1
        self.depth_sum += current[1] + current[3]
        self.depth_n += 1
        if previous is not None:
            self.ofi += ofi_term(previous, current)
            self.ofi_terms += 1
            self.mid_change2 += current[0] + current[2] - previous[0] - previous[2]

    def sample_snapshot(
        self, bids: tuple[Level, ...], asks: tuple[Level, ...], levels: int, t_bridge_ns: int | None = None
    ) -> None:
        if t_bridge_ns is not None:
            self.samples.append(BookSample(t_bridge_ns, bids, asks))
        self.snapshots += 1
        value = imbalance(bids, asks, levels)
        if value is not None:
            self.imbalance_sum += value[0]
            self.imbalance_n += 1
        if bids and asks:
            self.spread_sum += asks[0][0] - bids[0][0]
            self.spread_n += 1

    def finish(
        self, *, symbol: str, data_mode: DataMode, cvd: int, cvd_since_ns: int, partial_end: str | None
    ) -> FlowBar:
        status = QualityStatus.OK
        reasons: list[str] = []
        for text, level in self.notes.items():
            status = worse(status, level)
            reasons.append(text)
        if self.lost_messages:
            status = worse(status, QualityStatus.DEGRADED)
            reasons.append(f"{self.lost_messages} message(s) perdu(s) : transactions possiblement manquantes")
        if self.unknown_volume:
            status = worse(status, QualityStatus.DEGRADED)
            reasons.append(
                f"côté agresseur non fourni pour {self.unknown_volume} contrat(s) : "
                "hors delta (delta incomplet)"
            )
        if self.excluded:
            status = worse(status, QualityStatus.DEGRADED)
            detail = ", ".join(f"{n} {why}" for why, n in sorted(self.excluded.items()))
            reasons.append(f"transaction(s) écartée(s) : {detail}")
        if self.late_trades:
            status = worse(status, QualityStatus.DEGRADED)
            reasons.append(
                f"{self.late_trades} transaction(s) reçue(s) après la clôture de leur barre "
                "(comptées à part, hors barres et hors CVD)"
            )
        if self.without_source_time:
            status = worse(status, QualityStatus.DEGRADED)
            reasons.append(
                f"{self.without_source_time} transaction(s) sans heure source exploitable, "
                "rangées dans la barre en cours"
            )
        partial = "; ".join(p for p in (self.partial_start, partial_end) if p) or None
        if partial:
            status = worse(status, QualityStatus.DEGRADED)
            reasons.append(f"barre partielle : {partial}")
        return FlowBar(
            symbol=symbol,
            data_mode=data_mode,
            start_ns=self.start_ns,
            end_ns=self.end_ns,
            trading_day=self.trading_day,
            open_ticks=self.open_ticks,
            high_ticks=self.high_ticks,
            low_ticks=self.low_ticks,
            close_ticks=self.close_ticks,
            trades=self.trades,
            volume=self.volume,
            buy_volume=self.buy_volume,
            sell_volume=self.sell_volume,
            unknown_volume=self.unknown_volume,
            cvd=cvd,
            cvd_since_ns=cvd_since_ns,
            max_trades_per_second=max(self.per_second.values(), default=0),
            footprint=tuple(
                FootprintLevel(price, *counts)
                for price, counts in sorted(self.footprint.items(), reverse=True)
            ),
            book_end=self.book_end or BookView(False, "aucun état du carnet relevé"),
            snapshots=self.snapshots,
            snapshots_compared=self.snapshots_compared,
            snapshots_agreed=self.snapshots_agreed,
            first_difference=self.first_difference,
            mean_imbalance=self.imbalance_sum / self.imbalance_n if self.imbalance_n else None,
            mean_spread_ticks=self.spread_sum / self.spread_n if self.spread_n else None,
            liquidity_added=MappingProxyType(dict(self.added)),
            liquidity_removed=MappingProxyType(dict(self.removed)),
            lost_messages=self.lost_messages,
            late_trades=self.late_trades,
            excluded_trades=MappingProxyType(dict(self.excluded)),
            trades_without_source_time=self.without_source_time,
            max_silence_ns=self.max_silence_ns,
            max_excess_delay_ns=self.max_excess_ns,
            min_clock_gap_ns=self.min_clock_gap_ns,
            status=status,
            reasons=tuple(reasons),
            partial=partial,
            level_flow=MappingProxyType(
                {key: LevelFlow(*flow) for key, flow in sorted(self.level_flow.items())}
            ),
            book_gaps=self.book_gaps,
            near_unknown=self.near_unknown,
            interruptions=self.interruptions,
            late_trades_by_bar=MappingProxyType(dict(sorted(self.late_for.items()))),
            tape=TradeTape(self.tape_ns, self.tape_price, self.tape_size, self.tape_side),
            book_samples=tuple(self.samples),
            book_updates=MappingProxyType(dict(sorted(self.updates.items()))),
            book_updates_untimed=self.updates_untimed,
            quote_updates=self.quotes,
            ofi=self.ofi if self.ofi_terms else None,
            ofi_terms=self.ofi_terms,
            mean_best_depth=self.depth_sum / (2 * self.depth_n) if self.depth_n else None,
            mid_change_half_ticks=self.mid_change2 if self.ofi_terms else None,
        )
