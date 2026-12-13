"""Phase 2 of the research directive: the 14 order-flow dimensions and their statistics
(docs/formulas/dimensions_orderflow_v1.md). Every formula is checked against values computed by hand."""

from __future__ import annotations

import json
import math
import random
import shutil
from array import array
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import MappingProxyType
from typing import Any

import numpy as np
import pytest

from fluxes import cli
from fluxes.config.loader import FluxesConfig, load_config
from fluxes.core.enums import BookSide, DataMode, QualityStatus
from fluxes.core.time import datetime_to_ns
from fluxes.discovery import flow_dimensions as fd
from fluxes.discovery import flow_render as fr
from fluxes.discovery import flow_stats as fs
from fluxes.ingestion.quantower.recorder import BridgeRecorder
from fluxes.orderflow.bars import BookSample, BookView, FlowBar, FootprintLevel, LevelFlow, TradeTape
from fluxes.orderflow.engine import OrderFlowSettings
from fluxes.storage.compression import zstd_available
from fluxes.storage.raw_archive import RawArchiveWriter
from quantower_synthetic import NS, SyntheticBridge, ticks

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]
BID, ASK = BookSide.BID, BookSide.ASK
OPEN = datetime_to_ns(datetime(2026, 12, 3, 14, 30, tzinfo=UTC))  # Thursday 09:30 New York
MINUTE = 60 * NS


@pytest.fixture(scope="module")
def cfg() -> FluxesConfig:
    return load_config(ROOT, environ={})


@pytest.fixture(scope="module")
def settings(cfg: FluxesConfig) -> fd.DimensionSettings:
    flow = OrderFlowSettings.from_config(cfg.quality, cfg.sessions, "America/New_York")
    return fd.DimensionSettings(flow.bar_ns, flow.calendar, 10, 500_000_000, 20, 20, 2)


def sample(bids: list[tuple[int, int]], asks: list[tuple[int, int]], t: int = 0) -> BookSample:
    return BookSample(t, tuple(bids), tuple(asks))


def bar(i: int = 0, **changes: Any) -> FlowBar:
    """A complete bar of the regular session, ``i`` minutes after the open."""
    start = OPEN + i * MINUTE
    base = FlowBar(
        symbol="ESZ6",
        data_mode=DataMode.SYNTHETIC_TEST,
        start_ns=start,
        end_ns=start + MINUTE,
        trading_day="2026-12-03",
        open_ticks=24000,
        high_ticks=24002,
        low_ticks=23999,
        close_ticks=24001,
        trades=4,
        volume=10,
        buy_volume=6,
        sell_volume=4,
        unknown_volume=0,
        cvd=2,
        cvd_since_ns=OPEN,
        max_trades_per_second=2,
        footprint=(),
        book_end=BookView(True, None, ((24000, 5),), ((24001, 7),)),
        snapshots=0,
        snapshots_compared=0,
        snapshots_agreed=0,
        first_difference=None,
        mean_imbalance=None,
        mean_spread_ticks=None,
        liquidity_added=MappingProxyType({BID: 0, ASK: 0}),
        liquidity_removed=MappingProxyType({BID: 0, ASK: 0}),
        lost_messages=0,
        late_trades=0,
        excluded_trades=MappingProxyType({}),
        trades_without_source_time=0,
        max_silence_ns=0,
        max_excess_delay_ns=None,
        min_clock_gap_ns=None,
        status=QualityStatus.OK,
        reasons=(),
        partial=None,
    )
    return replace(base, **changes)


# ============================================================================================ formulas
def test_mlofi_follows_the_order_flow_imbalance_sign_rules_at_each_level() -> None:
    previous = sample([(100, 5), (99, 7)], [(101, 4), (102, 6)])
    up = sample([(101, 3), (100, 5)], [(102, 2), (103, 1)])  # the whole book one tick higher
    # level 1: bid up -> +3 ; ask up -> +4 (the old ask size left) ; level 2: +5 and +6
    assert fd.mlofi_terms(previous, up, 10) == [7, 11]
    same = sample([(101, 6), (100, 5)], [(102, 2), (103, 4)])  # same prices, other sizes
    # level 1: 6 - 3 = 3 on the bid, -2 + 2 = 0 on the ask ; level 2: 0 on the bid, -4 + 1 = -3 on the ask
    assert fd.mlofi_terms(up, same, 10) == [3, -3]
    result = fd.mlofi(previous, [up, same], 10)
    assert result is not None
    assert (result.levels, result.per_level, result.pairs) == (2, (10, 8), 2)
    assert result.mean_depth == pytest.approx(((3 + 2 + 5 + 1) / 2 + (6 + 2 + 5 + 4) / 2) / 2)
    thin = sample([(101, 6)], [(102, 2), (103, 4)])  # one bid level only: level 2 is never filled in
    shallow = fd.mlofi(None, [same, thin], 10)
    assert shallow is not None and shallow.levels == 1 and shallow.per_level == (0,)
    assert fd.mlofi(None, [up], 10) is None  # one snapshot: no pair


def test_depth_imbalance_and_concentration_are_means_over_the_snapshots() -> None:
    s1 = sample([(100, 10), (99, 30)], [(101, 20), (102, 20)])
    s2 = sample([(100, 20)], [(101, 20), (102, 20)])
    m = fd.snapshot_measures([s1, s2], 10)
    assert m["profondeur_n1_bid"] == 15 and m["profondeur_n1_ask"] == 20
    assert m["profondeur_10_bid"] == 30 and m["profondeur_10_ask"] == 40 and m["profondeur_10_totale"] == 70
    assert m["niveaux_recus_min"] == 1
    assert m["desequilibre_n1"] == pytest.approx((-10 / 30 + 0) / 2)
    assert m["desequilibre_10"] == 0  # 40 / 40 on two levels, then 20 / 20 on the one level of both sides
    assert m["concentration_bid"] == pytest.approx((0.0625 + 0.5625 + 1.0) / 2)
    assert m["concentration_ask"] == pytest.approx(0.5)
    assert m["concentration_ecart"] == pytest.approx(0.3125)
    assert fd.snapshot_measures([sample([], [(101, 1)])], 10) == {}
    assert fd.hhi([(100, 0)], 10) is None


def test_book_flow_cancellations_and_absorption_by_hand() -> None:
    b = bar(
        buy_volume=5,
        sell_volume=8,
        volume=13,
        footprint=(FootprintLevel(24001, 0, 5, 0), FootprintLevel(24000, 8, 0, 0)),
        level_flow=MappingProxyType(
            {
                (BID, 24000): LevelFlow(6, 10, 9),
                (BID, 23999): LevelFlow(2, 3, 4),
                (ASK, 24001): LevelFlow(1, 2, 3),
                (ASK, 24002): LevelFlow(4, 0, 4),
            }
        ),
    )
    m = fd.book_flow_measures(b)
    assert (m["ajouts_bid"], m["retraits_bid"], m["ajouts_ask"], m["retraits_ask"]) == (8, 13, 5, 2)
    assert m["annulations_est_bid"] == 2 + 3  # 10 removed - 8 sold at 24000 ; 3 removed, none sold, at 23999
    assert m["annulations_est_ask"] == 0  # 2 removed but 5 bought at 24001
    assert m["execute_sans_retrait_bid"] == 0 and m["execute_sans_retrait_ask"] == 3
    assert m["au_dela_affiche_bid"] == 0 and m["au_dela_affiche_ask"] == 2  # 5 bought, at most 3 shown
    assert m["flux_net_carnet"] == pytest.approx(((8 - 13) - (5 - 2)) / 28)
    assert m["annulations_desequilibre"] == -1
    # the bid held at 24000 (best bid at the end): min(8 sold, 6 added) ; the ask held at 24001: min(5, 1)
    assert (m["absorption_bid"], m["absorption_ask"]) == (6, 1)
    assert m["absorption_nette"] == pytest.approx(5 / 13)
    broken = fd.book_flow_measures(replace(b, book_end=BookView(False, "carnet non synchronisé")))
    assert "absorption_bid" not in broken and broken["ajouts_bid"] == 8


def test_aggressive_sequences_stop_at_another_side_a_missing_side_or_a_gap() -> None:
    ms = 1_000_000
    tape = TradeTape(
        array("q", [0, 100 * ms, 200 * ms, 1000 * ms, 1100 * ms, 1200 * ms, 3000 * ms, 3600 * ms]),
        array("q", [1, 1, 2, 2, 2, 1, 1, 1]),
        array("q", [1, 2, 3, 4, 1, 1, 5, 2]),
        array("b", [1, 1, 1, -1, -1, 0, 1, 1]),
    )
    # buyers 1+2+3 on two prices ; sellers 4+1 ; a trade without side ; buyer 5, then 600 ms later buyer 2
    assert fd.runs(tape, 500 * ms) == fd.Runs(6, 5, 1, 0)
    assert fd.path_ticks(tape) == 2  # 1 -> 2, then 2 -> 1


# ============================================================================================= tracker
def test_rows_cover_the_regular_session_only_and_the_cvd_stops_at_a_hole(
    settings: fd.DimensionSettings,
) -> None:
    tracker = fd.DimensionTracker(settings)
    assert tracker.add(bar(-1)) is None and tracker.skipped["hors séance régulière"] == 1
    rows = [
        tracker.add(bar(0, buy_volume=6, sell_volume=4)),
        tracker.add(bar(1, buy_volume=3, sell_volume=4)),
        tracker.add(bar(2, buy_volume=5, sell_volume=2)),
        tracker.add(bar(4, buy_volume=5, sell_volume=2)),  # the bar of minute 3 is missing
    ]
    assert all(r is not None for r in rows)
    cvd = [r.values["cvd_seance"] for r in rows if r is not None]
    assert cvd[:3] == [2, 1, 4] and math.isnan(cvd[3])
    last = rows[3]
    assert last is not None and last.index == 4 and last.minute == 4
    assert last.missing["cvd_seance"] == "barres précédentes de la séance absentes ou incomplètes"
    assert math.isnan(last.values["variation_delta_ratio"])
    second = rows[1]
    assert second is not None
    assert second.values["variation_delta_ratio"] == pytest.approx(-1 / 7 - 2 / 10)
    unknown = tracker.add(bar(5, unknown_volume=2, volume=12))
    assert unknown is not None and math.isnan(unknown.values["delta"])
    assert unknown.missing["delta"] == "côté agresseur non fourni pour une partie du volume"
    assert unknown.values["volume_sans_cote_part"] == pytest.approx(2 / 12)  # prices are complete
    lost = tracker.add(bar(6, lost_messages=3))
    assert lost is not None and not lost.prices_ok and math.isnan(lost.values["trajet_ticks"])
    assert lost.missing["trajet_ticks"].startswith("transactions de la barre incomplètes")


def test_snapshot_and_book_flow_needs_are_reported_when_missing(settings: fd.DimensionSettings) -> None:
    tracker = fd.DimensionTracker(settings)
    one = (sample([(24000, 3)], [(24001, 5)], OPEN),)
    row = tracker.add(bar(0, book_samples=one))
    assert row is not None and math.isnan(row.values["profondeur_10_totale"])
    assert row.missing["profondeur_10_totale"] == "moins de 2 instantanés du carnet dans la barre"
    two = (
        sample([(24000, 5)], [(24001, 5)], OPEN + MINUTE),
        sample([(24000, 9)], [(24001, 5)], OPEN + MINUTE),
    )
    gaps = bar(1, book_samples=two, book_gaps=1)
    row = tracker.add(gaps)
    assert row is not None and row.values["mlofi_1"] == 2 + 4  # from the previous bar's last snapshot: +2, +4
    assert row.missing["ajouts_bid"].startswith("flux du carnet incomplet")
    row = tracker.add(bar(2, ofi=None, ofi_terms=0))
    assert row is not None and row.missing["ofi_norm"] == "aucune mise à jour de cotation exploitable"
    row = tracker.add(bar(3, ofi=30, ofi_terms=12, mean_best_depth=15.0))
    assert row is not None and row.values["ofi"] == 30 and row.values["ofi_norm"] == 2


def test_exhaustion_is_defined_only_on_a_new_extreme_of_the_reference_bars(
    settings: fd.DimensionSettings,
) -> None:
    tracker = fd.DimensionTracker(settings)
    for i in range(20):
        tracker.add(bar(i))
    first = tracker.add(bar(20, high_ticks=24005, buy_volume=3, volume=7))
    assert first is not None and first.values["epuisement_haut"] == pytest.approx(3 / 6)
    assert first.missing["epuisement_bas"] == "pas de nouveau plus bas des barres de référence (non défini)"
    second = tracker.add(bar(21, high_ticks=24003))
    assert second is not None and math.isnan(second.values["epuisement_haut"])
    assert second.missing["epuisement_haut"].startswith("pas de nouveau plus haut")
    early = fd.DimensionTracker(settings).add(bar(0, high_ticks=24009))
    assert early is not None
    assert early.missing["epuisement_haut"] == "barres précédentes de la séance absentes ou incomplètes"


def test_divergences_need_opposite_signs(settings: fd.DimensionSettings) -> None:
    tracker = fd.DimensionTracker(settings)
    down = tracker.add(bar(0, close_ticks=23999))  # buyers dominate, the price fell: divergence +1
    assert down is not None and down.values["divergence_delta_prix"] == 1
    up = tracker.add(bar(1))  # buyers dominate, the price rose
    assert up is not None and up.values["divergence_delta_prix"] == 0


def test_every_variable_has_a_known_need_nature_and_test() -> None:
    assert set(fd.DIMENSIONS) == set(range(1, 15))
    for v in fd.VARIABLES:
        assert v.needs in fd.NEEDS_TEXT and v.nature in (fd.BRUTE, fd.CALCULEE, fd.APPROXIMATION)
        assert v.test in (fd.SIGNED, fd.AMPLITUDE, fd.DESCRIPTIVE) and v.formula and v.sources
    covered = {v.dimension for v in fd.VARIABLES} | {13}  # 13: event studies on dimensions 1, 3 and 8
    assert covered == set(range(1, 15))
    assert all(name in fd.BY_NAME for name in (*fs.REACTION_SOURCES, *fs.DIVERGENCES))


# =========================================================================================== statistics
def test_ranks_and_shifted_sums_match_a_direct_count() -> None:
    ranks = fs.average_ranks(np.array([3.0, 1.0, np.nan, 3.0]))
    assert ranks[0] == 2.5 and ranks[1] == 1 and math.isnan(ranks[2]) and ranks[3] == 2.5
    rng = np.random.default_rng(3)
    x, y = rng.normal(size=12), rng.normal(size=12)
    x[[2, 5]] = np.nan
    y[7] = np.nan
    table = fs.shifted_sums(x, y, np.array([0, 3], dtype=np.int64))
    for row, k in zip(table, (0, 3), strict=True):
        pairs = [
            (x[(t - k) % 12], y[t]) for t in range(12) if np.isfinite(x[(t - k) % 12]) and np.isfinite(y[t])
        ]
        a = np.array([p[0] for p in pairs])
        b = np.array([p[1] for p in pairs])
        assert row == pytest.approx(
            [len(pairs), a.sum(), b.sum(), (a * a).sum(), (b * b).sum(), (a * b).sum()]
        )


def test_benjamini_hochberg_known_values() -> None:
    q = fs.benjamini_hochberg([0.01, 0.04, 0.03, 0.2, math.nan])
    assert q[:4] == pytest.approx([0.04, 0.04 * 4 / 3, 0.04 * 4 / 3, 0.2]) and math.isnan(q[4])


def test_the_verdict_separates_a_direction_from_an_amplitude() -> None:
    def link(target: str, q: float) -> fs.LinkTest:
        return fs.LinkTest(1, "ESZ6", "x", 10, target, 1, 100, 2, 100.0, 0.3, 0.1, 0.5, 0.001, q_value=q)

    def event(q: float) -> fs.EventTest:
        return fs.EventTest(
            2, "ESZ6", "REACTION", "ofi_norm", 1, 9, 9, 2, 1.0, 1.0, 0.6, 1.0, 0.2, 1.8, 0.01, q
        )

    assert fr.verdict([], [], 0).startswith("INÉVALUABLE")
    assert fr.verdict([link(fd.AMPLITUDE, math.nan)], [], 5).startswith("NON TESTÉE")
    assert fr.verdict([link(fd.AMPLITUDE, 0.2), link(fd.SIGNED, 0.3)], [event(0.4)], 5) == (
        "AUCUN LIEN après correction"
    )
    amplitude = fr.verdict([link(fd.AMPLITUDE, 0.01), link(fd.SIGNED, 0.3)], [], 5)
    assert amplitude.startswith("LIEN D'AMPLITUDE À CONFIRMER") and "pas sa direction" in amplitude
    assert fr.verdict([link(fd.AMPLITUDE, 0.01), link(fd.SIGNED, 0.04)], [], 5).startswith("LIEN DE SENS")
    assert fr.verdict([link(fd.AMPLITUDE, 0.3)], [event(0.02)], 5).startswith("LIEN DE SENS")


def test_reaction_events_read_only_earlier_bars_of_the_session() -> None:
    values = np.array([[1.0, -1.0, 1.0, 1.0, 5.0, np.nan, -0.5, 9.0]])
    signs = fs.reaction_signs(values, 3.0, 3)
    assert np.isnan(signs[0, :3]).all()  # the first three measured bars have no reference
    assert signs[0, 3] == 0 and signs[0, 4] == 1 and np.isnan(signs[0, 5]) and signs[0, 6] == 0
    changed = values.copy()
    changed[0, 7] = -100.0  # a later bar never changes an earlier event
    assert np.array_equal(fs.reaction_signs(changed, 3.0, 3)[0, :7], signs[0, :7], equal_nan=True)
    assert fs._independent(np.array([[1.0, 1.0, 0.0, -1.0, 1.0]]), np.zeros((1, 5)), 2) == 2


def _random_rows(seed: int, link: bool) -> list[fd.DimensionRow]:
    rng = np.random.default_rng(seed)
    rows = []
    for d in range(6):
        day = date(2026, 12, 1) + timedelta(days=d)
        close = 28000 + np.cumsum(rng.normal(0, 4, 400).round())
        for i in range(390):
            values = {v.name: float(rng.normal()) for v in fd.VARIABLES}
            if link:
                values["ofi_norm"] = float(close[i + 5] - close[i] + rng.normal(0, 25))
            for name in fs.DIVERGENCES:
                values[name] = float(rng.choice([-1, 0, 0, 0, 1]))
            rows.append(fd.DimensionRow("ESZ6", day, 0, i, i, int(close[i]), int(close[i - 1]), True, values))
    return rows


def test_the_placebo_keeps_its_level_without_a_link_and_finds_an_injected_one() -> None:
    settings = fs.StatsSettings(60, 390, (1, 5, 15, 60), 400, 7, 3.0, 20)
    result = fs.run_statistics(_random_rows(1, link=True), settings)
    assert result.tests == len(result.links) + len(result.events) == 96
    null = [t.p_value for t in result.links if t.variable != "ofi_norm"]
    assert 0.35 < float(np.mean(null)) < 0.65 and sum(p < 0.05 for p in null) <= 0.15 * len(null)
    found = next(t for t in result.links if t.variable == "ofi_norm" and t.horizon == 5)
    assert found.rho > 0.2 and found.p_value == pytest.approx(1 / 401) and found.q_value <= 0.05
    assert found.low <= found.rho <= found.high and found.independent == pytest.approx(found.pairs / 5)
    assert found.sessions_needed is not None and found.min_detectable < found.rho
    again = fs.run_statistics(_random_rows(1, link=True), settings)
    assert [t.p_value for t in again.links] == [t.p_value for t in result.links]  # same seed, same report
    other = fs.run_statistics(_random_rows(1, link=True), replace(settings, seed=8))
    assert [t.p_value for t in other.links] != [t.p_value for t in result.links]


def test_a_single_session_carrying_a_test_gives_no_interval_and_the_same_p_values() -> None:
    settings = fs.StatsSettings(60, 390, (1, 5, 15, 60), 400, 7, 3.0, 20)
    rows = _random_rows(1, link=True)
    first = rows[0].day
    one = fs.run_statistics([r for r in rows if r.day == first], settings)
    found = next(t for t in one.links if t.variable == "ofi_norm" and t.horizon == 5)
    assert found.sessions == 1 and math.isfinite(found.rho) and math.isfinite(found.p_value)
    assert all(math.isnan(t.low) and math.isnan(t.high) for t in one.links)  # never [rho ; rho]
    assert all(math.isnan(e.low) and math.isnan(e.high) for e in one.events)
    assert one.events and all(math.isnan(c.low) and math.isnan(c.high) for c in one.contemporaneous)
    # Two sessions read, the variable measured on one only: still no interval for it, one for the others.
    two = [
        r if r.day == first else replace(r, values={**r.values, "ofi_norm": math.nan})
        for r in rows
        if r.day <= first + timedelta(days=1)
    ]
    both = fs.run_statistics(two, settings)
    alone = next(t for t in both.links if t.variable == "ofi_norm" and t.horizon == 5)
    assert alone.sessions == 1 and math.isnan(alone.low) and math.isnan(alone.high)
    kept = next(t for t in both.links if t.variable == "delta_ratio" and t.horizon == 5)
    assert kept.sessions == 2 and kept.low <= kept.rho <= kept.high
    # Only the interval changes: the bootstrap draws are still made, so the placebo draws that follow
    # (and every p-value) are those of before. Two sessions, the second without the variable.
    g = np.random.default_rng(3)
    x = g.normal(size=(2, 30))
    y = 0.3 * x + g.normal(size=(2, 30))
    x[1] = np.nan
    check = fs._resample(x, y, 1, 200, np.random.default_rng([7, 1]), event=False)
    rng = np.random.default_rng([7, 1])
    rng.integers(0, 2, size=(200, 2))  # the bootstrap draws come first, then the placebo
    shifts = np.arange(2, 29, dtype=np.int64)
    null_sums = np.zeros((200, 6))
    for s in (0, 1):
        null_sums += fs.shifted_sums(x[s], y[s], shifts)[rng.integers(0, shifts.size, size=200)]
    null = fs._corr(null_sums)
    expected = (1 + int((np.abs(null) >= abs(check.observed) - 1e-12).sum())) / 201
    assert math.isnan(check.low) and math.isnan(check.high) and check.p_value == pytest.approx(expected)
    assert 0.05 < check.p_value < 1


# ================================================================================================= CLI
def _mbp(b: SyntheticBridge, t: int, bid_size: int) -> bytes:
    data = b._base("mbp", t)
    data.update(
        req=10,
        bids=[[6000.0 - 0.25 * i, bid_size if i == 0 else 10 + i, 1, ticks(t), "U"] for i in range(10)],
        asks=[[6000.25 + 0.25 * i, 10 + i, 1, ticks(t), "U"] for i in range(10)],
    )
    return b._line(data)


def _session(open_ns: int, minutes: int, rnd: random.Random, sid: str) -> list[tuple[int, bytes]]:
    b = SyntheticBridge(sid=sid)
    lines = [(open_ns, b.hello(open_ns)), (open_ns, b.quote(open_ns)), (open_ns, _mbp(b, open_ns, 10))]
    for step in range(1, minutes * 30):
        t = open_ns + step * 2 * NS
        size = 8 + rnd.randrange(6)
        lines.append((t, b.l2(t, "Bid", 6000.0, size, "B6000")))
        lines.append((t, _mbp(b, t + NS // 2, size)))
        buy = rnd.random() < 0.5
        lines.append(
            (
                t + NS,
                b.trade(
                    t + NS, 6000.25 if buy else 6000.0, 1 + rnd.randrange(3), aggr="Buy" if buy else "Sell"
                ),
            )
        )
    return lines


@pytest.fixture
def project_copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def _record(data_dir: Path) -> None:
    rnd = random.Random(7)
    codec = "zstd" if zstd_available() else "gzip"
    for i, day in enumerate((3, 4)):
        open_ns = datetime_to_ns(datetime(2026, 12, day, 14, 30, tzinfo=UTC))
        run = f"t{i}"
        writer = RawArchiveWriter(data_dir, data_mode=DataMode.SYNTHETIC_TEST, run_id=run, compression=codec)
        recorder = BridgeRecorder(
            writer,
            data_mode=DataMode.SYNTHETIC_TEST,
            run_id=run,
            batch_max_seconds=1.0,
            batch_max_bytes=1 << 20,
        )
        for t, raw in _session(open_ns, 30, rnd, str(i) * 32):
            recorder.add(1, raw, t + 200_000)
        recorder.close()


def test_cli_research_writes_report_2_its_tables_and_the_provenance(
    project_copy: Path, cfg: FluxesConfig, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["recherche", "orderflow", "--donnees-de-test"]) == 1
    assert "Aucune archive scellée de la passerelle Quantower" in capsys.readouterr().out
    _record(project_copy / "data")
    assert cli.main(["recherche", "orderflow", "--donnees-de-test", "--barre", "7"]) == 1
    assert "--barre : un nombre entier de secondes qui divise 5 minutes" in capsys.readouterr().out
    assert cli.main(["recherche", "orderflow", "--donnees-de-test", "--tirages", "200"]) == 0
    out = capsys.readouterr().out
    assert "60 barre(s) de la séance régulière" in out and "ESZ6 : 2 séance(s), 60 barres" in out
    assert "Tests : " in out and "q ≤ 0,05 après Benjamini-Hochberg" in out
    folder = next((project_copy / "reports" / "recherche").iterdir())
    names = {p.name for p in folder.iterdir()}
    assert names == {
        "2_dimensions_orderflow.md",
        "2_dimensions_par_barre.csv",
        "2_variables.csv",
        "2_liens_futurs.csv",
        "2_evenements.csv",
        "2_controle_mesure.csv",
        "provenance.json",
    }
    report = (folder / "2_dimensions_orderflow.md").read_text(encoding="utf-8")
    for number, title in fd.DIMENSIONS.items():
        assert f"### {number}. {title}" in report
    assert "## Tests multiples et placebo" in report and "SANS coûts" in report
    assert f"Empreinte des moteurs de votre configuration : {cli._engine_fingerprint(cfg, 60)}" in report
    assert "| 3. Order Flow Imbalance (OFI) | `ofi_norm` | CALCULEE | 0 / 60 | INÉVALUABLE" in report
    bars = (folder / "2_dimensions_par_barre.csv").read_text(encoding="utf-8-sig").splitlines()
    assert len(bars) == 61 and bars[0].startswith("symbole;jour;barre_debut;numero;minute;prix_complets")
    provenance = json.loads((folder / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["jours"] == ["2026-12-03", "2026-12-04"] and provenance["tirages"] == 200
    assert provenance["formule"] == fd.FORMULA_ID and provenance["graine"] == 20261213
    shutil.rmtree(folder)
    assert (
        cli.main(["recherche", "orderflow", "--donnees-de-test", "--tirages", "200", "--jours", "2026-12-04"])
        == 0
    )
    assert "ESZ6 : 1 séance(s), 30 barres" in capsys.readouterr().out


# ============================================================================== controls (phase 3)
def test_the_hour_residual_removes_the_mean_of_the_other_sessions_at_the_same_minutes() -> None:
    v = np.array([[1.0, 2.0, 3.0], [3.0, np.nan, 5.0], [5.0, 6.0, 7.0]])
    r = fs.hour_residual(v, 0)
    assert r[0, 0] == 1 - (3 + 5) / 2 and r[1, 0] == 3 - (1 + 5) / 2 and r[2, 2] == 7 - (3 + 5) / 2
    assert r[0, 1] == 2 - 6 and math.isnan(r[1, 1])  # a missing bar stays missing, the others skip it
    wide = fs.hour_residual(v, 1)  # +/- 1 bar, clipped to the session: bars 0 and 1 of the others
    assert wide[0, 0] == pytest.approx(1 - (3 + 5 + 6) / 3)
    shape = np.tile(np.array([5.0, 1.0, 1.0, 5.0]), (4, 1))
    assert np.allclose(fs.hour_residual(shape, 0), 0)  # a shape common to every session is gone
    assert np.isnan(fs.hour_residual(v[:1], 0)).all()  # one session: no other session to learn from


def test_residualize_removes_the_least_squares_line_on_the_control() -> None:
    c = np.array([[0.0, 1.0, 2.0, 3.0], [4.0, np.nan, 6.0, 7.0]])
    noise = np.array([[0.5, -0.5, 0.25, -0.25], [0.1, 9.0, -0.1, 0.0]])
    r = fs.residualize(3 * c + 2 + noise, c)
    ok = np.isfinite(c)
    assert math.isnan(r[1, 1]) and abs(float(np.sum(r[ok] * (c[ok] - c[ok].mean())))) < 1e-9
    assert np.allclose(fs.residualize(3 * c + 2, c)[ok], 0)


def _rows_from(close: np.ndarray, values: dict[str, np.ndarray]) -> list[fd.DimensionRow]:
    """Rows of 'ESZ6' from a (sessions, bars + 1) grid of closes (column 0: the close before the open)."""
    rows = []
    for s in range(close.shape[0]):
        day = date(2026, 11, 2) + timedelta(days=s)
        for i in range(close.shape[1] - 1):
            v = {name: 0.0 for name in (x.name for x in fd.VARIABLES)}
            v.update({name: float(grid[s, i]) for name, grid in values.items()})
            rows.append(
                fd.DimensionRow("ESZ6", day, 0, i, i, int(close[s, i + 1]), int(close[s, i]), True, v)
            )
    return rows


def test_a_time_of_day_shape_alone_disappears_with_the_hour_control_and_a_real_link_stays() -> None:
    rng = np.random.default_rng(11)
    sessions, bars = 6, 390
    i = np.arange(bars)
    sigma = 1 + 3 * np.exp(-i / 20) + 2 * np.exp(-(bars - 1 - i) / 20)  # larger moves at open and close
    moves = np.round(4 * sigma * rng.normal(size=(sessions, bars)))
    close = np.concatenate([np.full((sessions, 1), 28000.0), 28000 + np.cumsum(moves, axis=1)], axis=1)
    nxt = np.abs(np.concatenate([moves[:, 1:], np.zeros((sessions, 1))], axis=1))
    values = {
        "transactions_par_s": sigma * (1 + 0.3 * rng.normal(size=(sessions, bars))),  # the shape only
        "mises_a_jour_carnet_par_s": nxt + rng.normal(size=(sessions, bars)),  # knows the next move size
        "trajet_ticks": np.abs(moves) + rng.random((sessions, bars)),
    }
    settings = fs.StatsSettings(60, bars, (1, 5), 400, 7, 3.0, 20)
    result = fs.run_statistics(_rows_from(close, values), settings)
    shape = next(t for t in result.links if t.variable == "transactions_par_s" and t.horizon == 1)
    assert shape.q_value <= 0.05 and shape.rho > 0.1
    assert shape.hour is not None and shape.hour.q_value > 0.05 and abs(shape.hour.rho) < 0.06
    assert fr.reading(shape).startswith("disparaît une fois l'heure retirée")
    real = next(t for t in result.links if t.variable == "mises_a_jour_carnet_par_s" and t.horizon == 1)
    assert real.hour is not None and real.hour.q_value <= 0.05 and real.hour.rho > 0.3
    assert real.partial is not None and real.partial.q_value <= 0.05
    assert fr.reading(real) == "tient aux deux contrôles"
    path = next(t for t in result.links if t.variable == "trajet_ticks" and t.horizon == 1)
    assert path.partial is None and path.hour is not None  # the path of the bar is the control itself
    row = next(line for line in fr.links_csv(result, settings).splitlines() if ";trajet_ticks;" in line)
    assert ";sans objet (la variable est ce contrôle);;;;;;" in row
    assert fr.control_verdict([shape, real]) == "heure : 1/2 ; heure + barre : 1/2"
    assert fr.control_verdict([path]) == "heure : 0/1"  # no denominator for a control without meaning


def test_a_signed_link_that_is_only_its_own_bar_move_disappears_with_the_bar_control() -> None:
    rng = np.random.default_rng(5)
    sessions, bars = 6, 390
    x = np.zeros((sessions, bars))
    shocks = rng.normal(size=(sessions, bars))
    for k in range(bars):  # bar moves follow their predecessor (autocorrelation 0.4)
        x[:, k] = (0.4 * x[:, k - 1] if k else 0) + shocks[:, k]
    moves = np.round(8 * x)
    close = np.concatenate([np.full((sessions, 1), 28000.0), 28000 + np.cumsum(moves, axis=1)], axis=1)
    values = {"delta_ratio": x + 0.5 * rng.normal(size=(sessions, bars))}  # mostly the bar's own move
    settings = fs.StatsSettings(60, bars, (1,), 400, 7, 3.0, 20)
    result = fs.run_statistics(_rows_from(close, values), settings)
    t = next(t for t in result.links if t.variable == "delta_ratio")
    assert t.q_value <= 0.05 and t.rho > 0.2 and t.hour is not None and t.hour.q_value <= 0.05
    assert t.partial is not None and t.partial.q_value > 0.05 and abs(t.partial.rho) < 0.06
    assert fr.reading(t) == "tient à l'heure ; rien de plus que l'activité de prix de sa barre"
    report = "\n".join(fr._controls(result, settings))
    assert (
        "Tiennent une fois l'heure retirée : 1 ; une fois l'heure et la barre retirées : 0 (sur 1 où ce "
        "contrôle a un sens) ; aux deux : 0." in report
    )


def test_the_reading_of_a_link_follows_its_two_controls() -> None:
    def link(q: float, hour_q: float, partial_q: float | None, rho: float = 0.3, partial_rho: float = 0.2):
        hour = fs.Controlled(rho, rho, rho, hour_q, 100, hour_q)
        partial = None if partial_q is None else fs.Controlled(partial_rho, 0, 0, partial_q, 100, partial_q)
        return fs.LinkTest(
            1, "ESZ6", "x", 1, fd.AMPLITUDE, 1, 100, 6, 100, rho, 0, 0, q, q, hour=hour, partial=partial
        )

    assert fr.reading(link(0.01, 0.01, 0.01)) == "tient aux deux contrôles"
    assert fr.reading(link(0.01, 0.01, 0.5)).startswith("tient à l'heure ; rien de plus")
    assert fr.reading(link(0.01, 0.01, None)).startswith("tient à l'heure (contrôle de la barre sans objet")
    assert fr.reading(link(0.01, 0.5, 0.5)).startswith("disparaît une fois l'heure retirée")
    # The time of day alone is not conclusive (a slow variable makes the placebo wide), but once the bar's own
    # activity is removed too, the link is clear: not "disappears".
    assert fr.reading(link(0.01, 0.2, 0.01)) == (
        "l'heure seule ne tranche pas ; tient une fois l'heure et la barre retirées : à confirmer"
    )
    assert fr.reading(link(0.01, 0.2, 0.01, partial_rho=-0.2)).endswith(
        " ; sens inversé par rapport au lien sans contrôle"
    )
    assert fr.reading(link(0.3, 0.01, 0.5)) == "n'apparaît qu'une fois l'heure retirée : à confirmer"
    assert fr.reading(link(0.3, 0.5, 0.01)) == "n'apparaît qu'avec le contrôle de la barre : à confirmer"
    assert fr.reading(link(0.3, 0.5, 0.5)) == "non retenu"
    kept = [link(0.01, 0.01, 0.01), link(0.01, 0.2, 0.01), link(0.01, 0.01, None)]
    assert fr._control_counts(kept) == (
        "Tiennent une fois l'heure retirée : 2 ; une fois l'heure et la barre retirées : 2 (sur 2 où ce "
        "contrôle a un sens) ; aux deux : 1."
    )


def test_the_per_bar_file_reads_back_the_same_rows() -> None:
    rows = _random_rows(2, link=False)[:50]
    rows[3].values["ofi_norm"] = math.nan
    rows[4] = replace(rows[4], close_ticks=None, prices_ok=False)
    text = fr.rows_csv(rows, "America/New_York")
    back = fr.read_rows_csv("﻿" + text, "America/New_York")

    def key(r: fd.DimensionRow) -> tuple[object, ...]:
        return (r.symbol, r.day, r.index, r.minute, r.close_ticks, r.open_ticks, r.prices_ok)

    assert [key(r) for r in back] == [key(r) for r in rows]
    for a, b in zip(rows, back, strict=True):
        for name, value in a.values.items():
            assert (math.isnan(value) and math.isnan(b.values[name])) or b.values[name] == pytest.approx(
                value, rel=1e-11
            )
    assert fr.rows_csv(back, "America/New_York") == text
    with pytest.raises(ValueError, match="colonne"):
        fr.read_rows_csv("symbole;jour\n", "America/New_York")
    with pytest.raises(ValueError, match="ligne 2"):
        fr.read_rows_csv(text.replace(";OUI;", ";PEUT-ETRE;", 1), "America/New_York")


def test_cli_research_takes_back_the_bars_of_an_earlier_run_without_replay(
    project_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(project_copy / "data")
    assert cli.main(["recherche", "orderflow", "--donnees-de-test", "--tirages", "200"]) == 0
    capsys.readouterr()
    reports = project_copy / "reports" / "recherche"
    first = next(reports.iterdir())
    shutil.rmtree(project_copy / "data")  # the archive is not read again
    assert cli.main(["recherche", "orderflow", "--tirages", "200", "--barres", str(first)]) == 0
    out = capsys.readouterr().out
    assert "aucun rejeu" in out and "ESZ6 : 2 séance(s), 60 barres" in out
    second = next(p for p in reports.iterdir() if p != first)

    def raw(folder: Path) -> list[list[str]]:
        lines = (folder / "2_liens_futurs.csv").read_text(encoding="utf-8-sig").splitlines()
        return [line.split(";")[:16] for line in lines]

    assert raw(second) == raw(first)  # same bars, same seed: the same tests to the last digit
    assert "q_heure" in (second / "2_liens_futurs.csv").read_text(encoding="utf-8-sig")
    provenance = json.loads((second / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["source_barres"]["dossier"] == str(first) and provenance["barres"] == 60
    assert provenance["sha256_par_barre"] == provenance["source_barres"]["sha256_par_barre"]
    assert provenance["barre_s"] == 60 and "--barres" in provenance["commande"]
    report = (second / "2_dimensions_orderflow.md").read_text(encoding="utf-8")
    assert "barres reprises de" in report and "(identique)" in report
    assert "## Contrôle de l'heure de la journée et de la barre (phase 3)" in report
    assert cli.main(["recherche", "orderflow", "--barres", str(second), "--barre", "30"]) == 1
    assert "les barres reprises durent 60 s" in capsys.readouterr().out
    assert cli.main(["recherche", "orderflow", "--barres", str(first), "--jours", "2026-11-30"]) == 1
    assert "Aucune barre de ces jours ou symboles" in capsys.readouterr().out
    bars = first / "2_dimensions_par_barre.csv"
    bars.write_text(bars.read_text(encoding="utf-8-sig").replace(";OUI;", ";NON;", 1), encoding="utf-8-sig")
    assert cli.main(["recherche", "orderflow", "--barres", str(first)]) == 1
    assert "a changé depuis sa mesure" in capsys.readouterr().out
    assert cli.main(["recherche", "orderflow", "--barres", str(project_copy / "nulle_part")]) == 1
    assert "Dossier sans barres mesurées" in capsys.readouterr().out
    data = json.loads((second / "provenance.json").read_text(encoding="utf-8"))
    (second / "provenance.json").write_text(json.dumps({**data, "formule": "autre_v0"}), encoding="utf-8")
    assert cli.main(["recherche", "orderflow", "--barres", str(second)]) == 1
    assert "une autre formule" in capsys.readouterr().out
