"""Order-flow analysis v1 (imbalances, unfinished auctions, book flow, potential absorption and its
follow-up, liquidity events) on SYNTHETIC_TEST bars. Prices, volumes and sizes are invented fixtures:
they never represent real market data.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pytest

from fluxes.config.loader import FluxesConfig, load_config
from fluxes.config.models import OrderFlowAnalysisSettings
from fluxes.contracts.events import NOT_VALIDATED, Nature, Sens
from fluxes.core.enums import AggressorSide, BookSide, DataMode, Provenance, QualityStatus
from fluxes.core.time import datetime_to_ns
from fluxes.orderflow.analysis import (
    FORMULA_ID,
    EventKind,
    FlowEvent,
    SymbolAnalyzer,
    diagonal_imbalances,
    stacked_zones,
)
from fluxes.orderflow.bars import BookView, FlowBar, FootprintLevel, LevelFlow
from fluxes.orderflow.engine import OrderFlowSettings
from fluxes.orderflow.render import analysis_summary_lines, analysis_to_records, event_line

pytestmark = pytest.mark.unit
NS = 1_000_000_000
MINUTE = 60 * NS
RTH = datetime_to_ns(datetime(2026, 12, 3, 15, 0, tzinfo=UTC))  # 10:00 New York
BID, ASK = BookSide.BID, BookSide.ASK
P = 24000  # 6000.00 in ticks of 0.25

PARAMS = OrderFlowAnalysisSettings.model_validate(
    {
        "schema_version": 1,
        "status": "PROVISIONAL",
        "baseline_bars": 5,
        "book_flow": {"near_best_ticks": 10},
        "imbalance": {"ratio": 3.0, "min_volume": {"ES": 10, "MES": 10}, "stacked_min_levels": 3},
        "unfinished_auction": {"min_volume_each_side": 1},
        "absorption": {
            "zone_ticks": 2,
            "volume_multiple": 3.0,
            "min_trades": 5,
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
            "range_bars": 500,  # never full here: these tests read the v1 events only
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


Levels = Mapping[int, tuple[int, int, int, int]]
"""price -> (bid volume, ask volume, bid trades, ask trades)."""


def bar(
    minute: int,
    levels: Levels,
    *,
    close: int | None = None,
    level_flow: Mapping[tuple[BookSide, int], LevelFlow] | None = None,
    status: QualityStatus = QualityStatus.OK,
    reasons: tuple[str, ...] = (),
    partial: str | None = None,
    unknown_volume: int = 0,
    lost_messages: int = 0,
    late_trades_by_bar: Mapping[int, int] | None = None,
) -> FlowBar:
    """A closed bar; its book flow is complete only when ``level_flow`` is given."""
    start = RTH + minute * MINUTE
    footprint = tuple(
        FootprintLevel(p, bid, ask, 0, bid_n, ask_n)
        for p, (bid, ask, bid_n, ask_n) in sorted(levels.items())[::-1]
    )
    prices = sorted(levels)
    buy = sum(v[1] for v in levels.values())
    sell = sum(v[0] for v in levels.values())
    return FlowBar(
        symbol="ESZ6",
        data_mode=DataMode.SYNTHETIC_TEST,
        start_ns=start,
        end_ns=start + MINUTE,
        trading_day="2026-12-03",
        open_ticks=prices[0] if prices else None,
        high_ticks=prices[-1] if prices else None,
        low_ticks=prices[0] if prices else None,
        close_ticks=(close if close is not None else prices[-1]) if prices else None,
        trades=sum(v[2] + v[3] for v in levels.values()),
        volume=buy + sell + unknown_volume,
        buy_volume=buy,
        sell_volume=sell,
        unknown_volume=unknown_volume,
        cvd=0,
        cvd_since_ns=RTH,
        max_trades_per_second=1,
        footprint=footprint,
        book_end=BookView(False, "test"),
        snapshots=0,
        snapshots_compared=0,
        snapshots_agreed=0,
        first_difference=None,
        mean_imbalance=None,
        mean_spread_ticks=None,
        liquidity_added=MappingProxyType({}),
        liquidity_removed=MappingProxyType({}),
        lost_messages=lost_messages,
        late_trades=0,
        excluded_trades=MappingProxyType({}),
        trades_without_source_time=0,
        max_silence_ns=0,
        max_excess_delay_ns=None,
        min_clock_gap_ns=None,
        status=status,
        reasons=reasons,
        partial=partial,
        level_flow=MappingProxyType(dict(level_flow or {})),
        book_gaps=0 if level_flow is not None else 1,
        late_trades_by_bar=MappingProxyType(dict(late_trades_by_bar or {})),
    )


QUIET: Levels = {P: (10, 10, 2, 2), P + 1: (10, 10, 2, 2), P + 2: (10, 10, 2, 2), P + 3: (10, 10, 2, 2)}
"""A balanced bar: no imbalance, every per-price volume 10 (the absorption reference)."""


def feed(analyzer: SymbolAnalyzer, bars: list[FlowBar]) -> list[FlowEvent]:
    events: list[FlowEvent] = []
    for one in bars:
        events.extend(analyzer.on_bar(one).events)
    return events


def documented_names() -> str:
    return (Path(__file__).resolve().parents[2] / "docs" / "formulas" / f"{FORMULA_ID}.md").read_text(
        encoding="utf-8"
    )


def check_event_contract(event: FlowEvent) -> None:
    """Every event: not validated, its nature stated, every fact documented and computed by FLUXES,
    never a word about hidden or stop orders."""
    doc = documented_names()
    assert event.validation == NOT_VALIDATED
    assert re.search(r"\bstops?\b", event.text, re.IGNORECASE) is None
    for fact in event.facts:
        assert f"`{fact.name}`" in doc, fact.name
        if fact.provenance is not Provenance.UNAVAILABLE:
            assert fact.formula_id == FORMULA_ID


# ================================================================== imbalances and auctions
def test_diagonal_and_stacked_imbalances(analyzer: SymbolAnalyzer, settings: OrderFlowSettings) -> None:
    levels: Levels = {
        P + 5: (11, 12, 1, 1),  # buyers: 12 >= 3 x 2 ; sellers at the high: nothing above to compare
        P + 4: (2, 30, 1, 3),  # buyers: 30 >= 3 x 5
        P + 3: (5, 40, 1, 4),  # buyers: 40 >= 3 x 0 (no trade at P + 2, inside the bar)
        P + 1: (3, 9, 1, 1),  # 9 < 10 contracts: never an imbalance
        P: (27, 15, 3, 2),  # sellers: 27 >= 3 x 9 (inclusive) ; buyers at the low: nothing below
    }
    footprint = bar(0, levels).footprint
    found = {
        (i.price_ticks, i.side, i.volume, i.opposite)
        for i in diagonal_imbalances(footprint, P, P + 5, 3.0, 10)
    }
    assert found == {
        (P + 5, AggressorSide.BUY, 12, 2),
        (P + 4, AggressorSide.BUY, 30, 5),
        (P + 3, AggressorSide.BUY, 40, 0),
        (P, AggressorSide.SELL, 27, 9),
    }
    step = analyzer.on_bar(bar(0, levels))
    assert [(z.side, z.low_ticks, z.high_ticks, z.levels) for z in step.bar.stacked] == [
        (AggressorSide.BUY, P + 3, P + 5, 3)
    ]
    (event,) = step.events
    assert (event.kind, event.nature, event.zone) == (
        EventKind.DESEQUILIBRES_EMPILES,
        Nature.FAIT_OBSERVE,
        (P + 3, P + 5),
    )
    facts = {f.name: f.value for f in event.facts}
    assert (
        facts["niveaux_empiles"],
        facts["volume_dominant_zone"],
        facts["volume_oppose_diagonal_zone"],
    ) == (3, 82, 7)
    assert [p for p, _ in event.per_price] == [P + 3, P + 4, P + 5]
    assert event.event_id == "ESZ6-20261203T150000Z-DES-1" and event.sens is Sens.ACHAT
    assert "3 déséquilibres diagonaux acheteurs empilés de 6000.75 à 6001.25" in event.text
    check_event_contract(event)
    assert event_line(event, settings).startswith(
        "  -> 10:01:00 EST ESZ6 DÉSÉQUILIBRES EMPILÉS [fait observé ; NON VALIDÉ STATISTIQUEMENT] : "
    )
    # unfinished auctions: buyers and sellers traded at both extremes of this bar
    assert step.bar.high is not None and step.bar.high.unfinished
    assert step.bar.low is not None and step.bar.low.unfinished
    finished = analyzer.on_bar(bar(1, {P + 1: (4, 0, 1, 0), P: (0, 6, 0, 2)}))
    assert finished.bar.high is not None and not finished.bar.high.unfinished
    assert finished.bar.low is not None and not finished.bar.low.unfinished
    single = analyzer.on_bar(bar(2, {P: (5, 5, 1, 1)}))
    assert single.bar.high is None and single.bar.low is None  # one price: not assessed
    t = analyzer.totals
    assert (t.edges_assessed, t.unfinished_high, t.unfinished_low) == (2, 1, 1)


def test_stacked_zones_need_consecutive_prices() -> None:
    footprint = bar(
        0, {P + 4: (0, 20, 0, 1), P + 3: (0, 20, 0, 1), P + 1: (0, 20, 0, 1), P: (1, 1, 1, 1)}
    ).footprint
    imbalances = diagonal_imbalances(footprint, P, P + 4, 3.0, 10)
    assert {i.price_ticks for i in imbalances} == {P + 1, P + 3, P + 4}
    assert stacked_zones(imbalances, 3) == []  # P + 2 is missing: two runs, neither of 3 prices
    assert [z.levels for z in stacked_zones(imbalances, 2)] == [2]


def test_bars_whose_content_is_incomplete_are_not_analysed_and_say_why(analyzer: SymbolAnalyzer) -> None:
    levels: Levels = {P + 2: (0, 40, 0, 4), P + 1: (0, 40, 0, 4), P: (0, 40, 0, 4)}
    for incomplete, why in (
        (bar(0, levels, partial="flux commencé en cours de barre"), "barre partielle"),
        (bar(1, levels, unknown_volume=3), "côté agresseur non fourni pour 3 contrat(s)"),
        (bar(2, levels, lost_messages=2), "2 message(s) perdu(s)"),
        (bar(3, levels, status=QualityStatus.DISCONNECTED), "qualité DISCONNECTED"),
    ):
        step = analyzer.on_bar(incomplete)
        assert any(why in gap for gap in step.bar.content_gaps), step.bar.content_gaps
        assert step.bar.imbalances == () and step.bar.absorption == () and step.events == ()
        assert step.bar.flows == () and step.bar.book_gaps  # the book flow needs the trades too
    assert analyzer.totals.content_complete == 0 and analyzer.totals.bars == 4


# ================================================================== absorption and follow-up
ABSORBED: Levels = {
    P + 4: (2, 3, 1, 1),
    P + 3: (2, 3, 1, 1),
    P + 2: (3, 4, 1, 1),
    P + 1: (20, 5, 2, 1),
    P: (40, 5, 4, 1),  # sellers hit the low: 40 = 4 x the reference 10, 6 aggressive sells in the zone
}


def _clue(analyzer: SymbolAnalyzer) -> FlowEvent:
    assert feed(analyzer, [bar(i, QUIET) for i in range(5)]) == []
    step = analyzer.on_bar(bar(5, ABSORBED, close=P + 3))
    (event,) = step.events
    low_check, high_check = step.bar.absorption
    assert low_check.clue and not high_check.clue and high_check.missing is None
    return event


def test_potential_absorption_is_a_clue_with_its_facts(analyzer: SymbolAnalyzer) -> None:
    first = analyzer.on_bar(bar(0, ABSORBED, close=P + 3))  # no reference yet: never a clue
    assert first.events == () and all(c.missing and not c.clue for c in first.bar.absorption)
    assert first.bar.absorption[0].missing == "référence incomplète : 0 barre(s) complète(s) sur 5"


def test_absorption_then_failure_to_continue(analyzer: SymbolAnalyzer) -> None:
    clue = _clue(analyzer)
    assert (clue.kind, clue.nature, clue.zone) == (
        EventKind.ABSORPTION_POTENTIELLE,
        Nature.INDICE,
        (P, P + 1),
    )
    facts = {f.name: f for f in clue.facts}
    assert facts["volume_agressif_zone"].value == 60 and facts["volume_agressif_oppose_zone"].value == 10
    assert facts["reference_mediane_par_prix"].value == 10.0 and facts["rapport_a_la_reference"].value == 4.0
    assert facts["transactions_agressives_zone"].value == 6 and facts["rebond_cloture_ticks"].value == 3
    beyond = facts["execute_au_dela_de_l_affiche_zone"]  # book flow incomplete in this bar
    assert (
        beyond.provenance is Provenance.UNAVAILABLE
        and beyond.note
        and "flux du carnet incomplet" in beyond.note
    )
    assert "Indice, pas une preuve de retournement" in clue.text
    assert "acheteurs passifs au bas de la barre (6000.00 à 6000.25)" in clue.text
    check_event_contract(clue)
    assert feed(analyzer, [bar(6, {P + 2: (5, 5, 1, 1), P + 1: (5, 5, 1, 1)})]) == []
    (verdict,) = feed(analyzer, [bar(7, {P + 3: (5, 5, 1, 1), P + 2: (5, 5, 1, 1)})])
    assert (verdict.kind, verdict.nature, verdict.refers_to) == (
        EventKind.ECHEC_CONTINUATION,
        Nature.FAIT_OBSERVE,
        clue.event_id,
    )
    assert verdict.event_id == f"{clue.event_id}-SUIVI" and verdict.window == (
        RTH + 5 * MINUTE,
        RTH + 8 * MINUTE,
    )
    followed = {f.name: f.value for f in verdict.facts}
    assert followed == {
        "barres_suivies": 2,
        "extreme_atteint_pendant_le_suivi": 6000.25,
        "ecart_au_bord_de_zone_ticks": 1,
    }
    assert "échec de continuation des ventes agressives" in verdict.text
    assert clue.sens is verdict.sens is Sens.BID  # passive buyers at the bid; the follow-up keeps it
    check_event_contract(verdict)


def test_absorption_then_continuation(analyzer: SymbolAnalyzer) -> None:
    clue = _clue(analyzer)
    (verdict,) = feed(analyzer, [bar(6, {P + 1: (5, 5, 1, 1), P - 1: (8, 2, 2, 1)})])
    assert verdict.kind is EventKind.CONTINUATION and verdict.refers_to == clue.event_id
    assert {f.name: f.value for f in verdict.facts}["ecart_au_bord_de_zone_ticks"] == -1
    assert "l'indice d'absorption n'a pas tenu" in verdict.text


@pytest.mark.parametrize(
    ("following", "why"),
    [
        ([bar(7, QUIET)], "aucune barre de 10:06:00 EST à 10:07:00 EST"),
        ([bar(6, QUIET, lost_messages=1), bar(7, QUIET)], "barre de 10:06:00 EST : 1 message(s) perdu(s)"),
    ],
)
def test_absorption_follow_up_undetermined(
    analyzer: SymbolAnalyzer, following: list[FlowBar], why: str
) -> None:
    clue = _clue(analyzer)
    (verdict,) = feed(analyzer, following)
    assert verdict.kind is EventKind.SUIVI_INDETERMINE and verdict.refers_to == clue.event_id
    assert why in verdict.text


def test_open_follow_ups_end_undetermined_with_the_stream(analyzer: SymbolAnalyzer) -> None:
    clue = _clue(analyzer)
    (verdict,) = analyzer.finish()
    assert (
        verdict.kind is EventKind.SUIVI_INDETERMINE and "flux terminé avant la fin du suivi" in verdict.text
    )
    assert verdict.refers_to == clue.event_id and analyzer.finish() == []


# ================================================================== liquidity
def _flow(bid: LevelFlow, ask: LevelFlow) -> dict[tuple[BookSide, int], LevelFlow]:
    return {(BID, P): bid, (ASK, P + 1): ask}


def test_withdrawal_is_an_estimate_and_reconstitution_an_observation(
    analyzer: SymbolAnalyzer, settings: OrderFlowSettings, cfg: FluxesConfig
) -> None:
    # reference: 5 complete book flows; bid: 25 removed with 5 executed = 20 cancelled, 10 added -> net 10
    # (median of the estimated cancellations of the bid: 20)
    quiet = {P + 1: (0, 2, 0, 1), P: (5, 0, 1, 0)}
    reference = [
        bar(i, quiet, level_flow=_flow(LevelFlow(10, 25, 30), LevelFlow(10, 12, 8))) for i in range(5)
    ]
    assert feed(analyzer, reference) == []
    # then: 105 removed on the bid with 5 executed and nothing added; 30 bought where at most 8 were shown
    busy = {P + 1: (0, 30, 0, 3), P: (5, 0, 1, 0)}
    step = analyzer.on_bar(bar(5, busy, level_flow=_flow(LevelFlow(0, 105, 40), LevelFlow(25, 12, 8))))
    bid_flow, ask_flow = step.bar.flows
    assert (bid_flow.cancelled_estimate, bid_flow.net_withdrawal, bid_flow.executed) == (100, 100, 5)
    assert ask_flow.beyond_displayed == ((P + 1, 30, 8, 25),)
    kinds = {e.kind: e for e in step.events}
    withdrawal = kinds[EventKind.RETRAIT_LIQUIDITE]
    assert withdrawal.nature is Nature.ESTIMATION
    facts = {f.name: f for f in withdrawal.facts}
    assert (
        facts["retrait_net_estime"].value == 100
        and facts["reference_mediane_annulations_estimees"].value == 20
    )
    assert facts["variation_liquidite_pres_du_meilleur"].value == -105
    assert facts["rapport_a_la_reference"].value == 5.0
    assert facts["annulations_estimees"].provenance is Provenance.MODEL_ESTIMATED
    assert facts["reference_mediane_annulations_estimees"].provenance is Provenance.MODEL_ESTIMATED
    assert facts["liquidite_retiree_pres_du_meilleur"].provenance is Provenance.INTERNALLY_CALCULATED
    assert "liquidité affichée, jamais garantie" in withdrawal.text
    refill = kinds[EventKind.RECONSTITUTION_LIQUIDITE]
    assert (refill.nature, refill.zone) == (Nature.FAIT_OBSERVE, (P + 1, P + 1))
    observed = {f.name: f.value for f in refill.facts}
    assert (observed["volume_execute_au_prix"], observed["quantite_affichee_maximale_au_prix"]) == (30, 8)
    assert (
        observed["execute_au_dela_de_l_affiche"] == 22 and observed["ajoute_au_prix_pres_du_meilleur"] == 25
    )
    assert observed["reference_mediane_au_dela_de_l_affiche"] == 0  # none in the 5 reference bars
    assert "les données ne permettent pas de distinguer" in refill.text
    assert (withdrawal.sens, refill.sens) == (Sens.BID, Sens.ASK)
    for event in step.events:
        check_event_contract(event)
    # JSON-lines records: the bar, then its events with their facts and their source
    spec = cfg.instruments["ES"]
    source = {"enregistrement": "SYNTHETIC_TEST-run"}
    records = analysis_to_records(step, spec, settings, source)
    assert [r["type"] for r in records] == ["barre"] + ["evenement"] * len(step.events)
    assert records[0]["flux_carnet"]["bid"]["retrait_net_estime"] == 100
    event_record = next(r for r in records if r.get("genre") == "RECONSTITUTION_LIQUIDITE")
    assert event_record["zone"] == ["6000.25", "6000.25"] and event_record["source"] == source
    assert event_record["par_prix"] == [
        {"prix": "6000.25", "volume_execute": 30, "affiche_max": 8, "ajoute_pres_du_meilleur": 25}
    ]
    json.dumps(records)  # serialisable as is
    lines = analysis_summary_lines(analyzer)
    assert lines[0].startswith("--- Analyse order flow v1 ESZ6 : NON VALIDÉE STATISTIQUEMENT")
    assert lines[5] == (
        "Liquidité : 1 retrait(s) inhabituel(s) (règle corrigée le 2026-12-10) à moins de 10 ticks du "
        "meilleur prix (estimation) ; "
        "reconstitution observée à un prix (exécuté >= 2 x l'affiché, au moins 10 au-delà) sur 1 côté(s) "
        "de barre sur 12, dont 1 inhabituelle(s) (>= 3 x la médiane des 5 barres précédentes)"
    )


def test_a_reconstitution_seen_in_every_bar_is_not_an_event(analyzer: SymbolAnalyzer) -> None:
    """In ES, more is executed at some price than was ever displayed there in almost every bar: the
    observation stays in the bar record; only an unusual one (vs the previous bars) is an event."""
    quiet = {P + 1: (0, 30, 0, 3), P: (5, 0, 1, 0)}  # 30 bought where at most 8 were shown: 22 beyond
    usual = _flow(LevelFlow(0, 0, 30), LevelFlow(0, 0, 8))
    steps = [analyzer.on_bar(bar(i, quiet, level_flow=usual)) for i in range(6)]
    assert all(step.events == () for step in steps)  # 5 bars of reference, then the same: not unusual
    assert all(step.bar.flows[1].beyond_displayed == ((P + 1, 30, 8, 0),) for step in steps)
    busy = {P + 1: (0, 80, 0, 6), P: (5, 0, 1, 0)}  # 72 beyond: >= 3 x the median 22
    (event,) = analyzer.on_bar(bar(6, busy, level_flow=usual)).events
    assert (event.kind, event.nature, event.zone) == (
        EventKind.RECONSTITUTION_LIQUIDITE,
        Nature.FAIT_OBSERVE,
        (P + 1, P + 1),
    )
    facts = {f.name: f.value for f in event.facts}
    assert facts["execute_au_dela_de_l_affiche"] == 72
    assert facts["reference_mediane_au_dela_de_l_affiche"] == 22
    assert "reconstitution de liquidité inhabituelle des vendeurs passifs (ask)" in event.text
    assert "3.3 x la médiane 22 des 5 barres précédentes" in event.text
    check_event_contract(event)
    assert analyzer.totals.reconstitutions_observed == 7
    assert analyzer.totals.events[EventKind.RECONSTITUTION_LIQUIDITE] == 1


def test_withdrawal_when_more_is_added_than_cancelled_in_every_bar(analyzer: SymbolAnalyzer) -> None:
    """In ES, more is added near the best price than cancelled in almost every bar (what is executed is
    refilled): the estimated net withdrawal is negative, so the first rule (net withdrawal >= 3 x the
    median of its absolute value) could not fire. Rule corrected on 2026-12-10: unusual estimated
    cancellations while the displayed liquidity near the best price decreased (more removed than added)."""
    quiet = {P + 1: (0, 2, 0, 1), P: (600, 0, 1, 0)}  # 600 sold against the bid
    usual = _flow(LevelFlow(1000, 1100, 30), LevelFlow(10, 12, 8))  # bid: 500 cancelled, net -500
    steps = [analyzer.on_bar(bar(i, quiet, level_flow=usual)) for i in range(5)]
    assert all(step.bar.flows[0].net_withdrawal == -500 for step in steps)
    assert not [e for step in steps for e in step.events if e.kind is EventKind.RETRAIT_LIQUIDITE]
    # pulled: 1800 cancelled (3.6 x the median 500) and 2400 removed for 2000 added; the net is still < 0
    pulled = analyzer.on_bar(bar(5, quiet, level_flow=_flow(LevelFlow(2000, 2400, 30), LevelFlow(10, 12, 8))))
    assert pulled.bar.flows[0].net_withdrawal == -200
    (event,) = [e for e in pulled.events if e.kind is EventKind.RETRAIT_LIQUIDITE]
    assert (event.nature, event.sens) == (Nature.ESTIMATION, Sens.BID)
    facts = {f.name: f.value for f in event.facts}
    assert (facts["annulations_estimees"], facts["reference_mediane_annulations_estimees"]) == (1800, 500)
    assert (facts["variation_liquidite_pres_du_meilleur"], facts["rapport_a_la_reference"]) == (-400, 3.6)
    assert "retrait de liquidité inhabituel côté bid" in event.text
    check_event_contract(event)
    # as many cancellations, but more added than removed (the orders were replaced): not a withdrawal
    churn = analyzer.on_bar(bar(6, quiet, level_flow=_flow(LevelFlow(3000, 2400, 30), LevelFlow(10, 12, 8))))
    assert churn.bar.flows[0].cancelled_estimate == 1800
    assert not [e for e in churn.events if e.kind is EventKind.RETRAIT_LIQUIDITE]


def test_no_withdrawal_event_before_a_full_reference(analyzer: SymbolAnalyzer) -> None:
    busy = {P + 1: (0, 2, 0, 1), P: (5, 0, 1, 0)}
    step = analyzer.on_bar(bar(0, busy, level_flow=_flow(LevelFlow(0, 500, 40), LevelFlow(0, 0, 8))))
    assert step.bar.flows[0].net_withdrawal == 495
    assert all(e.kind is not EventKind.RETRAIT_LIQUIDITE for e in step.events)


# ================================================================== late trades, configuration
def test_late_trades_revise_the_analysis_of_their_bar(
    analyzer: SymbolAnalyzer, settings: OrderFlowSettings
) -> None:
    first = analyzer.on_bar(
        bar(0, {P + 3: (0, 20, 0, 2), P + 2: (0, 20, 0, 2), P + 1: (0, 20, 0, 2), P: (1, 1, 1, 1)})
    )
    assert [e.kind for e in first.events] == [EventKind.DESEQUILIBRES_EMPILES]
    second = analyzer.on_bar(bar(1, QUIET, late_trades_by_bar={RTH: 2}))
    (revision,) = second.revisions
    assert (revision.bar_start_ns, revision.late_trades, revision.event_ids) == (
        RTH,
        2,
        (first.events[0].event_id,),
    )
    assert analyzer.totals.revisions == 1


def test_thresholds_are_read_per_root(cfg: FluxesConfig, settings: OrderFlowSettings) -> None:
    data: dict[str, Any] = PARAMS.model_dump()
    data["imbalance"]["min_volume"] = {"ES": 10, "MES": 40}
    params = OrderFlowAnalysisSettings.model_validate(data)
    assert SymbolAnalyzer("MESZ6", cfg.instruments["MES"], settings, params).min_imbalance == 40
    assert SymbolAnalyzer("ESZ6", cfg.instruments["ES"], settings, params).min_imbalance == 10
    assert cfg.orderflow.status == "PROVISIONAL"  # the repository's values are starting values
