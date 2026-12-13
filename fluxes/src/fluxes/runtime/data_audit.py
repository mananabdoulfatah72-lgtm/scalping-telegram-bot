"""Audit of the recorded data, source by source (directive phase 1, docs/formulas/audit_donnees_v1.md).

Read only, for each New York day of the archive, three levels kept apart:

* ARCHIVED: the lines and responses the sealed segments hold (each segment verified against its manifest);
* EXPLOITABLE: the lines the strict bridge parser accepts, the FederGEX responses that are snapshots of the
  channel, the periods the day inventory does not exclude (``runtime/inventory.py``);
* INTEGRATED: the bars of the fusion tables of the replays (:func:`integrated`).

Quantower bridge, per symbol and message type: counts in and out of the regular session, cadence per second
of the session, the three delays (bridge - source time, receipt - bridge, receipt - source time), source
times out of order, nature of the times, sequence losses (during a link, between two links), fields present
and null, values of the categorical fields, book levels really sent per side, signs of an order-by-order
book, and the configuration each link's hello declares.

FederGEX, per channel: valid responses, provider statuses, contents identical to the previous one, interval
between valid responses, delays (receipt - snapshot time, announced age, receipt - fetch time, receipt -
oldest Greek time) and every leaf path present, with its null, zero, non-finite and text values.

The bridge delays go into a logarithmic histogram (classes of ×10^(1/20), about 12 %): their quantiles are
the upper bound of a class, written « ≤ ». Every other figure is exact. No market value is kept: counts,
shares, delays and field names only."""

from __future__ import annotations

import json
import math
import re
from array import array
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Final

from fluxes.core.enums import DataMode, Source
from fluxes.core.errors import IntegrityError, SchemaError
from fluxes.core.time import NS_PER_MS, NS_PER_S, ns_to_zone
from fluxes.ingestion.federgex.discovery import NonFinite
from fluxes.ingestion.quantower.protocol import (
    MARKET_DATA_TYPES,
    SOURCE_TIMED_TYPES,
    BridgeMessage,
    MessageType,
    parse_message,
)
from fluxes.ingestion.quantower.recorder import STREAM as BRIDGE_STREAM
from fluxes.intelligence.fusion import UNKNOWN_VALUES, FusionRow, data_need
from fluxes.normalization.federgex import parse_snapshot
from fluxes.normalization.federgex_mapping import FederGexMapping
from fluxes.runtime.inventory import (
    DayInventory,
    Interval,
    InventorySettings,
    _bridge_lines,
    _Scan,
    _segments,
    build_inventory,
    day_bounds,
    iter_verified,
    run_of,
)
from fluxes.storage.layout import raw_stream_dir
from fluxes.storage.raw_archive import MANIFEST_SUFFIX

_MARKET: Final = frozenset(t.value for t in MARKET_DATA_TYPES)
_TIMED: Final = frozenset(t.value for t in SOURCE_TIMED_TYPES)
_CATEGORICAL: Final[Mapping[str, tuple[str, ...]]] = {
    "trade": ("aggr", "tdir"),
    "l2": ("side", "closed", "implied"),
}
"""Fields whose values are counted (at most ``_MAX_VALUES`` distinct ones each)."""
_MAX_VALUES: Final = 12
_MAX_IDS_PER_PRICE: Final = 64
_COUNTERS: Final = ("drop_noclient", "drop_full", "lost_write", "n_err")
"""Cumulative counters of the heartbeats: what each link lost, by difference between its first and last."""
_HELLO_KEYS: Final = (
    "bridge_version",
    "levels_requested",
    "snapshot_interval_ms",
    "sym_tick_size",
    "clock_resolution_us",
    "stopwatch_high_resolution",
)
_DIGITS: Final = re.compile(r"\d+")


# ===================================================================================== measures
def _delay_class(ms: float) -> int:
    size = abs(ms)
    k = 0 if size < 1e-3 else 1 + math.floor(20 * math.log10(size / 1e-3))
    return -k if ms < 0 else k


def _class_bound(k: int) -> float:
    """Upper bound (towards +infinity) of a delay class, in ms."""
    if k > 0:
        return 1e-3 * 10 ** (k / 20)
    if k < 0:
        return -1e-3 * 10 ** ((-k - 1) / 20)
    return 1e-3


@dataclass(slots=True)
class Delays:
    """Delays in ms: exact count, mean, minimum, maximum and number of negative ones; quantiles at the
    resolution of the logarithmic classes (signed, so a clock out of step shows as negative delays)."""

    classes: Counter[int] = field(default_factory=Counter)
    n: int = 0
    negative: int = 0
    total: float = 0.0
    low: float = math.inf
    high: float = -math.inf

    def add(self, ms: float) -> None:
        self.n += 1
        self.total += ms
        self.low = min(self.low, ms)
        self.high = max(self.high, ms)
        self.negative += ms < 0
        self.classes[_delay_class(ms)] += 1

    def merge(self, other: Delays) -> None:
        self.classes.update(other.classes)
        self.n += other.n
        self.negative += other.negative
        self.total += other.total
        self.low = min(self.low, other.low)
        self.high = max(self.high, other.high)

    @property
    def mean(self) -> float | None:
        return self.total / self.n if self.n else None

    def quantile(self, q: float) -> float | None:
        if not self.n:
            return None
        target, seen = max(1, math.ceil(q * self.n)), 0
        for k in sorted(self.classes):
            seen += self.classes[k]
            if seen >= target:
                return min(_class_bound(k), self.high)
        return self.high


def quantile(values: Sequence[float], q: float) -> float | None:
    """Exact quantile (nearest rank) of a list: None when empty."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(q * len(ordered)) - 1)]


# ======================================================================================= bridge
@dataclass(slots=True)
class KindAudit:
    """One message type of one symbol over a day."""

    seconds: int
    """Length of the regular session in seconds: one cadence cell per second."""
    lines: int = 0
    in_session: int = 0
    first_ns: int | None = None
    last_ns: int | None = None
    time_kinds: Counter[str] = field(default_factory=Counter)
    out_of_order: int = 0
    bridge_delay: Delays = field(default_factory=Delays)
    """Bridge clock - time carried by the Quantower message (two clocks: the PC's and the source's)."""
    local_delay: Delays = field(default_factory=Delays)
    """Receipt by FLUXES - bridge clock (one clock: the PC's)."""
    total_delay: Delays = field(default_factory=Delays)
    """Receipt by FLUXES - time carried by the message."""
    present: Counter[str] = field(default_factory=Counter)
    null: Counter[str] = field(default_factory=Counter)
    values: Counter[str] = field(default_factory=Counter)
    levels: Counter[str] = field(default_factory=Counter)
    """``bids=N`` / ``asks=N``: snapshots (dom, mbp) holding N levels on that side."""
    level_total: int = 0
    level_fields: Counter[str] = field(default_factory=Counter)
    off_tick: int = 0
    tick_checked: int = 0
    crossed: int = 0
    duplicate_price: int = 0
    several_ids: int = 0
    per_second: array[int] = field(init=False)
    """Messages received during each second of the regular session."""

    def __post_init__(self) -> None:
        self.per_second = array("q", bytes(8 * self.seconds))


@dataclass(slots=True)
class SymbolAudit:
    seconds: int
    kinds: dict[str, KindAudit] = field(default_factory=dict)
    rejected: Counter[str] = field(default_factory=Counter)
    seq_messages: int = 0
    lost_in_link: int = 0
    lost_between_links: int = 0
    seq_backwards: int = 0
    hello: Counter[str] = field(default_factory=Counter)
    links: set[tuple[str, int]] = field(default_factory=set)
    runs: set[str] = field(default_factory=set)
    heartbeats: int = 0
    states: Counter[str] = field(default_factory=Counter)
    queue_max: int = 0
    lost_counters: Counter[str] = field(default_factory=Counter)

    def kind(self, name: str) -> KindAudit:
        found = self.kinds.get(name)
        if found is None:
            found = self.kinds[name] = KindAudit(self.seconds)
        return found


@dataclass(slots=True)
class _BridgeState:
    names: dict[tuple[str, int], str] = field(default_factory=dict)
    ticks: dict[str, float] = field(default_factory=dict)
    last_seq: dict[str, tuple[int, tuple[str, int]]] = field(default_factory=dict)
    last_source: dict[tuple[str, str, str, int], int] = field(default_factory=dict)
    live_ids: defaultdict[tuple[str, str, float], set[str]] = field(default_factory=lambda: defaultdict(set))
    counters: dict[tuple[str, int], tuple[str, dict[str, int], dict[str, int]]] = field(default_factory=dict)


def _on_tick(price: float, tick: float) -> bool:
    steps = price / tick
    return abs(steps - round(steps)) < 1e-6


def _fields(kind: KindAudit, mtype: str, message: BridgeMessage, audited: Sequence[str]) -> None:
    payload = message.fields
    for name in audited:
        if name not in payload:
            continue
        if payload[name] is None:
            kind.null[name] += 1
        else:
            kind.present[name] += 1
    for name in _CATEGORICAL.get(mtype, ()):
        value = payload.get(name)
        text = "null" if value is None else str(value).lower() if isinstance(value, bool) else str(value)
        key = f"{name}={text}"
        if key in kind.values or sum(1 for k in kind.values if k.startswith(name + "=")) < _MAX_VALUES:
            kind.values[key] += 1
        else:
            kind.values[f"{name}=(autre)"] += 1


def _book(kind: KindAudit, mtype: str, message: BridgeMessage) -> None:
    for side, levels in (("bids", message.bids), ("asks", message.asks)):
        kind.levels[f"{side}={len(levels)}"] += 1
        kind.level_total += len(levels)
        prices: set[float] = set()
        for level in levels:
            kind.level_fields["orders"] += level.orders is not None
            if mtype == MessageType.DOM.value:
                kind.level_fields["order_id"] += level.order_id is not None
                kind.level_fields["closed"] += level.closed is True
                if level.price in prices:
                    kind.duplicate_price += 1
                prices.add(level.price)
            else:
                kind.level_fields["time"] += level.time_ns is not None


def _market(
    entry: SymbolAudit,
    state: _BridgeState,
    message: BridgeMessage,
    t: int,
    link: tuple[str, int],
    window: Interval,
    audited: Mapping[str, Sequence[str]],
) -> None:
    mtype = message.type.value
    kind = entry.kind(mtype)
    kind.lines += 1
    kind.first_ns = t if kind.first_ns is None else min(kind.first_ns, t)
    kind.last_ns = t if kind.last_ns is None else max(kind.last_ns, t)
    if window.start_ns <= t < window.end_ns:
        kind.in_session += 1
        kind.per_second[(t - window.start_ns) // NS_PER_S] += 1
    kind.local_delay.add((t - message.t_bridge_ns) / NS_PER_MS)
    if mtype in _TIMED:
        kind.time_kinds[message.source_time_kind.value if message.source_time_kind else "?"] += 1
        if message.t_source_ns is not None:
            kind.bridge_delay.add((message.t_bridge_ns - message.t_source_ns) / NS_PER_MS)
            kind.total_delay.add((t - message.t_source_ns) / NS_PER_MS)
            key = (message.symbol or "?", mtype, *link)
            previous = state.last_source.get(key)
            if previous is not None and message.t_source_ns < previous:
                kind.out_of_order += 1
            state.last_source[key] = message.t_source_ns
    _fields(kind, mtype, message, audited.get(mtype, ()))
    payload = message.fields
    tick = state.ticks.get(message.symbol or "")
    if mtype in ("trade", "l2") and tick:
        kind.tick_checked += 1
        kind.off_tick += not _on_tick(float(payload["px"]), tick)
    if mtype == "quote":
        bid, ask = payload.get("bid"), payload.get("ask")
        kind.crossed += bid is not None and ask is not None and bid >= ask
    elif mtype == "l2" and payload.get("id") is not None:
        ids = state.live_ids[(message.symbol or "?", str(payload["side"]), float(payload["px"]))]
        if payload["closed"]:
            ids.discard(str(payload["id"]))
        elif len(ids) < _MAX_IDS_PER_PRICE:
            ids.add(str(payload["id"]))
        kind.several_ids += len(ids) > 1
    elif mtype in ("dom", "mbp"):
        _book(kind, mtype, message)


def _sequence(entry: SymbolAudit, state: _BridgeState, message: BridgeMessage, link: tuple[str, int]) -> None:
    if message.seq is None:
        return
    entry.seq_messages += 1
    previous = state.last_seq.get(message.session_id)
    if previous is not None:
        last, last_link = previous
        if message.seq <= last:
            entry.seq_backwards += 1
        elif message.seq > last + 1:
            if last_link == link:
                entry.lost_in_link += message.seq - last - 1
            else:
                entry.lost_between_links += message.seq - last - 1
    state.last_seq[message.session_id] = (max(message.seq, previous[0]) if previous else message.seq, link)


def _service(entry: SymbolAudit, state: _BridgeState, message: BridgeMessage, link: tuple[str, int]) -> None:
    payload = message.fields
    if message.type is MessageType.HELLO:
        for key in _HELLO_KEYS:
            entry.hello[f"{key}={payload.get(key)}"] += 1
        tick = payload.get("sym_tick_size")
        if isinstance(tick, int | float) and not isinstance(tick, bool) and tick > 0 and message.symbol:
            state.ticks[message.symbol] = float(tick)
    if message.type in (MessageType.HELLO, MessageType.HEARTBEAT, MessageType.BYE):
        if message.type is MessageType.HEARTBEAT:
            entry.heartbeats += 1
            entry.states[str(payload.get("conn_state"))] += 1
            queue = payload.get("queue")
            if isinstance(queue, int):
                entry.queue_max = max(entry.queue_max, queue)
        values = {k: int(payload[k]) for k in _COUNTERS if isinstance(payload.get(k), int)}
        known = state.counters.get(link)
        sym = message.symbol or "?"
        state.counters[link] = (sym, known[1] if known else values, values)


@dataclass(slots=True)
class _BridgeDay:
    lo: int
    hi: int
    window: Interval
    seconds: int
    audited: Mapping[str, Sequence[str]]
    symbols: dict[str, SymbolAudit] = field(default_factory=dict)
    state: _BridgeState = field(default_factory=_BridgeState)

    def entry(self, sym: str) -> SymbolAudit:
        if sym not in self.symbols:
            self.symbols[sym] = SymbolAudit(self.seconds)
        return self.symbols[sym]

    def line(self, run: str, link: tuple[str, int], raw: bytes, t: int) -> None:
        state = self.state
        try:
            message = parse_message(raw)
        except SchemaError as exc:
            if self.lo <= t < self.hi:
                self.entry(state.names.get(link, "?")).rejected[str(exc).split(", got")[0][:160]] += 1
            return
        if message.type is MessageType.HELLO and message.symbol:
            state.names[link] = message.symbol
        if not self.lo <= t < self.hi:
            return
        entry = self.entry(message.symbol or state.names.get(link, "?"))
        entry.links.add(link)
        entry.runs.add(run)
        _sequence(entry, state, message, link)
        if message.type.value in _MARKET:
            _market(entry, state, message, t, link, self.window, self.audited)
        else:
            _service(entry, state, message, link)


def bridge_day(
    data_dir: Path,
    day: date,
    window: Interval,
    timezone: str,
    audited: Mapping[str, Sequence[str]],
    *,
    mode: DataMode,
    scan: _Scan,
) -> dict[str, SymbolAudit]:
    """Every line of the bridge received during the New York day ``day``, per symbol. ``audited``: per
    message type, the fields whose presence is counted."""
    lo, hi = day_bounds(day, timezone)
    day_audit = _BridgeDay(lo, hi, window, (window.end_ns - window.start_ns) // NS_PER_S, audited)
    stream_dir = raw_stream_dir(data_dir, mode, Source.QUANTOWER, BRIDGE_STREAM)
    for manifest in _segments(stream_dir, day, data_dir, scan):
        run = run_of(manifest)
        try:
            for record in iter_verified(manifest):
                for link_id, raw, t in _bridge_lines(record):
                    day_audit.line(run, (run, link_id), raw, t)
        except (IntegrityError, OSError, ValueError, KeyError) as exc:
            scan.corrupt.append(f"{manifest.relative_to(data_dir).as_posix()} ({exc})")
    out, state = day_audit.symbols, day_audit.state
    for sym, first, last in state.counters.values():
        if sym in out:
            for key in _COUNTERS:
                if key in first and key in last and last[key] >= first[key]:
                    out[sym].lost_counters[key] += last[key] - first[key]
    return out


# ===================================================================================== FederGEX
@dataclass(slots=True)
class ChannelAudit:
    """The valid responses of one FederGEX channel over a day."""

    responses: int = 0
    in_session: int = 0
    unreadable: Counter[str] = field(default_factory=Counter)
    identical: int = 0
    statuses: Counter[str] = field(default_factory=Counter)
    issues: Counter[str] = field(default_factory=Counter)
    missing: Counter[str] = field(default_factory=Counter)
    unknown: Counter[str] = field(default_factory=Counter)
    intervals_s: list[float] = field(default_factory=list)
    """Between two valid responses received during the session."""
    snapshot_delay_ms: list[float] = field(default_factory=list)
    age_ms: list[float] = field(default_factory=list)
    fetch_delay_ms: list[float] = field(default_factory=list)
    greeks_delay_ms: list[float] = field(default_factory=list)
    paths: dict[str, list[int]] = field(default_factory=dict)
    """Leaf path -> [responses holding it, values, null, non-finite, text or boolean, zero]."""
    runs: set[str] = field(default_factory=set)
    last_sha: str | None = None
    last_t: int | None = None
    """Fingerprint and receive time of the last valid response: the next one is compared to them."""


def _walk(value: Any, star: str, prefix: str, out: dict[str, list[int]]) -> None:
    """Leaves of a response in the audit notation of ``normalization.federgex.leaf_paths``."""
    if isinstance(value, dict):
        for key, item in value.items():
            name = "*" if prefix == star else str(key)
            _walk(item, star, f"{prefix}.{name}" if prefix else name, out)
    elif isinstance(value, list):
        for item in value:
            _walk(item, star, prefix + "[]", out)
    else:
        cell = out.get(prefix)
        if cell is None:
            cell = out[prefix] = [0, 0, 0, 0, 0]
        cell[0] += 1
        if value is None:
            cell[1] += 1
        elif isinstance(value, NonFinite):
            cell[2] += 1
        elif isinstance(value, bool | str):
            cell[3] += 1
        elif value == 0:
            cell[4] += 1


def federgex_day(
    data_dir: Path,
    channel: str,
    day: date,
    window: Interval,
    timezone: str,
    mapping: FederGexMapping,
    *,
    mode: DataMode,
    scan: _Scan,
) -> ChannelAudit:
    lo, hi = day_bounds(day, timezone)
    audit = ChannelAudit()
    stream_dir = raw_stream_dir(data_dir, mode, Source.FEDERGEX, channel)
    for manifest in _segments(stream_dir, day, data_dir, scan):
        try:
            for record in iter_verified(manifest):
                if lo <= record.ts_recv_ns < hi:
                    audit.runs.add(run_of(manifest))
                    _response(audit, record.body, record.ts_recv_ns, channel, mapping, window)
        except (IntegrityError, OSError, ValueError, KeyError) as exc:
            scan.corrupt.append(f"{manifest.relative_to(data_dir).as_posix()} ({exc})")
    return audit


def _response(
    audit: ChannelAudit,
    body: bytes,
    t: int,
    channel: str,
    mapping: FederGexMapping,
    window: Interval,
) -> None:
    audit.responses += 1
    parsed = parse_snapshot(body, channel, mapping)
    if parsed.data is None:
        audit.unreadable[_DIGITS.sub("#", parsed.error or "?")] += 1
        return
    if window.start_ns <= t < window.end_ns:
        audit.in_session += 1
        if audit.last_t is not None and audit.last_t >= window.start_ns:
            audit.intervals_s.append((t - audit.last_t) / NS_PER_S)
    audit.identical += parsed.content_sha256 == audit.last_sha
    audit.last_sha, audit.last_t = parsed.content_sha256, t
    audit.statuses[parsed.provider_status or "(absent)"] += 1
    audit.issues.update(_DIGITS.sub("#", issue) for issue in parsed.issues)
    audit.missing.update(parsed.missing_paths)
    audit.unknown.update(parsed.unknown_paths)
    if parsed.ts_source_ns is not None:
        audit.snapshot_delay_ms.append((t - parsed.ts_source_ns) / NS_PER_MS)
    if parsed.provider_age_ms is not None:
        audit.age_ms.append(float(parsed.provider_age_ms))
    if parsed.fetched_at_ns is not None:
        audit.fetch_delay_ms.append((t - parsed.fetched_at_ns) / NS_PER_MS)
    if parsed.greeks_oldest_source_ns is not None:
        audit.greeks_delay_ms.append((t - parsed.greeks_oldest_source_ns) / NS_PER_MS)
    leaves: dict[str, list[int]] = {}
    _walk(parsed.data, mapping.greeks.path, "", leaves)
    for path, cell in leaves.items():
        total = audit.paths.get(path)
        if total is None:
            total = audit.paths[path] = [0, 0, 0, 0, 0, 0]
        total[0] += 1
        for i, n in enumerate(cell, start=1):
            total[i] += n


# =================================================================================== integrated
@dataclass(slots=True)
class IntegratedDay:
    """The bars of the fusion tables for one day and one symbol."""

    bars: int = 0
    ok: int = 0
    complete: Counter[str] = field(default_factory=Counter)
    stopped: int = 0
    known: Counter[str] = field(default_factory=Counter)
    """Per condition: bars where its value is known (neither INDETERMINE nor INDISPONIBLE)."""
    events: Counter[tuple[str, str, str]] = field(default_factory=Counter)
    """(source, kind, data need) -> bars where the event was seen on data of quality OK."""
    degraded_events: int = 0
    options_events: Counter[str] = field(default_factory=Counter)
    """Per options engine and channel (``greeks SPX``...): bars where one of its events was known."""


def integrated(rows: Iterable[FusionRow]) -> dict[tuple[str, str], IntegratedDay]:
    out: dict[tuple[str, str], IntegratedDay] = {}
    for row in rows:
        facts = row.facts
        entry = out.setdefault((facts.day.isoformat(), facts.symbol), IntegratedDay())
        entry.bars += 1
        entry.ok += facts.bar_quality == "OK"
        entry.complete.update(need for need, done in facts.complete.items() if done)
        entry.stopped += bool(facts.stopped)
        entry.known.update(name for name, value in facts.conditions if value and value not in UNKNOWN_VALUES)
        for token in facts.events:
            source, kind, _ = token.split("/", 2)
            entry.events[(source, kind, data_need(source, kind) or "-")] += 1
        entry.degraded_events += bool(facts.degraded_events)
        entry.options_events.update({token.split("/", 1)[0] for token in facts.options_events})
    return out


# ========================================================================================= day
@dataclass(frozen=True, slots=True)
class DayAudit:
    day: str
    inventory: DayInventory
    """The day inventory: what is EXPLOITABLE (gaps, unusable periods, segments set aside)."""
    bridge: Mapping[str, SymbolAudit]
    federgex: Mapping[str, ChannelAudit]


def audit_day(
    data_dir: Path,
    report_dir: Path,
    day: date,
    settings: InventorySettings,
    mapping: FederGexMapping,
    audited: Mapping[str, Sequence[str]],
    *,
    mode: DataMode,
    built_at_ns: int,
    fluxes_version: str,
) -> DayAudit:
    inventory = build_inventory(
        data_dir, report_dir, day, settings, mode=mode, built_at_ns=built_at_ns, fluxes_version=fluxes_version
    )
    window, scan = inventory.session, _Scan()  # segments set aside: already listed by the inventory
    bridge = bridge_day(data_dir, day, window, settings.timezone, audited, mode=mode, scan=scan)
    channels = {
        ch: federgex_day(data_dir, ch, day, window, settings.timezone, mapping, mode=mode, scan=scan)
        for ch in settings.federgex_channels
    }
    return DayAudit(day.isoformat(), inventory, bridge, channels)


def recorded_days(data_dir: Path, mode: DataMode, channels: Sequence[str], timezone: str) -> list[date]:
    """New York days whose receive times the sealed segments cover (read from the manifests only)."""
    folders = [raw_stream_dir(data_dir, mode, Source.QUANTOWER, BRIDGE_STREAM)]
    folders += [raw_stream_dir(data_dir, mode, Source.FEDERGEX, ch) for ch in channels]
    days: set[date] = set()
    for folder in folders:
        if not folder.is_dir():
            continue
        for manifest in folder.glob(f"*/*{MANIFEST_SUFFIX}"):
            try:
                content = json.loads(manifest.read_text(encoding="utf-8"))
                first, last = int(content["first_ts_recv_ns"]), int(content["last_ts_recv_ns"])
            except (OSError, ValueError, KeyError, TypeError):
                continue
            start, end = ns_to_zone(first, timezone).date(), ns_to_zone(last, timezone).date()
            while start <= end:
                days.add(start)
                start = date.fromordinal(start.toordinal() + 1)
    return sorted(days)
