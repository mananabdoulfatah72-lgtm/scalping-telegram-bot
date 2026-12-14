"""Deliverables 5, 6 and 7 (docs/formulas/livrables_v1.md): the specs measured on every session with their
levels, the regimes, the contradictions engine measured. SYNTHETIC_TEST rows only: every effect is planted on
purpose, never measured on a market."""

from __future__ import annotations

import functools
import json
import math
import shutil
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from fluxes import cli
from fluxes.config.loader import FluxesConfig, load_config
from fluxes.config.models import ConfigurationSettings
from fluxes.configurations.engine import HOLDING_FAMILIES, occurrences
from fluxes.configurations.evaluation import Market
from fluxes.configurations.spec import Spec, parse_spec
from fluxes.contradictions.engine import Rule, Rules
from fluxes.core.enums import Direction
from fluxes.core.time import NS_PER_S, datetime_to_ns
from fluxes.discovery import deliverable_render as render
from fluxes.discovery import deliverables as dl
from fluxes.discovery import regime_study as rs
from fluxes.discovery.interactions import EXPLORATORY, PROMISING
from fluxes.intelligence import fusion
from fluxes.intelligence.fusion import BOOK, PRICES, SIDES, BarFacts, FusionRow, FutureCell
from fluxes.multi_horizon.outcomes import CostAssumption, cost_assumption, horizons_from
from fluxes.multi_horizon.position import outcome, risk_stop_ticks
from fluxes.validation.confluences import one_contract

ROOT = Path(__file__).resolve().parents[2]
FP = "0123456789abcdef"
FIVE = "5 min"
STEP = rs.STEP_HORIZON
UP = "structure/CASSURE_TENUE/HAUSSE"
DOWN = "structure/CASSURE_TENUE/BAISSE"
STACKED_BUY = "orderflow/DESEQUILIBRES_EMPILES/ACHAT"
STACKED_SELL = "orderflow/DESEQUILIBRES_EMPILES/VENTE"
DELTA_UP = "orderflow/DELTA_SANS_PROGRESSION/ACHAT"
BELOW = {"options_spot_zero_gamma": "AU_DESSOUS"}
WRITTEN = date(2026, 12, 1)
BASE_CONDITIONS: dict[str, str] = {
    "periode": "MATINEE",
    "volatilite": "NORMALE",
    "tendance_volatilite": "STABLE",
    "directionnalite": "RANGE",
    "regime_structure": "ROTATIONNEL",
    "options_fraicheur": "OK",
    "options_spot_zero_gamma": "AU_DESSUS",
    "options_gex_vol": "NEGATIF",
    "options_gex_oi": "NEGATIF",
    "intermarche_correspondance": "OK",
}
SETTINGS = ConfigurationSettings(
    schema_version=1,
    status="PROVISIONAL",
    specs_dir="research/specs",
    alpha=0.05,
    replicates=999,
    seed=20261209,
    confidence=0.95,
    min_evaluation_days=5,
    max_evaluation_days=120,
    min_trades=10,
    min_trade_days=3,
    min_compared=10,
    max_judged_horizons=2,
    max_window_bars=10,
    ok_bars_only=True,
)
TESTS = dl.TestSettings(
    alpha=0.05,
    replicates=999,
    seed="7",
    exploratory=dl.Minimums(10, 2, 10),
    protocol=dl.Minimums(30, 8, 30),
    window=20,
)
REGIME = rs.RegimeSettings(reaction_ns=5 * NS_PER_S)


# ------------------------------------------------------------------------------------------- helpers
@functools.cache
def config() -> FluxesConfig:
    return load_config()


@functools.cache
def rules() -> Rules:
    return Rules(config().contradictions)


def costs(root: str) -> CostAssumption:
    spec = next(s for s in config().instruments.values() if s.root == root)
    return cost_assumption(config().costs, config().horizons, spec)


def facts(
    day: date, minute: int, events: Iterable[str] = (), conditions: Mapping[str, str] | None = None
) -> BarFacts:
    """A bar of ES from 09:30 New York (14:30 UTC from November to March) + ``minute``, known 61 s after."""
    start = (
        datetime_to_ns(datetime(day.year, day.month, day.day, 14, 30, tzinfo=UTC)) + minute * 60 * NS_PER_S
    )
    return BarFacts(
        symbol="ESZ6",
        instrument="ES",
        day=day,
        bar_start_ns=start,
        known_ns=start + 61 * NS_PER_S,
        known_label=f"{day} m{minute}",
        bar_quality="OK",
        complete={PRICES: True, SIDES: True, BOOK: True},
        stopped=(),
        costs="test",
        fingerprint=FP,
        conditions=tuple({**BASE_CONDITIONS, **(conditions or {})}.items()),
        events=frozenset(events),
        degraded_events=frozenset(),
        options_events=frozenset(),
    )


def cell(move: int) -> FutureCell:
    return FutureCell("COMPLET", move, max(move, 0), max(-move, 0))


def row(f: BarFacts, move: int, step: int = 1) -> FusionRow:
    return FusionRow(f, {FIVE: cell(move), STEP: cell(step)})


def raw_spec(**changes: Any) -> dict[str, Any]:
    raw: dict[str, Any] = {
        "formule": "configurations_v1",
        "id": "B",
        "version": 1,
        "famille": "B",
        "titre": "Cassure tenue sous le zéro gamma (test)",
        "ecrite_le": WRITTEN.isoformat(),
        "hypothese": "Écrite avant les séances qui la jugent.",
        "entrees": ["Structure et order flow"],
        "donnees_requises": ["Table de fusion"],
        "signal": "ES",
        "instrument": "MES",
        "barre_secondes": 60,
        "empreinte_moteurs": FP,
        "horizons_juges": [FIVE],
        "jours_evaluation": 5,
        "achat": {
            "contexte": [{"dimension": "options_spot_zero_gamma", "valeur": "AU_DESSOUS"}],
            "declencheurs": [UP],
            "confirmations": {"requises": 1, "evenements": [STACKED_BUY]},
            "fenetre_barres": 3,
            "invalidations": [],
        },
        "sortie": {"entree": "au marché", "stop": "stop de risque", "objectif": "sortie au temps"},
        "qualite": ["barres OK"],
        "jeu_de_test": "séances de développement",
        "jeu_de_validation": "séances après l'écriture",
        "resultats": "aucun",
        "limites": ["sortie au temps"],
    }
    raw.update(changes)
    return raw


SELL_BLOCK: dict[str, Any] = {
    "contexte": [{"dimension": "options_spot_zero_gamma", "valeur": "AU_DESSOUS"}],
    "declencheurs": [DOWN],
    "confirmations": {"requises": 1, "evenements": [STACKED_SELL]},
    "fenetre_barres": 3,
    "invalidations": [],
}


def sessions(n: int, inside: int, *, sell: int | None = None, first: date = WRITTEN) -> list[FusionRow]:
    """``n`` sessions of 40 bars: the buy configuration met at minutes 5, 15, 25 (move ``inside`` ticks), the
    sell one at 32 and 38 when ``sell`` is given (move ``sell``), +-3 ticks elsewhere; one-minute steps +1."""
    rows: list[FusionRow] = []
    for k in range(n):
        day = first + timedelta(days=k)
        for minute in range(40):
            if minute in (5, 15, 25):
                rows.append(row(facts(day, minute, [UP, STACKED_BUY], BELOW), inside))
            elif sell is not None and minute in (32, 38):
                rows.append(row(facts(day, minute, [DOWN, STACKED_SELL], BELOW), sell))
            else:
                rows.append(row(facts(day, minute), 3 if minute % 2 else -3))
    return rows


def configuration_study(specs: Sequence[Spec], rows: Sequence[FusionRow]) -> dl.ConfigurationStudy:
    chosen = one_contract(rows)
    mes, es = costs("MES"), costs("ES")
    stop, es_stop = risk_stop_ticks(mes, 250), risk_stop_ticks(es, 250)  # type: ignore[arg-type]
    variants = {
        dl.BASE: {"MES": Market(rows, chosen, mes, stop, SETTINGS)},
        dl.NO_SLIPPAGE: {
            "MES": Market(rows, chosen, replace(mes, slippage_ticks=Decimal(0)), stop, SETTINGS)
        },
        dl.MORE_SLIPPAGE: {
            "MES": Market(rows, chosen, replace(mes, slippage_ticks=Decimal(2)), stop, SETTINGS)
        },
        dl.NO_STOP: {"MES": Market(rows, chosen, mes, None, SETTINGS)},
        dl.ES_POLICY: {"MES": Market(rows, chosen, es, es_stop, SETTINGS)},
    }
    families = {h.name: HOLDING_FAMILIES[h.family] for h in horizons_from(config().horizons)}
    found = {s.name: occurrences(s, variants[dl.BASE]["MES"].spec_rows(s), rules(), families) for s in specs}
    drift = dl.drift_labels(rows, chosen, REGIME)
    return dl.study_configurations(
        specs, found, {FIVE: 300 * NS_PER_S}, 5 * NS_PER_S, variants, es, drift, TESTS, 10, 3
    )


def trade(day: int, net: float, *, blocked: bool = False, regime: str = rs.LATERAL) -> dl.Trade:
    return dl.Trade(
        day=date(2026, 12, 1) + timedelta(days=day),
        known_ns=day * 1000 + int(abs(net) * 10),
        side=Direction.LONG,
        net=net,
        net_es=10 * net,
        favourable=4,
        adverse=2,
        stopped=False,
        excess=net - 1.0,
        regime=regime,
        period="MATINEE",
        blocked=blocked,
        verdict="CONTRADICTOIRE" if blocked else "SANS_CONTRADICTION_MAJEURE",
        rules=("DELTA_SANS_PROGRESSION",) if blocked else (),
    )


# ------------------------------------------------------------------------------------------- measures
def test_sheet_arithmetic() -> None:
    trades = [
        trade(0, 10.0),
        trade(0, -5.0, blocked=True),
        trade(1, 20.0, regime=rs.HAUSSIER),
        trade(2, -8.0, blocked=True),
    ]
    s = dl.sheet(trades)
    assert (s.n, s.sessions, s.wins, s.longs, s.shorts) == (4, 3, 2, 4, 0)
    assert s.total == pytest.approx(17.0)
    assert s.mean == pytest.approx(4.25)
    assert s.mean_es == pytest.approx(42.5)
    assert s.profit_factor == pytest.approx(30 / 13)
    assert s.max_drawdown == pytest.approx(8.0)  # 25 cumulated, then 17
    assert s.losing_streak == 1
    assert s.quantiles[0] == pytest.approx(-8.0)
    assert s.quantiles[-1] == pytest.approx(20.0)
    assert s.best_share == pytest.approx(20 / 17)
    assert s.without_best == pytest.approx(-1.0)  # (17 - 20) / 3: nothing left without the best session
    assert s.positive_sessions == 2
    assert s.not_blocked == (2, pytest.approx(15.0))
    assert s.blocked == (2, pytest.approx(-6.5))
    assert s.by_regime == ((rs.LATERAL, 3, pytest.approx(-3.0)), (rs.HAUSSIER, 1, pytest.approx(20.0)))
    empty = dl.sheet([])
    assert empty.n == 0 and math.isnan(empty.mean) and math.isnan(empty.profit_factor)


def test_the_tests_need_the_sessions() -> None:
    days = [date(2026, 12, 1) + timedelta(days=k) for k in range(5)]
    boot, flip, k = dl.mean_test({d: [1.0, 2.0] for d in days}, 999, "s")
    assert k == 5 and flip == pytest.approx(1 / 32)  # exact: the only pattern as large
    assert boot == pytest.approx(1 / 1000)
    _, flip_mixed, _ = dl.mean_test({d: [1.0 if i % 2 else -1.5] for i, d in enumerate(days)}, 999, "s")
    assert flip_mixed > 0.5
    few = dl.compare({days[0]: [1.0] * 5}, {days[0]: [0.0] * 50}, dl.Minimums(10, 2, 10), 999, "s")
    assert few.p_value is None
    assert few.missing == ("5 barre(s) présente(s) < 10", "1 séance(s) < 2")
    assert dl.adjust([0.01, None, 0.04]) == [pytest.approx(0.02), None, pytest.approx(0.04)]
    assert dl.correction_status(0.01, 0.02, 0.05) == dl.AFTER
    assert dl.correction_status(0.03, 0.06, 0.05) == dl.BEFORE_ONLY
    assert dl.correction_status(None, None, 0.05) == dl.INSUFFICIENT
    assert dl.more_sessions(5, 30, 5) == 25
    assert dl.more_sessions(0, 30, 5) is None
    assert dl.more_sessions(40, 30, 5) == 0


# ------------------------------------------------------------------------------------------- L5
def test_a_spec_measured_on_every_session_with_its_level() -> None:
    spec = parse_spec(raw_spec())
    rows = sessions(6, inside=12)
    study = configuration_study([spec], rows)
    [s] = study.studies
    assert [d.isoformat() for d in s.sessions] == [
        (WRITTEN + timedelta(days=k)).isoformat() for k in range(6)
    ]
    assert len(s.after_written) == 5  # the day it was written is not after it
    assert {c.policy for c in s.cells} == {dl.BUY}  # one block: no SELL, no both
    judged = [c for c in s.cells if c.judged]
    assert sorted(c.variant for c in judged) == sorted(dl.VARIANTS)
    net = {c.variant: c.sheet.mean for c in judged}
    # one tick of slippage a side is 2 x 1.25 $ a position on MES
    assert net[dl.NO_SLIPPAGE] - net[dl.BASE] == pytest.approx(2.5)
    assert net[dl.BASE] - net[dl.MORE_SLIPPAGE] == pytest.approx(2.5)
    assert net[dl.NO_STOP] == pytest.approx(net[dl.BASE])  # never reached here
    base = next(c for c in judged if c.variant == dl.BASE)
    assert base.raw == 18 and base.sheet.n == 18 and base.sheet.sessions == 6
    expected = [
        float(outcome(cell(12 + 0), Direction.LONG, costs("MES"), 197).net)  # type: ignore[union-attr]
    ]
    assert base.trades[0].net == pytest.approx(expected[0])
    es_expected = outcome(cell(12), Direction.LONG, costs("ES"), 197)
    assert es_expected is not None and base.trades[0].net_es == pytest.approx(float(es_expected.net))
    assert base.sheet.excess > 0 and base.sheet.profit_factor == math.inf
    assert base.p_net is not None and base.p_net[1] == pytest.approx(1 / 64)  # six sessions, all positive
    assert base.p_value == pytest.approx(1 / 64)
    assert base.adjusted_p == pytest.approx(1 / 64)  # one test only
    assert base.level == PROMISING and base.reasons == ()
    assert study.family == 1
    # the trades of the configuration as written feed L7
    assert len(dl.written_trades(study)) == 18
    report = "\n".join(
        render.configurations_report(study, ["En-tête"], "uv run fluxes recherche livrables", TESTS, 10, 3)
    )
    for title in ("## 1. Ce que mesure ce rapport", "## 2. Synthèse aux horizons jugés", "#### Entonnoir"):
        assert title in report
    assert "#### Par séance (positions / total MES, horizons jugés)" in report
    assert "Niveau 3 (VALIDÉE) : jamais ici" in report
    assert len(render.configurations_csv(study).splitlines()) == 1 + len(s.cells)
    assert len(render.positions_csv(study, "America/New_York").splitlines()) == 1 + 18  # base, judged


def test_sides_apart_and_a_losing_configuration_has_no_edge() -> None:
    spec = parse_spec(raw_spec(vente=SELL_BLOCK))
    study = configuration_study([spec], sessions(6, inside=1, sell=-1))
    [s] = study.studies
    assert {c.policy for c in s.cells} == {dl.BUY, dl.SELL, dl.BOTH}
    by_policy = {c.policy: c for c in s.cells if c.judged and c.variant == dl.BASE}
    assert by_policy[dl.BUY].sheet.n == 18 and by_policy[dl.SELL].sheet.n == 12
    # both sides, one position at a time: 5, 15, 25, 32 and 38 minutes, each after the previous one closed
    assert by_policy[dl.BOTH].sheet.n == 30
    assert by_policy[dl.BOTH].sheet.longs == 18 and by_policy[dl.BOTH].sheet.shorts == 12
    for c in by_policy.values():
        assert c.sheet.mean < 0  # one tick does not pay the costs
        assert c.level == dl.NO_EDGE
        assert "net moyen après coûts ≤ 0" in c.reasons
    assert study.family == 3


def test_an_exploratory_lead_lacks_sessions() -> None:
    spec = parse_spec(raw_spec())
    study = configuration_study([spec], sessions(2, inside=12))
    base = next(c for c in study.studies[0].cells if c.judged and c.variant == dl.BASE)
    assert base.sheet.n == 6
    assert base.p_value is None  # fewer positions than the exploratory minimum (10)
    assert base.level == EXPLORATORY
    assert "6 position(s) < 10" in base.reasons and "2 séance(s) avec une position < 3" in base.reasons
    assert base.sessions_needed == 2  # four more positions at three a session, one more session: 2


# ------------------------------------------------------------------------------------------- L6
def regime_rows(n: int, first: date) -> list[FusionRow]:
    """``n`` sessions of 60 bars: « volatilite » FORTE on minutes 40 to 59 (move +8 ticks), NORMALE before
    (move -2); one-minute steps +1 (a rising session from its 32nd bar or so)."""
    rows = []
    for k in range(n):
        day = first + timedelta(days=k)
        for minute in range(60):
            hot = minute >= 40
            rows.append(
                row(
                    facts(day, minute, conditions={"volatilite": "FORTE" if hot else "NORMALE"}),
                    8 if hot else -2,
                )
            )
    return rows


def test_regimes_described_and_es_alone_in_each() -> None:
    rows = regime_rows(6, date(2026, 12, 1))
    chosen = one_contract(rows)
    studied = dl.regular_rows(rows, chosen, "ES", REGIME)
    assert len(studied) == 360
    drift = dl.drift_labels(rows, chosen, REGIME)
    analysis = dl.analyse_regimes(
        studied, drift, ("volatilite", "absente_ici"), (FIVE,), costs("MES"), 197, TESTS
    )
    assert analysis.dimensions == (dl.DRIFT, "volatilite")
    assert analysis.absent == ("absente_ici",)
    spread = {(s.dimension, s.value): s for s in analysis.spreads}
    assert spread[("volatilite", "FORTE")].bars == 120 and spread[
        ("volatilite", "FORTE")
    ].share == pytest.approx(1 / 3)
    # the drift is known from its 30th step: the hot bars all fall in a rising session
    assert spread[("volatilite", "FORTE")].drift == (0, 0, 120, 0)
    persistence = {p.dimension: p for p in analysis.persistence}
    assert persistence["volatilite"].changes == pytest.approx(1.0)
    assert persistence["volatilite"].run == pytest.approx(30.0)
    assert persistence[dl.DRIFT].unknown > 0
    hot = next(c for c in analysis.cells if c.value == "FORTE" and c.side is Direction.LONG)
    assert hot.compared.difference > 0
    assert hot.compared.p_sessions == pytest.approx(1 / 64)
    cold = next(c for c in analysis.cells if c.value == "NORMALE" and c.side is Direction.LONG)
    assert cold.compared.p_value is not None and cold.compared.p_value > 0.5
    assert hot.status in (dl.AFTER, dl.BEFORE_ONLY)
    report = "\n".join(render.regimes_report(analysis, ["En-tête"], "cmd", TESTS, 15))
    assert "## 3. ES seul dans chaque régime (exploratoire)" in report
    assert "| absente_ici" not in report and "absentes des tables (non classées) : absente_ici" in report


# ------------------------------------------------------------------------------------------- L7
def contradiction_rows(days: Sequence[date]) -> list[FusionRow]:
    """40 bars a session: a delta of aggressive buyers without progress at minutes 6, 16, 26, 36 (move -6
    ticks for a buyer), +2 ticks elsewhere."""
    rows = []
    for day in days:
        for minute in range(40):
            if minute % 10 == 6:
                rows.append(row(facts(day, minute, [DELTA_UP]), -6))
            else:
                rows.append(row(facts(day, minute), 2))
    return rows


def test_the_contradiction_warns_and_is_judged_on_the_window_only() -> None:
    archive = [dl.STUDY_DAY - timedelta(days=k) for k in range(4, -1, -1)]
    window = [dl.STUDY_DAY + timedelta(days=k) for k in range(1, 21)]
    rows = contradiction_rows(archive + window)
    chosen = one_contract(rows)
    studied = dl.regular_rows(rows, chosen, "ES", REGIME)
    trades = [trade(k, 5.0) for k in range(10)] + [trade(k, -5.0, blocked=True) for k in range(10)]
    study = dl.study_contradictions(studied, rules(), (FIVE,), costs("MES"), 197, trades, TESTS)
    assert study.family == 7  # 3 rules x 2 readings x 1 horizon + blocking
    assert len(study.window_days) == 20
    coverage = {c.rule: c for c in study.coverage}
    assert coverage[Rule.DELTA_SANS_PROGRESSION].present == 100
    assert coverage[Rule.DELTA_SANS_PROGRESSION].against == (100, 0)
    assert coverage[Rule.OPTIONS_PERIMEES].present == 0
    cells = {(c.rule, c.against, c.part): c for c in study.cells}
    warned = cells[(Rule.DELTA_SANS_PROGRESSION, Direction.LONG, dl.ARCHIVE)]
    assert warned.difference > 0 and warned.present.n == 20 and warned.absent.n == 180
    assert warned.status in (dl.AFTER, dl.BEFORE_ONLY)
    judged = cells[(Rule.DELTA_SANS_PROGRESSION, Direction.LONG, dl.WINDOW)]
    # twenty sessions: the signs are drawn (999 draws), none as large as the one seen
    assert judged.compared is not None and judged.compared.p_sessions == pytest.approx(1 / 1000)
    assert judged.status == dl.VALIDATED
    # no contradiction against a seller: nothing to compare, insufficient, never validated
    other = cells[(Rule.DELTA_SANS_PROGRESSION, Direction.SHORT, dl.WINDOW)]
    assert other.status == dl.INSUFFICIENT
    plain = [c for c in study.cells if c.rule is Rule.OPTIONS_PERIMEES]
    assert plain and all(c.status == dl.DESCRIBED and c.compared is None for c in plain)
    [blocking] = [b for b in study.blocking if b.part == dl.ARCHIVE]
    assert blocking.compared.present.n == 10 and blocking.compared.other.n == 10  # all before the window
    assert blocking.compared.difference == pytest.approx(10.0)
    report = "\n".join(render.contradictions_report(study, ["En-tête"], "cmd", TESTS))
    assert "## 5. Valeur du blocage des configurations" in report
    assert "CONTRADICTOIRE 10 position(s)" in report


def test_an_absence_for_lack_of_data_is_shown_as_such() -> None:
    """A bar without options, or whose mapping is not measured, is ABSENTE for the engine (unchanged): the
    coverage names why, so that such an absence is never read as a rule checked on real data."""
    day = dl.STUDY_DAY - timedelta(days=1)
    rows = [row(facts(day, m), 2) for m in range(4)]
    rows += [row(facts(day, m, conditions={"options_fraicheur": "ABSENTE"}), 2) for m in range(4, 10)]
    unmeasured = {"intermarche_correspondance": "NON_MESURE"}
    rows += [row(facts(day, m, conditions=unmeasured), 2) for m in range(10, 13)]
    studied = dl.regular_rows(rows, one_contract(rows), "ES", REGIME)
    study = dl.study_contradictions(studied, rules(), (FIVE,), costs("MES"), 197, [], TESTS)
    coverage = {c.rule: c for c in study.coverage}
    options = coverage[Rule.OPTIONS_PERIMEES]
    assert (options.present, options.absent, options.unknown) == (0, 13, 0)
    assert dict(options.absent_reasons) == {
        "aucune donnée options sur la barre": 6,
        "contexte options à jour": 7,
    }
    mapping = coverage[Rule.CORRESPONDANCE_REJETEE]
    assert dict(mapping.absent_reasons) == {
        "intermarche_correspondance = OK": 10,
        "intermarche_correspondance = NON_MESURE": 3,
    }
    console = render.contradictions_console(study)
    [line] = [x for x in console if x.startswith("  OPTIONS_PERIMEES")]
    assert line.endswith("absente : 7 × contexte options à jour; 6 × aucune donnée options sur la barre")
    [line] = [x for x in console if x.startswith("  DELTA_SANS_PROGRESSION")]
    assert "absente :" not in line  # a directional rule: its absences are no lack of data
    report = "\n".join(render.contradictions_report(study, ["En-tête"], "cmd", TESTS))
    assert "6 × aucune donnée options sur la barre" in report
    assert "Une telle absence ne dit rien de la règle" in report


def test_the_window_waits_for_its_sessions() -> None:
    days = [dl.STUDY_DAY - timedelta(days=1)] + [dl.STUDY_DAY + timedelta(days=k) for k in range(1, 4)]
    rows = contradiction_rows(days)
    studied = dl.regular_rows(rows, one_contract(rows), "ES", REGIME)
    study = dl.study_contradictions(studied, rules(), (FIVE,), costs("MES"), 197, [], TESTS)
    waiting = [c for c in study.cells if c.part == dl.WINDOW and c.compared is not None]
    assert waiting and all(c.status == f"{dl.PENDING} (3/20 séances)" for c in waiting)
    assert study.blocking == ()


# ------------------------------------------------------------------------------------------- command line
@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copytree(ROOT / "research" / "specs", tmp_path / "research" / "specs")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def _write_table(path: Path, rows: Sequence[FusionRow]) -> None:
    dimensions, horizons = tuple(BASE_CONDITIONS), (STEP, FIVE)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        handle.write(fusion.csv_line(fusion.header(dimensions, horizons)))
        for item in rows:
            handle.write(fusion.csv_line(fusion.row_cells(item, dimensions, horizons)))


def test_the_command_writes_the_three_reports_and_changes_nothing(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    days = [dl.STUDY_DAY - timedelta(days=k) for k in range(3, -1, -1)] + [dl.STUDY_DAY + timedelta(days=1)]
    _write_table(project / "reports" / "resultats" / "fusion_rejeu_tout.csv", contradiction_rows(days))
    specs = sorted((project / "research" / "specs").rglob("*.yaml"))
    before = {p: p.read_bytes() for p in specs}
    assert (
        cli.main(["recherche", "livrables", "--sans-seance", (dl.STUDY_DAY + timedelta(days=1)).isoformat()])
        == 1
    )
    assert "suit le gel du 2026-12-13" in capsys.readouterr().out
    assert not (project / "reports" / "recherche").exists()
    left = (dl.STUDY_DAY - timedelta(days=3)).isoformat()
    assert cli.main(["recherche", "livrables", "--sans-seance", left]) == 0
    out = capsys.readouterr().out
    assert "Livrable 5 : 7 fiche(s)" in out and "Livrable 6 :" in out and "Livrable 7 :" in out
    assert f"de la séance régulière (sans {left}, laissée(s) de côté)" in out
    assert "Net moyen par position, après coûts. Entre parenthèses : le même trade sur 1 ES" in out
    [folder] = (project / "reports" / "recherche").iterdir()
    assert sorted(p.name for p in folder.iterdir()) == [
        "L5_cellules.csv",
        "L5_configurations.md",
        "L5_positions.csv",
        "L6_cellules.csv",
        "L6_regimes.md",
        "L6_repartition.csv",
        "L7_cellules.csv",
        "L7_contradictions.md",
        "provenance.json",
    ]
    provenance = json.loads((folder / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["formule"] == dl.FORMULA_ID
    assert provenance["seances_laissees_de_cote"] == [left]
    assert provenance["commande"] == f"uv run fluxes recherche livrables --sans-seance {left}"
    assert provenance["tests_livrable_7_par_partie"] == 19  # 3 rules x 2 readings x 3 horizons + blocking
    assert {p: p.read_bytes() for p in specs} == before
    assert cli.main(["recherche", "livrables", "--sans-fichier"]) == 0
    assert len(list((project / "reports" / "recherche").iterdir())) == 1
