"""Order-flow engine v0 (bars, footprint, delta / CVD, rebuilt book, quality) on SYNTHETIC_TEST
bridge lines. Prices, sizes and times are invented fixtures: they never represent real market data.
"""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import socket
import threading
import time
from collections import Counter
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from federgex_synthetic import payload as federgex_payload
from federgex_synthetic import record as federgex_record
from fluxes import cli
from fluxes.config.loader import FluxesConfig, load_config
from fluxes.core.calendar import CmeCalendar
from fluxes.core.enums import BookSide, DataMode, QualityStatus
from fluxes.core.errors import ContractViolationError
from fluxes.core.ids import new_run_id
from fluxes.core.time import NS_PER_MS, datetime_to_ns
from fluxes.data_quality.clock import RollingMinimum
from fluxes.ingestion.quantower.orderflow_feed import (
    BridgeArchive,
    FeedStats,
    OrderFlowSink,
    bridge_archive,
    follow_orderflow,
    replay_orderflow,
    seal_intervals,
)
from fluxes.ingestion.quantower.protocol import parse_message
from fluxes.ingestion.quantower.recorder import BridgeRecorder, BridgeRecording, open_bridge_recording
from fluxes.intelligence import fusion
from fluxes.market_structure.engine import DaySummary, MarketStructure, StructureEvent, StructureStep
from fluxes.multi_horizon.outcomes import OutcomeCollector
from fluxes.orderflow.analysis import AnalysisStep, FlowEvent, OrderFlowAnalysis
from fluxes.orderflow.bars import FlowBar, LevelFlow
from fluxes.orderflow.book import LevelDifference, PriceBook
from fluxes.orderflow.engine import MBO_REASON, HeartbeatLog, OrderFlowEngine, OrderFlowSettings
from fluxes.orderflow.render import bar_line, bar_to_dict, summary_lines
from fluxes.storage.compression import zstd_available
from fluxes.storage.raw_archive import RawArchiveWriter
from fluxes.volatility.engine import VolatilityEngine
from quantower_synthetic import NS, SyntheticBridge, ticks

pytestmark = pytest.mark.unit
CODEC = "zstd" if zstd_available() else "gzip"
RECV_DELAY = 200_000  # received 0.2 ms after the bridge stamped the line
BID, ASK = BookSide.BID, BookSide.ASK


def utc(*args: int) -> int:
    return datetime_to_ns(datetime(*args, tzinfo=UTC))  # type: ignore[misc]


RTH = utc(2026, 12, 3, 15, 0)  # Thursday 10:00 New York, 09:00 Chicago: regular hours
NIGHT = utc(2026, 12, 3, 3, 0)  # Wednesday 22:00 New York: overnight session


@pytest.fixture(scope="module")
def cfg() -> FluxesConfig:
    return load_config(Path(__file__).resolve().parents[2], environ={})


@pytest.fixture(scope="module")
def settings(cfg: FluxesConfig) -> OrderFlowSettings:
    return OrderFlowSettings.from_config(cfg.quality, cfg.sessions, "America/New_York")


@pytest.fixture
def engine(cfg: FluxesConfig, settings: OrderFlowSettings) -> OrderFlowEngine:
    return OrderFlowEngine(settings, cfg.instruments, data_mode=DataMode.SYNTHETIC_TEST)


def feed(engine: OrderFlowEngine, lines: list[tuple[int, bytes]]) -> list[FlowBar]:
    bars: list[FlowBar] = []
    for t_ns, raw in lines:
        bars.extend(engine.feed(parse_message(raw), t_ns + RECV_DELAY))
    return bars


def run(engine: OrderFlowEngine, lines: list[tuple[int, bytes]]) -> list[FlowBar]:
    return feed(engine, lines) + engine.flush()


def mbp(b: SyntheticBridge, t: int, bids: list[tuple[float, int]], asks: list[tuple[float, int]]) -> bytes:
    data = b._base("mbp", t)
    data.update(
        req=10,
        bids=[[p, s, 1, ticks(t), "U"] for p, s in bids],
        asks=[[p, s, 1, ticks(t), "U"] for p, s in asks],
    )
    return b._line(data)


DEFAULT_BIDS = [(6000.0 - 0.25 * i, 10 + i) for i in range(10)]
DEFAULT_ASKS = [(6000.25 + 0.25 * i, 10 + i) for i in range(10)]


def opening(b: SyntheticBridge, t: int = RTH, *, book: bool = True) -> list[tuple[int, bytes]]:
    lines = [(t, b.hello(t)), (t, b.quote(t))]
    if book:
        lines.append((t, b.mbp(t)))
    return lines


# ================================================================== book (source-agnostic)
def test_book_increments_are_read_best_first() -> None:
    book = PriceBook()
    assert not book.synced and book.unsynced_reason == "aucun instantané du carnet reçu"
    assert book.apply(BID, 100, 5) == 5
    assert book.apply(BID, 99, 7) == 7
    assert book.apply(BID, 100, 3) == -2
    assert book.apply(ASK, 102, 4) == 4
    assert book.apply(ASK, 101, 1) == 1
    assert book.levels(BID) == [(100, 3), (99, 7)]
    assert book.levels(ASK, 1) == [(101, 1)]
    assert book.apply(ASK, 101, 0) == -1
    assert book.levels(ASK) == [(102, 4)]
    with pytest.raises(ValueError, match="negative"):
        book.apply(BID, 98, -1)


def test_snapshot_rewrites_only_the_window_it_covers() -> None:
    book = PriceBook()
    first = book.check_and_sync([(100, 5), (99, 6)], [(101, 7), (102, 8)], requested=2)
    assert not first.was_synced and book.synced
    book.apply(BID, 97, 3)  # deeper than what a full 2-level snapshot covers: kept
    book.apply(BID, 100, 0)  # an increment the platform's book does not show
    check = book.check_and_sync([(100, 5), (99, 6)], [(101, 7), (102, 8)], requested=2)
    assert check.was_synced and not check.agreed
    assert check.difference == LevelDifference(BID, 0, (99, 6), (100, 5))
    assert book.levels(BID) == [(100, 5), (99, 6), (97, 3)]
    again = book.check_and_sync([(100, 5), (99, 6)], [(101, 7), (102, 8)], requested=2)
    assert again.agreed
    book.check_and_sync([(100, 5)], [(101, 7), (102, 8)], requested=2)  # fewer levels: the whole side
    assert book.levels(BID) == [(100, 5)]
    book.apply(BID, 102, 1)
    invalid, _ = book.problems(10)
    assert any("crossed" in problem for problem in invalid)
    book.invalidate("test")
    assert not book.synced and book.unsynced_reason == "test"


def test_book_knows_which_prices_it_has_received() -> None:
    """Known: inside a snapshot window or beyond its best (the snapshot showed nothing there), or set by
    an increment. A level deeper than every window and never sent as an increment is unknown."""
    book = PriceBook()
    assert not book.known(BID, 100) and not book.known(ASK, 101)
    book.check_and_sync([(100, 5), (99, 6)], [(101, 7), (102, 8)], requested=2)
    assert book.known(BID, 100) and book.known(BID, 99) and book.known(BID, 105)
    assert not book.known(BID, 98)
    assert book.known(ASK, 102) and book.known(ASK, 95) and not book.known(ASK, 103)
    book.apply(BID, 90, 4)  # an increment far below the window
    assert book.known(BID, 90) and not book.known(BID, 91)
    book.check_and_sync([(97, 5), (96, 6)], [(98, 7), (99, 8)], requested=2)  # the market went down
    assert book.known(BID, 96) and book.known(BID, 98) and not book.known(BID, 95)
    assert book.known(ASK, 102) and not book.known(ASK, 103)  # the deepest ask window stays known
    book.invalidate("test")
    assert not book.known(BID, 97) and not book.known(BID, 90) and not book.known(ASK, 98)
    book.check_and_sync([(97, 5)], [(98, 7), (99, 8)], requested=2)  # a complete bid side: all known
    assert book.known(BID, 10) and not book.known(ASK, 100)
    book.invalidate("test")
    book.replace([(97, 5)], [(98, 7)])  # a full book pushed: every price known
    assert book.known(BID, 10) and book.known(ASK, 500)


def test_a_difference_at_a_known_price_is_told_apart_from_one_never_received() -> None:
    book = PriceBook()
    book.check_and_sync([(100, 5), (99, 6)], [(101, 7), (102, 8)], requested=2)
    known = book.check_and_sync([(100, 9), (99, 6)], [(101, 7), (102, 8)], requested=2)
    assert known.difference == LevelDifference(BID, 0, (100, 5), (100, 9)) and not known.never_received
    unseen = book.check_and_sync([(100, 9), (99, 6)], [(101, 7), (103, 2)], requested=2)
    assert unseen.difference == LevelDifference(ASK, 1, (102, 8), (103, 2)) and unseen.never_received


def test_heartbeat_windows_show_the_longest_interval_around_them() -> None:
    log = HeartbeatLog()
    for second, ping, queue in ((0, 40.0, 0), (1, None, None), (2, 55.5, 3), (6, 41.0, 0), (7, 42.0, 1)):
        log.add(second * NS, ping, queue)
    assert (len(log), log.ordered) == (5, True)
    assert log.gaps(2 * NS - 1) == [(2 * NS, 6 * NS)]
    empty = log.window(3 * NS, 5 * NS)  # no beat inside: the interval around it is the whole gap
    assert (empty.beats, empty.max_gap_ns, empty.max_ping_ms, empty.max_queue) == (0, 4 * NS, None, None)
    around = log.window(1 * NS, 2 * NS)
    assert (around.beats, around.max_gap_ns, around.max_ping_ms, around.max_queue) == (2, 4 * NS, 55.5, 3)
    calm = log.window(0, NS)
    assert (calm.beats, calm.max_gap_ns, calm.max_ping_ms, calm.max_queue) == (2, 1 * NS, 40.0, 0)
    log.add(3 * NS, 39.0, 0)  # the bridge clock went back (time resynchronised during the run)
    assert not log.ordered
    unordered = log.window(3 * NS + 1, 5 * NS)
    assert (unordered.beats, unordered.max_gap_ns) == (0, 4 * NS)
    assert log.window(-5 * NS, -NS).max_gap_ns is None


def test_rolling_minimum_follows_its_window() -> None:
    floor = RollingMinimum(10)
    assert floor.add(0, 5) == 5
    assert floor.add(1, 7) == 5
    assert floor.add(2, 3) == 3
    assert floor.add(12, 9) == 3  # the window includes its start: 3 (at time 2) is 10 units old
    assert floor.add(13, 9) == 9  # older than 10 units: gone
    with pytest.raises(Exception, match="positive"):
        RollingMinimum(0)


# ================================================================== calendar
def test_calendar_hours_trading_day_and_closures(settings: OrderFlowSettings) -> None:
    cal = settings.calendar
    assert isinstance(cal, CmeCalendar)
    assert cal.is_rth(utc(2026, 12, 3, 15, 0))  # 10:00 New York
    assert not cal.is_rth(utc(2026, 12, 3, 14, 29))  # 09:29
    assert not cal.is_rth(utc(2026, 12, 5, 15, 0))  # Saturday
    assert cal.trading_day(utc(2026, 12, 6, 23, 0)) == date(2026, 12, 7)  # Sunday 18:00 counts for Monday
    assert cal.trading_day(utc(2026, 12, 7, 21, 59)) == date(2026, 12, 7)
    assert cal.closure_between(utc(2026, 12, 4, 21, 59), utc(2026, 12, 6, 23, 1))  # weekend
    assert cal.closure_between(utc(2026, 12, 3, 21, 59), utc(2026, 12, 3, 22, 1))  # daily maintenance
    assert not cal.closure_between(utc(2026, 12, 3, 15, 0), utc(2026, 12, 3, 15, 5))


def test_settings_refuse_bars_that_do_not_divide_a_day(cfg: FluxesConfig) -> None:
    with pytest.raises(Exception, match="diviser exactement une journée"):
        OrderFlowSettings.from_config(cfg.quality, cfg.sessions, "America/New_York", bar_seconds=7)
    with pytest.raises(Exception, match="délai de clôture"):
        OrderFlowSettings.from_config(
            cfg.quality, cfg.sessions, "America/New_York", bar_seconds=60, close_grace_seconds=60
        )


# ================================================================== bars
def test_bars_delta_cvd_footprint_and_poc(engine: OrderFlowEngine, settings: OrderFlowSettings) -> None:
    b = SyntheticBridge()
    lines = opening(b)
    for second, px, size, side in ((1, 6000.25, 2, "Buy"), (2, 6000.0, 3, "Sell"), (3, 6000.25, 5, "Buy")):
        t = RTH + second * NS
        lines.append((t, b.trade(t, px, size, aggr=side)))
    lines.append((RTH + 4 * NS, b.trade(RTH + 4 * NS, 6000.0, 1, aggr="Sell")))
    lines.append((RTH + 70 * NS, b.trade(RTH + 70 * NS, 5999.75, 6, aggr="Sell")))
    lines.append((RTH + 123 * NS, b.quote(RTH + 123 * NS)))  # closes the 10:01 bar (2 s grace)
    first, second = feed(engine, lines)
    assert (first.start_ns, second.start_ns) == (RTH, RTH + 60 * NS)
    assert (first.open_ticks, first.high_ticks, first.low_ticks, first.close_ticks) == (
        24001,
        24001,
        24000,
        24000,
    )
    assert (first.volume, first.buy_volume, first.sell_volume, first.delta, first.cvd) == (11, 7, 4, 3, 3)
    assert [(lv.price_ticks, lv.bid_volume, lv.ask_volume, lv.delta) for lv in first.footprint] == [
        (24001, 0, 7, 7),
        (24000, 4, 0, -4),
    ]
    assert first.poc_ticks == 24001 and first.max_trades_per_second == 1 and first.trades == 4
    assert first.status is QualityStatus.OK and first.reasons == () and first.partial is None
    assert first.trading_day == "2026-12-03"
    book = first.book_end
    assert book.usable and book.bids[0] == (24000, 10) and book.asks[0] == (24001, 10)
    assert book.imbalance(10) == (0.0, 10) and book.spread_ticks == 1
    assert (first.snapshots, first.snapshots_compared, first.mean_imbalance) == (1, 0, 0.0)
    assert first.mean_spread_ticks == 1.0
    assert (second.delta, second.cvd, second.cvd_since_ns) == (-6, -3, RTH)
    (last,) = engine.flush()
    assert last.trades == 0 and last.partial == "flux arrêté avant la fin de la barre"
    assert last.status is QualityStatus.DEGRADED
    spec = engine.flows["ESZ6"].spec
    line = bar_line(first, spec, settings)
    assert line.startswith("10:00 EST ESZ6 | O 6000.25 H 6000.25 B 6000.00 C 6000.00")
    assert "achats 7 ventes 4 delta +3 CVD +3" in line and line.endswith("| OK")
    # displayed liquidity of the 10 best levels of each side (10 + 11 + ... + 19 = 145)
    assert "carnet bid 6000.00 x 10 ask 6000.25 x 10, 10 niv. 145/145 déséq. +0.00" in line
    record = bar_to_dict(first, spec, settings)
    assert record["footprint"][0] == {
        "prix": "6000.25",
        "volume_bid": 0,
        "volume_ask": 7,
        "volume_cote_inconnu": 0,
        "delta": 7,
    }
    assert record["poc"] == "6000.25" and record["mode"] == "SYNTHETIC_TEST"
    json.dumps(record)  # serialisable as is


def test_trades_per_side_and_book_flow_near_the_best_price(engine: OrderFlowEngine) -> None:
    b = SyntheticBridge()
    lines = opening(b)  # best bid 6000.00 x 10, best ask 6000.25 x 10, 10 levels a side
    t = RTH + NS
    lines += [
        (t, b.l2(t, "Bid", 6000.0, 4, "a")),  # best bid 10 -> 4
        (t, b.l2(t, "Bid", 5997.0, 50, "b")),  # 12 ticks below the best bid: far from it
        (t, b.l2(t, "Ask", 6000.5, 30, "c")),  # 2nd ask 11 -> 30, one tick from the best ask
        (t, b.trade(t, 6000.0, 3, aggr="Sell")),  # hits the bid: 4 displayed there
        (t, b.trade(t, 6000.25, 2, aggr="Buy")),  # lifts the offer: 10 displayed there
        (t, b.trade(t, 6000.25, 1, aggr="Buy")),
        (RTH + 63 * NS, b.quote(RTH + 63 * NS)),
    ]
    (bar,) = feed(engine, lines)
    assert [(lv.price_ticks, lv.bid_trades, lv.ask_trades) for lv in bar.footprint] == [
        (24001, 0, 2),
        (24000, 1, 0),
    ]
    assert dict(bar.level_flow) == {
        (ASK, 24001): LevelFlow(0, 0, 10),  # seen at the trades only
        (ASK, 24002): LevelFlow(19, 0, 30),
        (BID, 23988): LevelFlow(0, 0, 50),  # far: its change is not near-best flow
        (BID, 24000): LevelFlow(0, 6, 10),  # largest size: before the change
    }
    assert (bar.liquidity_added[BID], bar.liquidity_removed[BID], bar.liquidity_added[ASK]) == (50, 6, 19)
    assert (bar.book_gaps, bar.near_unknown, bar.interruptions) == (0, 0, 0)
    assert bar.content_gaps() == [] and bar.book_flow_gaps() == []


def test_book_flow_gaps_and_interruptions_are_counted(engine: OrderFlowEngine) -> None:
    b = SyntheticBridge()
    t = RTH + NS
    lines = [
        (RTH, b.hello(RTH)),
        (t, b.l2(t, "Bid", 6000.0, 5, "a")),  # no snapshot yet: book not synchronised
        (t, b.trade(t, 6000.0, 1, aggr="Sell")),  # idem
        (t, b.mbp(t)),
        (t, b.l2(t, "Bid", 6000.0, 7, "a")),  # synchronised, but no best price known yet (no quote)
        (t, b.bye(t)),
    ]
    (bar,) = run(engine, lines)
    assert (bar.book_gaps, bar.near_unknown, bar.interruptions) == (2, 1, 1)
    gaps = bar.content_gaps()
    assert "passerelle ou connexion interrompue" in gaps and any("barre partielle" in g for g in gaps)
    flow_gaps = bar.book_flow_gaps()
    assert "2 incrément(s) ou transaction(s) reçu(s) sans carnet synchronisé" in flow_gaps
    assert "1 incrément(s) reçu(s) sans meilleur prix connu" in flow_gaps


def test_grace_period_and_late_trades(engine: OrderFlowEngine) -> None:
    b = SyntheticBridge()
    lines = opening(b, book=False)
    t1 = RTH + 61 * NS  # 10:01:01: still inside the grace period of the 10:00 bar
    lines += [(t1, b.quote(t1)), (t1, b.trade(t1, 6000.25, 2, aggr="Buy", src_ns=RTH + 59_900 * NS_PER_MS))]
    t2 = RTH + 63 * NS  # 10:01:03: the 10:00 bar is closed
    lines += [(t2, b.quote(t2)), (t2, b.trade(t2, 6000.25, 4, aggr="Buy", src_ns=RTH + 59_950 * NS_PER_MS))]
    first, second = run(engine, lines)
    assert first.volume == 2 and first.late_trades == 0
    assert second.volume == 0 and second.late_trades == 1 and second.cvd == 2
    assert dict(second.late_trades_by_bar) == {RTH: 1}  # the 10:00 bar was published without it
    assert any("après la clôture de leur barre" in reason for reason in second.reasons)


def test_missing_aggressor_is_never_estimated(engine: OrderFlowEngine) -> None:
    b = SyntheticBridge()
    lines = opening(b)
    lines += [
        (RTH + NS, b.trade(RTH + NS, 6000.25, 3, aggr="NotSet")),
        (RTH + 2 * NS, b.trade(RTH + 2 * NS, 6000.25, 2, aggr="Buy")),
    ]
    (bar,) = run(engine, lines)
    assert (bar.volume, bar.unknown_volume, bar.buy_volume, bar.delta) == (5, 3, 2, 2)
    assert bar.footprint[0].unknown_volume == 3 and bar.footprint[0].delta == 2
    assert bar.status is QualityStatus.DEGRADED
    assert any("côté agresseur non fourni pour 3 contrat(s)" in reason for reason in bar.reasons)
    assert sum(engine.flows["ESZ6"].totals.aggressor_check.values()) == 1


def test_invalid_trades_are_excluded_with_their_reason(engine: OrderFlowEngine) -> None:
    b = SyntheticBridge()
    lines = opening(b)
    lines += [
        (RTH + NS, b.trade(RTH + NS, 6000.1, 1)),
        (RTH + NS, b.trade(RTH + NS, 6000.25, 1.5)),
        (RTH + NS, b.trade(RTH + NS, 6000.25, 0)),
    ]
    (bar,) = run(engine, lines)
    assert bar.volume == 0
    assert dict(bar.excluded_trades) == {
        "prix hors de la grille de cotation": 1,
        "quantité nulle ou non entière": 2,
    }
    assert any("transaction(s) écartée(s)" in reason for reason in bar.reasons)


def test_aggressor_is_compared_with_the_last_best_quote(engine: OrderFlowEngine) -> None:
    b = SyntheticBridge()
    lines = [(RTH, b.hello(RTH)), (RTH, b.trade(RTH, 6000.25, 1, aggr="Buy"))]
    t = RTH + NS
    lines += [
        (t, b.quote(t, 6000.0, 6000.25)),
        (t, b.trade(t, 6000.25, 1, aggr="Buy")),
        (t, b.trade(t, 6000.0, 1, aggr="Sell")),
        (t, b.trade(t, 6000.0, 1, aggr="Buy")),
    ]
    run(engine, lines)
    assert engine.flows["ESZ6"].totals.aggressor_check == Counter(
        {"sans meilleur prix connu": 1, "cohérent": 2, "contraire": 1}
    )


def test_trading_day_resets_the_cvd_and_the_daily_closure_is_not_a_silence(engine: OrderFlowEngine) -> None:
    b = SyntheticBridge()
    before = utc(2026, 12, 3, 21, 59, 10)  # 16:59:10 New York, before the daily maintenance
    after = utc(2026, 12, 3, 23, 0, 10)  # 18:00:10 New York: trading day of Friday
    lines = [
        (before, b.hello(before)),
        (before, b.trade(before, 6000.25, 5, aggr="Buy")),
        (after, b.trade(after, 6000.0, 2, aggr="Sell")),
    ]
    first, second = run(engine, lines)
    assert (first.trading_day, first.cvd) == ("2026-12-03", 5)
    assert (second.trading_day, second.cvd, second.cvd_since_ns) == ("2026-12-04", -2, second.start_ns)
    assert not any("silence" in reason for reason in second.reasons)


# ================================================================== quality
def test_sequence_gap_degrades_the_bar_and_unsyncs_the_book(engine: OrderFlowEngine) -> None:
    b = SyntheticBridge()
    lines = opening(b)
    b.seq += 3  # three messages never reach FLUXES
    trade = b.trade(RTH + NS, 6000.25, 1, aggr="Buy")
    lines += [(RTH + NS, trade), (RTH + NS, trade)]  # ... and one arrives twice
    t2 = RTH + 61 * NS
    lines += [(t2, b.quote(t2)), (t2, b.mbp(t2))]
    t3 = RTH + 125 * NS
    lines.append((t3, b.quote(t3)))
    first, second = feed(engine, lines)
    assert first.lost_messages == 3 and first.volume == 1
    assert not first.book_end.usable and first.book_end.reason == "3 message(s) perdu(s) dans la liaison"
    assert any("3 message(s) perdu(s)" in reason for reason in first.reasons)
    assert first.status is QualityStatus.DEGRADED
    assert second.book_end.usable and second.lost_messages == 0
    assert engine.flows["ESZ6"].totals.out_of_order == 1


def test_lost_messages_between_two_links_are_counted(engine: OrderFlowEngine) -> None:
    b = SyntheticBridge()
    lines = opening(b)
    lines.append((RTH + NS, b.trade(RTH + NS, 6000.25, 1)))
    b.seq += 5  # messages dropped while the link was down
    t = RTH + 2 * NS
    lines += [(t, b.hello(t)), (t, b.trade(t, 6000.25, 1))]
    (bar,) = run(engine, lines)
    assert bar.lost_messages == 5 and bar.volume == 2


def test_lost_messages_are_told_apart_by_where_they_went_missing(engine: OrderFlowEngine) -> None:
    """The bridge numbers every message, even those it cannot send because no FLUXES receiver is
    connected (its own drop_noclient counter): between two links, those are not a loss of a recording."""
    b = SyntheticBridge()
    lines = opening(b)
    lines.append((RTH + NS, b.trade(RTH + NS, 6000.25, 1)))
    b.seq += 2  # lost inside the link
    lines.append((RTH + 2 * NS, b.trade(RTH + 2 * NS, 6000.25, 1)))
    b.seq += 7  # numbered between the two links: 5 while no receiver was connected
    t = RTH + 3 * NS
    hello = json.loads(b.hello(t))
    hello["drop_noclient"] = 5
    lines += [(t, (json.dumps(hello) + "\n").encode("utf-8")), (t, b.trade(t, 6000.25, 1))]
    run(engine, lines)
    flow = engine.flows["ESZ6"]
    assert flow.totals.lost_messages == 9
    assert dict(flow.totals.lost_by_place) == {"dans la liaison": 2, "entre deux liaisons": 7}
    assert flow.totals.lost_without_receiver == 5
    text = "\n".join(summary_lines(flow))
    assert (
        "Messages perdus pendant les liaisons : 2 (dans une liaison 2, à l'ouverture d'une liaison 0)" in text
    )
    assert "Entre deux liaisons : 7 message(s) numéroté(s) par la passerelle sans être reçus, dont 5" in text


def test_silence_thresholds_depend_on_the_session(cfg: FluxesConfig, settings: OrderFlowSettings) -> None:
    b = SyntheticBridge()
    day = OrderFlowEngine(settings, cfg.instruments, data_mode=DataMode.SYNTHETIC_TEST)
    (bar,) = run(day, [*opening(b, book=False), (RTH + 6 * NS, b.quote(RTH + 6 * NS))])
    assert any("silence de 6.0 s" in reason and "(seuil 5 s)" in reason for reason in bar.reasons)

    b = SyntheticBridge()
    night = OrderFlowEngine(settings, cfg.instruments, data_mode=DataMode.SYNTHETIC_TEST)
    lines = [*opening(b, NIGHT, book=False), (NIGHT + 6 * NS, b.quote(NIGHT + 6 * NS))]
    lines.append((NIGHT + 67 * NS, b.quote(NIGHT + 67 * NS)))
    first, second = run(night, lines)
    assert not any("silence" in reason for reason in first.reasons)
    assert any("silence de 61.0 s" in reason and "(seuil 60 s)" in reason for reason in second.reasons)


def test_clock_lag_is_reported_and_excess_delay_degrades_the_bar(engine: OrderFlowEngine) -> None:
    b = SyntheticBridge()
    lines = opening(b, book=False)
    for i in range(1, 30):  # the PC clock is 320 ms behind the source
        t = RTH + i * NS
        lines.append((t, b.trade(t, 6000.25, 1, aggr="Buy", src_ns=t + 320 * NS_PER_MS)))
    t = RTH + 40 * NS  # one trade delivered 1 875 ms later than the fastest ones
    lines.append((t, b.trade(t, 6000.25, 1, aggr="Buy", src_ns=t - 1_555 * NS_PER_MS)))
    (bar,) = run(engine, lines)
    assert bar.min_clock_gap_ns == -320 * NS_PER_MS
    assert bar.max_excess_delay_ns == 1_875 * NS_PER_MS
    assert any(
        "1 transaction(s) reçue(s) avec plus de 500 ms de retard" in reason and "1875 ms" in reason
        for reason in bar.reasons
    )
    text = "\n".join(summary_lines(engine.flows["ESZ6"]))
    assert "l'horloge du PC retarde d'au moins 320 ms sur la source (seuil 250 ms)" in text
    assert "1 transaction(s) au-delà de 500 ms" in text


def _stalled_trades(b: SyntheticBridge, arrival_s: int) -> list[tuple[int, bytes]]:
    """The trades of the 3 seconds (source time) before arrival_s reach the bridge together then."""
    t = RTH + arrival_s * NS
    return [(t, b.trade(t, 6000.25, 1, src_ns=RTH + s * NS)) for s in range(arrival_s - 3, arrival_s)]


def test_delay_episodes_are_told_apart_by_the_bridge_heartbeats(engine: OrderFlowEngine) -> None:
    """Regular beats during a delay: Quantower ran, the delay came from upstream. Missing beats: the
    bridge itself was not running (Quantower or the PC stalled). Seals of the FLUXES archive overlapping
    an episode are shown."""
    b = SyntheticBridge()
    lines = opening(b, book=False)
    for second in range(1, 50):
        t = RTH + second * NS
        if not 37 <= second <= 39:  # the bridge timer stopped from 37 s to 39 s
            ping, queue = (180.0, 2) if 17 <= second <= 20 else (40.0, 0)
            lines.append((t, b.heartbeat(t, ping=ping, queue=queue)))
        if second in (20, 40):
            lines += _stalled_trades(b, second)
        elif not (17 <= second <= 19 or 37 <= second <= 39):
            lines.append((t, b.trade(t, 6000.25, 1)))
    run(engine, lines)
    totals = engine.flows["ESZ6"].totals
    assert totals.delayed_trades == 6
    upstream, stalled = totals.delay_episodes
    assert (upstream.first_source_ns, upstream.last_source_ns) == (RTH + 17 * NS, RTH + 19 * NS)
    assert (upstream.window_start_ns, upstream.last_bridge_ns) == (RTH + 17 * NS, RTH + 20 * NS)
    assert (upstream.trades, upstream.max_excess_ns, upstream.max_excess_at_ns) == (3, 3 * NS, RTH + 17 * NS)
    assert (stalled.first_source_ns, stalled.trades) == (RTH + 37 * NS, 3)
    text = "\n".join(summary_lines(engine.flows["ESZ6"], busy=[(RTH + 38 * NS, RTH + 41 * NS)]))
    assert (
        "  2 épisode(s) de retard (transactions en retard à moins de 5 s d'intervalle) ; battements de la "
        "passerelle interrompus pendant 1 d'entre eux ; pendant un scellement de l'archive FLUXES : 1 ; les "
        "plus forts :"
    ) in text
    assert (
        "    10:00:17 EST -> 10:00:19 EST : 3 transaction(s), jusqu'à 3000 ms ; battements réguliers "
        "(intervalle max 1.0 s) : Quantower tournait, retard en amont (Rithmic, réseau ou traitement des "
        "données dans Quantower) ; ping jusqu'à 180 ms ; file de la passerelle jusqu'à 2 ; hors des "
        "scellements de l'archive FLUXES"
    ) in text
    assert (
        "    10:00:37 EST -> 10:00:39 EST : 3 transaction(s), jusqu'à 3000 ms ; battements de la passerelle "
        "INTERROMPUS 4.0 s (Quantower ou le PC ne faisait plus tourner la passerelle) ; ping jusqu'à 40 ms ; "
        "file de la passerelle jusqu'à 0 ; pendant un scellement de l'archive FLUXES"
    ) in text
    assert (
        "Battements de la passerelle (un par seconde, depuis Quantower) : 46 reçu(s) ; plus long intervalle "
        "4.00 s (fin à 10:00:40 EST) ; intervalles de 2 s ou plus : 1 ; ping de la connexion annoncé par "
        "Quantower : médiane 40 ms, max 180 ms ; file de la passerelle : max 2 message(s)"
    ) in text
    without_seals = "\n".join(summary_lines(engine.flows["ESZ6"]))
    assert "hors des scellements" not in without_seals and "pendant un scellement" not in without_seals


def test_a_stream_without_heartbeats_says_so(engine: OrderFlowEngine) -> None:
    b = SyntheticBridge()
    lines = [*opening(b, book=False), (RTH + NS, b.trade(RTH + NS, 6000.25, 1)), *_stalled_trades(b, 13)]
    run(engine, lines)
    text = "\n".join(summary_lines(engine.flows["ESZ6"]))
    assert "Battements de la passerelle : aucun reçu" in text
    assert "jusqu'à 3000 ms ; battements de la passerelle : aucun autour" in text


def test_platform_disconnection(engine: OrderFlowEngine) -> None:
    b = SyntheticBridge()
    lines = opening(b)
    t1, t2 = RTH + 10 * NS, RTH + 40 * NS
    lines += [(t1, b.connection(t1, "Disconnected")), (t2, b.connection(t2, "Connected")), (t2, b.quote(t2))]
    (bar,) = run(engine, lines)
    assert bar.status is QualityStatus.DISCONNECTED
    assert "connexion Quantower « Disconnected »" in bar.reasons
    assert not any("silence" in reason for reason in bar.reasons)  # an outage is not a feed silence
    assert not bar.book_end.usable and bar.book_end.reason == "connexion Quantower « Disconnected »"
    assert engine.flows["ESZ6"].totals.disconnections == Counter({"Disconnected": 1})


def test_rebuilt_book_is_checked_against_quantower_snapshots(engine: OrderFlowEngine) -> None:
    b = SyntheticBridge()
    lines = opening(b)
    t1 = RTH + NS  # an increment Quantower also applied: the next snapshot agrees
    lines += [
        (t1, b.l2(t1, "Bid", 6000.0, 25, "B6000")),
        (t1, mbp(b, t1, [(6000.0, 25), *DEFAULT_BIDS[1:]], DEFAULT_ASKS)),
    ]
    t2 = RTH + 2 * NS  # a change no increment carried: the snapshot disagrees, and wins
    lines.append((t2, mbp(b, t2, [(6000.0, 30), *DEFAULT_BIDS[1:]], DEFAULT_ASKS)))
    t3 = RTH + 3 * NS
    lines.append((t3, mbp(b, t3, [(6000.0, 30), *DEFAULT_BIDS[1:]], DEFAULT_ASKS)))
    t4 = RTH + 4 * NS  # the best offer shrinks from 10 to 4: 6 contracts of displayed liquidity removed
    lines.append((t4, b.l2(t4, "Ask", 6000.25, 4, "A6000.25")))
    (bar,) = run(engine, lines)
    totals = engine.flows["ESZ6"].totals
    assert (totals.initial_syncs, totals.compared, totals.agreed) == (1, 3, 2)
    assert totals.first_difference == LevelDifference(BID, 0, (24000, 25), (24000, 30))
    assert (bar.snapshots, bar.snapshots_compared, bar.snapshots_agreed) == (4, 3, 2)
    assert bar.book_end.bids[0] == (24000, 30) and bar.book_end.asks[0] == (24001, 4)
    assert bar.liquidity_added[BID] == 15 and bar.liquidity_removed[BID] == 0
    assert bar.liquidity_added[ASK] == 0 and bar.liquidity_removed[ASK] == 6
    assert totals.differences == Counter({(BID, 0): 1})
    assert totals.max_depth == {BID: 10, ASK: 10}
    text = "\n".join(summary_lines(engine.flows["ESZ6"]))
    assert "2 identique(s) (66.7 %)" in text
    assert totals.differences_never_received == 0
    assert totals.difference_log == [(RTH + 2 * NS, LevelDifference(BID, 0, (24000, 25), (24000, 30)), False)]
    first = (
        "premier écart à 10:00:02 EST (2.0 s après la synchronisation initiale) : bid niveau 1 : "
        "reconstruit 6000.00 x 25, Quantower 6000.00 x 30"
    )
    assert first in text
    assert "  dont 0 sur 1 à un prix jamais reçu par le carnet reconstruit" in text
    entry = "    10:00:02 EST : bid niveau 1 : reconstruit 6000.00 x 25, Quantower 6000.00 x 30 (prix connu)"
    assert entry in text
    assert "écarts, au premier niveau différent de chaque instantané (bid examiné d'abord) : " in text
    assert "(bid examiné d'abord) : bid niveau 1 : 1" in text
    assert "jusqu'à 10 niveau(x) bid et 10 ask (10 demandés dans les instantanés)" in text
    assert "par prix (MBP)" in text


def test_a_level_entering_the_snapshot_window_unseen_is_a_difference_at_its_edge(
    engine: OrderFlowEngine,
) -> None:
    """A level that becomes the last of the window with no increment ever received for it: the rebuilt
    book shows the next price it knows there, the snapshot wins, and the summary says where and how deep."""
    b = SyntheticBridge()
    lines = opening(b)
    t1 = RTH + NS  # an increment beyond the 10-level window: the rebuilt book holds 11 ask levels
    lines += [
        (t1, b.l2(t1, "Ask", 6003.0, 7, "A6003")),
        (t1, mbp(b, t1, DEFAULT_BIDS, DEFAULT_ASKS)),
    ]
    t2 = RTH + 2 * NS  # the 4th offer goes; Quantower shows 6002.75 as its 10th, never sent as an increment
    lines += [
        (t2, b.l2(t2, "Ask", 6001.0, 0, "A6001")),
        (t2, mbp(b, t2, DEFAULT_BIDS, [*DEFAULT_ASKS[:3], *DEFAULT_ASKS[4:], (6002.75, 5)])),
    ]
    t3 = RTH + 3 * NS
    lines.append((t3, mbp(b, t3, DEFAULT_BIDS, [*DEFAULT_ASKS[:3], *DEFAULT_ASKS[4:], (6002.75, 5)])))
    (bar,) = run(engine, lines)
    totals = engine.flows["ESZ6"].totals
    assert (totals.compared, totals.agreed) == (3, 2)
    assert totals.first_difference == LevelDifference(ASK, 9, (24012, 7), (24011, 5))
    assert totals.differences == Counter({(ASK, 9): 1})
    assert totals.max_depth == {BID: 10, ASK: 11}
    assert bar.book_end.asks[-1] == (24011, 5) and len(bar.book_end.asks) == 10
    text = "\n".join(summary_lines(engine.flows["ESZ6"]))
    assert totals.differences_never_received == 1
    assert totals.difference_log == [(RTH + 2 * NS, LevelDifference(ASK, 9, (24012, 7), (24011, 5)), True)]
    first = (
        "premier écart à 10:00:02 EST (2.0 s après la synchronisation initiale) : ask niveau 10 : "
        "reconstruit 6003.00 x 7, Quantower 6002.75 x 5"
    )
    assert first in text
    assert "  dont 1 sur 1 à un prix jamais reçu par le carnet reconstruit" in text
    entry = (
        "    10:00:02 EST : ask niveau 10 : reconstruit 6003.00 x 7, Quantower 6002.75 x 5 (prix jamais reçu)"
    )
    assert entry in text
    assert "(bid examiné d'abord) : ask niveau 10 : 1" in text
    assert "jusqu'à 10 niveau(x) bid et 11 ask (10 demandés dans les instantanés)" in text


def test_order_by_order_book_is_never_rebuilt_by_price(engine: OrderFlowEngine) -> None:
    b = SyntheticBridge()
    lines = opening(b)
    t = RTH + NS
    lines += [
        (t, b.l2(t, "Bid", 6000.0, 4, "order-1")),
        (t, b.l2(t, "Bid", 6000.0, 6, "order-2")),
        (t, b.mbp(t)),
    ]
    (bar,) = run(engine, lines)
    flow = engine.flows["ESZ6"]
    assert flow.mbo_observed and flow.totals.compared == 0
    assert not bar.book_end.usable and bar.book_end.reason == MBO_REASON
    assert "comportement ordre par ordre (MBO) observé" in "\n".join(summary_lines(flow))


def test_a_new_gateway_session_never_meets_the_identifiers_of_the_last_one(engine: OrderFlowEngine) -> None:
    """Stop/Run in Quantower, or the next recording of a replay over several days: the levels still live when
    a session ended never get their removal, and the next session names its levels anew. Read together, they
    once looked like an order-by-order book, and the book stayed unsynchronised for the rest of the stream."""
    first = SyntheticBridge(sid="a" * 32)
    lines = opening(first)
    t = RTH + NS
    lines.append((t, first.l2(t, "Bid", 6000.0, 4, "first-6000")))  # still live when its session ends
    second = SyntheticBridge(sid="b" * 32)
    t2 = RTH + 61 * NS
    lines += opening(second, t2)
    t3 = t2 + NS
    lines.append((t3, second.l2(t3, "Bid", 6000.0, 6, "second-6000")))
    t4 = RTH + 121 * NS
    lines += [(t4, second.l2(t4, "Bid", 6000.0, 7, "second-6000")), (t4, second.trade(t4))]
    bars = run(engine, lines)
    flow = engine.flows["ESZ6"]
    assert not flow.mbo_observed and flow.totals.initial_syncs == 2
    last = bars[-1]
    assert last.start_ns == RTH + 120 * NS and last.book_gaps == 0
    assert last.book_end.usable and last.book_end.bids[0] == (24000, 7)
    # an order-by-order book within the new session is still seen at once
    lines = [(t4 + NS, second.l2(t4 + NS, "Bid", 6000.0, 2, "second-other"))]
    feed(engine, lines)
    assert flow.mbo_observed


def test_the_best_prices_of_a_past_session_never_classify_the_next_one(engine: OrderFlowEngine) -> None:
    """The last quote of a gateway session (the day before, in a replay over several days) is not the market
    of the next one: until its first quote, a book increment is counted without a known best price, never
    set near or far from an old bid, and a trade is never compared with an old bid / ask."""
    first = SyntheticBridge(sid="a" * 32)
    lines = opening(first)  # best bid 6000.00, best ask 6000.25
    second = SyntheticBridge(sid="b" * 32)
    t = RTH + 61 * NS
    lines += [
        (t, second.hello(t)),
        (t, second.mbp(t, best_bid=6100.0)),  # the book of the new session comes before its first quote
        (t, second.l2(t, "Bid", 6100.0, 15, "x")),  # 400 ticks above the old bid: once taken as near
        (t, second.trade(t, 6100.25, 1, aggr="Buy")),
    ]
    t2 = t + NS
    lines += [(t2, second.quote(t2, 6100.0, 6100.25)), (t2, second.l2(t2, "Bid", 6100.0, 16, "x"))]
    bars = run(engine, lines)
    bar = bars[-1]
    assert bar.start_ns == RTH + 60 * NS
    assert bar.near_unknown == 1 and bar.book_gaps == 0
    assert dict(bar.level_flow) == {
        (ASK, 24401): LevelFlow(0, 0, 10),  # seen at the trade only
        (BID, 24400): LevelFlow(1, 0, 16),  # the increment after the quote, not the one before
    }
    assert "1 incrément(s) reçu(s) sans meilleur prix connu" in bar.book_flow_gaps()
    assert engine.flows["ESZ6"].totals.aggressor_check == Counter({"sans meilleur prix connu": 1})


def test_unsupported_symbols_are_ignored_and_counted(engine: OrderFlowEngine) -> None:
    b = SyntheticBridge(sym="NQZ6", root="NQ")
    run(engine, opening(b))
    assert not engine.flows
    assert engine.ignored["NQZ6 : instrument non pris en charge (ES ou MES)"] == 3


# ================================================================== replay, live, command line
def _session(b: SyntheticBridge, start: int = RTH, level_id: str = "B6000") -> list[tuple[int, bytes]]:
    lines = opening(b, start)
    for i in range(1, 150):
        t = start + i * NS
        lines.append(
            (t, b.trade(t, 6000.25 if i % 3 else 6000.0, 1 + i % 4, aggr="Buy" if i % 2 else "Sell"))
        )
        lines.append((t, b.l2(t, "Bid", 6000.0, 10 + i % 5, level_id)))
        if i % 5 == 0:
            lines.append((t, b.mbp(t)))
    return lines


def _record(data_dir: Path, lines: list[tuple[int, bytes]], run_id: str = "test") -> None:
    writer = RawArchiveWriter(data_dir, data_mode=DataMode.SYNTHETIC_TEST, run_id=run_id, compression=CODEC)
    recorder = BridgeRecorder(
        writer,
        data_mode=DataMode.SYNTHETIC_TEST,
        run_id=run_id,
        batch_max_seconds=1.0,
        batch_max_bytes=1 << 20,
    )
    for t_ns, raw in lines:
        recorder.add(1, raw, t_ns + RECV_DELAY)
    recorder.close()


def test_replay_of_the_recorded_bridge_gives_the_same_bars(
    tmp_path: Path, cfg: FluxesConfig, settings: OrderFlowSettings, engine: OrderFlowEngine
) -> None:
    lines = _session(SyntheticBridge())
    _record(tmp_path, lines)
    archive = bridge_archive(tmp_path, mode=DataMode.SYNTHETIC_TEST)
    assert archive.manifests and not archive.unsealed
    replayed: list[FlowBar] = []
    replay_engine = OrderFlowEngine(settings, cfg.instruments, data_mode=DataMode.SYNTHETIC_TEST)
    stats = replay_orderflow(archive.manifests, replay_engine, replayed.append)
    assert stats.lines == len(lines) and not stats.rejected
    assert replayed == run(engine, lines)
    assert len(replayed) == 3 and sum(bar.volume for bar in replayed) > 0
    assert bridge_archive(tmp_path, mode=DataMode.SYNTHETIC_TEST, run_id="test") == archive
    assert bridge_archive(tmp_path, mode=DataMode.SYNTHETIC_TEST, run_id="autre") == BridgeArchive((), ())
    stray = archive.manifests[0].parent / "bridge_interrompu.jsonl"
    stray.write_bytes(b"")
    assert bridge_archive(tmp_path, mode=DataMode.SYNTHETIC_TEST).unsealed == (stray,)


def _follow(
    cfg: FluxesConfig,
    engine: OrderFlowEngine,
    lines: list[tuple[int, bytes]],
    recording: BridgeRecording | None = None,
) -> tuple[FeedStats, list[FlowBar], list[str]]:
    bars: list[FlowBar] = []
    events: list[str] = []

    async def main() -> FeedStats:
        port: asyncio.Future[int] = asyncio.get_running_loop().create_future()
        task = asyncio.create_task(
            follow_orderflow(
                cfg.quantower.bridge,
                engine,
                duration_s=1.0,
                on_bar=bars.append,
                on_event=events.append,
                port=0,
                on_listening=port.set_result,
                recording=recording,
            )
        )
        _, writer = await asyncio.open_connection("127.0.0.1", await port)
        for _, raw in lines:
            writer.write(raw)
        await writer.drain()
        writer.close()
        await writer.wait_closed()
        return await task

    return asyncio.run(main()), bars, events


def _recording(cfg: FluxesConfig, data_dir: Path, mode: DataMode) -> BridgeRecording:
    return open_bridge_recording(
        data_dir,
        cfg.general.storage.raw,
        cfg.quantower.recording,
        data_mode=mode,
        run_id=new_run_id(mode, RTH),
    )


def test_live_follow_over_the_local_socket(cfg: FluxesConfig, settings: OrderFlowSettings) -> None:
    b = SyntheticBridge()
    lines = [*opening(b), *((RTH + i * NS, b.trade(RTH + i * NS, 6000.25, 1)) for i in range(1, 5))]
    lines.append((RTH + 5 * NS, b.bye(RTH + 5 * NS)))
    engine = OrderFlowEngine(settings, cfg.instruments, data_mode=DataMode.SYNTHETIC_TEST)
    stats, bars, events = _follow(cfg, engine, lines)
    assert stats.links == 1 and stats.lines == len(lines) and not stats.rejected and not stats.ignored
    assert [bar.volume for bar in bars] == [4]
    assert any("arrêtée" in reason for reason in bars[0].reasons)
    assert any("ouverte" in event for event in events) and any("fermée" in event for event in events)
    hello = "liaison 1 : ESZ6, connexion 'SYNTHETIC', fournisseur 'SYNTHETIC_TEST', état 'Connected'"
    assert f"{hello} ; non enregistrée" in events


def test_a_recorded_live_follow_replays_to_the_bars_shown_live(
    tmp_path: Path, cfg: FluxesConfig, settings: OrderFlowSettings
) -> None:
    lines = _session(SyntheticBridge())
    engine = OrderFlowEngine(settings, cfg.instruments, data_mode=DataMode.SYNTHETIC_TEST)
    recording = _recording(cfg, tmp_path, DataMode.SYNTHETIC_TEST)
    stats, bars, events = _follow(cfg, engine, lines, recording)
    assert any(event.endswith(" ; enregistrée") for event in events)
    manifests = recording.close()
    archive = bridge_archive(tmp_path, mode=DataMode.SYNTHETIC_TEST, run_id=recording.run_id)
    assert archive.manifests == tuple(manifests) and len(manifests) == 1 and not archive.unsealed
    replay_engine = OrderFlowEngine(settings, cfg.instruments, data_mode=DataMode.SYNTHETIC_TEST)
    replayed: list[FlowBar] = []
    replay_stats = replay_orderflow(archive.manifests, replay_engine, replayed.append)
    assert replay_stats.lines == stats.lines == len(lines) and not replay_stats.rejected
    assert len(bars) == 3 and replayed == bars
    assert summary_lines(replay_engine.flows["ESZ6"]) == summary_lines(engine.flows["ESZ6"])


def test_live_mode_never_uses_nor_records_a_link_that_is_not_rithmic(
    tmp_path: Path, cfg: FluxesConfig, settings: OrderFlowSettings
) -> None:
    b = SyntheticBridge()  # its connection vendor is SYNTHETIC_TEST, not Rithmic
    lines = [*opening(b), (RTH + NS, b.trade(RTH + NS, 6000.25, 1))]
    engine = OrderFlowEngine(settings, cfg.instruments, data_mode=DataMode.LIVE)
    recording = _recording(cfg, tmp_path, DataMode.LIVE)
    stats, bars, events = _follow(cfg, engine, lines, recording)
    assert not bars and not engine.flows
    assert stats.ignored == Counter({"ESZ6 : fournisseur 'SYNTHETIC_TEST', pas une connexion Rithmic": 4})
    assert any("PAS une connexion Rithmic, ignorée (ni barres ni enregistrement)" in e for e in events)
    assert recording.close() == [] and recording.not_recorded_vendors == {"SYNTHETIC_TEST"}
    assert not any(tmp_path.iterdir())


def test_a_recording_never_mixes_data_modes(
    tmp_path: Path, cfg: FluxesConfig, settings: OrderFlowSettings
) -> None:
    engine = OrderFlowEngine(settings, cfg.instruments, data_mode=DataMode.SYNTHETIC_TEST)
    with pytest.raises(ContractViolationError, match="modes never mix"):
        OrderFlowSink(engine, print, print, recording=_recording(cfg, tmp_path, DataMode.LIVE))


@pytest.fixture
def project_copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = Path(__file__).resolve().parents[2]
    shutil.copytree(root / "config", tmp_path / "config")
    shutil.copy(root / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def test_cli_replay_without_archive(project_copy: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["orderflow", "rejouer"]) == 1
    assert "Aucune archive scellée de la passerelle Quantower" in capsys.readouterr().out


def test_cli_replay_prints_bars_and_writes_the_footprint(
    project_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(project_copy / "data", _session(SyntheticBridge()))
    assert cli.main(["orderflow", "rejouer", "--donnees-de-test"]) == 0
    out = capsys.readouterr().out
    assert "10:00 EST ESZ6 | O " in out
    assert "=== Order flow ESZ6 (ES) : 3 barre(s)" in out
    assert "usage personnel, ne pas les publier" in out
    assert "Résultats futurs" not in out and not (project_copy / "reports" / "resultats").exists()
    path = project_copy / "reports" / "orderflow" / "barres_rejeu_tout.jsonl"
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 3 and records[0]["footprint"] and records[0]["mode"] == "SYNTHETIC_TEST"
    assert "analyse v1 (déséquilibres, absorption potentielle, liquidité), structure de marché v1" in out
    assert "et volatilité v1 (régimes classés aux mêmes heures des séances précédentes" in out
    assert "NON VALIDÉES STATISTIQUEMENT" in out
    assert "--- Analyse order flow v1 ESZ6 : NON VALIDÉE STATISTIQUEMENT" in out
    analysis = project_copy / "reports" / "orderflow" / "analyse_rejeu_tout.jsonl"
    rows = [json.loads(line) for line in analysis.read_text(encoding="utf-8").splitlines()]
    bars = [row for row in rows if row["type"] == "barre"]
    assert len(bars) == 3 and all(row["validation"] == "NON VALIDÉ STATISTIQUEMENT" for row in bars)
    assert bars[0]["contenu_complet"] and bars[0]["flux_carnet_complet"]
    assert set(bars[0]["flux_carnet"]) == {"bid", "ask"} and len(bars[0]["absorption"]) == 2
    assert bars[-1]["lacunes_contenu"] == ["barre partielle (flux arrêté avant la fin de la barre)"]
    assert f"Analyse v1 détaillée (barres, événements, faits justificatifs) : {analysis}" in out
    # market structure v1 on the same bars: states, events and the day summary, stored apart (test data)
    structure = project_copy / "reports" / "structure" / "structure_rejeu_tout.jsonl"
    rows = [json.loads(line) for line in structure.read_text(encoding="utf-8").splitlines()]
    assert [row["type"] for row in rows if row["type"] != "evenement"] == ["etat", "etat", "etat", "journee"]
    texts = [row["texte"] for row in rows if row["type"] == "evenement"]
    assert texts[0].startswith(
        "niveaux de la veille : plus haut de la veille, plus bas de la veille et dernier"
    )
    assert "ouverture de la séance indisponible (enregistrement de la séance commencé à 10:00:00" in texts[1]
    assert texts[2].startswith("opening ranges de 5, 15 et 30 min : ")
    assert all(
        row["validation"] == "NON VALIDÉ STATISTIQUEMENT" for row in rows if row["type"] == "evenement"
    )
    assert (
        "  -> 10:01:00 EST ESZ6 STRUCTURE [fait observé ; NON VALIDÉ STATISTIQUEMENT] : niveaux de la" in out
    )
    assert "--- Structure de marché v1 ESZ6 : NON VALIDÉE STATISTIQUEMENT" in out
    assert "Journée 2026-12-03 ESZ6 : ouverture de la séance indisponible ;" in out
    day = (
        project_copy
        / "data"
        / "analytics"
        / "synthetic_test"
        / "market_structure"
        / "jours"
        / "ESZ6_2026-12-03.json"
    )
    assert f"Résumé de journée ESZ6 2026-12-03 enregistré (0/6 niveaux complets) : {day}" in out
    assert json.loads(day.read_text(encoding="utf-8"))["journee"] == "2026-12-03"
    assert not (project_copy / "data" / "analytics" / "live").exists()
    assert f"Structure de marché v1 détaillée (états par barre, événements, journées) : {structure}" in out


def test_cli_replay_measures_what_followed_each_bar_and_event(
    project_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """--resultats: each bar close of the regular session (the reference) and each event becomes an
    observation; what followed it, per horizon, after costs, or why it could not be measured."""
    _record(project_copy / "data", _session(SyntheticBridge()))
    assert cli.main(["orderflow", "rejouer", "--donnees-de-test", "--resume", "--resultats"]) == 0
    out = capsys.readouterr().out
    folder = project_copy / "reports" / "resultats"
    detail, synthesis = folder / "resultats_rejeu_tout.jsonl", folder / "synthese_rejeu_tout.md"
    rows = [json.loads(line) for line in detail.read_text(encoding="utf-8").splitlines()]
    # 3 bars (10:00, 10:01, 10:02 stopped before its end) x 9 horizons; no event in this short session
    assert len(rows) == 27 and {row["source"] for row in rows} == {"barre"}
    assert all(row["validation"] == "NON VALIDÉ STATISTIQUEMENT" for row in rows)
    first = rows[0]
    assert (first["observation"], first["horizon"], first["statut"]) == (
        "ESZ6-20261203T150000Z-BARRE",
        "30 s",
        "COMPLET",
    )
    # known at the end of the bar plus the 2 s grace, entry at the first trade 5 s later
    assert (first["connue_locale"], first["entree_utc"]) == ("10:01:02 EST", "2026-12-03T15:01:07.000000000Z")
    assert (first["mouvement_ticks"], first["net_achat_usd"], first["net_vente_usd"]) == (
        -1,
        "-41.48",
        "-16.48",
    )
    assert first["couts"]["commission_aller_retour_usd"] == "3.98"
    # the conditions at the end of the bar: too little history yet for any volatility regime; no FederGEX
    # response archived for that day, so no options context
    assert first["contexte"] == {
        "periode": "OUVERTURE",
        "volatilite": "INDETERMINE",
        "tendance_volatilite": "INDETERMINE",
        "directionnalite": "INDETERMINE",
        "volume": "INDETERMINE",
        "structure": "INDETERMINEE",
        "regime_structure": "INDISPONIBLE",
        "options_fraicheur": "ABSENTE",
        "options_spot_zero_gamma": "INDETERMINE",
        "options_niveaux_majeurs": "INDETERMINE",
        "options_gex_vol": "INDETERMINE",
        "options_gex_oi": "INDETERMINE",
        "options_dex": "INDETERMINE",
        "options_vanna": "INDETERMINE",
        "options_charm": "INDETERMINE",
        "options_variation_gex_vol_5min": "INDETERMINE",
        "intermarche_correspondance": "NON_MESURE",
        "intermarche_es_zero_gamma": "INDETERMINE",
        "intermarche_es_majeur_positif": "INDETERMINE",
        "intermarche_es_majeur_negatif": "INDETERMINE",
    }
    assert "Contexte options : aucune réponse FederGEX archivée pour les jours de ces barres" in out
    # 1 min from 10:01:07 needs the bar of 10:02, which stopped before its end: no value, only the reason
    second = rows[1]
    assert (second["horizon"], second["statut"], second["mouvement_ticks"]) == ("1 min", "INCOMPLET", None)
    assert second["raison"] == (
        "barre de 10:02:00 EST incomplète (barre partielle (flux arrêté avant la fin de la barre))"
    )
    assert {row["raison"] for row in rows[18:]} == {"aucune barre après 10:03:00 EST"}
    assert "--- Résultats futurs par horizon (resultats_futurs_v1) : description de l'échantillon, PAS" in out
    assert "Observations : 3 (toutes les barres de la séance (référence) : 3) ; horizons : 30 s, 1 min" in out
    assert "Résultats complets : 1 sur 27" in out
    assert "Non calculés : aucune barre après : 9 ; barre incomplète : 17" in out
    assert f"Résultats détaillés (une ligne par observation et par horizon) : {detail}" in out
    text = synthesis.read_text(encoding="utf-8")
    assert "PAS une validation" in text and "## fin de séance (famille C, day trading)" in text
    assert "| toutes les barres de la séance (référence) | 1 / 3 | -1.00 | -1.0 | 0 % / 100 % |" in text
    assert "commission 3.98 $ aller-retour, glissement 1 tick(s) par côté (ordre market)" in text
    split = folder / "regimes_rejeu_tout.csv"
    assert f"Résultats par période de la journée et par régime (tableur) : {split}" in out
    table = split.read_bytes().decode("utf-8-sig").splitlines()
    assert len(table) == 1 + 9 * 21  # header; per horizon, the whole group then its 20 conditions
    assert table[1] == (
        "ES;barre;BARRE;;;A;30 s;toutes;toutes;1;3;-1,000;;-1,0;0,0000;1,0000;-41,48;0,0000;;-41,48;0,000;"
        "-16,48;0,0000;;-16,48;0,000;0,00;1,00"
    )
    assert table[2].startswith("ES;barre;BARRE;;;A;30 s;periode;OUVERTURE;1;3;-1,000;")
    # the fusion table: one row per bar of the session, its conditions and events as known at its close,
    # its results per horizon apart (f:...), read back as written
    fusion_path = folder / "fusion_rejeu_tout.csv"
    lines = fusion_path.read_bytes().decode("utf-8-sig").splitlines()
    header = lines[0].split(";")
    assert header[:13] == list(fusion.ID_COLUMNS)
    assert [c for c in header if c.startswith("c:")] == [f"c:{name}" for name in first["contexte"]]
    assert header[13 + 20 : 16 + 20] == list(fusion.EVENT_COLUMNS)
    assert len(header) == 13 + 20 + 3 + 9 * 6 and header[-1] == "f:fin de séance:net_vente_usd"
    assert len(lines) == 4
    assert lines[1].startswith("ESZ6;ES;2026-12-03;2026-12-03T15:00:00.000000000Z;")
    fingerprint = lines[1].split(";")[header.index("empreinte")]
    assert (
        f"Table de fusion v1 (3 barre(s) de la séance, une ligne par barre : conditions de tous les "
        f"moteurs, événements de la barre, résultats par horizon à part ; empreinte des paramètres "
        f"{fingerprint}) : {fusion_path}"
    ) in out
    with fusion_path.open(encoding="utf-8-sig", newline="") as handle:
        read = fusion.read_table(fusion_path.name, handle)
    assert read.problems == () and len(read.rows) == 3
    assert read.horizons == (
        "30 s",
        "1 min",
        "2 min",
        "5 min",
        "15 min",
        "30 min",
        "1 h",
        "2 h",
        "fin de séance",
    )
    row = read.rows[0]
    assert dict(row.conditions)["periode"] == "OUVERTURE"
    assert dict(row.conditions)["options_fraicheur"] == "ABSENTE"
    assert (row.futures["30 s"].net("ACHAT"), row.futures["30 s"].net("VENTE")) == (
        Decimal("-41.48"),
        Decimal("-16.48"),
    )
    assert row.futures["1 min"].status == "INCOMPLET" and row.futures["1 min"].net("ACHAT") is None
    assert row.facts.complete == {"prix": True, "agresseur": True, "carnet": True}
    assert row.facts.stopped == () and row.facts.events == frozenset()
    # reproducible: the same archive and the same configuration give the same files, byte for byte
    first_files = detail.read_bytes(), synthesis.read_bytes(), split.read_bytes(), fusion_path.read_bytes()
    assert cli.main(["orderflow", "rejouer", "--donnees-de-test", "--resume", "--resultats"]) == 0
    assert (
        detail.read_bytes(),
        synthesis.read_bytes(),
        split.read_bytes(),
        fusion_path.read_bytes(),
    ) == first_files


def test_cli_replay_joins_the_options_context_and_events_to_the_bars(
    project_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """--resultats with a FederGEX archive of the same day: the conditions of the context channel at the end
    of each bar join its context; each options event becomes an observation, known at its receipt."""
    _record(project_copy / "data", _session(SyntheticBridge()))
    responses = []
    for i in range(59):  # SPX every 5 s from 09:59:05 to 10:03:55; the net GEX volume negative from 10:00:20
        t = RTH - 55 * NS + 5 * i * NS
        data = federgex_payload("SPX", ts_ms=t // NS_PER_MS - 400)
        data["netGexVol"] = -2.0e8 if t >= RTH + 20 * NS else 1.0e9
        responses.append(federgex_record("SPX", data, t, i + 1))
    with RawArchiveWriter(
        project_copy / "data", data_mode=DataMode.SYNTHETIC_TEST, run_id="test", compression=CODEC
    ) as writer:
        for item in responses:
            writer.append(item)
    assert cli.main(["orderflow", "rejouer", "--donnees-de-test", "--resume", "--resultats"]) == 0
    out = capsys.readouterr().out
    detail = project_copy / "reports" / "resultats" / "resultats_rejeu_tout.jsonl"
    rows = [json.loads(line) for line in detail.read_text(encoding="utf-8").splitlines()]
    bars = [row for row in rows if row["source"] == "barre"]
    assert len(bars) == 27
    # the bar of 10:00 ends at 10:01:00: the SPX minute 10:00-10:01, from its response of 10:00:55
    assert {k: v for k, v in bars[0]["contexte"].items() if k.startswith("options_")} == {
        "options_fraicheur": "OK",
        "options_spot_zero_gamma": "AU_DESSUS",
        "options_niveaux_majeurs": "ENTRE_LES_DEUX",
        "options_gex_vol": "NEGATIF",
        "options_gex_oi": "NEGATIF",
        "options_dex": "POSITIF",
        "options_vanna": "POSITIF",
        "options_charm": "POSITIF",
        "options_variation_gex_vol_5min": "INDETERMINE",
    }
    # the sign change, confirmed by the third negative response (10:00:30): one observation of ESZ6, with
    # what followed it per horizon; a sign is never a direction
    options = [row for row in rows if row["source"] == "options SPX"]
    assert len(options) == 9
    assert {(row["genre"], row["sens"], row["symbole"]) for row in options} == {
        ("SIGNE_GEX_VOL_NEGATIF", None, "ESZ6")
    }
    assert options[0]["observation"] == "SPX-20261203T150030Z-SIGNE_GEX_VOL_NEGATIF-1-ESZ6"
    assert "Contexte options (--resultats) : réponses FederGEX archivées des mêmes jours" in out
    assert (
        "Réponses FederGEX lues à côté des barres : SPX 59 ; écartées (jours antérieurs à la première " in out
    )
    assert "Événements OPTIONS (4.1) : SIGNE_GEX_VOL_NEGATIF 1" in out
    folder = project_copy / "reports" / "options"
    assert (folder / "options_rejeu_es_tout.jsonl").is_file()
    stored = (
        project_copy / "data" / "analytics" / "synthetic_test" / "options" / "jours" / "SPX_2026-12-03.json"
    )
    assert json.loads(stored.read_text(encoding="utf-8"))["canal"] == "SPX"


def test_cli_replay_measures_volatility_and_keeps_the_day_profile(
    project_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Volatility v1 on every bar: states, the period under way when the stream ends, the profile of the
    day stored as the reference of the NEXT sessions only."""
    _record(project_copy / "data", _session(SyntheticBridge()))
    assert cli.main(["orderflow", "rejouer", "--donnees-de-test"]) == 0
    out = capsys.readouterr().out
    path = project_copy / "reports" / "volatilite" / "volatilite_rejeu_tout.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [row["type"] for row in rows] == ["etat", "etat", "etat", "evenement", "journee"]
    state = rows[0]
    assert (state["periode"], state["debut_local"], state["barres_contigues"]) == (
        "OUVERTURE",
        "10:00:00 EST",
        1,
    )
    assert state["regimes"]["volatilite"]["raison"] == "1 barre(s) contiguë(s) et complète(s), il en faut 16"
    assert state["regimes"]["volume"]["raison"] == (
        "référence insuffisante : 0 valeur(s) aux mêmes heures sur 0 séance(s) précédente(s), minimum 100"
    )
    period = rows[3]
    assert (period["genre"], period["qualite"], period["validation"]) == (
        "PERIODE",
        "DEGRADED",
        "NON VALIDÉ STATISTIQUEMENT",
    )
    assert period["texte"].startswith(
        "période OUVERTURE (09:30-10:30) ; incomplète (2 barre(s) complète(s) sur 60 : première barre à "
        "10:00:00, après le début de la période, 1 barre(s) aux transactions incomplètes, fin du flux avant "
        "la fin de la période)"
    )
    assert "  -> 10:03:00 EST ESZ6 VOLATILITÉ [fait observé ; NON VALIDÉ STATISTIQUEMENT] : période" in out
    assert rows[4]["periodes"][0]["nom"] == "OUVERTURE" and rows[4]["barres"] == 3
    assert "--- Volatilité et régimes v1 ESZ6 : NON VALIDÉS STATISTIQUEMENT" in out
    assert "Référence : 0 séance(s) précédente(s) de ES disponible(s) au départ" in out
    assert "Aucun régime déterminé : la référence aux mêmes heures des séances précédentes" in out
    day = (
        project_copy / "data" / "analytics" / "synthetic_test" / "volatility" / "jours" / "ES_2026-12-03.json"
    )
    assert f"Profil de volatilité ES 2026-12-03 (ESZ6) enregistré (2 valeurs, 1 périodes) : {day}" in out
    assert json.loads(day.read_text(encoding="utf-8"))["journee"] == "2026-12-03"
    assert not (project_copy / "data" / "analytics" / "live").exists()
    assert f"Volatilité et régimes v1 détaillés (états par barre, événements, journées) : {path}" in out
    # replayed again: the stored profile of that same day is never its own reference
    assert cli.main(["orderflow", "rejouer", "--donnees-de-test", "--resume"]) == 0
    assert "Référence : 0 séance(s) précédente(s) de ES disponible(s) au départ" in capsys.readouterr().out


def test_a_replay_over_several_recordings_keeps_the_book_of_each(
    project_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two recordings, the next day: each opens its own gateway session, which names its levels anew. Their
    identifiers never meet: once they made the book look order-by-order from the second recording on, and
    left it unsynchronised for the rest of the replay (seen on the real recordings of several days)."""
    _record(project_copy / "data", _session(SyntheticBridge(sid="a" * 32)), run_id="test-1")
    next_day = RTH + 24 * 3600 * NS
    second = _session(SyntheticBridge(sid="b" * 32), next_day, "B6000-2")
    _record(project_copy / "data", second, run_id="test-2")
    assert cli.main(["orderflow", "rejouer", "--donnees-de-test"]) == 0
    out = capsys.readouterr().out
    assert "session(s) de la passerelle : 2" in out
    assert "2 synchronisation(s) initiale(s) ; 58 comparaison(s) avec le carnet reconstruit : 58 " in out
    assert "nature observée : par prix (MBP) : un seul identifiant actif par prix" in out
    assert "Barres analysées : 6 ; contenu complet (transactions) : 4 ; flux du carnet complet : 4" in out


@pytest.mark.parametrize("failing", ["on_bar", "finish"])
def test_a_volatility_error_never_stops_the_bars(
    project_copy: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, failing: str
) -> None:
    def broken(*args: object, **kwargs: object) -> None:
        raise ZeroDivisionError("division by zero")

    monkeypatch.setattr(VolatilityEngine, failing, broken)
    _record(project_copy / "data", _session(SyntheticBridge()))
    assert cli.main(["orderflow", "rejouer", "--donnees-de-test", "--resume", "--resultats"]) == 0
    out = capsys.readouterr().out
    assert out.count("VOLATILITÉ v1 ARRÊTÉE (erreur interne ZeroDivisionError : division by zero)") == 1
    assert "Volatilité v1 arrêtée en cours de flux par une erreur interne : ZeroDivisionError" in out
    assert "=== Order flow ESZ6 (ES) : 3 barre(s)" in out and "--- Structure de marché v1 ESZ6" in out
    bars = project_copy / "reports" / "orderflow" / "barres_rejeu_tout.jsonl"
    assert len(bars.read_text(encoding="utf-8").splitlines()) == 3
    assert not (project_copy / "data" / "analytics" / "synthetic_test" / "volatility").exists()
    detail = project_copy / "reports" / "resultats" / "resultats_rejeu_tout.jsonl"
    rows = [json.loads(line) for line in detail.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 27  # the results go on
    if failing == "on_bar":  # no volatility state at all: even the period is unknown
        assert {row["contexte"]["periode"] for row in rows} == {"INDETERMINE"}


def test_a_results_error_never_stops_the_bars(
    project_copy: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing(self: OutcomeCollector, bar: object) -> list[object]:
        raise ZeroDivisionError("division by zero")

    monkeypatch.setattr(OutcomeCollector, "on_bar", failing)
    _record(project_copy / "data", _session(SyntheticBridge()))
    assert cli.main(["orderflow", "rejouer", "--donnees-de-test", "--resume", "--resultats"]) == 0
    out = capsys.readouterr().out
    assert out.count("RÉSULTATS FUTURS ARRÊTÉS (erreur interne ZeroDivisionError : division by zero)") == 1
    assert "Résultats futurs arrêtés par une erreur interne : ZeroDivisionError : division by zero" in out
    assert "=== Order flow ESZ6 (ES) : 3 barre(s)" in out
    bars = project_copy / "reports" / "orderflow" / "barres_rejeu_tout.jsonl"
    assert len(bars.read_text(encoding="utf-8").splitlines()) == 3
    assert not (project_copy / "reports" / "resultats" / "synthese_rejeu_tout.md").exists()


@pytest.mark.parametrize("failing", ["on_bar", "finish"])
def test_a_market_structure_error_never_stops_the_bars(
    project_copy: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, failing: str
) -> None:
    """The market structure is isolated like the analysis: bars, analysis and files go on."""
    structured, finished = MarketStructure.on_bar, MarketStructure.finish
    calls = Counter[str]()

    def on_bar(self: MarketStructure, bar: FlowBar, spec: object) -> StructureStep:
        calls["on_bar"] += 1
        if failing == "on_bar" and calls["on_bar"] == 2:
            raise ZeroDivisionError("division by zero")
        return structured(self, bar, spec)  # type: ignore[arg-type]

    def finish(self: MarketStructure) -> list[tuple[list[StructureEvent], DaySummary | None]]:
        if failing == "finish":
            raise ZeroDivisionError("division by zero")
        return finished(self)

    monkeypatch.setattr(MarketStructure, "on_bar", on_bar)
    monkeypatch.setattr(MarketStructure, "finish", finish)
    _record(project_copy / "data", _session(SyntheticBridge()))
    assert cli.main(["orderflow", "rejouer", "--donnees-de-test"]) == 0
    out = capsys.readouterr().out
    assert calls["on_bar"] == (2 if failing == "on_bar" else 3)
    assert (
        out.count("STRUCTURE DE MARCHÉ v1 ARRÊTÉE (erreur interne ZeroDivisionError : division by zero)") == 1
    )
    assert "Structure de marché v1 arrêtée en cours de flux par une erreur interne : ZeroDivisionError" in out
    folder = project_copy / "reports" / "orderflow"
    assert len((folder / "barres_rejeu_tout.jsonl").read_text(encoding="utf-8").splitlines()) == 3
    text = (folder / "analyse_rejeu_tout.jsonl").read_text(encoding="utf-8")
    assert len([row for row in map(json.loads, text.splitlines()) if row["type"] == "barre"]) == 3
    assert "Résumé de journée" not in out


@pytest.mark.parametrize("failing", ["on_bar", "finish"])
def test_an_analysis_error_never_stops_the_bars(
    project_copy: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, failing: str
) -> None:
    """The v1 analysis is isolated: an internal error stops it, said once; bars and files go on."""
    analysed, finished = OrderFlowAnalysis.on_bar, OrderFlowAnalysis.finish
    calls = Counter[str]()

    def on_bar(self: OrderFlowAnalysis, bar: FlowBar, spec: object) -> AnalysisStep:
        calls["on_bar"] += 1
        if failing == "on_bar" and calls["on_bar"] == 2:
            raise ZeroDivisionError("division by zero")
        return analysed(self, bar, spec)  # type: ignore[arg-type]

    def finish(self: OrderFlowAnalysis) -> list[FlowEvent]:
        if failing == "finish":
            raise ZeroDivisionError("division by zero")
        return finished(self)

    monkeypatch.setattr(OrderFlowAnalysis, "on_bar", on_bar)
    monkeypatch.setattr(OrderFlowAnalysis, "finish", finish)
    _record(project_copy / "data", _session(SyntheticBridge()))
    assert cli.main(["orderflow", "rejouer", "--donnees-de-test"]) == 0
    out = capsys.readouterr().out
    assert calls["on_bar"] == (2 if failing == "on_bar" else 3)  # never called again once stopped
    assert out.count("ANALYSE v1 ARRÊTÉE (erreur interne ZeroDivisionError : division by zero)") == 1
    assert "les barres et l'enregistrement continuent" in out
    assert "Analyse v1 arrêtée en cours de flux par une erreur interne : ZeroDivisionError" in out
    folder = project_copy / "reports" / "orderflow"
    assert len((folder / "barres_rejeu_tout.jsonl").read_text(encoding="utf-8").splitlines()) == 3
    text = (folder / "analyse_rejeu_tout.jsonl").read_text(encoding="utf-8")
    bars = [row for row in map(json.loads, text.splitlines()) if row["type"] == "barre"]
    assert len(bars) == (1 if failing == "on_bar" else 3)


def _send_when_listening(port: int, lines: list[bytes]) -> threading.Thread:
    def send() -> None:
        deadline = time.monotonic() + 10.0
        while True:
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=1.0) as sock:
                    for raw in lines:
                        sock.sendall(raw)
                return
            except OSError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(0.05)

    thread = threading.Thread(target=send, daemon=True)
    thread.start()
    return thread


def test_cli_follow_records_and_its_replay_gives_the_same_bars(
    project_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = int(probe.getsockname()[1])
    sender = _send_when_listening(port, [raw for _, raw in _session(SyntheticBridge())])
    assert cli.main(["orderflow", "suivre", "--donnees-de-test", "--duree", "2", "--port", str(port)]) == 0
    sender.join(timeout=5)
    out = capsys.readouterr().out
    assert "Enregistrement brut : ACTIVÉ, en local (Accord officiel d'Apex pour le stockage" in out
    assert "Scellement de l'archive brute (Ctrl+C est ignoré pendant ce temps)..." in out
    found = re.search(r"Archive brute (SYNTHETIC_TEST-\S+) : 1 segment\(s\) scellé\(s\), ", out)
    assert found is not None
    run_id = found.group(1)
    assert f"uv run fluxes orderflow rejouer --enregistrement {run_id} --donnees-de-test" in out
    assert cli.main(["orderflow", "rejouer", "--donnees-de-test", "--enregistrement", run_id]) == 0
    folder = project_copy / "reports" / "orderflow"
    live = (folder / f"barres_direct_{run_id}.jsonl").read_text(encoding="utf-8")
    replayed = (folder / f"barres_rejeu_{run_id}.jsonl").read_text(encoding="utf-8")
    assert len(live.splitlines()) == 3 and replayed == live
    out = capsys.readouterr().out
    assert (
        f"Comparaison avec les barres du direct (barres_direct_{run_id}.jsonl) : 3 barre(s) sur 3 "
        "identiques (le champ « mode » mis à part)"
    ) in out
    seals = re.search(r"Scellements de l'archive FLUXES pendant cet enregistrement .*: (.+)", out)
    assert seals is not None and len(seals.group(1).split(", ")) == 1


def test_seal_intervals_come_from_the_manifests(tmp_path: Path) -> None:
    manifests = []
    for name, fields in (
        ("new", {"last_ts_recv_ns": 100, "seal_started_ns": 150, "sealed_at_ns": 400}),
        ("old", {"last_ts_recv_ns": 500, "sealed_at_ns": 900}),  # written before seal_started_ns
        ("odd", {"last_ts_recv_ns": 700, "sealed_at_ns": 600}),  # the clock went back: no interval
    ):
        path = tmp_path / f"{name}.manifest.json"
        path.write_text(json.dumps(fields), encoding="utf-8")
        manifests.append(path)
    assert seal_intervals(manifests) == [(150, 400), (500, 900)]


def test_the_replay_of_a_follow_reports_where_it_differs_from_the_live_bars(tmp_path: Path) -> None:
    live = [{"mode": "LIVE", "debut_local": f"10:0{i} EST", "volume": 10 + i} for i in range(3)]
    path = tmp_path / "barres_direct_RUN.jsonl"
    path.write_text("".join(json.dumps(bar) + "\n" for bar in live), encoding="utf-8")
    same = [{**bar, "mode": "REPLAY"} for bar in live]
    assert cli._compare_with_live(path, same) == [
        "Comparaison avec les barres du direct (barres_direct_RUN.jsonl) : 3 barre(s) sur 3 identiques "
        "(le champ « mode » mis à part)"
    ]
    changed = [*same[:1], {**same[1], "volume": 99, "poc": 1}, *same[2:]]
    lines = cli._compare_with_live(path, changed)
    assert lines[0].endswith(": 3 en direct, 3 rejouée(s), 1 différente(s) parmi les 3 premières")
    assert lines[1] == "  première différence : barre 10:01 EST, champ(s) poc, volume"
    assert "version de FLUXES différente" in lines[2]
    shorter = cli._compare_with_live(path, same[:2])
    assert shorter[0].endswith(": 3 en direct, 2 rejouée(s), 0 différente(s) parmi les 2 premières")
    assert len(shorter) == 2


def test_cli_follow_without_recording_stores_nothing(
    project_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = int(probe.getsockname()[1])
    sender = _send_when_listening(port, [raw for _, raw in _session(SyntheticBridge())])
    argv = [
        "orderflow",
        "suivre",
        "--donnees-de-test",
        "--duree",
        "1",
        "--port",
        str(port),
        "--sans-enregistrement",
    ]
    assert cli.main(argv) == 0
    sender.join(timeout=5)
    out = capsys.readouterr().out
    assert "Enregistrement brut : désactivé (rien n'est stocké)" in out
    assert "Archive brute : désactivée pour ce suivi (--sans-enregistrement) : rien n'a été stocké." in out
    assert not (project_copy / "data" / "raw").exists()


# ================================================================== real recordings (local only)
@pytest.mark.live
def test_real_bridge_recordings_are_consistent(cfg: FluxesConfig, settings: OrderFlowSettings) -> None:
    """Runs only with --run-live, over the user's own recordings. Asserts structure only: no market
    value is written in this file."""
    archive = bridge_archive(Path(__file__).resolve().parents[2] / "data")
    if not archive.manifests:
        pytest.skip("aucune séance Quantower enregistrée sur cette machine")
    engine = OrderFlowEngine(settings, cfg.instruments, data_mode=DataMode.REPLAY)
    bars: list[FlowBar] = []
    stats = replay_orderflow(archive.manifests, engine, bars.append)
    assert bars and not stats.rejected
    cvd: dict[tuple[str, str], int] = {}
    for bar in bars:
        assert sum(level.volume for level in bar.footprint) == bar.volume
        assert sum(level.ask_volume for level in bar.footprint) == bar.buy_volume
        assert bar.buy_volume + bar.sell_volume + bar.unknown_volume == bar.volume
        key = (bar.symbol, bar.trading_day)
        cvd[key] = cvd.get(key, 0) + bar.delta
        assert bar.cvd == cvd[key]
