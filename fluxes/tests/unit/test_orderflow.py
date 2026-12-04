"""Order-flow engine v0 (bars, footprint, delta / CVD, rebuilt book, quality) on SYNTHETIC_TEST
bridge lines. Prices, sizes and times are invented fixtures: they never represent real market data.
"""

from __future__ import annotations

import asyncio
import json
import shutil
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from fluxes import cli
from fluxes.config.loader import FluxesConfig, load_config
from fluxes.core.enums import BookSide, DataMode, QualityStatus
from fluxes.core.time import NS_PER_MS, datetime_to_ns
from fluxes.data_quality.clock import RollingMinimum
from fluxes.ingestion.quantower.orderflow_feed import bridge_archive, follow_orderflow, replay_orderflow
from fluxes.ingestion.quantower.protocol import parse_message
from fluxes.ingestion.quantower.recorder import BridgeRecorder
from fluxes.orderflow.bars import FlowBar
from fluxes.orderflow.book import LevelDifference, PriceBook
from fluxes.orderflow.calendar import CmeCalendar
from fluxes.orderflow.engine import MBO_REASON, OrderFlowEngine, OrderFlowSettings
from fluxes.orderflow.render import bar_line, bar_to_dict, summary_lines
from fluxes.storage.compression import zstd_available
from fluxes.storage.raw_archive import RawArchiveWriter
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
    text = "\n".join(summary_lines(engine.flows["ESZ6"]))
    assert "premier écart : bid niveau 1 : reconstruit 6000.00 x 25, Quantower 6000.00 x 30" in text
    assert "par prix (MBP)" in text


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


def test_unsupported_symbols_are_ignored_and_counted(engine: OrderFlowEngine) -> None:
    b = SyntheticBridge(sym="NQZ6", root="NQ")
    run(engine, opening(b))
    assert not engine.flows
    assert engine.ignored["NQZ6 : instrument non pris en charge (ES ou MES)"] == 3


# ================================================================== replay, live, command line
def _session(b: SyntheticBridge) -> list[tuple[int, bytes]]:
    lines = opening(b)
    for i in range(1, 150):
        t = RTH + i * NS
        lines.append(
            (t, b.trade(t, 6000.25 if i % 3 else 6000.0, 1 + i % 4, aggr="Buy" if i % 2 else "Sell"))
        )
        lines.append((t, b.l2(t, "Bid", 6000.0, 10 + i % 5, "B6000")))
        if i % 5 == 0:
            lines.append((t, b.mbp(t)))
    return lines


def _record(data_dir: Path, lines: list[tuple[int, bytes]]) -> None:
    writer = RawArchiveWriter(data_dir, data_mode=DataMode.SYNTHETIC_TEST, run_id="test", compression=CODEC)
    recorder = BridgeRecorder(
        writer,
        data_mode=DataMode.SYNTHETIC_TEST,
        run_id="test",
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
    stray = archive.manifests[0].parent / "bridge_interrompu.jsonl"
    stray.write_bytes(b"")
    assert bridge_archive(tmp_path, mode=DataMode.SYNTHETIC_TEST).unsealed == (stray,)


def test_live_follow_over_the_local_socket(cfg: FluxesConfig, settings: OrderFlowSettings) -> None:
    b = SyntheticBridge()
    lines = [*opening(b), *((RTH + i * NS, b.trade(RTH + i * NS, 6000.25, 1)) for i in range(1, 5))]
    lines.append((RTH + 5 * NS, b.bye(RTH + 5 * NS)))
    engine = OrderFlowEngine(settings, cfg.instruments, data_mode=DataMode.SYNTHETIC_TEST)
    bars: list[FlowBar] = []
    events: list[str] = []

    async def main():  # type: ignore[no-untyped-def]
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
            )
        )
        _, writer = await asyncio.open_connection("127.0.0.1", await port)
        for _, raw in lines:
            writer.write(raw)
        await writer.drain()
        writer.close()
        await writer.wait_closed()
        return await task

    stats = asyncio.run(main())
    assert stats.links == 1 and stats.lines == len(lines) and not stats.rejected
    assert [bar.volume for bar in bars] == [4]
    assert any("arrêtée" in reason for reason in bars[0].reasons)
    assert any("ouverte" in event for event in events) and any("fermée" in event for event in events)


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
    path = project_copy / "reports" / "orderflow" / "barres_rejeu_tout.jsonl"
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 3 and records[0]["footprint"] and records[0]["mode"] == "SYNTHETIC_TEST"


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
