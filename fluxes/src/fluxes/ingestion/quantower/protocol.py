"""Protocol v1 of the FLUXES Quantower data bridge (``bridges/quantower/FluxesDataBridge``).

One UTF-8 JSON object per line, written by the C# strategy running INSIDE Quantower and sent to
127.0.0.1. Parsing is strict: a line that does not match is rejected with its reason, never
repaired. The raw bytes are archived untouched whatever the outcome.

Times are .NET ticks (100 ns since 0001-01-01):

* ``tb``: bridge clock (``DateTime.UtcNow`` when the Quantower event was handled);
* ``ts``: the time carried by the Quantower message itself (property ``Time``, read by reflection
  because the documentation does not list it; ``null`` with ``tk="absent"`` when it does not exist);
* ``tk``: nature of ``ts``: ``U`` UTC, ``L`` local time converted to UTC by the bridge,
  ``N`` unspecified (passed as-is: its coherence is MEASURED by the acceptance test, never assumed).

Field values are exactly what Quantower exposes (aggressor flag, trade id, order count...).
Whether Quantower relays them from Rithmic or computes them is NOT knowable from this API; the
acceptance report says so instead of presenting them as exchange-provided facts.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Any, Final, TypeIs

from fluxes.core.errors import SchemaError

PROTOCOL_VERSION: Final = 1
DOTNET_UNIX_EPOCH_TICKS: Final = 621_355_968_000_000_000
"""``DateTime(1970, 1, 1).Ticks``: .NET ticks at the Unix epoch."""


class MessageType(StrEnum):
    HELLO = "hello"
    """First line of every TCP link: bridge, Quantower, symbol and connection description."""
    HEARTBEAT = "hb"
    """Every second: counters and Quantower connection state."""
    TRADE = "trade"
    QUOTE = "quote"
    LEVEL2 = "l2"
    """One incremental order-book change (Level2Quote)."""
    DOM = "dom"
    """A full order-book snapshot pushed by Quantower (DOMQuote)."""
    MBP = "mbp"
    """Quantower's own book aggregated by price, read periodically by the bridge."""
    CONNECTION = "conn"
    """The Quantower connection of the symbol changed state."""
    BYE = "bye"
    """Clean stop of the bridge (strategy stopped in Quantower)."""


MARKET_DATA_TYPES: Final = frozenset(
    {MessageType.TRADE, MessageType.QUOTE, MessageType.LEVEL2, MessageType.DOM, MessageType.MBP}
)
SOURCE_TIMED_TYPES: Final = frozenset(
    {MessageType.TRADE, MessageType.QUOTE, MessageType.LEVEL2, MessageType.DOM}
)


class TimeKind(StrEnum):
    UTC = "U"
    LOCAL_CONVERTED = "L"
    UNSPECIFIED = "N"
    ABSENT = "absent"


COUNTER_FIELDS: Final = (
    "n_trade",
    "n_quote",
    "n_l2",
    "n_dom",
    "n_mbp",
    "n_conn",
    "n_err",
    "drop_noclient",
    "drop_full",
    "lost_write",
    "sent",
    "tcp_connects",
)


def is_rithmic_vendor(vendor: object) -> bool:
    """True when the vendor of a Quantower connection (``conn_vendor`` of the hello) names Rithmic,
    the only live futures source of FLUXES (Apex account). Any other connection (simulation, another
    broker) is never taken for it."""
    return isinstance(vendor, str) and "rithmic" in vendor.lower()


def ticks_to_ns(ticks: int) -> int:
    """.NET ticks -> nanoseconds since the Unix epoch (exact integer arithmetic)."""
    return (ticks - DOTNET_UNIX_EPOCH_TICKS) * 100


@dataclass(frozen=True, slots=True)
class BridgeLevel:
    """One entry of a book snapshot, as sent. ``order_id``/``closed`` exist for ``dom`` entries,
    ``time_ns``/``time_kind`` for ``mbp`` levels (Level2Item.QuoteTime; ``None`` when unset)."""

    price: float
    size: float
    orders: float | None
    order_id: str | None = None
    closed: bool | None = None
    time_ns: int | None = None
    time_kind: TimeKind | None = None


@dataclass(frozen=True, slots=True)
class BridgeMessage:
    type: MessageType
    session_id: str
    symbol: str | None
    seq: int | None
    """Per bridge session, assigned when queued: every loss shows as a gap. None for ``hello``."""
    t_bridge_ns: int
    t_source_ns: int | None
    source_time_kind: TimeKind | None
    fields: Mapping[str, Any]
    bids: tuple[BridgeLevel, ...] = ()
    asks: tuple[BridgeLevel, ...] = ()

    @property
    def is_market_data(self) -> bool:
        return self.type in MARKET_DATA_TYPES


# ---------------------------------------------------------------------------------- validation
_COMMON_KEYS: Final = frozenset({"v", "type", "sid", "sym", "tb", "seq"})
_TIME_KEYS: Final = frozenset({"ts", "tk"})
_CONN_KEYS: Final = frozenset({"conn_found", "conn_state", "conn_name", "conn_vendor", "conn_ping"})
_ALLOWED: Final[dict[MessageType, frozenset[str]]] = {
    MessageType.TRADE: frozenset({"px", "sz", "aggr", "tid", "tdir"}) | _TIME_KEYS,
    MessageType.QUOTE: frozenset({"bid", "bsz", "ask", "asz"}) | _TIME_KEYS,
    MessageType.LEVEL2: frozenset({"side", "px", "sz", "closed", "id", "n", "prio", "implied"}) | _TIME_KEYS,
    MessageType.DOM: frozenset({"bids", "asks"}) | _TIME_KEYS,
    MessageType.MBP: frozenset({"req", "bids", "asks"}),
    MessageType.CONNECTION: _CONN_KEYS,
    MessageType.HEARTBEAT: frozenset(COUNTER_FIELDS)
    | _CONN_KEYS
    | {"t_qt", "t_qt_kind", "queue", "last_error"},
    MessageType.BYE: frozenset(COUNTER_FIELDS) | _CONN_KEYS,
    MessageType.HELLO: frozenset(COUNTER_FIELDS)
    | _CONN_KEYS
    | {
        "bridge_version",
        "quantower_version",
        "runtime",
        "sym_id",
        "sym_root",
        "sym_description",
        "sym_exchange",
        "sym_expiration",
        "sym_tick_size",
        "levels_requested",
        "snapshot_interval_ms",
        "clock_resolution_us",
        "stopwatch_high_resolution",
        "seq_next",
    },
}


def _is_int(value: object) -> TypeIs[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_num(value: object) -> TypeIs[int | float]:
    return (isinstance(value, int | float) and not isinstance(value, bool)) and math.isfinite(value)


def _req_int(data: Mapping[str, Any], key: str, *, minimum: int | None = None) -> int:
    value = data.get(key)
    if not _is_int(value):
        raise SchemaError(f"{key!r} must be an integer, got {value!r}")
    if minimum is not None and value < minimum:
        raise SchemaError(f"{key!r} must be >= {minimum}, got {value}")
    return int(value)


def _req_num(data: Mapping[str, Any], key: str, *, non_negative: bool = False) -> float:
    value = data.get(key)
    if not _is_num(value):
        raise SchemaError(f"{key!r} must be a finite number, got {value!r}")
    if non_negative and value < 0:
        raise SchemaError(f"{key!r} must be >= 0, got {value}")
    return float(value)


def _opt_num(data: Mapping[str, Any], key: str) -> float | None:
    value = data.get(key)
    if value is None:
        return None
    if not _is_num(value):
        raise SchemaError(f"{key!r} must be a finite number or null, got {value!r}")
    return float(value)


def _opt_str(data: Mapping[str, Any], key: str, *, max_len: int = 512) -> str | None:
    value = data.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > max_len:
        raise SchemaError(f"{key!r} must be a string of at most {max_len} characters, got {value!r}")
    return value


def _opt_scalar(data: Mapping[str, Any], key: str) -> str | None:
    """Fields the bridge serializes from a property of undocumented type: kept as text."""
    value = data.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, str | int | float):
        raise SchemaError(f"{key!r} must be a scalar, got {value!r}")
    return str(value)


def _req_bool(data: Mapping[str, Any], key: str) -> bool:
    value = data.get(key)
    if not isinstance(value, bool):
        raise SchemaError(f"{key!r} must be true or false, got {value!r}")
    return value


def _source_time(data: Mapping[str, Any]) -> tuple[int | None, TimeKind]:
    if "ts" not in data or "tk" not in data:
        raise SchemaError("market data message without 'ts'/'tk'")
    try:
        kind = TimeKind(data["tk"])
    except ValueError as exc:
        raise SchemaError(f"unknown time kind {data['tk']!r}") from exc
    ts = data["ts"]
    if kind is TimeKind.ABSENT:
        if ts is not None:
            raise SchemaError("'ts' must be null when tk='absent'")
        return None, kind
    if not _is_int(ts) or ts <= 0:
        raise SchemaError(f"'ts' must be positive .NET ticks, got {ts!r}")
    return ticks_to_ns(int(ts)), kind


def _dom_levels(data: Mapping[str, Any], key: str) -> tuple[BridgeLevel, ...]:
    raw = data.get(key)
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise SchemaError(f"{key!r} must be a list")
    levels = []
    for item in raw:
        if not (isinstance(item, list) and len(item) == 5):
            raise SchemaError(f"{key!r}: each entry must be [price, size, orders, id, closed]")
        price, size, orders, order_id, closed = item
        if not (_is_num(price) and _is_num(size)) or (orders is not None and not _is_num(orders)):
            raise SchemaError(f"{key!r}: invalid numbers in {item!r}")
        if (order_id is not None and not isinstance(order_id, str)) or not isinstance(closed, bool):
            raise SchemaError(f"{key!r}: invalid id/closed in {item!r}")
        levels.append(
            BridgeLevel(
                float(price),
                float(size),
                None if orders is None else float(orders),
                order_id=order_id,
                closed=closed,
            )
        )
    return tuple(levels)


def _mbp_levels(data: Mapping[str, Any], key: str) -> tuple[BridgeLevel, ...]:
    raw = data.get(key)
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise SchemaError(f"{key!r} must be a list")
    levels = []
    for item in raw:
        if not (isinstance(item, list) and len(item) == 5):
            raise SchemaError(f"{key!r}: each level must be [price, size, orders, ticks, kind]")
        price, size, orders, ticks, kind = item
        if not (_is_num(price) and _is_num(size)) or (orders is not None and not _is_num(orders)):
            raise SchemaError(f"{key!r}: invalid numbers in {item!r}")
        if not _is_int(ticks) or ticks < 0 or kind not in ("U", "L", "N"):
            raise SchemaError(f"{key!r}: invalid level time in {item!r}")
        levels.append(
            BridgeLevel(
                float(price),
                float(size),
                None if orders is None else float(orders),
                time_ns=ticks_to_ns(int(ticks)) if ticks > 0 else None,
                time_kind=TimeKind(kind) if ticks > 0 else None,
            )
        )
    return tuple(levels)


def _check_connection_fields(data: Mapping[str, Any]) -> None:
    if "conn_found" not in data:
        raise SchemaError("'conn_found' missing")
    if _req_bool(data, "conn_found"):
        for key in ("conn_state", "conn_name", "conn_vendor"):
            _opt_str(data, key)
        _opt_num(data, "conn_ping")


def parse_message(line: bytes | str) -> BridgeMessage:
    """Validate one line of the bridge. Raises SchemaError (with the reason) when it does not match."""
    try:
        data = json.loads(line)
    except (ValueError, UnicodeDecodeError) as exc:
        raise SchemaError(f"not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise SchemaError("a bridge line must be a JSON object")
    if data.get("v") != PROTOCOL_VERSION or isinstance(data.get("v"), bool):
        raise SchemaError(f"unsupported bridge protocol version {data.get('v')!r}")
    raw_type = data.get("type")
    if not isinstance(raw_type, str):
        raise SchemaError(f"unknown message type {raw_type!r}")
    try:
        mtype = MessageType(raw_type)
    except ValueError as exc:
        raise SchemaError(f"unknown message type {raw_type!r}") from exc
    unknown = set(data) - _COMMON_KEYS - _ALLOWED[mtype]
    if unknown:
        raise SchemaError(f"{mtype.value}: unexpected field(s) {sorted(unknown)}")

    sid = _opt_str(data, "sid", max_len=64)
    if not sid:
        raise SchemaError("'sid' (bridge session id) is mandatory")
    symbol = _opt_str(data, "sym", max_len=64)
    t_bridge_ns = ticks_to_ns(_req_int(data, "tb", minimum=DOTNET_UNIX_EPOCH_TICKS))
    seq: int | None = None
    if mtype is MessageType.HELLO:
        if "seq" in data:
            raise SchemaError("'hello' carries no sequence number")
    else:
        seq = _req_int(data, "seq", minimum=1)

    t_source_ns: int | None = None
    kind: TimeKind | None = None
    if mtype in SOURCE_TIMED_TYPES:
        t_source_ns, kind = _source_time(data)

    bids: tuple[BridgeLevel, ...] = ()
    asks: tuple[BridgeLevel, ...] = ()
    if mtype is MessageType.TRADE:
        _req_num(data, "px")
        _req_num(data, "sz", non_negative=True)
        for key in ("aggr", "tid", "tdir"):
            _opt_str(data, key)
    elif mtype is MessageType.QUOTE:
        for key in ("bid", "bsz", "ask", "asz"):
            _opt_num(data, key)
    elif mtype is MessageType.LEVEL2:
        if not _opt_str(data, "side"):
            raise SchemaError("'side' is mandatory for l2")
        _req_num(data, "px")
        _req_num(data, "sz", non_negative=True)
        _req_bool(data, "closed")
        _opt_str(data, "id")
        for key in ("n", "prio", "implied"):
            _opt_num(data, key)
    elif mtype is MessageType.DOM:
        bids, asks = _dom_levels(data, "bids"), _dom_levels(data, "asks")
    elif mtype is MessageType.MBP:
        _req_int(data, "req", minimum=1)
        bids, asks = _mbp_levels(data, "bids"), _mbp_levels(data, "asks")
    elif mtype is MessageType.CONNECTION:
        _check_connection_fields(data)
    else:  # HEARTBEAT, BYE, HELLO
        for key in COUNTER_FIELDS:
            _req_int(data, key, minimum=0)
        _check_connection_fields(data)
        if mtype is MessageType.HEARTBEAT:
            _req_int(data, "t_qt", minimum=0)
            _opt_str(data, "t_qt_kind")
            _req_int(data, "queue", minimum=0)
            _opt_str(data, "last_error", max_len=2048)
        elif mtype is MessageType.HELLO:
            for key in ("bridge_version", "quantower_version", "runtime", "sym_exchange", "sym_expiration"):
                _opt_str(data, key)
            for key in ("sym_id", "sym_root", "sym_description"):
                _opt_scalar(data, key)
            _opt_num(data, "sym_tick_size")
            _opt_num(data, "clock_resolution_us")
            _req_int(data, "levels_requested", minimum=1)
            _req_int(data, "snapshot_interval_ms", minimum=1)
            _req_bool(data, "stopwatch_high_resolution")
            _req_int(data, "seq_next", minimum=1)

    payload = {k: v for k, v in data.items() if k not in ("bids", "asks")}
    return BridgeMessage(
        type=mtype,
        session_id=sid,
        symbol=symbol,
        seq=seq,
        t_bridge_ns=t_bridge_ns,
        t_source_ns=t_source_ns,
        source_time_kind=kind,
        fields=MappingProxyType(payload),
        bids=bids,
        asks=asks,
    )
