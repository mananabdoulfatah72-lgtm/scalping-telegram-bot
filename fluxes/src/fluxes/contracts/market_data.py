"""Normalised futures market-data events (produced by the Rithmic adapter, Phase 3).

These contracts describe what FLUXES needs. They do NOT claim that a given feed provides
every field: optional fields are ``None`` when the source does not deliver them, and the
adapter declares its measured capabilities separately (ingestion.rithmic.gateway).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from fluxes.core.enums import AggressorSide, BookAction, BookSide, DataMode, Provenance, Source
from fluxes.core.errors import ContractViolationError


class FeedState(StrEnum):
    CONNECTED = "CONNECTED"
    SUBSCRIBED = "SUBSCRIBED"
    HEARTBEAT = "HEARTBEAT"
    DISCONNECTED = "DISCONNECTED"
    RECONNECTING = "RECONNECTING"
    GAP_DETECTED = "GAP_DETECTED"


@dataclass(frozen=True, slots=True)
class EventHeader:
    """Identity and timestamps of one normalised event.

    * ``ts_source_ns``: time stamped by the source/exchange, ``None`` if not provided.
    * ``ts_recv_ns``: local UTC wall-clock time of receipt. This is when FLUXES *knew* the
      fact; replay orders events by it to prevent look-ahead.
    * ``ts_recv_mono_ns``: monotonic clock at receipt, for latency measurement only.
    There is deliberately no property that silently falls back from one timestamp to another.
    """

    event_id: str
    source: Source
    data_mode: DataMode
    instrument: str
    ts_recv_ns: int
    ts_recv_mono_ns: int
    ts_source_ns: int | None = None
    seq: int | None = None
    raw_ref: str | None = None

    def __post_init__(self) -> None:
        if not self.event_id or not self.instrument:
            raise ContractViolationError("event_id and instrument are mandatory")
        if self.ts_recv_ns <= 0:
            raise ContractViolationError(f"{self.event_id}: ts_recv_ns must be positive")
        if self.ts_source_ns is not None and self.ts_source_ns <= 0:
            raise ContractViolationError(f"{self.event_id}: ts_source_ns must be positive when present")
        if self.seq is not None and self.seq < 0:
            raise ContractViolationError(f"{self.event_id}: negative sequence number")

    @property
    def ts_knowledge_ns(self) -> int:
        """When FLUXES knew the event (receipt time). Used for causal ordering in replay."""
        return self.ts_recv_ns


_AGGRESSOR_PROVENANCE = (Provenance.SOURCE_PROVIDED, Provenance.MODEL_ESTIMATED, Provenance.UNAVAILABLE)


@dataclass(frozen=True, slots=True)
class TradePrint:
    """One executed trade (Time & Sales)."""

    header: EventHeader
    price_ticks: int
    size: int
    aggressor: AggressorSide
    aggressor_provenance: Provenance
    trade_id: str | None = None

    def __post_init__(self) -> None:
        if self.size <= 0:
            raise ContractViolationError(f"{self.header.event_id}: trade size must be positive")
        if self.aggressor_provenance not in _AGGRESSOR_PROVENANCE:
            raise ContractViolationError(
                f"{self.header.event_id}: aggressor provenance must be one of {_AGGRESSOR_PROVENANCE}"
            )
        unknown = self.aggressor is AggressorSide.UNKNOWN
        unavailable = self.aggressor_provenance is Provenance.UNAVAILABLE
        if unknown != unavailable:
            raise ContractViolationError(
                f"{self.header.event_id}: aggressor UNKNOWN <=> provenance UNAVAILABLE"
            )


@dataclass(frozen=True, slots=True)
class BboUpdate:
    """Best bid / best ask (level 1). A side may be absent (empty book side)."""

    header: EventHeader
    bid_ticks: int | None
    bid_size: int | None
    ask_ticks: int | None
    ask_size: int | None

    def __post_init__(self) -> None:
        for side, price, size in (
            ("bid", self.bid_ticks, self.bid_size),
            ("ask", self.ask_ticks, self.ask_size),
        ):
            if (price is None) != (size is None):
                raise ContractViolationError(f"{self.header.event_id}: {side} price and size go together")
            if size is not None and size <= 0:
                raise ContractViolationError(f"{self.header.event_id}: {side} size must be positive")


@dataclass(frozen=True, slots=True)
class DepthLevelUpdate:
    """Change of the displayed quantity at one price level (market-by-price depth)."""

    header: EventHeader
    side: BookSide
    action: BookAction
    price_ticks: int
    size: int
    level_index: int | None = None

    def __post_init__(self) -> None:
        if self.action is BookAction.DELETE and self.size != 0:
            raise ContractViolationError(f"{self.header.event_id}: a DELETE leaves size 0")
        if self.action is not BookAction.DELETE and self.size <= 0:
            raise ContractViolationError(f"{self.header.event_id}: NEW/CHANGE need a positive size")
        if self.level_index is not None and self.level_index < 0:
            raise ContractViolationError(f"{self.header.event_id}: negative level index")


@dataclass(frozen=True, slots=True)
class BookLevel:
    price_ticks: int
    size: int

    def __post_init__(self) -> None:
        if self.size <= 0:
            raise ContractViolationError("a displayed book level has a positive size")


@dataclass(frozen=True, slots=True)
class BookSnapshot:
    """Displayed book. ``max_depth_available`` states the depth the feed REALLY provides
    (1 for level 1 only, 10 for MBP-10...). Displayed liquidity is never guaranteed liquidity."""

    header: EventHeader
    bids: tuple[BookLevel, ...]
    asks: tuple[BookLevel, ...]
    max_depth_available: int

    def __post_init__(self) -> None:
        if self.max_depth_available < 1:
            raise ContractViolationError("max_depth_available must be >= 1")
        if len(self.bids) > self.max_depth_available or len(self.asks) > self.max_depth_available:
            raise ContractViolationError(
                f"{self.header.event_id}: more levels than the declared available depth"
            )


@dataclass(frozen=True, slots=True)
class FeedStatusEvent:
    header: EventHeader
    state: FeedState
    detail: str

    def __post_init__(self) -> None:
        if not self.detail:
            raise ContractViolationError("a feed status event must explain itself")


MarketDataEvent = TradePrint | BboUpdate | DepthLevelUpdate | BookSnapshot | FeedStatusEvent
