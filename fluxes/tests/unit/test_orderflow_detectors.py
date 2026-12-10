"""Order-flow elements 4.4 B, D, E, F (detectors.py, measures.py) and the raw content the engine keeps for
them, on SYNTHETIC_TEST data. Prices, sizes and times are invented fixtures: they never represent real
market data.
"""

from __future__ import annotations

import re
from array import array
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pytest

from fluxes.config.loader import FluxesConfig, load_config
from fluxes.config.models import OrderFlowAnalysisSettings
from fluxes.contracts.events import NOT_VALIDATED, Nature, Sens
from fluxes.core.enums import BookSide, DataMode, Provenance, QualityStatus
from fluxes.core.time import datetime_to_ns
from fluxes.ingestion.quantower.protocol import parse_message
from fluxes.intelligence import fusion
from fluxes.orderflow import measures as m
from fluxes.orderflow.analysis import FORMULA_ID, EventKind, FlowEvent, SymbolAnalyzer
from fluxes.orderflow.bars import BookSample, BookView, FlowBar, FootprintLevel, TradeTape, ofi_term
from fluxes.orderflow.engine import OrderFlowEngine, OrderFlowSettings
from fluxes.orderflow.render import KIND_FR, analysis_summary_lines, analysis_to_records, event_line
from quantower_synthetic import SyntheticBridge, ticks

pytestmark = pytest.mark.unit
NS = 1_000_000_000
MS = 1_000_000
MINUTE = 60 * NS
RTH = datetime_to_ns(datetime(2026, 12, 3, 15, 0, tzinfo=UTC))  # 10:00 New York
EVENING = datetime_to_ns(datetime(2026, 12, 3, 23, 30, tzinfo=UTC))  # 18:30 New York: next trading day
P = 24000  # 6000.00 in ticks of 0.25
BID, ASK = BookSide.BID, BookSide.ASK

PARAMS = OrderFlowAnalysisSettings.model_validate(
    {
        "schema_version": 1,
        "status": "PROVISIONAL",
        "baseline_bars": 5,
        "book_flow": {"near_best_ticks": 10},
        "imbalance": {"ratio": 3.0, "min_volume": {"ES": 1000, "MES": 1000}, "stacked_min_levels": 3},
        "unfinished_auction": {"min_volume_each_side": 1},
        "absorption": {
            "zone_ticks": 2,
            "volume_multiple": 50.0,
            "min_trades": 500,
            "min_rebound_ticks": 2,
            "continuation_bars": 2,
        },
        "liquidity": {
            "withdrawal_multiple": 3.0,
            "withdrawal_min": {"ES": 50, "MES": 50},
            "reconstitution_multiple": 2.0,
            "reconstitution_min": {"ES": 10, "MES": 10},
            "reconstitution_reference_multiple": 3.0,
        },
        "dom": {
            "min_snapshots": 2,
            "concentration_multiple": 3.0,
            "concentration_min": {"ES": 50, "MES": 50},
            "pressure_multiple": 3.0,
            "instability_multiple": 3.0,
            "exhaustion_fraction": 0.25,
            "rapid_multiple": 3.0,
            "imbalance_change_multiple": 3.0,
        },
        "moves": {
            "run_gap_ms": 500,
            "crossing_max_ms": 1000,
            "crossing_min_ticks": 4,
            "range_bars": 5,
            "rejection_bars": 2,
            "sweep_return_bars": 1,
        },
        "acceleration": {"window_seconds": 10, "multiple": 3.0, "dominance_ratio": 2.0},
        "divergence": {"delta_multiple": 1.0},
        "reaction": {"delta_multiple": 2.0},
        "profile": {"min_bars": 5, "high_multiple": 2.0, "low_fraction": 0.5, "min_width_ticks": 2},
    }
)


@pytest.fixture(scope="module")
def cfg() -> FluxesConfig:
    return load_config(Path(__file__).resolve().parents[2], environ={})


@pytest.fixture(scope="module")
def settings(cfg: FluxesConfig) -> OrderFlowSettings:
    return OrderFlowSettings.from_config(cfg.quality, cfg.sessions, "America/New_York")


@pytest.fixture
def analyzer(cfg: FluxesConfig, settings: OrderFlowSettings) -> SymbolAnalyzer:
    return SymbolAnalyzer("ESZ6", cfg.instruments["ES"], settings, PARAMS)


Trade = tuple[int, int, int, int]
"""(ms after the start of the bar, price in ticks, size, aggressor: 1 buyer, -1 seller, 0 not provided)."""


def make_bar(
    minute: int,
    trades: Sequence[Trade],
    *,
    samples: Sequence[BookSample] = (),
    updates: Mapping[tuple[int, BookSide], int] | None = None,
    ofi: int | None = None,
    ofi_terms: int = 0,
    best_depth: float | None = None,
    mid_change: int | None = None,
    imbalance: float | None = None,
    cvd: int = 0,
    lost: int = 0,
    start: int | None = None,
    day: str = "2026-12-03",
) -> FlowBar:
    """A closed bar whose footprint, prices and volumes are those of ``trades`` (its tape)."""
    start_ns = RTH + minute * MINUTE if start is None else start
    tape = TradeTape(
        array("q", [start_ns + ms * MS for ms, _, _, _ in trades]),
        array("q", [t[1] for t in trades]),
        array("q", [t[2] for t in trades]),
        array("b", [t[3] for t in trades]),
    )
    levels: dict[int, list[int]] = {}
    for _, price, size, side in trades:
        row = levels.setdefault(price, [0, 0, 0, 0, 0])
        if side > 0:
            row[1] += size
            row[4] += 1
        elif side < 0:
            row[0] += size
            row[3] += 1
        else:
            row[2] += size
    prices = [t[1] for t in trades]
    buy = sum(t[2] for t in trades if t[3] > 0)
    sell = sum(t[2] for t in trades if t[3] < 0)
    unknown = sum(t[2] for t in trades if t[3] == 0)
    return FlowBar(
        symbol="ESZ6",
        data_mode=DataMode.SYNTHETIC_TEST,
        start_ns=start_ns,
        end_ns=start_ns + MINUTE,
        trading_day=day,
        open_ticks=prices[0] if prices else None,
        high_ticks=max(prices) if prices else None,
        low_ticks=min(prices) if prices else None,
        close_ticks=prices[-1] if prices else None,
        trades=len(trades),
        volume=buy + sell + unknown,
        buy_volume=buy,
        sell_volume=sell,
        unknown_volume=unknown,
        cvd=cvd,
        cvd_since_ns=RTH,
        max_trades_per_second=1,
        footprint=tuple(FootprintLevel(p, *row) for p, row in sorted(levels.items(), reverse=True)),
        book_end=BookView(False, "test"),
        snapshots=len(samples),
        snapshots_compared=0,
        snapshots_agreed=0,
        first_difference=None,
        mean_imbalance=imbalance,
        mean_spread_ticks=None,
        liquidity_added=MappingProxyType({}),
        liquidity_removed=MappingProxyType({}),
        lost_messages=lost,
        late_trades=0,
        excluded_trades=MappingProxyType({}),
        trades_without_source_time=0,
        max_silence_ns=0,
        max_excess_delay_ns=None,
        min_clock_gap_ns=None,
        status=QualityStatus.DEGRADED if lost else QualityStatus.OK,
        reasons=(),
        partial=None,
        tape=tape,
        book_samples=tuple(samples),
        book_updates=MappingProxyType(dict(updates or {})),
        quote_updates=ofi_terms,
        ofi=ofi,
        ofi_terms=ofi_terms,
        mean_best_depth=best_depth,
        mid_change_half_ticks=mid_change,
    )


QUIET: list[Trade] = [(i * 7000, P + i % 4, 5, 1 if i % 2 == 0 else -1) for i in range(8)]
"""Eight trades over the minute, prices P to P+3, aggressors alternating: no run, delta 0, close P+3."""


def side_levels(best: int, sizes: Sequence[int], *, bid: bool) -> tuple[tuple[int, int], ...]:
    return tuple((best - i if bid else best + i, size) for i, size in enumerate(sizes))


def sample(t_ms: int, bids: Sequence[int], asks: Sequence[int], minute: int = 0) -> BookSample:
    """A platform snapshot: bid sizes from P down, ask sizes from P+1 up."""
    return BookSample(
        RTH + minute * MINUTE + t_ms * MS, side_levels(P, bids, bid=True), side_levels(P + 1, asks, bid=False)
    )


def of_kind(events: Sequence[FlowEvent], kind: EventKind) -> list[FlowEvent]:
    return [e for e in events if e.kind is kind]


def feed(analyzer: SymbolAnalyzer, bars: Sequence[FlowBar]) -> list[FlowEvent]:
    out: list[FlowEvent] = []
    for one in bars:
        out.extend(analyzer.on_bar(one).events)
    return out


def facts(event: FlowEvent) -> dict[str, Any]:
    return {f.name: f.value for f in event.facts}


def check_contract(event: FlowEvent) -> None:
    """Not validated, nature stated, every fact documented and computed by FLUXES, never a word about
    hidden or stop orders."""
    doc = (Path(__file__).resolve().parents[2] / "docs" / "formulas" / f"{FORMULA_ID}.md").read_text(
        encoding="utf-8"
    )
    assert event.validation == NOT_VALIDATED
    assert re.search(r"\bstops?\b", event.text, re.IGNORECASE) is None
    for fact in event.facts:
        assert f"`{fact.name}`" in doc, fact.name
        if fact.provenance is not Provenance.UNAVAILABLE:
            assert fact.formula_id == FORMULA_ID


# ================================================================== raw content kept by the engine
def _quote(b: SyntheticBridge, t: int, bid: float, bsz: int, ask: float, asz: int) -> bytes:
    data = b._base("quote", t)
    data.update(bid=bid, bsz=bsz, ask=ask, asz=asz, ts=ticks(t), tk="U")
    return b._line(data)


def test_ofi_term_follows_cont_kukanov_stoikov() -> None:
    before = (100, 10, 101, 12)
    assert ofi_term(before, (100, 15, 101, 12)) == 5  # same prices: bid size +5
    assert ofi_term(before, (100, 10, 101, 20)) == -8  # same prices: ask size +8
    assert ofi_term(before, (101, 7, 102, 9)) == 7 + 12  # bid up (+7), ask up (+ the previous ask size)
    assert ofi_term(before, (99, 8, 100, 5)) == -10 - 5  # bid down (- previous bid size), ask down (-5)


def test_engine_keeps_the_tape_snapshots_increments_and_quote_imbalance(
    cfg: FluxesConfig, settings: OrderFlowSettings
) -> None:
    engine = OrderFlowEngine(settings, cfg.instruments, data_mode=DataMode.SYNTHETIC_TEST)
    b = SyntheticBridge()
    t1, t2 = RTH + 2 * NS, RTH + 2 * NS + 300 * MS
    lines = [
        (RTH, b.hello(RTH)),
        (RTH, _quote(b, RTH, 6000.0, 10, 6000.25, 12)),
        (RTH, b.mbp(RTH)),
        (t1, b.l2(t1, "Bid", 6000.0, 15, "a")),
        (t1, b.l2(t1, "Bid", 5999.75, 30, "b")),
        (t1, b.l2(t1, "Ask", 6000.5, 40, "c")),
        (t1, _quote(b, t1, 6000.0, 15, 6000.25, 12)),  # bid size 10 -> 15: +5
        (t1, b.trade(t1, 6000.25, 2, aggr="Buy")),
        (t2, b.trade(t2, 6000.0, 1, aggr="Sell")),
        (t2, b.mbp(t2)),
        (RTH + 63 * NS, b.quote(RTH + 63 * NS)),
    ]
    bars = []
    for t, raw in lines:
        bars.extend(engine.feed(parse_message(raw), t + 200_000))
    (bar,) = bars
    assert list(bar.tape.ns) == [t1, t2]
    assert (list(bar.tape.price), list(bar.tape.size), list(bar.tape.side)) == (
        [24001, 24000],
        [2, 1],
        [1, -1],
    )
    assert [s.t_bridge_ns for s in bar.book_samples] == [RTH, t2]
    assert len(bar.book_samples[0].bids) == 10
    assert dict(bar.book_updates) == {(t1 // NS, BID): 2, (t1 // NS, ASK): 1}
    assert (bar.quote_updates, bar.ofi, bar.ofi_terms) == (2, 5, 1)  # the first quote has no reference
    assert bar.mean_best_depth == ((10 + 12) + (15 + 12)) / 4


def test_the_mid_price_change_follows_the_ofi_terms(cfg: FluxesConfig, settings: OrderFlowSettings) -> None:
    engine = OrderFlowEngine(settings, cfg.instruments, data_mode=DataMode.SYNTHETIC_TEST)
    b = SyntheticBridge()
    t1, t2 = RTH + NS, RTH + 2 * NS
    lines = [
        (RTH, b.hello(RTH)),
        (RTH, _quote(b, RTH, 6000.0, 10, 6000.25, 12)),
        (t1, _quote(b, t1, 6000.25, 4, 6000.5, 9)),  # bid and ask up one tick: mid +2 half-ticks
        (t2, _quote(b, t2, 6000.25, 6, 6000.75, 3)),  # ask up one tick: mid +1 half-tick
        (RTH + 63 * NS, b.quote(RTH + 63 * NS)),
    ]
    bars = []
    for t, raw in lines:
        bars.extend(engine.feed(parse_message(raw), t + 200_000))
    (bar,) = bars
    first = ofi_term((24000, 10, 24001, 12), (24001, 4, 24002, 9))
    second = ofi_term((24001, 4, 24002, 9), (24001, 6, 24003, 3))
    assert (bar.ofi, bar.ofi_terms, bar.mid_change_half_ticks) == (first + second, 2, 3)


def test_a_lost_message_restarts_the_quote_reference(cfg: FluxesConfig, settings: OrderFlowSettings) -> None:
    engine = OrderFlowEngine(settings, cfg.instruments, data_mode=DataMode.SYNTHETIC_TEST)
    b = SyntheticBridge()
    t1 = RTH + NS
    lines = [(RTH, b.hello(RTH)), (RTH, _quote(b, RTH, 6000.0, 10, 6000.25, 12))]
    b.trade(t1)  # generated, never received: a sequence gap
    lines += [(t1, _quote(b, t1, 6000.0, 30, 6000.25, 12)), (RTH + 63 * NS, b.quote(RTH + 63 * NS))]
    bars = []
    for t, raw in lines:
        bars.extend(engine.feed(parse_message(raw), t + 200_000))
    (bar,) = bars
    assert (bar.lost_messages, bar.quote_updates, bar.ofi, bar.ofi_terms) == (1, 2, None, 0)
    assert bar.mid_change_half_ticks is None


# ================================================================== pure measures
def test_seconds_and_the_strongest_window_of_one_side() -> None:
    tape = make_bar(0, [(1000, P, 5, 1), (1500, P + 1, 3, 1), (2000, P, 4, -1), (30000, P + 2, 9, -1)]).tape
    flows = m.seconds(tape)
    assert [
        (f.second - RTH // NS, f.trades, f.buy, f.sell, f.first, f.last, f.high, f.low) for f in flows
    ] == [
        (1, 2, 8, 0, P, P + 1, P + 1, P),
        (2, 1, 0, 4, P, P, P, P),
        (30, 1, 0, 9, P + 2, P + 2, P + 2, P + 2),
    ]
    first = RTH // NS
    buys = m.strongest_window(flows, first, first + 59, 10, buyers=True)
    assert buys is not None
    assert (buys.start_s - first, buys.volume, buys.opposite, buys.trades) == (
        0,
        8,
        4,
        3,
    )  # earliest on a tie
    assert (buys.first, buys.last) == (P, P)
    sells = m.strongest_window(flows, first, first + 59, 10, buyers=False)
    assert sells is not None and (sells.start_s - first, sells.volume, sells.opposite) == (21, 9, 0)
    assert m.strongest_window(flows, first, first + 5, 10, buyers=True) is None  # shorter than the window


def test_crossings_follow_one_aggressor_side_whose_price_never_moves_back() -> None:
    run = [(1000 + 50 * i, P + i, 2, 1) for i in range(6)]  # buyers P -> P+5 in 250 ms
    found = m.crossings(make_bar(0, run).tape, 500 * MS, 1000 * MS)
    assert [(c.side, c.from_ticks, c.to_ticks, c.ticks, c.trades, c.volume) for c in found] == [
        (1, P, P + 5, 5, 6, 12)
    ]
    assert (found[0].duration_ns, found[0].instants, found[0].run_trades) == (250 * MS, 6, 6)
    broken = [*run[:3], (1120, P + 2, 1, -1), *run[3:]]  # a seller in between: two runs of 2 ticks
    assert [c.ticks for c in m.crossings(make_bar(0, broken).tape, 500 * MS, 1000 * MS)] == [2, 2]
    back = [(1000, P, 1, 1), (1010, P + 3, 1, 1), (1020, P + 2, 1, 1), (1030, P + 4, 1, 1)]  # moved back
    assert [c.ticks for c in m.crossings(make_bar(0, back).tape, 500 * MS, 1000 * MS)] == [3, 2]
    slow = [(1000 + 700 * i, P + i, 1, 1) for i in range(5)]  # 700 ms apart: no run
    assert m.crossings(make_bar(0, slow).tape, 500 * MS, 1000 * MS) == []
    steady = [(1000 + 250 * i, P - i, 1, -1) for i in range(9)]  # sellers, 8 ticks in 2 s
    (c,) = m.crossings(make_bar(0, steady).tape, 500 * MS, 1000 * MS)
    assert (c.side, c.ticks, c.duration_ns, c.run_trades, c.run_to_ticks) == (-1, 4, 1000 * MS, 9, P - 8)


def test_depth_concentration_and_imbalance_of_snapshots() -> None:
    c = m.concentration(((P, 10), (P - 1, 20), (P - 2, 70)), bid=True)
    assert c is not None
    assert (c.price_ticks, c.size, c.total, c.distance_ticks, c.levels) == (P - 2, 70, 100, 2, 3)
    assert c.share == pytest.approx(0.7) and c.hhi == pytest.approx(0.01 + 0.04 + 0.49)
    assert m.concentration((), bid=True) is None
    tie = m.concentration(((P + 1, 30), (P + 2, 30)), bid=False)
    assert tie is not None and (tie.price_ticks, tie.distance_ticks) == (P + 1, 0)  # nearest on a tie
    assert m.near_depth(((P, 5), (P - 9, 5), (P - 10, 100)), bid=True, near_ticks=10) == 10
    samples = [sample(0, [100], [10]), sample(250, [50], [10]), sample(500, [150], [10])]
    d = m.depth_stats(samples, bid=True, near_ticks=10)
    assert d is not None
    assert (d.samples, d.mean, d.minimum, d.maximum, d.minimum_at_ns) == (3, 100, 50, 150, RTH + 250 * MS)
    assert d.cv == pytest.approx((50 * 50 * 2 / 3) ** 0.5 / 100)
    flat = m.depth_stats([sample(0, [0], [10])], bid=True, near_ticks=10)
    assert flat is not None and flat.cv is None  # nothing displayed: no variation coefficient
    assert m.mean_imbalance([sample(0, [30], [10]), sample(1, [10], [10])], 10) == pytest.approx(0.25)


def test_profile_zones_of_high_and_low_volume() -> None:
    profile = m.VolumeProfile()
    profile.reset(RTH)
    sizes = [8, 40, 45, 2, 1, 2, 38, 42, 2, 1]
    for _ in range(5):
        profile.add([FootprintLevel(P + i, s, 0, 0) for i, s in enumerate(sizes)], complete=True)
    zones = profile.zones(2.0, 0.5, 2)
    assert zones is not None
    assert (zones.bars, zones.incomplete_bars, zones.poc_ticks, zones.median) == (5, 0, P + 2, 25.0)
    assert [(z.low_ticks, z.high_ticks, z.volume) for z in zones.high] == [
        (P + 1, P + 2, 425),
        (P + 6, P + 7, 400),
    ]
    assert [(z.low_ticks, z.high_ticks, z.ticks) for z in zones.low] == [(P + 3, P + 5, 3)]  # tail left out
    profile.reset(RTH + MINUTE)
    assert profile.zones(2.0, 0.5, 2) is None


# ================================================================== 4.4 B: displayed book
def test_concentration_of_the_displayed_book(analyzer: SymbolAnalyzer) -> None:
    usual = [sample(0, [10, 12, 14], [10, 12, 14]), sample(500, [10, 12, 14], [10, 12, 14])]
    assert (
        of_kind(
            feed(analyzer, [make_bar(i, QUIET, samples=usual) for i in range(5)]),
            EventKind.CONCENTRATION_LIQUIDITE,
        )
        == []
    )
    wall = [usual[0], sample(59_000, [10, 12, 80], [10, 12, 14], minute=5)]
    step = analyzer.on_bar(make_bar(5, QUIET, samples=wall))
    (event,) = of_kind(step.events, EventKind.CONCENTRATION_LIQUIDITE)
    check_contract(event)
    assert (event.nature, event.sens, event.zone) == (Nature.FAIT_OBSERVE, Sens.BID, (P - 2, P - 2))
    f = facts(event)
    assert (f["quantite_niveau_le_plus_charge"], f["distance_au_meilleur_prix_ticks"]) == (80, 2)
    assert f["reference_mediane_plus_gros_niveau"] == 14 and f["part_du_niveau_le_plus_charge"] == round(
        80 / 102, 4
    )
    assert "jamais garantie" in event.text
    assert step.bar.measures is not None and step.bar.measures.concentration[ASK].size == 14


def test_pressure_at_the_best_prices(analyzer: SymbolAnalyzer) -> None:
    feed(
        analyzer,
        [make_bar(i, QUIET, ofi=10 if i % 2 else -10, ofi_terms=40, best_depth=20.0) for i in range(5)],
    )
    (up,) = of_kind(
        analyzer.on_bar(make_bar(5, QUIET, ofi=40, ofi_terms=40, best_depth=20.0)).events,
        EventKind.PRESSION_CARNET,
    )
    check_contract(up)
    assert up.sens is Sens.BID and facts(up)["desequilibre_flux_meilleurs_prix"] == 40
    assert facts(up)["ofi_par_taille_moyenne"] == 2.0
    (down,) = of_kind(
        analyzer.on_bar(make_bar(6, QUIET, ofi=-35, ofi_terms=40)).events, EventKind.PRESSION_CARNET
    )
    assert down.sens is Sens.ASK and "ofi_par_taille_moyenne" not in facts(down)
    assert (
        of_kind(analyzer.on_bar(make_bar(7, QUIET, ofi=-20, ofi_terms=40)).events, EventKind.PRESSION_CARNET)
        == []
    )


def test_instability_of_the_displayed_liquidity(analyzer: SymbolAnalyzer) -> None:
    steady = [sample(0, [100], [50]), sample(500, [110], [50])]
    feed(analyzer, [make_bar(i, QUIET, samples=steady) for i in range(5)])
    shaky = [sample(0, [100], [50]), sample(500, [20], [50]), sample(1000, [180], [50])]
    (event,) = of_kind(
        analyzer.on_bar(make_bar(5, QUIET, samples=shaky)).events, EventKind.INSTABILITE_LIQUIDITE
    )
    check_contract(event)
    f = facts(event)
    assert event.sens is Sens.BID
    assert (f["profondeur_minimale_pres_du_meilleur"], f["profondeur_maximale_pres_du_meilleur"]) == (20, 180)
    assert f["instantanes_lus"] == 3 and f["renouvellement_pres_du_meilleur"] == 0.0


def test_exhaustion_of_the_displayed_liquidity(analyzer: SymbolAnalyzer) -> None:
    usual = [sample(0, [100], [100]), sample(500, [100], [100])]
    feed(analyzer, [make_bar(i, QUIET, samples=usual) for i in range(5)])
    thin = [sample(0, [100], [100]), sample(30_000, [100], [15], minute=5)]
    buyers = [*QUIET, (55_000, P + 3, 30, 1)]
    (event,) = of_kind(
        analyzer.on_bar(make_bar(5, buyers, samples=thin)).events, EventKind.EPUISEMENT_LIQUIDITE
    )
    check_contract(event)
    f = facts(event)
    assert event.sens is Sens.ASK
    assert (f["profondeur_minimale_pres_du_meilleur"], f["volume_agressif_contre_ce_cote"]) == (15, 50)
    assert f["part_de_la_reference"] == 0.15 and f["volume_agressif_oppose"] == 20
    sellers = [*QUIET, (55_000, P, 30, -1)]  # the thin ask side was not the one being hit
    assert (
        of_kind(analyzer.on_bar(make_bar(6, sellers, samples=thin)).events, EventKind.EPUISEMENT_LIQUIDITE)
        == []
    )


def test_rapid_changes_of_the_book(analyzer: SymbolAnalyzer) -> None:
    def updates(minute: int, bid: int, ask: int) -> dict[tuple[int, BookSide], int]:
        second = (RTH + minute * MINUTE) // NS + 3
        return {(second, BID): bid, (second, ASK): ask, (second + 1, BID): 2}

    feed(analyzer, [make_bar(i, QUIET, updates=updates(i, 6, 4)) for i in range(5)])
    step = analyzer.on_bar(make_bar(5, QUIET, updates=updates(5, 25, 10)))
    (event,) = of_kind(step.events, EventKind.CHANGEMENT_RAPIDE_CARNET)
    check_contract(event)
    f = facts(event)
    assert event.sens is Sens.BID
    assert (f["increments_seconde_la_plus_active"], f["increments_de_la_barre"]) == (35, 37)
    assert f["reference_mediane_seconde_la_plus_active"] == 10
    assert step.bar.measures is not None and step.bar.measures.book_updates == 37


def test_changes_of_the_depth_imbalance(analyzer: SymbolAnalyzer) -> None:
    two = [sample(0, [10], [10]), sample(500, [10], [10])]
    feed(analyzer, [make_bar(i, QUIET, samples=two, imbalance=0.10 + 0.02 * (i % 2)) for i in range(6)])
    step = analyzer.on_bar(make_bar(6, QUIET, samples=two, imbalance=-0.30))
    (event,) = of_kind(step.events, EventKind.CHANGEMENT_DESEQUILIBRE)
    check_contract(event)
    f = facts(event)
    assert event.sens is Sens.ASK and f["basculement_du_cote_le_plus_charge"] == 1
    assert f["variation_du_desequilibre"] == pytest.approx(-0.42)
    # a missing bar in between: no change is measured across it
    assert (
        analyzer.on_bar(make_bar(8, QUIET, samples=two, imbalance=0.5)).bar.measures.imbalance_change is None
    )  # type: ignore[union-attr]


# ================================================================== 4.4 D and F: trades
RUN_UP: list[Trade] = [(20_000 + 50 * i, P + i, 3, 1) for i in range(6)]
"""Aggressive buyers from P to P+5 in 250 ms."""


def test_aggressive_crossing_of_price_levels(analyzer: SymbolAnalyzer) -> None:
    trades = sorted([*QUIET, *RUN_UP])
    (event,) = of_kind(analyzer.on_bar(make_bar(0, trades)).events, EventKind.TRAVERSEE_AGRESSIVE)
    check_contract(event)
    f = facts(event)
    assert (event.sens, event.zone) == (Sens.ACHAT, (P, P + 5))
    assert (f["ticks_traverses"], f["duree_traversee_ms"], f["volume_traversee"]) == (5, 250.0, 18)
    broken = sorted([*QUIET, *RUN_UP, (20_120, P + 2, 1, -1)])
    assert of_kind(analyzer.on_bar(make_bar(1, broken)).events, EventKind.TRAVERSEE_AGRESSIVE) == []


BREAKOUT: list[Trade] = [
    (0, P, 5, 1),
    (7000, P + 1, 5, -1),
    (14_000, P + 2, 5, 1),
    (21_000, P + 3, 5, -1),
    (30_000, P + 4, 5, 1),
    (31_000, P + 5, 5, 1),
    (32_000, P + 6, 5, 1),
    (40_000, P + 5, 5, -1),
]


def test_breakout_followed_by_a_rejection_in_the_same_bar(analyzer: SymbolAnalyzer) -> None:
    feed(analyzer, [make_bar(i, QUIET) for i in range(5)])
    trades = [*BREAKOUT, (45_000, P + 3, 5, -1), (50_000, P + 2, 5, -1)]
    step = analyzer.on_bar(make_bar(5, trades))
    (event,) = of_kind(step.events, EventKind.CASSURE_REJETEE)
    check_contract(event)
    f = facts(event)
    assert (event.sens, event.zone, event.nature) == (Sens.HAUSSE, (P + 3, P + 3), Nature.FAIT_OBSERVE)
    assert (f["depassement_ticks"], f["retour_ticks"], f["barres_entre_cassure_et_rejet"]) == (3, 1, 0)
    assert (f["achats_agressifs_au_dela"], f["ventes_agressives_au_dela"]) == (15, 5)
    assert [p for p, _ in event.per_price] == [P + 4, P + 5, P + 6]
    assert step.bar.measures is not None and step.bar.measures.range == (P, P + 3)


def test_breakout_rejected_later_or_held(analyzer: SymbolAnalyzer) -> None:
    feed(analyzer, [make_bar(i, QUIET) for i in range(5)])
    assert (
        of_kind(analyzer.on_bar(make_bar(5, BREAKOUT)).events, EventKind.CASSURE_REJETEE) == []
    )  # closes P+5
    assert (
        of_kind(
            analyzer.on_bar(make_bar(6, [(0, P + 5, 5, 1), (9000, P + 4, 5, -1)])).events,
            EventKind.CASSURE_REJETEE,
        )
        == []
    )
    (event,) = of_kind(
        analyzer.on_bar(make_bar(7, [(0, P + 4, 5, -1), (9000, P + 3, 5, -1)])).events,
        EventKind.CASSURE_REJETEE,
    )
    f = facts(event)
    assert (f["barres_entre_cassure_et_rejet"], f["extreme_atteint"], f["achats_agressifs_au_dela"]) == (
        2,
        6001.5,
        20,
    )
    # held: the close stays above the level for the 2 bars that follow
    other = SymbolAnalyzer("ESZ6", analyzer.spec, analyzer.settings, PARAMS)
    feed(other, [make_bar(i, QUIET) for i in range(5)])
    held = feed(
        other, [make_bar(5, BREAKOUT), make_bar(6, [(0, P + 5, 5, 1)]), make_bar(7, [(0, P + 5, 5, 1)])]
    )
    assert of_kind(held, EventKind.CASSURE_REJETEE) == []
    assert (other.detectors.totals.breakouts, other.detectors.totals.breakouts_held) == (1, 1)


SWEEP: list[Trade] = [
    (0, P, 5, 1),
    (7000, P + 1, 5, -1),
    (14_000, P + 2, 5, 1),
    *[(20_000 + 50 * i, P + 2 + i, 3, 1) for i in range(6)],  # P+2 -> P+7 in 250 ms, through P+3
    (30_000, P + 5, 5, -1),
]


def test_potential_sweep_is_a_clue(analyzer: SymbolAnalyzer) -> None:
    feed(analyzer, [make_bar(i, QUIET) for i in range(5)])
    events = analyzer.on_bar(make_bar(5, [*SWEEP, (40_000, P + 3, 5, -1), (50_000, P + 2, 5, -1)])).events
    (event,) = of_kind(events, EventKind.SWEEP_POTENTIEL)
    check_contract(event)
    f = facts(event)
    assert (event.nature, event.sens, event.zone) == (Nature.INDICE, Sens.ACHAT, (P + 3, P + 3))
    assert (f["ticks_traverses"], f["depassement_ticks"], f["barres_avant_le_retour"]) == (5, 4, 0)
    assert "ne sont pas visibles" in event.text
    assert of_kind(events, EventKind.CASSURE_REJETEE) and of_kind(events, EventKind.TRAVERSEE_AGRESSIVE)


def test_potential_sweep_back_inside_the_next_bar_only(analyzer: SymbolAnalyzer) -> None:
    feed(analyzer, [make_bar(i, QUIET) for i in range(5)])
    assert of_kind(analyzer.on_bar(make_bar(5, SWEEP)).events, EventKind.SWEEP_POTENTIEL) == []  # closes P+5
    (event,) = of_kind(
        analyzer.on_bar(make_bar(6, [(0, P + 4, 5, -1), (9000, P + 3, 5, -1)])).events,
        EventKind.SWEEP_POTENTIEL,
    )
    assert facts(event)["barres_avant_le_retour"] == 1
    late = SymbolAnalyzer("ESZ6", analyzer.spec, analyzer.settings, PARAMS)
    feed(late, [make_bar(i, QUIET) for i in range(5)])
    after = feed(
        late, [make_bar(5, SWEEP), make_bar(6, [(0, P + 5, 5, 1)]), make_bar(7, [(0, P + 2, 5, -1)])]
    )
    assert of_kind(after, EventKind.SWEEP_POTENTIEL) == []  # back two bars later: beyond the 1 bar allowed


def test_accelerations_of_aggressive_buys_and_sells(analyzer: SymbolAnalyzer) -> None:
    feed(analyzer, [make_bar(i, QUIET) for i in range(5)])  # strongest 10 s window: 5 contracts a side
    burst = [(25_000 + 500 * i, P + 1, 5, 1) for i in range(10)]
    (buy,) = of_kind(
        analyzer.on_bar(make_bar(5, sorted([*QUIET, *burst]))).events, EventKind.ACCELERATION_AGRESSIVE
    )
    check_contract(buy)
    f = facts(buy)
    assert buy.sens is Sens.ACHAT
    assert (f["volume_agressif_fenetre"], f["volume_agressif_oppose_fenetre"], f["duree_fenetre_s"]) == (
        55,
        5,
        10,
    )
    assert f["reference_mediane_fenetre_la_plus_forte"] == 5
    dump = [(10_000 + 400 * i, P + 2, 5, -1) for i in range(10)]
    (sell,) = of_kind(
        analyzer.on_bar(make_bar(6, sorted([*QUIET, *dump]))).events, EventKind.ACCELERATION_AGRESSIVE
    )
    assert sell.sens is Sens.VENTE and facts(sell)["volume_agressif_fenetre"] >= 50
    both = sorted([*QUIET, *burst, *[(25_100 + 500 * i, P + 1, 5, -1) for i in range(10)]])
    assert (
        of_kind(analyzer.on_bar(make_bar(7, both)).events, EventKind.ACCELERATION_AGRESSIVE) == []
    )  # no side led


def test_significant_delta_price_divergence(analyzer: SymbolAnalyzer) -> None:
    def ref(minute: int, cvd: int, top: int) -> FlowBar:
        return make_bar(minute, [*QUIET, (50_000, top, 10, 1)], cvd=cvd)  # delta +10 a bar

    feed(
        analyzer,
        [ref(0, 100, P + 3), ref(1, 150, P + 3), ref(2, 200, P + 4), ref(3, 180, P + 3), ref(4, 160, P + 3)],
    )
    higher = [*QUIET, (50_000, P + 6, 10, 1)]
    (event,) = of_kind(analyzer.on_bar(make_bar(5, higher, cvd=185)).events, EventKind.DIVERGENCE_DELTA_PRIX)
    check_contract(event)
    f = facts(event)
    assert (event.sens, event.zone) == (Sens.HAUSSE, (P + 4, P + 4))
    assert (f["delta_cumule_extreme_precedent"], f["ecart_delta_cumule"], f["marge_delta"]) == (
        200,
        -15,
        10.0,
    )
    other = SymbolAnalyzer("ESZ6", analyzer.spec, analyzer.settings, PARAMS)
    feed(
        other,
        [ref(0, 100, P + 3), ref(1, 150, P + 3), ref(2, 200, P + 4), ref(3, 180, P + 3), ref(4, 160, P + 3)],
    )
    assert of_kind(other.on_bar(make_bar(5, higher, cvd=195)).events, EventKind.DIVERGENCE_DELTA_PRIX) == []


# ================================================================== facts read by the contradictions engine
def test_delta_without_price_progress(analyzer: SymbolAnalyzer) -> None:
    feed(analyzer, [make_bar(i, [*QUIET, (50_000, P + 3, 10, 1 if i % 2 else -1)]) for i in range(5)])
    stuck = make_bar(5, [*QUIET, (50_000, P, 30, 1)])  # delta +30, closes at its open
    (event,) = of_kind(analyzer.on_bar(stuck).events, EventKind.DELTA_SANS_PROGRESSION)
    check_contract(event)
    f = facts(event)
    assert (event.nature, event.sens) == (Nature.FAIT_OBSERVE, Sens.ACHAT)
    assert (f["delta_barre"], f["reference_mediane_delta_absolu"]) == (30, 10.0)
    assert f["variation_ouverture_cloture_ticks"] == 0
    assert "aucune hausse" in event.text
    progressed = make_bar(6, [*QUIET, (50_000, P + 5, 30, 1)])  # the price rose with the buyers
    assert of_kind(analyzer.on_bar(progressed).events, EventKind.DELTA_SANS_PROGRESSION) == []
    sellers = make_bar(7, [*QUIET, (50_000, P + 3, 40, -1)])  # sellers dominate, the price rose 3 ticks
    (down,) = of_kind(analyzer.on_bar(sellers).events, EventKind.DELTA_SANS_PROGRESSION)
    assert down.sens is Sens.VENTE and facts(down)["variation_ouverture_cloture_ticks"] == 3
    small = make_bar(8, [*QUIET, (50_000, P, 15, 1)])  # under 2 x the median of |delta|
    assert of_kind(analyzer.on_bar(small).events, EventKind.DELTA_SANS_PROGRESSION) == []


def test_depth_imbalance_without_price_reaction(analyzer: SymbolAnalyzer) -> None:
    """Section 30, rule corrected on 2026-12-10: an unusual depth imbalance of the displayed book (mean
    of the bar's snapshots) while the mid-price did not move towards the heavier side. The OFI is no
    longer read here: its mid-price change is measured on the same quote updates, so an unusual OFI
    almost always came with a move in its direction and the first rule could not fire."""
    two = [sample(0, [10], [10]), sample(500, [10], [10])]
    feed(
        analyzer,
        [
            make_bar(
                i,
                QUIET,
                samples=two,
                imbalance=0.04 if i % 2 else -0.04,
                ofi=10 if i % 2 else -10,
                ofi_terms=40,
                mid_change=2,
            )
            for i in range(5)
        ],
    )
    # unusual OFI and no move, ordinary imbalance: the pressure is reported, not a missing reaction
    step = analyzer.on_bar(
        make_bar(5, QUIET, samples=two, imbalance=0.05, ofi=40, ofi_terms=40, mid_change=0)
    )
    assert len(of_kind(step.events, EventKind.PRESSION_CARNET)) == 1
    assert of_kind(step.events, EventKind.PRESSION_SANS_REACTION) == []
    # unusual imbalance towards the bid (0.15 >= 3 x the median 0.04) and the mid-price did not rise
    (event,) = of_kind(
        analyzer.on_bar(make_bar(6, QUIET, samples=two, imbalance=0.15, mid_change=0)).events,
        EventKind.PRESSION_SANS_REACTION,
    )
    check_contract(event)
    assert (event.nature, event.sens) == (Nature.FAIT_OBSERVE, Sens.BID)
    f = facts(event)
    assert (f["desequilibre_moyen_barre"], f["variation_prix_moyen_ticks"], f["instantanes_lus"]) == (
        0.15,
        0.0,
        2,
    )
    assert (f["reference_mediane_desequilibre_absolu"], f["rapport_a_la_reference"]) == (0.04, 3.75)
    assert (
        "déséquilibre du carnet côté bid sans réaction du prix" in event.text
        and "aucune hausse" in event.text
    )
    moved = analyzer.on_bar(make_bar(7, QUIET, samples=two, imbalance=0.15, mid_change=4))  # it rose
    assert of_kind(moved.events, EventKind.PRESSION_SANS_REACTION) == []
    (ask,) = of_kind(
        analyzer.on_bar(make_bar(8, QUIET, samples=two, imbalance=-0.16, mid_change=1)).events,
        EventKind.PRESSION_SANS_REACTION,
    )
    assert ask.sens is Sens.ASK and facts(ask)["variation_prix_moyen_ticks"] == 0.5
    usual = analyzer.on_bar(make_bar(9, QUIET, samples=two, imbalance=0.05, mid_change=-3))  # median 0.15
    assert of_kind(usual.events, EventKind.PRESSION_SANS_REACTION) == []
    few = analyzer.on_bar(make_bar(10, QUIET, samples=two[:1], imbalance=0.9, mid_change=0))  # 1 snapshot
    assert of_kind(few.events, EventKind.PRESSION_SANS_REACTION) == []


# ================================================================== 4.4 E: volume profile
def test_session_profile_zones_are_point_in_time_and_reset_by_session(analyzer: SymbolAnalyzer) -> None:
    sizes = [8, 40, 45, 2, 1, 2, 38, 42, 2, 1]
    trades = [(1000 * i, P + i, s, 1 if i % 2 else -1) for i, s in enumerate(sizes)]
    steps = [analyzer.on_bar(make_bar(i, trades)) for i in range(5)]
    assert all(s.bar.measures is not None and s.bar.measures.profile is None for s in steps[:4])
    zones = steps[4].bar.measures.profile  # type: ignore[union-attr]
    assert zones is not None and zones is analyzer.detectors.zones
    assert [(z.low_ticks, z.high_ticks) for z in zones.high] == [(P + 1, P + 2), (P + 6, P + 7)]
    assert [(z.low_ticks, z.high_ticks) for z in zones.low] == [(P + 3, P + 5)]
    evening = analyzer.on_bar(make_bar(0, trades, start=EVENING, day="2026-12-04"))
    assert evening.bar.measures is not None and evening.bar.measures.profile is None
    assert analyzer.detectors.profile.bars == 1


# ================================================================== missing data
def test_missing_messages_stop_the_detectors_and_their_follow_ups(analyzer: SymbolAnalyzer) -> None:
    feed(analyzer, [make_bar(i, QUIET) for i in range(5)])
    analyzer.on_bar(make_bar(5, BREAKOUT))  # closes beyond the range high: followed
    step = analyzer.on_bar(make_bar(6, sorted([(0, P + 4, 1, -1), *RUN_UP]), ofi=500, ofi_terms=9, lost=1))
    kinds = {e.kind for e in step.events}
    assert not kinds & {EventKind.TRAVERSEE_AGRESSIVE, EventKind.CASSURE_REJETEE, EventKind.PRESSION_CARNET}
    assert analyzer.detectors.totals.follow_ups_dropped == 1
    ms = step.bar.measures
    assert ms is not None and (ms.ofi, ms.crossings, dict(ms.windows), ms.range) == (None, (), {}, (P, P + 6))


# ================================================================== outputs
def test_outputs_name_every_kind_and_write_the_measures(
    analyzer: SymbolAnalyzer, settings: OrderFlowSettings
) -> None:
    assert set(KIND_FR) == set(EventKind)
    usual = [sample(0, [10, 12, 14], [10, 12, 14]), sample(500, [10, 12, 14], [10, 12, 14])]
    feed(analyzer, [make_bar(i, QUIET, samples=usual) for i in range(5)])
    step = analyzer.on_bar(
        make_bar(5, QUIET, samples=[usual[0], sample(59_000, [10, 12, 80], [10], minute=5)])
    )
    record = analysis_to_records(step, analyzer.spec, settings, {})[0]
    mesures = record["mesures"]
    assert (
        mesures["concentration"]["bid"]["quantite"] == 80 and mesures["concentration"]["ask"]["total"] == 10
    )
    assert mesures["profondeur_pres_du_meilleur"]["bid"]["instantanes"] == 2
    assert mesures["plage_reference"] == ["6000.00", "6000.75"]
    (event,) = of_kind(step.events, EventKind.CONCENTRATION_LIQUIDITE)
    assert "CONCENTRATION DE LIQUIDITÉ" in event_line(event, settings)
    text = "\n".join(analysis_summary_lines(analyzer))
    assert "Mouvements :" in text and "Accélérations agressives" in text and "Profil de la séance" in text


def test_fusion_knows_which_data_each_new_kind_needs() -> None:
    for kind in (
        EventKind.PRESSION_CARNET,
        EventKind.CONCENTRATION_LIQUIDITE,
        EventKind.CHANGEMENT_DESEQUILIBRE,
    ):
        assert fusion.data_need("orderflow", kind.value) == fusion.BOOK
    assert fusion.data_need("orderflow", EventKind.PRESSION_SANS_REACTION.value) == fusion.BOOK
    assert fusion.data_need("orderflow", EventKind.CASSURE_REJETEE.value) == fusion.PRICES
    for kind in (
        EventKind.TRAVERSEE_AGRESSIVE,
        EventKind.SWEEP_POTENTIEL,
        EventKind.DIVERGENCE_DELTA_PRIX,
        EventKind.DELTA_SANS_PROGRESSION,
    ):
        assert fusion.data_need("orderflow", kind.value) == fusion.SIDES
