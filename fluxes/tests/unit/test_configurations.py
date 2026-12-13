"""Configurations A to F v1 (docs/formulas/configurations_v1.md): the specs, their occurrences read point in
time, the positions, the verdicts, the report and the command. Synthetic bars only."""

from __future__ import annotations

import csv
import functools
import io
import shutil
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from fluxes import cli
from fluxes.config.loader import FluxesConfig, load_config
from fluxes.config.models import ConfigurationSettings
from fluxes.configurations.engine import HOLDING_FAMILIES, Occurrence, Stage, occurrences
from fluxes.configurations.evaluation import (
    AFTER,
    DEVELOPMENT,
    JUDGED,
    Market,
    SpecResult,
    evaluate,
    take,
)
from fluxes.configurations.render import (
    LIMITS,
    POSITIONS_COLUMNS,
    WARNING,
    occurrences_csv,
    positions_csv,
    report_lines,
)
from fluxes.configurations.spec import Spec, control_of, parse_spec, problems, set_problems
from fluxes.contradictions.engine import Rules
from fluxes.core.enums import Direction, EvidenceClass, Horizon, ScenarioStatus, ValidationStatus
from fluxes.core.errors import ContractViolationError
from fluxes.intelligence import fusion
from fluxes.intelligence.fusion import BOOK, PRICES, SIDES, BarFacts, FusionRow, FutureCell
from fluxes.multi_horizon.outcomes import CostAssumption, cost_assumption, horizons_from
from fluxes.multi_horizon.position import Outcome, outcome, risk_stop_ticks
from fluxes.validation.confluences import Verdict, Vocabulary, one_contract
from fluxes.validation.confluences_render import PRIVATE

ROOT = Path(__file__).resolve().parents[2]
S = 1_000_000_000
MINUTE = 60 * S
DAY = 86_400 * S
OPEN = 1_767_623_400_000_000_000  # 2026-01-05 14:30 UTC: the open of the day the test spec is written
WRITTEN = date(2026, 1, 5)
FINGERPRINT = "0123456789abcdef"
FIVE = "5 min"

UP = "structure/CASSURE_TENUE/HAUSSE"
DOWN = "structure/CASSURE_TENUE/BAISSE"
STACKED = "orderflow/DESEQUILIBRES_EMPILES/ACHAT"
SPEED = "orderflow/ACCELERATION_AGRESSIVE/ACHAT"
REJECTED_UP = "orderflow/CASSURE_REJETEE/HAUSSE"
BELOW = {"options_spot_zero_gamma": "AU_DESSOUS"}
ZONE = {"dimension": "intermarche_es_zero_gamma", "valeur": "DANS_LA_ZONE"}
BASE: dict[str, str] = {
    "periode": "MATINEE",
    "volatilite": "NORMALE",
    "tendance_volatilite": "STABLE",
    "directionnalite": "RANGE",
    "volume": "HABITUEL",
    "structure": "INDETERMINEE",
    "regime_structure": "ROTATIONNEL",
    "options_fraicheur": "OK",
    "options_spot_zero_gamma": "AU_DESSUS",
    "options_gex_vol": "NEGATIF",
    "options_gex_oi": "NEGATIF",
    "intermarche_correspondance": "OK",
    "intermarche_es_zero_gamma": "AU_DESSUS",
    "intermarche_es_majeur_positif": "AU_DESSUS",
    "intermarche_es_majeur_negatif": "AU_DESSUS",
}
BUY: dict[str, Any] = {
    "contexte": [{"dimension": "options_spot_zero_gamma", "valeur": "AU_DESSOUS"}],
    "declencheurs": [UP],
    "confirmations": {"requises": 1, "evenements": [STACKED, SPEED]},
    "fenetre_barres": 3,
    "invalidations": [REJECTED_UP],
}
SELL: dict[str, Any] = {
    "contexte": [{"dimension": "options_spot_zero_gamma", "valeur": "AU_DESSOUS"}],
    "declencheurs": [DOWN],
    "confirmations": {
        "requises": 1,
        "evenements": ["orderflow/DESEQUILIBRES_EMPILES/VENTE", "orderflow/ACCELERATION_AGRESSIVE/VENTE"],
    },
    "fenetre_barres": 3,
    "invalidations": ["orderflow/CASSURE_REJETEE/BAISSE"],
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
SHIPPED_SEALS = {
    "A-v1": "de581a2272883e6f",
    "B-v1": "802546376373bf7e",
    "C-v1": "e49c912dcc543c67",
    "D1-v1": "3fe1b492dd85aab1",
    "D2-v1": "bcca8707699ce61d",
    "E-v1": "43a0ec626a2e2b92",
    "F-v1": "c923edf9ecf6359a",
}
"""A published spec never changes: a new version is a new file (chapter 12)."""
SHIPPED_FINGERPRINT = "a5ac2a3f0e0be6e8"
"""Parameters of the engines the shipped specs were written for (bars of 60 s)."""


# ------------------------------------------------------------------------------------------------ helpers
@functools.cache
def config() -> FluxesConfig:
    return load_config()


@functools.cache
def rules() -> Rules:
    return Rules(config().contradictions)


@functools.cache
def vocabulary() -> Vocabulary:
    return cli._confluence_vocabulary(config())


@functools.cache
def families() -> dict[str, Horizon]:
    return {h.name: HOLDING_FAMILIES[h.family] for h in horizons_from(config().horizons)}


def costs(root: str) -> CostAssumption:
    spec = next(s for s in config().instruments.values() if s.root == root)
    return cost_assumption(config().costs, config().horizons, spec)


def raw_spec(**changes: Any) -> dict[str, Any]:
    raw: dict[str, Any] = {
        "formule": "configurations_v1",
        "id": "B",
        "version": 1,
        "famille": "B",
        "titre": "Cassure tenue dans un contexte gamma (test)",
        "ecrite_le": WRITTEN.isoformat(),
        "hypothese": "Une hypothèse écrite avant les séances qui la jugent.",
        "entrees": ["Structure et order flow"],
        "donnees_requises": ["Table de fusion"],
        "signal": "ES",
        "instrument": "MES",
        "barre_secondes": 60,
        "empreinte_moteurs": FINGERPRINT,
        "horizons_juges": [FIVE],
        "jours_evaluation": 5,
        "achat": BUY,
        "sortie": {"entree": "au marché", "stop": "stop de risque", "objectif": "sortie au temps"},
        "qualite": ["barres OK"],
        "jeu_de_test": "séances de développement",
        "jeu_de_validation": "séances après l'écriture",
        "resultats": "aucun",
        "limites": ["sortie au temps"],
    }
    raw.update(changes)
    return raw


def bar(
    minute: int,
    events: Iterable[str] = (),
    conditions: Mapping[str, str] | None = None,
    *,
    day: int = 0,
    degraded: Iterable[str] = (),
    incomplete: Iterable[str] = (),
    quality: str = "OK",
    symbol: str = "ESH6",
) -> BarFacts:
    start = OPEN + day * DAY + minute * MINUTE
    return BarFacts(
        symbol=symbol,
        instrument="ES",
        day=WRITTEN + timedelta(days=day),
        bar_start_ns=start,
        known_ns=start + MINUTE + S,
        known_label=f"j{day} m{minute}",
        bar_quality=quality,
        complete={need: need not in set(incomplete) for need in (PRICES, SIDES, BOOK)},
        stopped=(),
        costs="test",
        fingerprint=FINGERPRINT,
        conditions=tuple({**BASE, **(conditions or {})}.items()),
        events=frozenset(events),
        degraded_events=frozenset(degraded),
        options_events=frozenset(),
    )


def cell(move: int, status: str = "COMPLET") -> FutureCell:
    return FutureCell(status, move, max(move, 0), max(-move, 0))


def rows_of(facts: Iterable[BarFacts], move: int = 0) -> list[FusionRow]:
    return [FusionRow(f, {FIVE: cell(move)}) for f in facts]


def found(spec: Spec, *facts: BarFacts) -> list[Occurrence]:
    return occurrences(spec, rows_of(facts), rules(), families())


def market(rows: Sequence[FusionRow], stop: int | None = 197) -> Market:
    return Market(rows, one_contract(rows), costs("MES"), stop, SETTINGS)


def session(
    day: int,
    inside: int,
    outside: int = 0,
    *,
    inside_at: Sequence[int] = (5, 15, 25),
    outside_at: Sequence[int] = (10, 20, 30),
) -> list[FusionRow]:
    """40 bars: the configuration met in its context at ``inside_at`` (move ``inside``), out of its context at
    ``outside_at`` (move ``outside``), alternating +3 / -3 ticks elsewhere; the day shifts both by 0 to 2."""
    rows: list[FusionRow] = []
    for minute in range(40):
        if minute in inside_at:
            facts, move = bar(minute, [UP, STACKED], BELOW, day=day), inside + day % 3
        elif minute in outside_at:
            facts, move = bar(minute, [UP, STACKED], day=day), outside + day % 3
        else:
            facts, move = bar(minute, day=day), 3 if minute % 2 else -3
        rows.append(FusionRow(facts, {FIVE: cell(move)}))
    return rows


def run(specs: Sequence[Spec], rows: Sequence[FusionRow]) -> list[SpecResult]:
    markets = {"MES": market(rows)}
    found_ = {s.name: occurrences(s, markets["MES"].spec_rows(s), rules(), families()) for s in specs}
    return evaluate(specs, found_, {FIVE: 300 * S}, 5 * S, markets, SETTINGS)


# --------------------------------------------------------------------------------------------------- specs
def test_the_shipped_specs_are_accepted_sealed_and_written_for_the_current_engines() -> None:
    specs, refused = cli._read_specs(config())
    assert refused == []
    assert {s.name: s.seal[:16] for s in specs} == SHIPPED_SEALS, "une fiche publiée ne se modifie jamais"
    assert cli._engine_fingerprint(config(), 60) == SHIPPED_FINGERPRINT, (
        "les paramètres des moteurs ont changé : les fiches v1 ne lisent plus les nouvelles tables ; "
        "écrivez de nouvelles versions (jugées sur les séances qui suivent leur écriture)"
    )
    assert {s.fingerprint for s in specs} == {SHIPPED_FINGERPRINT}
    assert {s.name: s.control for s in specs} == {
        "A-v1": "D1",
        "B-v1": "E",
        "C-v1": None,
        "D1-v1": None,
        "D2-v1": None,
        "E-v1": "D2",
        "F-v1": "B",
    }
    mirror = {"HAUSSE": "BAISSE", "ACHAT": "VENTE", "BID": "ASK"}
    mirror |= {v: k for k, v in mirror.items()}

    def flipped(pattern: str) -> str:
        source, kind, sens = pattern.split("/")
        return f"{source}/{kind}/{mirror[sens]}"

    for spec in specs:
        assert (spec.written, spec.signal, spec.instrument, spec.bar_seconds) == (
            date(2026, 12, 9),
            "ES",
            "MES",
            60,
        )
        buy, sell = spec.blocks
        assert (buy.direction, sell.direction) == (Direction.LONG, Direction.SHORT)
        # options and regime states are the same for both directions: no direction is read from a GEX sign
        assert (buy.context, buy.recent, buy.required, buy.window) == (
            sell.context,
            sell.recent,
            sell.required,
            sell.window,
        )
        assert [flipped(t.pattern) for t in buy.triggers] == [t.pattern for t in sell.triggers]
        assert [flipped(c.pattern) for c in buy.confirmations] == [c.pattern for c in sell.confirmations]
    by_name = {s.name: s for s in specs}
    # the control of a family is the same configuration without what the family adds (chapter 6)
    assert by_name["E-v1"].blocks == tuple(replace(b, context=()) for b in by_name["B-v1"].blocks)
    assert by_name["D1-v1"].blocks[0].confirmations == by_name["A-v1"].blocks[0].confirmations


def test_a_spec_says_what_is_wrong_with_it() -> None:
    with pytest.raises(ValueError, match=r"champ\(s\) inconnu\(s\) : couleur"):
        parse_spec(raw_spec(couleur="bleu"))
    without = raw_spec()
    del without["hypothese"]
    with pytest.raises(ValueError, match=r"champ\(s\) manquant\(s\) : hypothese"):
        parse_spec(without)
    with pytest.raises(ValueError, match="seule configurations_v1 est connue"):
        parse_spec(raw_spec(formule="configurations_v0"))
    with pytest.raises(ValueError, match="AAAA-MM-JJ"):
        parse_spec(raw_spec(ecrite_le="hier"))
    with pytest.raises(ValueError, match=r"achat : champ\(s\) manquant\(s\) : fenetre_barres"):
        parse_spec(raw_spec(achat={k: v for k, v in BUY.items() if k != "fenetre_barres"}))

    def wrong(**changes: Any) -> list[str]:
        return problems(parse_spec(raw_spec(**changes)), vocabulary(), SETTINGS, rules())

    assert wrong() == []
    assert wrong(vente=SELL) == []
    assert wrong(id="G") == ["identifiant 'G' : une lettre de A à F, éventuellement suivie d'un chiffre"]
    assert wrong(famille="C") == ["famille 'C' : celle de l'identifiant (B)"]
    assert wrong(empreinte_moteurs="abc") == [
        "empreinte_moteurs : 16 caractères hexadécimaux (empreinte de la table de fusion)"
    ]
    assert wrong(barre_secondes=7) == ["barre_secondes 7 : doit diviser exactement une journée"]
    assert wrong(horizons_juges=[FIVE, "1 h", "2 h"]) == ["3 horizon(s) jugé(s) : de 1 à 2"]
    assert wrong(horizons_juges=[FIVE, FIVE]) == ["un horizon jugé deux fois"]
    assert wrong(horizons_juges=["3 min"])[0].startswith("horizon '3 min' inconnu (30 s, 1 min, 2 min")
    assert wrong(controle="B") == ["une fiche n'est pas son propre contrôle"]
    assert wrong(jours_evaluation=4) == ["jours_evaluation 4 : entre 5 et 120 séances"]
    assert wrong(achat=None) == ["ni « achat » ni « vente » : au moins un sens"]
    assert wrong(achat={**BUY, "fenetre_barres": 11}) == ["achat : fenetre_barres 11 : de 1 à 10"]
    assert wrong(achat={**BUY, "confirmations": {"requises": 3, "evenements": [STACKED, SPEED]}}) == [
        "achat : confirmations requises 3 : de 0 à 2"
    ]
    assert wrong(achat={**BUY, "declencheurs": ["structure/CASSURE_TENUE"]}) == [
        "achat : déclencheur structure/CASSURE_TENUE : sens obligatoire"
    ]
    assert "sens impossible pour ce genre (sens possibles : BAISSE, HAUSSE)" in " ".join(
        wrong(achat={**BUY, "declencheurs": ["orderflow/CASSURE_REJETEE/BID"]})
    )
    assert wrong(achat={**BUY, "confirmations": {"requises": 1, "evenements": [STACKED, STACKED]}}) == [
        f"achat : {STACKED} : à la fois déclencheur, confirmation ou invalidation, ou écrit deux fois"
    ]
    assert wrong(
        achat={**BUY, "contexte_recent": [{"dimension": "options_spot_zero_gamma", "valeur": "AU_NIVEAU"}]}
    ) == ["achat : deux conditions de contexte portent sur la même dimension"]
    # what config/contradictions.yaml declares to go with the other way is no trigger or confirmation of this
    # one, and no invalidation goes with the spec's own way
    assert wrong(achat={**BUY, "declencheurs": [DOWN]}) == [
        f"achat : déclencheur {DOWN} : supposé accompagner l'autre sens (config/contradictions.yaml)"
    ]
    assert wrong(achat={**BUY, "invalidations": ["orderflow/ABSORPTION_POTENTIELLE/BID"]}) == [
        "achat : invalidation orderflow/ABSORPTION_POTENTIELLE/BID : supposée accompagner le sens de la "
        "fiche (config/contradictions.yaml)"
    ]


def test_the_seal_follows_the_content_and_a_control_is_the_version_written_before() -> None:
    spec = parse_spec(raw_spec())
    assert spec.name == "B-v1"
    assert (
        parse_spec(raw_spec(hypothese="Une  hypothèse écrite\navant les séances qui la jugent.")).seal
        == spec.seal
    )
    assert parse_spec(raw_spec(jours_evaluation=6)).seal != spec.seal
    assert parse_spec(raw_spec(achat={**BUY, "fenetre_barres": 4})).seal != spec.seal
    e1 = replace(spec, config_id="E", family="E", blocks=tuple(replace(b, context=()) for b in spec.blocks))
    e2 = replace(e1, version=2, written=WRITTEN + timedelta(days=3))
    b = replace(spec, control="E")
    # a version of the control written after the spec never changes its judgement
    assert control_of(b, [b, e1, e2]) == e1
    assert control_of(replace(b, written=WRITTEN + timedelta(days=3)), [b, e1, e2]) == e2
    assert control_of(spec, [spec, e1]) is None
    assert set_problems([b, e1, e2]) == {}
    assert set_problems([b, e2]) == {
        "B-v1": ["contrôle E : aucune fiche acceptée écrite au plus tard le 2026-01-05"]
    }
    assert set_problems([b, replace(e1, instrument="ES")]) == {
        "B-v1": ["contrôle E-v1 : positions en ES, celles de la fiche en MES (résultats non comparables)"]
    }
    assert set_problems([e1, e1]) == {"E-v1": ["deux fiches de même identifiant et de même version"]}


# ----------------------------------------------------------------------------------------------- occurrences
def test_a_configuration_is_read_point_in_time_on_its_window() -> None:
    spec = parse_spec(raw_spec())
    (occ,) = found(spec, bar(0, [STACKED]), bar(1), bar(2, [UP], BELOW), bar(3, [SPEED]))
    assert occ.stage is Stage.DECLENCHEE
    assert occ.triggers == (UP,)
    assert occ.found == (f"{STACKED} (barre connue à j0 m0)",)
    assert occ.context.text == "contexte rempli : options_spot_zero_gamma = AU_DESSOUS"
    assert occ.confirmations.text == (
        "1 confirmation(s) sur 1 requise(s) dans les 3 dernière(s) barre(s) : "
        f"{STACKED} (barre connue à j0 m0)"
    )
    assert occ.invalidations.text == "aucune invalidation observée"
    s = occ.scenario
    assert (s.status, s.direction, s.confidence, s.configuration_id, s.horizon, s.instrument) == (
        ScenarioStatus.RESEARCH_ONLY,
        Direction.LONG,
        ValidationStatus.DRAFT,
        "B-v1",
        Horizon.SCALP,
        "MES",
    )
    assert s.scenario_id.startswith("B-v1:achat:")
    assert s.plan is None and s.validation_ref is None  # never a candidate: no spec is VALIDATED
    window = [(e.claim, e.classification) for e in s.evidence if "#fenetre-" in e.evidence_id]
    assert window == [(f"confirmation {STACKED} (fenêtre)", EvidenceClass.SUPPORTING)]
    # three bars before its trigger, a confirmation is out of a window of 3; after it, never read
    (late,) = found(spec, bar(0, [STACKED]), bar(1), bar(2), bar(3, [UP], BELOW), bar(4, [STACKED]))
    assert late.stage is Stage.NON_CONFIRMEE
    assert late.scenario.status is ScenarioStatus.WAIT
    assert late.confirmations.text == "0 confirmation(s) sur 1 requise(s) dans les 3 dernière(s) barre(s)"


def test_an_unknown_is_never_read_as_an_absence() -> None:
    spec = parse_spec(raw_spec())

    def one(*facts: BarFacts) -> Occurrence:
        (occ,) = found(spec, *facts)
        return occ

    missing = one(bar(0), bar(2, [UP], BELOW))  # the bar of 1 minute before is not in the table
    assert missing.stage is Stage.CONFIRMATION_INCONNUE
    assert missing.confirmations.text.endswith(f"absence inconnue : {STACKED}, {SPEED}")
    degraded = one(bar(0), bar(1, degraded=[STACKED]), bar(2, [UP], BELOW))
    assert degraded.stage is Stage.CONFIRMATION_INCONNUE
    assert degraded.confirmations.text.endswith(f"absence inconnue : {STACKED}")
    sides = one(bar(0), bar(1, incomplete=[SIDES]), bar(2, [UP], BELOW))
    assert sides.stage is Stage.CONFIRMATION_INCONNUE
    stale = one(bar(0, [STACKED]), bar(1, [UP], {**BELOW, "options_fraicheur": "PERIME"}))
    assert stale.stage is Stage.CONTEXTE_INCONNU
    assert stale.context.text == (
        "contexte inconnu : options_spot_zero_gamma = AU_DESSOUS : contexte options périmé : "
        "options_spot_zero_gamma inutilisable"
    )
    unsure = one(bar(0, [STACKED]), bar(1, [UP], BELOW, degraded=[REJECTED_UP]))
    assert unsure.stage is Stage.INVALIDATION_INCONNUE
    for occ in (missing, degraded, sides, stale, unsure):
        assert occ.scenario.status is ScenarioStatus.INSUFFICIENT_DATA
        assert any(
            e.classification in (EvidenceClass.INSUFFICIENT, EvidenceClass.INVALID)
            for e in occ.scenario.evidence
        )


def test_context_invalidations_and_both_directions() -> None:
    spec = parse_spec(raw_spec(vente=SELL))
    (outside,) = found(spec, bar(0, [STACKED]), bar(1, [UP]))
    assert outside.stage is Stage.HORS_CONTEXTE and outside.without_context
    assert outside.scenario.status is ScenarioStatus.NO_TRADE
    assert outside.context.text == "contexte non rempli : options_spot_zero_gamma = AU_DESSUS"
    (both,) = found(spec, bar(0, [STACKED]), bar(1, [UP, REJECTED_UP]))
    assert both.stage is Stage.HORS_CONTEXTE and not both.without_context
    (invalid,) = found(spec, bar(0, [STACKED]), bar(1, [UP, REJECTED_UP], BELOW))
    assert invalid.stage is Stage.INVALIDEE
    assert invalid.scenario.status is ScenarioStatus.CONTRADICTORY
    assert invalid.scenario.supporting and invalid.scenario.contradicting
    assert (
        invalid.invalidations.text
        == f"invalidation observée : événement {REJECTED_UP} (observé : {REJECTED_UP})"
    )
    pair = found(spec, bar(0, [STACKED]), bar(1, [UP, DOWN], BELOW))
    assert [(o.block.side, o.stage) for o in pair] == [("achat", Stage.DEUX_SENS), ("vente", Stage.DEUX_SENS)]
    assert {o.scenario.status for o in pair} == {ScenarioStatus.NO_TRADE}
    assert found(spec, bar(0, degraded=[UP])) == []  # a trigger on degraded data is no trigger


def test_a_recent_context_is_one_state_seen_on_the_window() -> None:
    spec = parse_spec(raw_spec(achat={**BUY, "contexte": [], "contexte_recent": [ZONE]}))
    zone = {"intermarche_es_zero_gamma": "DANS_LA_ZONE"}
    (seen,) = found(spec, bar(0, conditions=zone), bar(1), bar(2, [UP, STACKED]))
    assert seen.stage is Stage.DECLENCHEE
    assert (
        seen.context.text
        == "contexte récent : intermarche_es_zero_gamma = DANS_LA_ZONE à la barre connue à j0 m0"
    )
    (gone,) = found(spec, bar(0, conditions=zone), bar(1), bar(2), bar(3, [UP, STACKED]))
    assert gone.stage is Stage.HORS_CONTEXTE
    (rejected,) = found(
        spec, bar(0, conditions={"intermarche_correspondance": "REJETE"}), bar(1), bar(2, [UP, STACKED])
    )
    assert rejected.stage is Stage.CONTEXTE_INCONNU
    assert rejected.scenario.status is ScenarioStatus.INSUFFICIENT_DATA


# ------------------------------------------------------------------------------------------------ positions
def test_the_risk_stop_and_the_result_of_a_position() -> None:
    mes = costs("MES")
    assert risk_stop_ticks(mes, Decimal(250)) == 197
    assert (mes.net_usd(-197), mes.net_usd(-198)) == (Decimal("-249.77"), Decimal("-251.02"))
    assert risk_stop_ticks(costs("ES"), Decimal(250)) == 17
    with pytest.raises(ContractViolationError, match="inférieur aux coûts"):
        risk_stop_ticks(mes, Decimal(1))
    window = FutureCell("COMPLET", 8, 12, 5)
    assert outcome(window, Direction.LONG, mes, 197) == Outcome(mes.net_usd(8), False, 12, 5)
    assert outcome(window, Direction.SHORT, mes, 197) == Outcome(mes.net_usd(-8), False, 5, 12)
    # the adverse excursion reached the stop: out at the stop, whatever came after (pessimistic reading)
    reached = FutureCell("COMPLET", 30, 40, 197)
    assert outcome(reached, Direction.LONG, mes, 197) == Outcome(Decimal("-249.77"), True, 40, 197)
    assert outcome(reached, Direction.LONG, mes, None) == Outcome(mes.net_usd(30), False, 40, 197)
    assert outcome(reached, Direction.SHORT, mes, 197) == Outcome(mes.net_usd(-30), False, 197, 40)
    assert outcome(FutureCell("INCOMPLET"), Direction.LONG, mes, 197) is None
    assert outcome(FutureCell("HORS_SEANCE"), Direction.SHORT, mes, 197) is None


def test_one_position_at_a_time_on_the_bars_of_the_spec() -> None:
    spec = parse_spec(raw_spec())
    status = {0: "COMPLET", 3: "COMPLET", 6: "INCOMPLET", 12: "HORS_SEANCE", 13: "COMPLET"}
    rows = [
        FusionRow(bar(m, [UP, STACKED], BELOW), {FIVE: cell(4, s), "fin de séance": cell(4)})
        for m, s in status.items()
    ]
    rows.append(
        FusionRow(bar(20, [UP, STACKED], BELOW, quality="DEGRADE"), {FIVE: cell(4), "fin de séance": cell(4)})
    )
    rows.append(
        FusionRow(bar(21, [UP, STACKED], BELOW, symbol="ESM6"), {FIVE: cell(4), "fin de séance": cell(4)})
    )
    other = replace(bar(22, [UP, STACKED], BELOW), fingerprint="f" * 16)
    rows.append(FusionRow(other, {FIVE: cell(4), "fin de séance": cell(4)}))
    m = market(rows)
    assert len(m.spec_rows(spec)) == 6  # one contract a day, the spec's fingerprint
    found_ = occurrences(spec, m.spec_rows(spec), rules(), families())
    eligible = [o for o in found_ if m.eligible(o.row)]
    five = take(eligible, FIVE, 300 * S, 5 * S, m)
    assert [(p.occurrence.facts.known_label, p.result is None) for p in five.positions] == [
        ("j0 m0", False),
        ("j0 m6", True),  # data missing in its window: the position was open, its result is unknown
        ("j0 m13", False),
    ]
    assert (five.busy, five.after_close) == (1, 1)
    # mean of every eligible bar of the day with a result, in the direction: here three bars moving 4 ticks
    assert five.positions[0].reference == mes_net(4)
    day = take(eligible, "fin de séance", None, 5 * S, m)
    assert (len(day.positions), day.busy, day.after_close) == (1, 4, 0)


def mes_net(move: int) -> Decimal:
    return costs("MES").net_usd(move)


# ------------------------------------------------------------------------------------------------- verdicts
def test_a_planted_effect_is_found_out_of_sample_never_on_the_development_days() -> None:
    spec = parse_spec(raw_spec())
    rows = [r for d in range(-2, 1) for r in session(d, inside=-30)]  # up to the day it was written
    rows += [r for d in range(1, 6) for r in session(d, inside=20)]
    rows += [r for d in range(6, 8) for r in session(d, inside=-30)]  # after its judged days: counted only
    (result,) = run([spec], rows)
    (j,) = result.judgements
    assert j.verdict is Verdict.SUPERIEURE_HORS_ECHANTILLON
    assert j.days == tuple(WRITTEN + timedelta(days=d) for d in range(1, 6))
    assert j.later_days == 2
    assert (j.positions.n, j.positions.days) == (15, 5)
    assert [(c.name, c.group.n) for c in j.comparisons] == [("référence", 15), ("sans contexte", 15)]
    assert j.p_value == j.adjusted_p == pytest.approx(1 / 1000)
    assert j.family == 1
    assert j.interval is not None and 0 < j.interval[0] <= j.positions.mean <= j.interval[1]
    descriptions = {(d.sample, d.horizon): d for d in result.descriptions}
    development, judged = descriptions[(DEVELOPMENT, FIVE)], descriptions[(JUDGED, FIVE)]
    assert (development.days, development.stats.n, judged.days, judged.stats.n) == (3, 9, 5, 15)
    assert development.stats.expectancy is not None and development.stats.expectancy < 0
    assert judged.stats.expectancy is not None and judged.stats.expectancy > 0
    assert (judged.long_n, judged.short_n, judged.stopped, judged.incomplete) == (15, 0, 0, 0)
    assert (
        result.stages[DEVELOPMENT][Stage.DECLENCHEE] == result.stages[DEVELOPMENT][Stage.HORS_CONTEXTE] == 9
    )
    assert result.stages[AFTER][Stage.DECLENCHEE] == 21
    assert (result.bars, result.sessions) == (400, 10)
    again = run([spec], rows)[0].judgements[0]
    assert (again.p_value, again.interval) == (j.p_value, j.interval)  # seeded: reproducible


def test_no_superiority_without_a_real_difference() -> None:
    spec = parse_spec(raw_spec())

    def judged(inside: int, outside: int) -> Any:
        rows = [r for d in range(1, 6) for r in session(d, inside, outside)]
        return run([spec], rows)[0].judgements[0]

    assert judged(-5, 0).verdict is Verdict.NON_SUPERIEURE  # worse than the rest of its sessions
    # better than the rest of its sessions, but no better without its context: the context adds nothing
    same = judged(20, 20)
    assert same.verdict is Verdict.NON_SUPERIEURE
    reference, without = same.comparisons
    assert reference.p_value == pytest.approx(1 / 1000)
    assert without.p_value == 1.0 and without.difference == 0.0
    # the full model is not assumed better: a configuration that does no better than its control fails
    plain = parse_spec(raw_spec(achat={**BUY, "contexte": []}))
    twin = replace(plain, config_id="E", family="E")
    rows = [r for d in range(1, 6) for r in session(d, 20, 20)]
    (alone,) = run([plain], rows)
    assert alone.judgements[0].verdict is Verdict.SUPERIEURE_HORS_ECHANTILLON
    with_control, control = run([replace(plain, control="E"), twin], rows)
    assert [c.name for c in with_control.judgements[0].comparisons] == ["référence", "contrôle E-v1"]
    assert with_control.judgements[0].verdict is Verdict.NON_SUPERIEURE
    assert control.judgements[0].verdict is Verdict.SUPERIEURE_HORS_ECHANTILLON
    assert {j.family for r in (with_control, control) for j in r.judgements} == {2}  # Holm over both


def test_too_few_sessions_or_positions_conclude_nothing() -> None:
    spec = parse_spec(raw_spec())
    early = run([spec], [r for d in range(1, 4) for r in session(d, 20)])[0].judgements[0]
    assert early.verdict is Verdict.EN_ATTENTE
    assert early.reasons == ("3 séance(s) jugeable(s) après l'écriture sur les 5 fixées dans la fiche",)
    assert early.p_value is None and early.adjusted_p is None
    rows = [r for d in range(1, 6) for r in session(d, 20, inside_at=(5,), outside_at=(10,))]
    sparse = run([spec], rows)[0].judgements[0]
    assert sparse.verdict is Verdict.ECHANTILLON_INSUFFISANT
    assert sparse.reasons == (
        "5 position(s) (minimum 10)",
        "groupe sans contexte : 5 position(s) (minimum 10)",
    )


# ---------------------------------------------------------------------------------------------- outputs
def test_the_report_and_the_spreadsheets() -> None:
    spec = parse_spec(raw_spec())
    rows = [r for d in range(0, 6) for r in session(d, 20)]
    m = market(rows)
    found_ = {spec.name: occurrences(spec, m.spec_rows(spec), rules(), families())}
    results = evaluate([spec], found_, {FIVE: 300 * S}, 5 * S, {"MES": m}, SETTINGS)
    refused = ["research/specs/G/v1.yaml : identifiant 'G' : une lettre de A à F"]
    lines = report_lines(results, SETTINGS, "1 fichier(s), 240 barre(s)", {"MES": m}, refused)
    text = "\n".join(lines)
    assert lines[0] == (
        "Configurations v1 (configurations_v1, docs/formulas/configurations_v1.md) : 1 fiche(s) évaluée(s)."
    )
    assert "stop de risque à 197 ticks de l'entrée, soit -249,77 $ coûts compris" in text
    assert "Fiches refusées (non évaluées) :\n  - research/specs/G/v1.yaml" in text
    assert "    Barres lues : 240 barre(s) ES de la séance régulière sur 6 séance(s)" in text
    assert (
        "    Occurrences (développement) : 6 — déclenchée (configuration réunie) 3, hors contexte 3" in text
    )
    assert "    Horizon jugé 5 min : SUPÉRIEURE HORS ÉCHANTILLON" in text
    assert LIMITS in lines and WARNING in lines and lines[-1] == PRIVATE
    positions = list(csv.reader(io.StringIO(positions_csv(results)), delimiter=";"))
    assert positions[0] == list(POSITIONS_COLUMNS)
    assert [row[:5] for row in positions[1:]] == [
        ["B-v1", DEVELOPMENT, FIVE, "1", "3"],
        ["B-v1", JUDGED, FIVE, "5", "15"],
    ]
    journal = list(
        csv.reader(
            io.StringIO(
                occurrences_csv(results[0].occurrences, [FIVE], {"MES": m}, ["options_spot_zero_gamma"])
            ),
            delimiter=";",
        )
    )
    assert journal[0][-2:] == ["options_spot_zero_gamma", "net_seule_5 min"]
    assert len(journal) == 1 + 36
    assert journal[1][:8] == [
        "B-v1",
        "achat",
        "2026-01-05",
        "j0 m5",
        "ESH6",
        "OK",
        "DECLENCHEE",
        "RESEARCH_ONLY",
    ]
    assert journal[1][-2:] == ["AU_DESSOUS", "21,48"]  # 20 ticks: 18 after slippage, 22,50 $ - 1,02 $


# ---------------------------------------------------------------------------------------------- command
@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copytree(ROOT / "research" / "specs", tmp_path / "research" / "specs")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def write_table(path: Path, rows: Iterable[FusionRow]) -> None:
    dimensions = tuple(BASE)
    horizons = [h.name for h in horizons_from(config().horizons)]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        handle.write(fusion.csv_line(fusion.header(dimensions, horizons)))
        for row in rows:
            full = FusionRow(row.facts, {h: row.futures.get(h, cell(0)) for h in horizons})
            handle.write(fusion.csv_line(fusion.row_cells(full, dimensions, horizons)))


def shipped_rows(fingerprint: str) -> list[FusionRow]:
    """Two sessions around the day the shipped specs were written, with initiatives of buyers (D2)."""
    out: list[FusionRow] = []
    for when in (date(2026, 12, 8), date(2026, 12, 10)):
        offset = (when - WRITTEN).days
        for minute in range(30):
            events = [STACKED, SPEED] if minute % 10 == 5 else []
            facts = replace(bar(minute, events, day=offset), fingerprint=fingerprint, symbol="ESZ6")
            out.append(FusionRow(facts, {FIVE: cell(2)}))
    return out


def test_the_command_lists_and_evaluates_the_specs(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["configurations", "lister"]) == 0
    out = capsys.readouterr().out
    assert "7 fiche(s) acceptée(s), 0 refus" in out
    assert out.count("Empreinte des moteurs : celle de votre configuration actuelle.") == 7
    assert cli.main(["configurations", "evaluer"]) == 1
    assert "Aucune table de fusion dans " in capsys.readouterr().out
    tables = project / "reports" / "resultats"
    write_table(tables / "fusion_rejeu_tout.csv", shipped_rows(SHIPPED_FINGERPRINT))
    assert cli.main(["configurations", "evaluer"]) == 0
    out = capsys.readouterr().out
    assert out.count("    Barres lues : 60 barre(s) ES de la séance régulière sur 2 séance(s)") == 7
    assert "D2-v1 — Order flow seul : initiative agressive confirmée" in out
    assert "    Occurrences (développement) : 3 — déclenchée (configuration réunie) 3" in out
    assert out.count("EN ATTENTE") == 14  # 7 specs, 2 judged horizons each: 1 session after the writing
    written = sorted(p.name.split("_")[0] for p in (project / "reports" / "configurations").iterdir())
    assert written == ["configurations", "occurrences", "positions"]
    other = tables / "autre.csv"
    write_table(other, shipped_rows("f" * 16))
    assert cli.main(["configurations", "evaluer", "--sans-fichier", "--tables", str(other)]) == 0
    out = capsys.readouterr().out
    assert (
        out.count(
            f"aucune barre ES des tables n'a l'empreinte des moteurs de la fiche ({SHIPPED_FINGERPRINT})"
        )
        == 7
    )


def test_a_spec_out_of_place_or_whose_control_is_refused_is_refused(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    specs = project / "research" / "specs"
    (specs / "G").mkdir()
    shutil.copy(specs / "B" / "v1.yaml", specs / "G" / "v1.yaml")
    shutil.copy(specs / "D2" / "v1.yaml", specs / "D2" / "v2.yaml")
    (specs / "E" / "v1.yaml").write_text("formule: configurations_v1\nid: E\n", encoding="utf-8")
    assert cli.main(["configurations", "lister"]) == 1
    out = capsys.readouterr().out
    assert "research/specs/G/v1.yaml : identifiant 'B' rangé dans le dossier G" in out
    assert "research/specs/D2/v2.yaml : version 1 dans le fichier v2.yaml" in out
    assert "research/specs/E/v1.yaml : champ(s) manquant(s) : version, famille" in out
    # B's control is refused, so B is; then F, whose control is B
    assert "B-v1 : contrôle E : aucune fiche acceptée écrite au plus tard le 2026-12-09" in out
    assert "F-v1 : contrôle B : aucune fiche acceptée écrite au plus tard le 2026-12-09" in out
    assert "4 fiche(s) acceptée(s), 5 refus" in out
