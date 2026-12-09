"""Contradictions engine v1 (docs/formulas/contradictions_v1.md): the six examples of chapter 6, the five
classes of evidence with their reasons, and the verdicts that block a hypothesis."""

from __future__ import annotations

import csv
import io
import shutil
from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fluxes import cli
from fluxes.config.loader import FluxesConfig, load_config
from fluxes.config.models import ContradictionSettings
from fluxes.contracts.scenario import Scenario
from fluxes.contradictions.engine import (
    MARKET_RULES,
    Assessment,
    Check,
    CheckStatus,
    Hypothesis,
    Rule,
    Rules,
    Severity,
    Verdict,
    assess,
    market_checks,
)
from fluxes.contradictions.render import checks_csv, summarize, summary_lines
from fluxes.core.enums import Direction, EvidenceClass, ScenarioStatus
from fluxes.core.errors import ContractViolationError
from fluxes.intelligence import fusion
from fluxes.intelligence.fusion import BOOK, PRICES, SIDES, BarFacts, FusionRow, FutureCell
from fluxes.validation.confluences import EventCondition, StateCondition

RTH = 1_764_772_200_000_000_000  # 2025-12-03 14:30 UTC: any bar start will do
MINUTE = 60_000_000_000
DAY = 86_400_000_000_000
ROOT = Path(__file__).resolve().parents[2]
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
    "options_niveaux_majeurs": "ENTRE_LES_DEUX",
    "options_gex_vol": "NEGATIF",
    "options_gex_oi": "NEGATIF",
    "options_dex": "POSITIF",
    "intermarche_correspondance": "OK",
    "intermarche_es_zero_gamma": "AU_DESSUS",
}
GAMMA_EXPANSION = {
    "options_gex_oi": "POSITIF",
    "options_gex_vol": "POSITIF",
    "tendance_volatilite": "EXPANSION",
    "directionnalite": "DIRECTIONNEL",
}


@pytest.fixture(scope="module")
def cfg() -> FluxesConfig:
    return load_config()


@pytest.fixture(scope="module")
def rules(cfg: FluxesConfig) -> Rules:
    return Rules(cfg.contradictions)


def bar(
    conditions: Mapping[str, str] | None = None,
    events: Iterable[str] = (),
    *,
    degraded: Iterable[str] = (),
    incomplete: Iterable[str] = (),
    stopped: Iterable[str] = (),
) -> BarFacts:
    values = {**BASE, **(conditions or {})}
    return BarFacts(
        symbol="ESZ6",
        instrument="ES",
        day=date(2025, 12, 3),
        bar_start_ns=RTH,
        known_ns=RTH + 61_000_000_000,
        known_label="15:31:01 Paris",
        bar_quality="OK",
        complete={need: need not in set(incomplete) for need in (PRICES, SIDES, BOOK)},
        stopped=tuple(stopped),
        costs="test",
        fingerprint="0" * 16,
        conditions=tuple(values.items()),
        events=frozenset(events),
        degraded_events=frozenset(degraded),
        options_events=frozenset(),
    )


def check_of(checks: Iterable[Check], rule: Rule) -> Check:
    (found,) = [c for c in checks if c.rule is rule]
    return found


def hypothesis(
    direction: Direction = Direction.LONG,
    conditions: Mapping[str, str] | None = None,
    confirmations: Iterable[str] = (),
    min_confirmations: int = 0,
    invalidations: Iterable[str | tuple[str, str]] = (),
    triggers: Iterable[str] = (),
) -> Hypothesis:
    def event(pattern: str) -> EventCondition:
        source, kind, *sens = pattern.split("/")
        return EventCondition(source, kind, sens[0] if sens else None)

    return Hypothesis(
        "H-TEST",
        direction,
        tuple(StateCondition(d, v) for d, v in (conditions or {}).items()),
        tuple(event(p) for p in confirmations),
        min_confirmations,
        tuple(StateCondition(*i) if isinstance(i, tuple) else event(i) for i in invalidations),
        tuple(event(p) for p in triggers),
    )


def classes(a: Assessment) -> dict[str, EvidenceClass]:
    return {e.claim: e.classification for e in a.evidence}


def severities(a: Assessment) -> list[tuple[Rule, Severity]]:
    return [(c.rule, s) for c, s in a.contradictions]


# ================================================================================ rules of the config
def test_the_shipped_rules_load_and_unknown_or_options_directions_are_refused(cfg: FluxesConfig) -> None:
    rules = Rules(cfg.contradictions)
    assert rules.event_direction("orderflow/ACCELERATION_AGRESSIVE/VENTE") is Direction.SHORT
    assert rules.event_direction("orderflow/CASSURE_REJETEE/HAUSSE") is Direction.SHORT
    assert rules.event_direction("orderflow/INSTABILITE_LIQUIDITE/BID") is None  # points nowhere
    assert rules.state_direction("structure", "HAUSSIERE") is Direction.LONG
    raw: dict[str, Any] = cfg.contradictions.model_dump()

    def refused(**changes: Any) -> None:
        with pytest.raises(ContractViolationError):
            Rules(ContradictionSettings.model_validate({**raw, **changes}))

    refused(alignement={"orderflow/INCONNU": {"ACHAT": "HAUSSE"}})
    refused(alignement={"orderflow/ACCELERATION_AGRESSIVE": {"HAUT": "HAUSSE"}})
    refused(alignement={"options_gex_vol": {"POSITIF": "HAUSSE"}})  # no direction from the GEX sign
    refused(alignement={"orderflow/CONTINUATION": {"BID": "BAISSE"}})  # read by a rule: counted once
    refused(gamma_positif={"directionnalite": "RANGE"})
    refused(expansion_directionnelle={"options_gex_vol": "POSITIF"})
    with pytest.raises(ValidationError):
        ContradictionSettings.model_validate({**raw, "alignement": {"structure": {"HAUSSIERE": "MONTE"}}})
    with pytest.raises(ValidationError):
        ContradictionSettings.model_validate({**raw, "status": "VALIDATED"})


# ================================================================================ the six examples
def test_example_1_positive_gamma_context_but_strong_directional_expansion(rules: Rules) -> None:
    check = check_of(market_checks(bar(GAMMA_EXPANSION), rules), Rule.GAMMA_POSITIF_EXPANSION)
    assert check.status is CheckStatus.PRESENTE
    (found,) = check.contradictions
    assert (found.engines, found.against) == (frozenset({"options"}), Direction.NONE)
    assert "jamais une preuve" in found.text and "options_gex_oi = POSITIF" in found.items
    calm = check_of(
        market_checks(bar({**GAMMA_EXPANSION, "options_gex_vol": "NEGATIF"}), rules),
        Rule.GAMMA_POSITIF_EXPANSION,
    )
    assert calm.status is CheckStatus.ABSENTE and "options_gex_vol = NEGATIF" in calm.reason
    unknown = check_of(
        market_checks(bar({**GAMMA_EXPANSION, "tendance_volatilite": "INDETERMINE"}), rules),
        Rule.GAMMA_POSITIF_EXPANSION,
    )
    assert unknown.status is CheckStatus.NON_EVALUABLE and "tendance_volatilite INDETERMINE" in unknown.reason
    decided = check_of(  # no positive gamma: the unknown volatility does not matter
        market_checks(bar({"tendance_volatilite": "INDETERMINE"}), rules), Rule.GAMMA_POSITIF_EXPANSION
    )
    assert decided.status is CheckStatus.ABSENTE
    stale = check_of(
        market_checks(bar({**GAMMA_EXPANSION, "options_fraicheur": "PERIME"}), rules),
        Rule.GAMMA_POSITIF_EXPANSION,
    )
    assert stale.status is CheckStatus.NON_EVALUABLE and "non utilisable" in stale.reason


def test_examples_2_3_and_5_read_the_order_flow_facts(rules: Rules) -> None:
    events = (
        "orderflow/DELTA_SANS_PROGRESSION/ACHAT",
        "orderflow/CONTINUATION/BID",
        "orderflow/PRESSION_SANS_REACTION/ASK",
    )
    checks = market_checks(bar(events=events), rules)
    delta = check_of(checks, Rule.DELTA_SANS_PROGRESSION)
    absorption = check_of(checks, Rule.ABSORPTION_PUIS_POURSUITE)
    pressure = check_of(checks, Rule.PRESSION_SANS_REACTION)
    assert [c.status for c in (delta, absorption, pressure)] == [CheckStatus.PRESENTE] * 3
    assert delta.contradictions[0].against is Direction.LONG and "pas monté" in delta.reason
    assert absorption.contradictions[0].against is Direction.LONG  # the bid absorption pointed up
    assert "ventes agressives ont continué" in absorption.reason
    assert pressure.contradictions[0].against is Direction.SHORT and "côté ask" in pressure.reason
    quiet = market_checks(bar(), rules)
    for rule in (Rule.DELTA_SANS_PROGRESSION, Rule.ABSORPTION_PUIS_POURSUITE, Rule.PRESSION_SANS_REACTION):
        assert check_of(quiet, rule).status is CheckStatus.ABSENTE
    no_sides = market_checks(bar(incomplete=(SIDES, BOOK)), rules)
    assert check_of(no_sides, Rule.DELTA_SANS_PROGRESSION).status is CheckStatus.NON_EVALUABLE
    assert "« agresseur » incomplètes" in check_of(no_sides, Rule.DELTA_SANS_PROGRESSION).reason
    assert check_of(no_sides, Rule.PRESSION_SANS_REACTION).status is CheckStatus.NON_EVALUABLE
    assert check_of(no_sides, Rule.ABSORPTION_PUIS_POURSUITE).status is CheckStatus.ABSENTE  # needs prices
    degraded = check_of(
        market_checks(bar(degraded=("orderflow/CONTINUATION/ASK",)), rules), Rule.ABSORPTION_PUIS_POURSUITE
    )
    assert degraded.status is CheckStatus.NON_EVALUABLE and "dégradées" in degraded.reason
    stopped = market_checks(bar(stopped=("orderflow",)), rules)
    assert check_of(stopped, Rule.DELTA_SANS_PROGRESSION).status is CheckStatus.NON_EVALUABLE


def test_example_4_options_context_in_favour_but_order_flow_against(rules: Rules) -> None:
    rests_on_both = hypothesis(
        conditions={"options_spot_zero_gamma": "AU_DESSUS"},
        confirmations=("orderflow/ACCELERATION_AGRESSIVE/ACHAT",),
    )
    facts = bar(events=("orderflow/TRAVERSEE_AGRESSIVE/VENTE",))
    a = assess(rests_on_both, facts, rules)
    assert (Rule.OPTIONS_CONTRE_FLUX, Severity.MAJEURE) in severities(a)
    assert classes(a)["condition options_spot_zero_gamma = AU_DESSUS"] is EvidenceClass.SUPPORTING
    assert classes(a)["observation orderflow/TRAVERSEE_AGRESSIVE/VENTE"] is EvidenceClass.CONTRADICTING
    assert (a.verdict, a.blocked, a.status) == (Verdict.CONTRADICTOIRE, True, ScenarioStatus.CONTRADICTORY)
    (major,) = a.major
    assert "options_spot_zero_gamma = AU_DESSUS" in major.text
    options_only = assess(hypothesis(conditions={"options_spot_zero_gamma": "AU_DESSUS"}), facts, rules)
    assert (Rule.OPTIONS_CONTRE_FLUX, Severity.MINEURE) in severities(options_only)  # shown, not blocking
    assert options_only.verdict is Verdict.SANS_CONTRADICTION_MAJEURE


def test_example_6_stale_options_while_the_futures_is_live(rules: Rules) -> None:
    stale = check_of(market_checks(bar({"options_fraicheur": "PERIME"}), rules), Rule.OPTIONS_PERIMEES)
    assert stale.status is CheckStatus.PRESENTE and "flux ES de la barre est complet" in stale.reason
    absent = check_of(market_checks(bar({"options_fraicheur": "ABSENTE"}), rules), Rule.OPTIONS_PERIMEES)
    assert absent.status is CheckStatus.ABSENTE and "aucune donnée options" in absent.reason
    rejected = check_of(
        market_checks(bar({"intermarche_correspondance": "REJETE"}), rules), Rule.CORRESPONDANCE_REJETEE
    )
    assert rejected.status is CheckStatus.PRESENTE
    a = assess(hypothesis(conditions={"options_dex": "POSITIF"}), bar({"options_fraicheur": "PERIME"}), rules)
    assert classes(a)["condition options_dex = POSITIF"] is EvidenceClass.INVALID
    assert a.verdict is Verdict.INVALIDE and a.status is ScenarioStatus.INSUFFICIENT_DATA
    assert any("périmé" in r for r in a.reasons)
    levels = assess(
        hypothesis(conditions={"intermarche_es_zero_gamma": "AU_DESSUS"}),
        bar({"intermarche_correspondance": "REJETE"}),
        rules,
    )
    assert levels.verdict is Verdict.INVALIDE


# ================================================================================ evidence and verdicts
def test_every_class_of_evidence_comes_with_its_reason(rules: Rules) -> None:
    h = hypothesis(
        conditions={"structure": "HAUSSIERE", "options_dex": "POSITIF"},
        confirmations=("orderflow/ACCELERATION_AGRESSIVE/ACHAT", "orderflow/PRESSION_CARNET/BID"),
        min_confirmations=1,
    )
    facts = bar(
        {"structure": "HAUSSIERE", "options_fraicheur": "PERIME"},
        events=("orderflow/TRAVERSEE_AGRESSIVE/VENTE",),
        incomplete=(BOOK,),
    )
    a = assess(h, facts, rules)
    c = classes(a)
    assert c["condition structure = HAUSSIERE"] is EvidenceClass.SUPPORTING
    assert c["condition options_dex = POSITIF"] is EvidenceClass.INVALID
    assert c["confirmation orderflow/ACCELERATION_AGRESSIVE/ACHAT"] is EvidenceClass.NEUTRAL
    assert c["confirmation orderflow/PRESSION_CARNET/BID"] is EvidenceClass.INSUFFICIENT
    assert c["observation orderflow/TRAVERSEE_AGRESSIVE/VENTE"] is EvidenceClass.CONTRADICTING
    assert set(c.values()) == set(EvidenceClass)
    assert all(e.reason for e in a.evidence)
    for e in a.evidence:
        if e.classification in (EvidenceClass.SUPPORTING, EvidenceClass.CONTRADICTING):
            assert e.metrics and all(m.formula_id for m in e.metrics)
    assert a.verdict is Verdict.INVALIDE  # stale data comes first, the other reasons are kept
    assert any("contradiction majeure" in r for r in a.reasons)


def test_a_major_contradiction_blocks_and_a_minor_one_is_shown(rules: Rules) -> None:
    order_flow_only = hypothesis(
        confirmations=("orderflow/ACCELERATION_AGRESSIVE/ACHAT",), min_confirmations=1
    )
    quiet_conditions = {**GAMMA_EXPANSION, "structure": "BAISSIERE"}
    facts = bar(quiet_conditions, events=("orderflow/ACCELERATION_AGRESSIVE/ACHAT",))
    a = assess(order_flow_only, facts, rules)
    assert set(severities(a)) == {
        (Rule.DESACCORD, Severity.MINEURE),  # structure: an engine it does not rest on
        (Rule.GAMMA_POSITIF_EXPANSION, Severity.MINEURE),  # contradicts the options reading only
    }
    assert classes(a)["contrôle GAMMA_POSITIF_EXPANSION"] is EvidenceClass.NEUTRAL
    assert (a.verdict, a.blocked, a.status) == (
        Verdict.SANS_CONTRADICTION_MAJEURE,
        False,
        ScenarioStatus.RESEARCH_ONLY,
    )
    assert "NON VALIDÉ STATISTIQUEMENT" in a.reasons[-1]
    stuck = bar(quiet_conditions, events=(*facts.events, "orderflow/DELTA_SANS_PROGRESSION/ACHAT"))
    blocked = assess(order_flow_only, stuck, rules)
    assert (Rule.DELTA_SANS_PROGRESSION, Severity.MAJEURE) in severities(blocked)
    assert blocked.verdict is Verdict.CONTRADICTOIRE and blocked.status is ScenarioStatus.CONTRADICTORY
    short = hypothesis(Direction.SHORT, confirmations=("orderflow/ACCELERATION_AGRESSIVE/VENTE",))
    other_way = assess(short, stuck, rules)
    assert (Rule.DELTA_SANS_PROGRESSION, Severity.MINEURE) in severities(other_way)
    neutral = [e for e in other_way.evidence if e.claim == "contrôle DELTA_SANS_PROGRESSION"]
    assert neutral[0].classification is EvidenceClass.NEUTRAL and "pas le sens" in neutral[0].reason


def test_missing_or_unverifiable_data_is_insufficient(rules: Rules) -> None:
    on_options = hypothesis(conditions={"options_spot_zero_gamma": "AU_DESSUS"})
    unverifiable = assess(on_options, bar({**GAMMA_EXPANSION, "tendance_volatilite": "INDETERMINE"}), rules)
    assert unverifiable.verdict is Verdict.DONNEES_INSUFFISANTES
    assert any("non vérifiable" in r for r in unverifiable.reasons)
    on_structure = hypothesis(conditions={"structure": "HAUSSIERE"})
    unknown = assess(on_structure, bar({"structure": "INDETERMINE"}), rules)
    assert unknown.verdict is Verdict.DONNEES_INSUFFISANTES
    stopped = assess(on_structure, bar({"structure": "HAUSSIERE"}, stopped=("structure",)), rules)
    assert classes(stopped)["condition structure = HAUSSIERE"] is EvidenceClass.INSUFFICIENT
    assert any("arrêté" in r for r in stopped.reasons)
    incomplete = assess(on_structure, bar({"structure": "HAUSSIERE"}, incomplete=(PRICES,)), rules)
    assert incomplete.verdict is Verdict.DONNEES_INSUFFISANTES
    assert incomplete.status is ScenarioStatus.INSUFFICIENT_DATA


def test_too_few_confirmations_wait_unless_a_missing_one_could_be_there(rules: Rules) -> None:
    two = hypothesis(
        confirmations=("orderflow/ACCELERATION_AGRESSIVE/ACHAT", "orderflow/PRESSION_CARNET/BID"),
        min_confirmations=2,
    )
    one_seen = ("orderflow/ACCELERATION_AGRESSIVE/ACHAT",)
    wait = assess(two, bar(events=one_seen), rules)
    assert (wait.verdict, wait.status) == (Verdict.CONFIRMATION_INSUFFISANTE, ScenarioStatus.WAIT)
    assert "confirmations : 1 sur 2 requise(s)" in wait.reasons
    hidden = assess(two, bar(events=one_seen, incomplete=(BOOK,)), rules)
    assert hidden.verdict is Verdict.DONNEES_INSUFFISANTES
    both = assess(two, bar(events=(*one_seen, "orderflow/PRESSION_CARNET/BID")), rules)
    assert both.verdict is Verdict.SANS_CONTRADICTION_MAJEURE


def test_declared_invalidations_and_failed_conditions_are_major(rules: Rules) -> None:
    h = hypothesis(
        conditions={"structure": "HAUSSIERE"},
        invalidations=("orderflow/CASSURE_REJETEE/HAUSSE", ("regime_structure", "ROTATIONNEL")),
    )
    a = assess(h, bar({"structure": "HAUSSIERE"}, events=("orderflow/CASSURE_REJETEE/HAUSSE",)), rules)
    assert severities(a).count((Rule.INVALIDATION, Severity.MAJEURE)) == 2
    assert a.verdict is Verdict.CONTRADICTOIRE
    assert "observation orderflow/CASSURE_REJETEE/HAUSSE" not in classes(a)  # counted once, as declared
    failed = assess(hypothesis(conditions={"structure": "HAUSSIERE"}), bar({"structure": "BAISSIERE"}), rules)
    assert severities(failed) == [(Rule.CONDITION_NON_REMPLIE, Severity.MAJEURE)]
    assert failed.status is ScenarioStatus.NO_TRADE  # nothing in its favour: not even contradictory


def test_a_trigger_supports_once_and_an_assessment_needs_one(rules: Rules) -> None:
    """A configuration's trigger (chapter 7): observed, it supports the hypothesis and is not read again as an
    observation; the other triggers are not needed; the order flow becomes one of its engines."""
    reversal = ("orderflow/CASSURE_REJETEE/BAISSE", "structure/FAUSSE_CASSURE/BAISSE")
    h = hypothesis(triggers=reversal, confirmations=("orderflow/ABSORPTION_POTENTIELLE/BID",))
    assert h.engines == {"orderflow", "structure"}
    a = assess(h, bar(events=(reversal[0],)), rules)
    seen = classes(a)
    assert seen[f"déclencheur {reversal[0]}"] is EvidenceClass.SUPPORTING
    assert seen[f"déclencheur {reversal[1]}"] is EvidenceClass.NEUTRAL
    assert f"observation {reversal[0]}" not in seen  # declared: counted once
    assert a.verdict is Verdict.SANS_CONTRADICTION_MAJEURE and a.status is ScenarioStatus.RESEARCH_ONLY
    against = assess(h, bar(events=(reversal[0], "orderflow/DESEQUILIBRES_EMPILES/VENTE")), rules)
    assert severities(against) == [(Rule.DESACCORD, Severity.MAJEURE)]
    assert against.status is ScenarioStatus.CONTRADICTORY
    with pytest.raises(ContractViolationError, match="sans déclencheur observé"):
        assess(h, bar(events=("structure/FAUSSE_CASSURE/HAUSSE",)), rules)
    with pytest.raises(ContractViolationError):
        hypothesis(triggers=("options GEX/CROISEMENT_ZERO_GAMMA",))
    assert hypothesis(triggers=reversal).triggers  # a trigger alone is enough to state a hypothesis


def test_hypotheses_are_checked_when_declared() -> None:
    with pytest.raises(ContractViolationError):
        hypothesis(Direction.NONE, conditions={"structure": "HAUSSIERE"})
    with pytest.raises(ContractViolationError):
        hypothesis(confirmations=("orderflow/PRESSION_CARNET/BID",), min_confirmations=2)
    with pytest.raises(ContractViolationError):
        hypothesis(conditions={"humeur": "BONNE"})
    with pytest.raises(ContractViolationError):
        hypothesis(confirmations=("orderflow/INCONNU",))
    with pytest.raises(ContractViolationError):
        hypothesis(confirmations=("options GEX/CROISEMENT_ZERO_GAMMA",))  # options events: not in v1
    with pytest.raises(ContractViolationError):
        hypothesis()


def test_assessments_fit_the_scenario_contract(rules: Rules) -> None:
    """The verdicts give evidence the scenario contract of chapter 7 accepts as is."""
    cases = [
        assess(
            hypothesis(
                conditions={"options_spot_zero_gamma": "AU_DESSUS"},
                confirmations=("orderflow/ACCELERATION_AGRESSIVE/ACHAT",),
            ),
            bar(events=("orderflow/TRAVERSEE_AGRESSIVE/VENTE",)),
            rules,
        ),
        assess(
            hypothesis(conditions={"options_dex": "POSITIF"}), bar({"options_fraicheur": "PERIME"}), rules
        ),
        assess(hypothesis(conditions={"structure": "HAUSSIERE"}), bar({"structure": "INDETERMINE"}), rules),
    ]
    assert [a.status for a in cases] == [
        ScenarioStatus.CONTRADICTORY,
        ScenarioStatus.INSUFFICIENT_DATA,
        ScenarioStatus.INSUFFICIENT_DATA,
    ]
    for n, a in enumerate(cases):
        Scenario(f"S{n}", a.facts.known_ns, "ES", a.status, Direction.NONE, "; ".join(a.reasons), a.evidence)


# ================================================================================ report and command
def _four_bars() -> list[BarFacts]:
    return [
        bar(),
        replace(
            bar(GAMMA_EXPANSION, events=("orderflow/DELTA_SANS_PROGRESSION/VENTE",)),
            bar_start_ns=RTH + MINUTE,
            known_ns=RTH + 2 * MINUTE,
        ),
        replace(
            bar({"options_fraicheur": "PERIME"}, incomplete=(BOOK,)),
            bar_start_ns=RTH + 2 * MINUTE,
            known_ns=RTH + 3 * MINUTE,
        ),
        replace(
            bar({"intermarche_correspondance": "REJETE"}, stopped=("orderflow",)),
            day=date(2025, 12, 4),
            bar_start_ns=RTH + DAY,
            known_ns=RTH + DAY + MINUTE,
        ),
    ]


def test_the_report_counts_each_rule_and_says_why_it_could_not_be_evaluated(rules: Rules) -> None:
    checked = [(facts, market_checks(facts, rules)) for facts in _four_bars()]
    summary = summarize(checked)
    assert (summary.bars, summary.with_any, summary.degraded) == (4, 3, 0)
    present = {rule: summary.statuses[rule][CheckStatus.PRESENTE] for rule in MARKET_RULES}
    assert present == {
        Rule.OPTIONS_PERIMEES: 1,
        Rule.CORRESPONDANCE_REJETEE: 1,
        Rule.GAMMA_POSITIF_EXPANSION: 1,
        Rule.DELTA_SANS_PROGRESSION: 1,
        Rule.ABSORPTION_PUIS_POURSUITE: 0,
        Rule.PRESSION_SANS_REACTION: 0,
    }
    assert summary.statuses[Rule.PRESSION_SANS_REACTION][CheckStatus.NON_EVALUABLE] == 2  # no book; stopped
    assert summary.against[Rule.DELTA_SANS_PROGRESSION][Direction.SHORT] == 1
    text = "\n".join(summary_lines(summary, "1 fichier(s), 4 barre(s)"))
    assert text.startswith("Moteur de contradictions contradictions_v1 : règles PROVISOIRES, NON VALIDÉES")
    assert "Barres avec au moins une contradiction : 3 (75,0 %)" in text
    assert "contradictions trouvées : lecture baissière contredite 1" in text
    assert "contradictions trouvées : lecture sans sens contredite 1" in text
    assert "  2025-12-03        3" in text and "  2025-12-04        1" in text
    assert "1 × données « carnet » incomplètes sur la barre : absence inconnue" in text
    assert "1 × moteur order flow arrêté : absence inconnue" in text
    assert "barres aux données incomplètes : « prix » 0 ; « agresseur » 0 ; « carnet » 1" in text
    assert "options_fraicheur : OK 3, PERIME 1" in text
    assert "intermarche_correspondance : OK 3, REJETE 1" in text
    assert "moteurs arrêtés par une erreur interne : order flow 1 barre(s)" in text
    assert "mode shadow, hors échantillon" in text
    table = list(csv.reader(io.StringIO(checks_csv(checked)), delimiter=";"))
    header, lines = table[0], table[1:]
    assert header[4:10] == [f"r:{rule.value}" for rule in MARKET_RULES] and len(lines) == 4
    second = dict(zip(header, lines[1], strict=True))
    assert second["r:DELTA_SANS_PROGRESSION"] == "PRESENTE"
    assert "DELTA_SANS_PROGRESSION : delta des vendeurs agressifs important" in second["contradictions"]
    assert "GAMMA_POSITIF_EXPANSION : contexte gamma positif" in second["contradictions"]
    third = dict(zip(header, lines[2], strict=True))
    assert third["non_evaluables"] == (
        "PRESSION_SANS_REACTION : données « carnet » incomplètes sur la barre : absence inconnue"
    )
    empty = summary_lines(summarize([]), "0 fichier(s)")
    assert empty[-1] == "Aucune barre : rien à analyser."


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def _write_table(path: Path, facts: Iterable[BarFacts]) -> None:
    dimensions, horizons = tuple(BASE), ("30 s",)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        handle.write(fusion.csv_line(fusion.header(dimensions, horizons)))
        for item in facts:
            row = FusionRow(item, {"30 s": FutureCell("INCOMPLET")})
            handle.write(fusion.csv_line(fusion.row_cells(row, dimensions, horizons)))


def test_cli_analyses_the_fusion_tables_of_the_replays(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tables = project / "reports" / "resultats"
    assert cli.main(["contradictions", "analyser"]) == 1
    assert "Aucune table de fusion dans " in capsys.readouterr().out
    _write_table(tables / "fusion_rejeu_tout.csv", _four_bars())
    assert cli.main(["contradictions", "analyser"]) == 0
    out = capsys.readouterr().out
    assert "Tables de fusion lues : 1 fichier(s), 4 barre(s), séances du 2025-12-03 au 2025-12-04" in out
    assert "Barres avec au moins une contradiction : 3 (75,0 %)" in out
    reports = sorted((project / "reports" / "contradictions").iterdir())
    assert [p.suffix for p in reports] == [".csv", ".md"]
    assert reports[1].read_text(encoding="utf-8").startswith("Moteur de contradictions contradictions_v1")
    assert len(reports[0].read_text(encoding="utf-8-sig").splitlines()) == 5
    shutil.copy(tables / "fusion_rejeu_tout.csv", tables / "fusion_rejeu_2025-12-03.csv")
    assert cli.main(["contradictions", "analyser", "--sans-fichier"]) == 1
    out = capsys.readouterr().out
    assert "Des barres figurent dans plusieurs tables de fusion : aucune analyse" in out
    assert "fusion_rejeu_2025-12-03.csv et fusion_rejeu_tout.csv : 4 barre(s) en commun" in out
    one = ["contradictions", "analyser", "--sans-fichier", "--tables", str(tables / "fusion_rejeu_tout.csv")]
    assert cli.main(one) == 0
    assert "4 barre(s)" in capsys.readouterr().out
