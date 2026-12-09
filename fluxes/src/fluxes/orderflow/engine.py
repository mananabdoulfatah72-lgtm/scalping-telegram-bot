"""Order-flow engine v0 on the FLUXES Quantower data bridge (ES / MES, Rithmic through Quantower).

Input: the bridge messages as parsed by ``ingestion.quantower.protocol``, in the order they were
received, with their receive time. Time comes ONLY from the messages: a replay of the archive and
the live stream give the same bars.

Per symbol it maintains:

* the trades in bridge sequence order -> bars of volume, aggressive buys / sells, delta, cumulative
  delta of the CME trading day, volume at price split bid / ask (footprint), intensity;
* the displayed book by price, from the Level2 increments, checked against and re-synchronised from
  the platform's aggregated snapshots (``mbp``) or full pushed books (``dom``);
* the quality of what it computes: lost messages, silences, delay beyond the fastest delivery
  observed, platform disconnections, excluded or late trades, book not synchronised;
* what explains a delay: late trades are grouped into episodes, set against the bridge heartbeats
  (a timer of the bridge inside Quantower: when the beats stop, Quantower or the PC stopped running
  it), the connection ping Quantower announces and the bridge queue.

Bars are cut on the SOURCE time of the messages (the time Quantower attaches to them). A bar is
closed once the stream clock (highest source time seen) passes its end plus a grace period; a trade
that arrives later is counted apart, never added to a closed bar.

The aggressor side is Quantower's ``AggressorFlag``. Whether Quantower relays the exchange's
aggressor or derives it cannot be known from its API: it is reported as provided by the platform,
and nothing is estimated when it is missing (such volume stays out of the delta, and the bar says so).
"""

from __future__ import annotations

import math
from array import array
from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from itertools import pairwise
from typing import Any, Final

from fluxes.config.models import QualitySettings, SessionsSettings
from fluxes.core.calendar import CmeCalendar
from fluxes.core.enums import AggressorSide, BookSide, DataMode, QualityStatus
from fluxes.core.errors import ConfigurationError, OffTickPriceError, SchemaError, UnitError
from fluxes.core.instruments import InstrumentSpec
from fluxes.core.time import NS_PER_MS, NS_PER_S, ns_to_zone
from fluxes.data_quality.clock import RollingMinimum
from fluxes.ingestion.quantower.acceptance import instrument_root
from fluxes.ingestion.quantower.protocol import (
    SOURCE_TIMED_TYPES,
    BridgeLevel,
    BridgeMessage,
    MessageType,
    TimeKind,
)
from fluxes.orderflow.bars import BarBuilder, BookView, FlowBar, Quote
from fluxes.orderflow.book import Level, LevelDifference, PriceBook

_DAY_NS: Final = 86_400 * NS_PER_S
HEARTBEAT_PERIOD_NS: Final = NS_PER_S
"""Period of the bridge heartbeat (``HeartbeatPeriodMs`` in bridges/quantower). Two periods or more
between two beats: beats were missing."""
EPISODE_JOIN_NS: Final = 5 * NS_PER_S
"""Late trades closer than this (source time) belong to the same delay episode."""
DIFFERENCES_KEPT: Final = 20
_MAX_SOURCE_AHEAD_NS: Final = 60 * NS_PER_S
TradeListener = Callable[[str, int, int], None]
"""Told of a trade put into a bar: symbol, source time (ns), price (ticks)."""
"""A source time this far ahead of the bridge clock is not a time: it would close bars early."""
_USABLE_KINDS: Final = frozenset({TimeKind.UTC, TimeKind.LOCAL_CONVERTED})
_AGGRESSOR: Final[Mapping[str, AggressorSide]] = {"Buy": AggressorSide.BUY, "Sell": AggressorSide.SELL}
_SIDES: Final[Mapping[str, BookSide]] = {"Bid": BookSide.BID, "Ask": BookSide.ASK}
MBO_REASON: Final = (
    "comportement ordre par ordre (MBO) observé : la reconstruction du carnet par prix n'est pas garantie"
)
AGGRESSOR_PROVENANCE: Final = (
    "fourni par la plateforme (AggressorFlag de Quantower), jamais estimé par FLUXES"
)


@dataclass(frozen=True, slots=True)
class OrderFlowSettings:
    bar_ns: int
    close_grace_ns: int
    book_levels: int
    max_silence_rth_ns: int
    max_silence_overnight_ns: int
    max_excess_delay_ns: int
    delay_window_ns: int
    max_clock_lag_ns: int
    display_timezone: str
    calendar: CmeCalendar
    book_near_ticks: int = 10
    """Per-price book flow is counted within this many ticks of the best price of its side."""

    def __post_init__(self) -> None:
        if self.bar_ns <= 0 or _DAY_NS % self.bar_ns:
            raise ConfigurationError("la durée d'une barre doit diviser exactement une journée (ex. 60 s)")
        if not 0 <= self.close_grace_ns < self.bar_ns:
            raise ConfigurationError(
                "le délai de clôture d'une barre doit être positif et plus court qu'elle"
            )
        if self.book_levels < 1:
            raise ConfigurationError("au moins un niveau de carnet")
        if self.book_near_ticks < 1:
            raise ConfigurationError("le flux du carnet se compte à au moins un tick du meilleur prix")

    @classmethod
    def from_config(
        cls,
        quality: QualitySettings,
        sessions: SessionsSettings,
        display_timezone: str,
        *,
        bar_seconds: float = 60.0,
        close_grace_seconds: float = 2.0,
        book_levels: int = 10,
        book_near_ticks: int = 10,
    ) -> OrderFlowSettings:
        market = quality.feeds.rithmic_market_data
        return cls(
            bar_ns=round(bar_seconds * NS_PER_S),
            close_grace_ns=round(close_grace_seconds * NS_PER_S),
            book_levels=book_levels,
            max_silence_rth_ns=round(market.max_silence_seconds_rth * NS_PER_S),
            max_silence_overnight_ns=round(market.max_silence_seconds_overnight * NS_PER_S),
            max_excess_delay_ns=round(market.max_excess_delay_ms * NS_PER_MS),
            delay_window_ns=round(market.delay_window_seconds * NS_PER_S),
            max_clock_lag_ns=round(quality.clock.max_abs_skew_ms * NS_PER_MS),
            display_timezone=display_timezone,
            calendar=CmeCalendar.from_settings(sessions.cme_equity_index_futures),
            book_near_ticks=book_near_ticks,
        )

    def label(self, ts_ns: int) -> str:
        local = ns_to_zone(ts_ns, self.display_timezone)
        return f"{local:%H:%M:%S} {local.tzname()}"


@dataclass(slots=True)
class DelayEpisode:
    """Trades delivered later than the threshold beyond the fastest delivery, close to each other."""

    first_source_ns: int
    last_source_ns: int
    window_start_ns: int
    """Bridge clock: when the earliest of them would have arrived at the fastest delivery."""
    last_bridge_ns: int
    trades: int = 0
    max_excess_ns: int = 0
    max_excess_at_ns: int = 0
    """Source time of the trade delivered with the largest delay of the episode."""


@dataclass(frozen=True, slots=True)
class HeartbeatWindow:
    beats: int
    max_gap_ns: int | None
    """Longest interval between two beats overlapping the window (None: no beat around it)."""
    max_ping_ms: float | None
    max_queue: int | None


@dataclass(slots=True)
class HeartbeatLog:
    """The bridge heartbeats: bridge time, connection ping announced by Quantower (ms), bridge queue."""

    times: array[int] = field(default_factory=lambda: array("q"))
    pings: array[float] = field(default_factory=lambda: array("d"))
    """NaN when the beat carries no ping."""
    queues: array[int] = field(default_factory=lambda: array("q"))
    """-1 when the beat carries no queue length."""
    ordered: bool = True
    """False once the bridge clock went back (time resynchronised during the run)."""

    def add(self, t_ns: int, ping: object, queue: object) -> None:
        if self.times and t_ns < self.times[-1]:
            self.ordered = False
        self.times.append(t_ns)
        if isinstance(ping, int | float) and not isinstance(ping, bool) and math.isfinite(ping):
            self.pings.append(float(ping))
        else:
            self.pings.append(math.nan)
        self.queues.append(queue if isinstance(queue, int) and not isinstance(queue, bool) else -1)

    def __len__(self) -> int:
        return len(self.times)

    def gaps(self, longer_than_ns: int) -> list[tuple[int, int]]:
        """(previous beat, next beat) for every interval longer than ``longer_than_ns``."""
        return [(a, b) for a, b in pairwise(self.times) if b - a > longer_than_ns]

    def window(self, start_ns: int, end_ns: int) -> HeartbeatWindow:
        """Beats inside [start, end], and the longest interval between two consecutive beats that
        overlaps it (the beats just before and just after count: a window with no beat at all shows
        the whole interval around it)."""
        times, count = self.times, len(self.times)
        inside: range | list[int]
        pairs: range | list[int]  # j: the interval from beat j - 1 to beat j
        if self.ordered:
            first, last = bisect_left(times, start_ns), bisect_right(times, end_ns)
            inside = range(first, last)
            pairs = range(max(first, 1), min(last + 1, count))
        else:
            inside = [i for i, t in enumerate(times) if start_ns <= t <= end_ns]
            pairs = [j for j in range(1, count) if times[j - 1] <= end_ns and times[j] >= start_ns]
        gaps = [times[j] - times[j - 1] for j in pairs if times[j] >= times[j - 1]]
        pings = [self.pings[i] for i in inside if not math.isnan(self.pings[i])]
        queues = [self.queues[i] for i in inside if self.queues[i] >= 0]
        return HeartbeatWindow(
            len(inside),
            max(gaps) if gaps else None,
            max(pings) if pings else None,
            max(queues) if queues else None,
        )


@dataclass(slots=True)
class FlowTotals:
    """Counts over the whole stream of one symbol (for the final report)."""

    messages: Counter[str] = field(default_factory=Counter)
    sessions: set[str] = field(default_factory=set)
    first_source_ns: int | None = None
    last_source_ns: int | None = None
    bars: int = 0
    complete_bars: int = 0
    ok_bars: int = 0
    trades: int = 0
    volume: int = 0
    buy_volume: int = 0
    sell_volume: int = 0
    unknown_volume: int = 0
    excluded: Counter[str] = field(default_factory=Counter)
    late_trades: int = 0
    without_source_time: int = 0
    aggressor_check: Counter[str] = field(default_factory=Counter)
    snapshots: int = 0
    rejected_snapshots: int = 0
    initial_syncs: int = 0
    compared: int = 0
    agreed: int = 0
    first_difference: LevelDifference | None = None
    differences: Counter[tuple[BookSide, int]] = field(default_factory=Counter)
    """Disagreeing snapshots, by side and index (0 = best) of their first differing level."""
    differences_never_received: int = 0
    """...of which the snapshot showed, there, a price the rebuilt book had never received."""
    difference_log: list[tuple[int, LevelDifference, bool]] = field(default_factory=list)
    """The first DIFFERENCES_KEPT: (bridge time of the snapshot, difference, price never received)."""
    initial_sync_ns: int | None = None
    max_depth: dict[BookSide, int] = field(default_factory=lambda: {BookSide.BID: 0, BookSide.ASK: 0})
    """Most levels the rebuilt book held on each side just before a comparison."""
    dom_books: int = 0
    lost_messages: int = 0
    lost_by_place: Counter[str] = field(default_factory=Counter)
    """The same messages, by where their gap was seen (LOST_IN_LINK, LOST_AT_OPEN, LOST_BETWEEN_LINKS)."""
    lost_without_receiver: int = 0
    """Of those between two links, how many the bridge itself counted as dropped because no receiver
    was connected (its ``drop_noclient`` counter): never sent, so not a loss of any recording."""
    out_of_order: int = 0
    max_silence_ns: int = 0
    max_silence_at_ns: int | None = None
    silences_flagged: int = 0
    min_clock_gap_ns: int | None = None
    clock_gap_samples: int = 0
    excess_ms: Counter[int] = field(default_factory=Counter)
    max_excess_ns: int = 0
    max_excess_at_ns: int | None = None
    delayed_trades: int = 0
    delay_episodes: list[DelayEpisode] = field(default_factory=list)
    heartbeats: HeartbeatLog = field(default_factory=HeartbeatLog)
    receipt_ms: Counter[int] = field(default_factory=Counter)
    unusable_source_time: Counter[str] = field(default_factory=Counter)
    anomalies: Counter[str] = field(default_factory=Counter)
    disconnections: Counter[str] = field(default_factory=Counter)
    tick_size_note: str | None = None


LOST_IN_LINK: Final = "dans la liaison"
LOST_AT_OPEN: Final = "à l'ouverture de la liaison"
LOST_BETWEEN_LINKS: Final = "entre deux liaisons"


def _counter(value: object) -> int | None:
    """A cumulative counter of the bridge, when it is one."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


@dataclass(slots=True)
class _SessionSeq:
    last: int | None = None
    no_client: int | None = None
    """Last ``drop_noclient`` counter of the bridge session (hello, heartbeat, bye)."""
    expect_next: int | None = None


class SymbolFlow:
    """Order flow of ONE symbol, fed with its bridge messages in receive order."""

    def __init__(
        self,
        symbol: str,
        spec: InstrumentSpec,
        settings: OrderFlowSettings,
        data_mode: DataMode,
        on_trade: TradeListener | None = None,
    ) -> None:
        if spec.tick_size is None:
            raise ConfigurationError(f"{spec.root} : instrument sans grille de cotation")
        self.symbol = symbol
        self._on_trade = on_trade
        self.spec = spec
        self.settings = settings
        self.data_mode = data_mode
        self.book = PriceBook()
        self.totals = FlowTotals()
        self.mbo_observed = False
        self.conn_state: str | None = None
        self._bars: dict[int, BarBuilder] = {}
        self._current: BarBuilder | None = None
        self._hw_ns: int | None = None
        self._resuming = False
        self._cvd = 0
        self._cvd_day: str | None = None
        self._cvd_since_ns = 0
        self._sessions: dict[str, _SessionSeq] = {}
        self._last_session: str | None = None
        self._last_md_recv_ns: int | None = None
        self._delay_floor = RollingMinimum(settings.delay_window_ns)
        self._bid: int | None = None
        self._ask: int | None = None
        self._last_quote: Quote | None = None
        """Last complete quote (best bid, size, best ask, size) since the last loss: the reference of the
        next order-flow imbalance term."""
        self._near = settings.book_near_ticks
        self._live_ids: dict[tuple[BookSide, int], set[str]] = {}

    # ------------------------------------------------------------------ entry points
    def feed(self, message: BridgeMessage, t_recv_ns: int) -> list[FlowBar]:
        """Process one message; returns the bars it closed (oldest first)."""
        self.totals.messages[message.type.value] += 1
        if message.type is MessageType.HELLO:
            self._hello(message)
            return []
        if not self._sequence(message):
            return []
        if not message.is_market_data:
            self._status(message)
            return []
        return self._market_data(message, t_recv_ns)

    def flush(self) -> list[FlowBar]:
        """End of the stream: close every open bar (partial when the stream stopped before its end)."""
        out = []
        for start in sorted(self._bars):
            bar = self._bars[start]
            ended = self._hw_ns is not None and self._hw_ns >= bar.end_ns
            out.append(self._close(bar, None if ended else "flux arrêté avant la fin de la barre"))
        self._current = None
        return out

    # ------------------------------------------------------------------ sessions and status
    def _hello(self, message: BridgeMessage) -> None:
        f = message.fields
        self.totals.sessions.add(message.session_id)
        self._check_tick_size(f.get("sym_tick_size"))
        seq_next = int(f["seq_next"])
        state = self._sessions.get(message.session_id)
        if state is None:
            if self._last_session is not None:
                self._invalidate("nouvelle session de la passerelle (Stop/Run dans Quantower)")
                self._interrupted()
            state = self._sessions[message.session_id] = _SessionSeq()
        elif state.last is not None and seq_next > state.last + 1:
            gap = seq_next - state.last - 1
            self._lost(gap, LOST_BETWEEN_LINKS)
            now = _counter(f.get("drop_noclient"))
            if now is not None and state.no_client is not None and now >= state.no_client:
                self.totals.lost_without_receiver += min(gap, now - state.no_client)
        state.no_client = _counter(f.get("drop_noclient"))
        state.expect_next = seq_next
        self._last_session = message.session_id
        self._connection(f)

    def _check_tick_size(self, announced: object) -> None:
        if announced is None or isinstance(announced, bool) or not isinstance(announced, int | float):
            return
        try:
            value = Decimal(repr(float(announced)))
        except InvalidOperation:
            return
        if value != self.spec.tick_size:
            self.totals.tick_size_note = (
                f"pas de cotation annoncé par Quantower {value} différent de la spécification "
                f"{self.spec.tick_size} : prix vérifiés sur la spécification"
            )

    def _sequence(self, message: BridgeMessage) -> bool:
        seq = message.seq
        if seq is None:  # parse_message guarantees a sequence number on every message but hello
            raise SchemaError(f"message {message.type.value} sans numéro de séquence")
        state = self._sessions.get(message.session_id)
        if state is None:  # stream joined without its hello
            if self._last_session is not None:
                self._invalidate("nouvelle session de la passerelle")
                self._interrupted()
            state = self._sessions[message.session_id] = _SessionSeq()
        if state.last is not None and seq <= state.last:
            self.totals.out_of_order += 1
            return False
        if state.expect_next is not None:
            if seq > state.expect_next:
                self._lost(seq - state.expect_next, LOST_AT_OPEN)
            state.expect_next = None
        elif state.last is not None and seq > state.last + 1:
            self._lost(seq - state.last - 1, LOST_IN_LINK)
        state.last = seq
        self._last_session = message.session_id
        return True

    def _lost(self, count: int, where: str) -> None:
        self.totals.lost_messages += count
        self.totals.lost_by_place[where] += count
        if self._current is not None:
            self._current.lost_messages += count
        self._invalidate(f"{count} message(s) perdu(s) {where}")

    def _invalidate(self, reason: str) -> None:
        self._last_quote = None  # a quote may have been missed: the next one starts a new reference
        # nor are the best prices those of the market any more (the last quote of a gateway session ended
        # the day before, in a replay over several days): until the next quote, no increment is set near or
        # far from them and no trade is compared with them
        self._bid = self._ask = None
        if not self.mbo_observed:
            self.book.invalidate(reason)
            # the identifiers belong to the book just lost (another gateway session, missed messages): the
            # removals of its levels may never come, so they never meet those of the book rebuilt next
            self._live_ids.clear()

    def _interrupted(self) -> None:
        """The stream of the platform may have stopped during the current bar: trades may be missing."""
        if self._current is not None:
            self._current.interruptions += 1

    def _status(self, message: BridgeMessage) -> None:
        state = self._sessions.get(message.session_id)
        counter = _counter(message.fields.get("drop_noclient"))
        if state is not None and counter is not None:
            state.no_client = counter
        if message.type is MessageType.HEARTBEAT:
            f = message.fields
            self.totals.heartbeats.add(message.t_bridge_ns, f.get("conn_ping"), f.get("queue"))
        if message.type is MessageType.BYE:
            self._invalidate("passerelle arrêtée dans Quantower")
            self._interrupted()
            if self._current is not None:
                self._current.note(f"passerelle arrêtée à {self.settings.label(message.t_bridge_ns)}")
            self._last_md_recv_ns = None
            self._resuming = True
        self._connection(message.fields)

    def _connection(self, f: Mapping[str, Any]) -> None:
        if not f.get("conn_found"):
            return
        state = str(f.get("conn_state"))
        previous, self.conn_state = self.conn_state, state
        if state == "Connected":
            return
        if previous != state:
            self.totals.disconnections[state] += 1
        text = f"connexion Quantower « {state} »"
        self._invalidate(text)
        self._interrupted()
        self._last_md_recv_ns = None
        self._resuming = True
        if self._current is not None:
            self._current.note(text, QualityStatus.DISCONNECTED)

    # ------------------------------------------------------------------ market data
    def _market_data(self, message: BridgeMessage, t_recv_ns: int) -> list[FlowBar]:
        source_ns = self._usable_source_time(message)
        closed = self._advance(source_ns) if source_ns is not None else []
        self._resuming = False
        self._continuity(t_recv_ns)
        self.totals.receipt_ms[(t_recv_ns - message.t_bridge_ns) // NS_PER_MS] += 1
        kind = message.type
        if kind is MessageType.TRADE:
            self._trade(message, source_ns)
        elif kind is MessageType.LEVEL2:
            self._level2(message.fields, source_ns)
        elif kind is MessageType.QUOTE:
            self._quote(message.fields)
        elif kind is MessageType.MBP:
            self._mbp(message)
        elif kind is MessageType.DOM:
            self._dom(message)
        return closed

    def _usable_source_time(self, message: BridgeMessage) -> int | None:
        if message.type not in SOURCE_TIMED_TYPES:
            return None
        ts = message.t_source_ns
        if ts is None:
            self.totals.unusable_source_time["absente"] += 1
            return None
        if message.source_time_kind not in _USABLE_KINDS:
            self.totals.unusable_source_time[f"de nature {message.source_time_kind}"] += 1
            return None
        if ts - message.t_bridge_ns > _MAX_SOURCE_AHEAD_NS:
            self.totals.unusable_source_time["en avance de plus de 60 s sur l'horloge du PC"] += 1
            return None
        return ts

    def _advance(self, ts_ns: int) -> list[FlowBar]:
        """Move the stream clock forward; returns the bars whose grace period is over."""
        if self.totals.first_source_ns is None:
            self.totals.first_source_ns = ts_ns
        if self._hw_ns is not None and ts_ns <= self._hw_ns:
            return []
        self._hw_ns = self.totals.last_source_ns = ts_ns
        start = ts_ns - ts_ns % self.settings.bar_ns
        current = self._current
        if current is None or start > current.start_ns:
            if current is not None and current.book_end is None:
                current.book_end = self._book_view()
            partial = None
            if ts_ns > start and (current is None or self._resuming):
                partial = (
                    "flux commencé en cours de barre" if current is None else "reprise en cours de barre"
                )
            self._current = self._bar(start, partial)
        out = []
        for begin in sorted(self._bars):
            bar = self._bars[begin]
            if bar.end_ns + self.settings.close_grace_ns > ts_ns:
                break
            out.append(self._close(bar, None))
        return out

    def _bar(self, start: int, partial_start: str | None = None) -> BarBuilder:
        bar = self._bars.get(start)
        if bar is None:
            day = self.settings.calendar.trading_day(start).isoformat()
            bar = BarBuilder(start, start + self.settings.bar_ns, day, partial_start=partial_start)
            self._bars[start] = bar
        return bar

    def _close(self, bar: BarBuilder, partial_end: str | None) -> FlowBar:
        del self._bars[bar.start_ns]
        if bar.book_end is None:
            bar.book_end = self._book_view()
        if bar.trading_day != self._cvd_day:
            self._cvd_day = bar.trading_day
            self._cvd = 0
            self._cvd_since_ns = bar.start_ns
        self._cvd += bar.buy_volume - bar.sell_volume
        if bar.delayed_trades:
            limit_ms = self.settings.max_excess_delay_ns / NS_PER_MS
            worst_ms = (bar.max_excess_ns or 0) / NS_PER_MS
            bar.note(
                f"{bar.delayed_trades} transaction(s) reçue(s) avec plus de {limit_ms:g} ms de retard "
                f"au-delà du délai le plus court observé (jusqu'à {worst_ms:.0f} ms)"
            )
        result = bar.finish(
            symbol=self.symbol,
            data_mode=self.data_mode,
            cvd=self._cvd,
            cvd_since_ns=self._cvd_since_ns,
            partial_end=partial_end,
        )
        self.totals.bars += 1
        self.totals.complete_bars += result.partial is None
        self.totals.ok_bars += result.status is QualityStatus.OK
        return result

    def _continuity(self, t_recv_ns: int) -> None:
        last = self._last_md_recv_ns
        self._last_md_recv_ns = t_recv_ns if last is None else max(last, t_recv_ns)
        bar = self._current
        if last is None or bar is None or t_recv_ns <= last:
            return
        gap = t_recv_ns - last
        bar.max_silence_ns = max(bar.max_silence_ns, gap)
        if gap > self.totals.max_silence_ns:
            self.totals.max_silence_ns, self.totals.max_silence_at_ns = gap, t_recv_ns
        if gap <= min(self.settings.max_silence_rth_ns, self.settings.max_silence_overnight_ns):
            return
        calendar = self.settings.calendar
        limit = (
            self.settings.max_silence_rth_ns
            if calendar.is_rth(t_recv_ns)
            else self.settings.max_silence_overnight_ns
        )
        if gap > limit and not calendar.closure_between(last, t_recv_ns):
            self.totals.silences_flagged += 1
            bar.note(
                f"silence de {gap / NS_PER_S:.1f} s jusqu'à {self.settings.label(t_recv_ns)} "
                f"(seuil {limit / NS_PER_S:g} s)"
            )

    # ------------------------------------------------------------------ trades
    def _trade(self, message: BridgeMessage, source_ns: int | None) -> None:
        f = message.fields
        price = self._ticks(f["px"])
        if price is None:
            self._exclude("prix hors de la grille de cotation")
            return
        size = _contracts(f["sz"])
        if not size:
            self._exclude("quantité nulle ou non entière")
            return
        side = _AGGRESSOR.get(str(f.get("aggr")), AggressorSide.UNKNOWN)
        second: int | None = None
        if source_ns is not None:
            start = source_ns - source_ns % self.settings.bar_ns
            hw = self._hw_ns if self._hw_ns is not None else source_ns
            if start + self.settings.bar_ns + self.settings.close_grace_ns <= hw:
                self.totals.late_trades += 1
                if self._current is not None:
                    self._current.late_trades += 1
                    self._current.late_for[start] += 1
                return
            bar = self._bar(start)
            second = source_ns // NS_PER_S
            self._delay(message.t_bridge_ns, source_ns, bar)
        elif self._current is not None:
            bar = self._current
            bar.without_source_time += 1
            self.totals.without_source_time += 1
        else:
            self._exclude("sans heure source, avant la première barre")
            return
        bar.add_trade(price, size, side, second, source_ns)
        if self._on_trade is not None and source_ns is not None:
            self._on_trade(self.symbol, source_ns, price)
        if not self.book.synced:
            bar.book_gaps += 1
        elif side is not AggressorSide.UNKNOWN:
            passive = BookSide.BID if side is AggressorSide.SELL else BookSide.ASK
            bar.displayed_at_trade(passive, price, self.book.size(passive, price))
        t = self.totals
        t.trades += 1
        t.volume += size
        if side is AggressorSide.BUY:
            t.buy_volume += size
        elif side is AggressorSide.SELL:
            t.sell_volume += size
        else:
            t.unknown_volume += size
        self._check_aggressor(price, side)

    def _exclude(self, reason: str) -> None:
        self.totals.excluded[reason] += 1
        if self._current is not None:
            self._current.excluded[reason] += 1

    def _delay(self, t_bridge_ns: int, source_ns: int, bar: BarBuilder) -> None:
        """Bridge clock - trade time = latency + PC clock offset. The offset cancels out against the
        floor (smallest value over the window): what remains is delay beyond the fastest delivery."""
        gap = t_bridge_ns - source_ns
        excess = gap - self._delay_floor.add(t_bridge_ns, gap)
        t = self.totals
        t.clock_gap_samples += 1
        if t.min_clock_gap_ns is None or gap < t.min_clock_gap_ns:
            t.min_clock_gap_ns = gap
        if bar.min_clock_gap_ns is None or gap < bar.min_clock_gap_ns:
            bar.min_clock_gap_ns = gap
        t.excess_ms[excess // NS_PER_MS] += 1
        if bar.max_excess_ns is None or excess > bar.max_excess_ns:
            bar.max_excess_ns = excess
        if excess > t.max_excess_ns:
            t.max_excess_ns, t.max_excess_at_ns = excess, source_ns
        if excess > self.settings.max_excess_delay_ns:
            t.delayed_trades += 1
            bar.delayed_trades += 1
            self._late(source_ns, t_bridge_ns, excess)

    def _late(self, source_ns: int, t_bridge_ns: int, excess: int) -> None:
        episodes = self.totals.delay_episodes
        episode = episodes[-1] if episodes else None
        if episode is None or source_ns - episode.last_source_ns > EPISODE_JOIN_NS:
            episode = DelayEpisode(source_ns, source_ns, t_bridge_ns - excess, t_bridge_ns)
            episodes.append(episode)
        episode.first_source_ns = min(episode.first_source_ns, source_ns)
        episode.last_source_ns = max(episode.last_source_ns, source_ns)
        episode.window_start_ns = min(episode.window_start_ns, t_bridge_ns - excess)
        episode.last_bridge_ns = max(episode.last_bridge_ns, t_bridge_ns)
        episode.trades += 1
        if excess > episode.max_excess_ns:
            episode.max_excess_ns, episode.max_excess_at_ns = excess, source_ns

    def _check_aggressor(self, price: int, side: AggressorSide) -> None:
        """Is the platform's aggressor consistent with the last best bid / ask received before the
        trade? Informative only: the order of trade and quote messages is the platform's."""
        if side is AggressorSide.UNKNOWN:
            return
        bid, ask = self._bid, self._ask
        if bid is None or ask is None:
            verdict = "sans meilleur prix connu"
        elif side is AggressorSide.BUY:
            verdict = "cohérent" if price >= ask else "contraire" if price <= bid else "entre bid et ask"
        else:
            verdict = "cohérent" if price <= bid else "contraire" if price >= ask else "entre bid et ask"
        self.totals.aggressor_check[verdict] += 1

    def _quote(self, f: Mapping[str, Any]) -> None:
        prices: list[int | None] = []
        for key in ("bid", "ask"):
            value = f.get(key)
            ticks = None if value is None else self._ticks(value)
            if value is not None and ticks is None:
                self.totals.anomalies[f"meilleur {key} hors grille"] += 1
            prices.append(ticks)
        self._bid, self._ask = prices
        bid_size, ask_size = _contracts(f.get("bsz")), _contracts(f.get("asz"))
        bid, ask = prices
        if bid is None or ask is None or bid_size is None or ask_size is None:
            self._last_quote = None  # incomplete quote: no imbalance term against it
            return
        current: Quote = (bid, bid_size, ask, ask_size)
        if self._current is not None:
            self._current.quote(self._last_quote, current)
        self._last_quote = current

    # ------------------------------------------------------------------ book
    def _level2(self, f: Mapping[str, Any], source_ns: int | None) -> None:
        side = _SIDES.get(str(f["side"]))
        if side is None:
            self.totals.anomalies[f"côté Level2 inconnu {f['side']!r}"] += 1
            return
        if self._current is not None:
            self._current.book_update(side, source_ns)
        price = self._ticks(f["px"])
        size = 0 if f["closed"] else _contracts(f["sz"])
        if price is None or size is None:
            self.totals.anomalies["incrément Level2 hors grille ou de quantité non entière"] += 1
            self._invalidate("incrément Level2 inexploitable ignoré")
            return
        self._track_ids(side, price, f.get("id"), removed=size == 0)
        was_synced = self.book.synced
        change = self.book.apply(side, price, size)
        bar = self._current
        if bar is None:
            return
        if not (was_synced and self.book.synced):
            bar.book_gaps += 1
            return
        best = self._bid if side is BookSide.BID else self._ask
        if best is None:
            bar.near_unknown += 1
            near = False
        else:
            near = (best - price if side is BookSide.BID else price - best) < self._near
        bar.book_change(side, price, size - change, size, near=near)

    def _track_ids(self, side: BookSide, price: int, order_id: object, *, removed: bool) -> None:
        """Several live identifiers at one price = order-by-order book: never mistaken for MBP."""
        if order_id is None or self.mbo_observed:
            return
        key = (side, price)
        ids = self._live_ids.get(key)
        if removed:
            if ids is not None:
                ids.discard(str(order_id))
                if not ids:
                    del self._live_ids[key]
            return
        if ids is None:
            ids = self._live_ids[key] = set()
        ids.add(str(order_id))
        if len(ids) > 1:
            self._observe_mbo()

    def _observe_mbo(self) -> None:
        self.mbo_observed = True
        self.book.invalidate(MBO_REASON)
        self._live_ids.clear()

    def _mbp(self, message: BridgeMessage) -> None:
        bids = self._snapshot_side(message.bids, BookSide.BID)
        asks = self._snapshot_side(message.asks, BookSide.ASK)
        if bids is None or asks is None:
            self.totals.rejected_snapshots += 1
            return
        self.totals.snapshots += 1
        bar = self._current
        if bar is not None:
            bar.sample_snapshot(bids, asks, self.settings.book_levels, message.t_bridge_ns)
        if self.mbo_observed:
            return
        if self.book.synced:
            for side in (BookSide.BID, BookSide.ASK):
                self.totals.max_depth[side] = max(self.totals.max_depth[side], self.book.depth(side))
        check = self.book.check_and_sync(bids, asks, int(message.fields["req"]))
        if not check.was_synced:
            self.totals.initial_syncs += 1
            if self.totals.initial_sync_ns is None:
                self.totals.initial_sync_ns = message.t_bridge_ns
            return
        self.totals.compared += 1
        if bar is not None:
            bar.snapshots_compared += 1
        if check.agreed:
            self.totals.agreed += 1
            if bar is not None:
                bar.snapshots_agreed += 1
            return
        if check.difference is not None:
            self.totals.differences[(check.difference.side, check.difference.index)] += 1
            self.totals.differences_never_received += check.never_received
            log = self.totals.difference_log
            if len(log) < DIFFERENCES_KEPT:
                log.append((message.t_bridge_ns, check.difference, check.never_received))
        if self.totals.first_difference is None:
            self.totals.first_difference = check.difference
        if bar is not None and bar.first_difference is None:
            bar.first_difference = check.difference

    def _snapshot_side(self, levels: tuple[BridgeLevel, ...], side: BookSide) -> tuple[Level, ...] | None:
        out: list[Level] = []
        for level in levels:
            price = self._ticks(level.price)
            size = _contracts(level.size)
            if price is None or not size:
                self.totals.anomalies["instantané du carnet : prix hors grille ou quantité nulle"] += 1
                return None
            out.append((price, size))
        prices = [price for price, _ in out]
        ordered = all(a > b if side is BookSide.BID else a < b for a, b in pairwise(prices))
        if not ordered:
            self.totals.anomalies["instantané du carnet : niveaux non ordonnés"] += 1
            return None
        return tuple(out)

    def _dom(self, message: BridgeMessage) -> None:
        self.totals.dom_books += 1
        if self.mbo_observed:
            return
        sides: list[tuple[Level, ...]] = []
        for levels, side in ((message.bids, BookSide.BID), (message.asks, BookSide.ASK)):
            book_side: dict[int, int] = {}
            for level in levels:
                if level.closed:
                    continue
                price = self._ticks(level.price)
                size = _contracts(level.size)
                if price is None or size is None:
                    self.totals.anomalies["carnet complet poussé : niveau inexploitable"] += 1
                    self._invalidate("carnet complet poussé inexploitable")
                    return
                if price in book_side:
                    self._observe_mbo()
                    return
                if size:
                    book_side[price] = size
            sides.append(tuple(sorted(book_side.items(), reverse=side is BookSide.BID)))
        self.book.replace(sides[0], sides[1])
        self._live_ids.clear()  # a whole new book: the identifiers seen before describe the one replaced

    def _book_view(self) -> BookView:
        book = self.book
        if not book.synced:
            return BookView(False, book.unsynced_reason)
        levels = self.settings.book_levels
        invalid, degraded = book.problems(levels)
        return BookView(
            True,
            None,
            tuple(book.levels(BookSide.BID, levels)),
            tuple(book.levels(BookSide.ASK, levels)),
            tuple(invalid + degraded),
        )

    def _ticks(self, value: object) -> int | None:
        if isinstance(value, bool) or not isinstance(value, int | float):
            return None
        try:
            return self.spec.price_to_ticks(float(value))
        except (OffTickPriceError, UnitError):
            return None


def _contracts(value: object) -> int | None:
    """A size in whole contracts (sizes are sent as numbers): None when it is not one."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    number = float(value)
    if not math.isfinite(number) or number < 0 or number != int(number):
        return None
    return int(number)


class OrderFlowEngine:
    """Routes the bridge messages to one ``SymbolFlow`` per symbol (ES and MES only)."""

    def __init__(
        self,
        settings: OrderFlowSettings,
        instruments: Mapping[str, InstrumentSpec],
        *,
        data_mode: DataMode,
        symbols: Collection[str] | None = None,
        on_trade: TradeListener | None = None,
    ) -> None:
        """``on_trade``: told of every trade put into a bar with its source time (symbol, time, price in
        ticks), in arrival order; used by the replay to measure what followed an observation."""
        self.settings = settings
        self.data_mode = data_mode
        self._instruments = instruments
        self._on_trade = on_trade
        self._symbols = frozenset(symbols) if symbols else None
        self.flows: dict[str, SymbolFlow] = {}
        self.ignored: Counter[str] = Counter()

    def feed(self, message: BridgeMessage, t_recv_ns: int) -> list[FlowBar]:
        symbol = message.symbol
        if not symbol:
            self.ignored["message sans symbole"] += 1
            return []
        if self._symbols is not None and symbol not in self._symbols:
            self.ignored[f"{symbol} : non demandé"] += 1
            return []
        flow = self.flows.get(symbol)
        if flow is None:
            root_field = message.fields.get("sym_root") if message.type is MessageType.HELLO else None
            root = instrument_root(symbol, root_field if isinstance(root_field, str) else None)
            spec = self._instruments.get(root) if root else None
            if spec is None or spec.tick_size is None:
                self.ignored[f"{symbol} : instrument non pris en charge (ES ou MES)"] += 1
                return []
            flow = self.flows[symbol] = SymbolFlow(
                symbol, spec, self.settings, self.data_mode, self._on_trade
            )
        return flow.feed(message, t_recv_ns)

    def flush(self) -> list[FlowBar]:
        out: list[FlowBar] = []
        for symbol in sorted(self.flows):
            out.extend(self.flows[symbol].flush())
        return out
