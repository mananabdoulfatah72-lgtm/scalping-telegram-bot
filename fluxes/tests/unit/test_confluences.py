"""Confluences v1: frozen before their evaluation, judged on the sessions after the freeze only, against their
absence and each condition removed, by day-block bootstrap, Holm over the whole register (SYNTHETIC_TEST
rows only: the effects below are planted on purpose, never measured on a market)."""

from __future__ import annotations

import dataclasses
import json
import random
import shutil
from collections.abc import Iterable, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from fluxes import cli
from fluxes.config.loader import load_config
from fluxes.config.models import ConfluenceSettings
from fluxes.core.time import NS_PER_S, datetime_to_ns
from fluxes.cross_market.engine import context_values as cross_context_values
from fluxes.intelligence import fusion
from fluxes.intelligence.fusion import BarFacts, FusionRow, FutureCell
from fluxes.options.engine import context_values as options_context_values
from fluxes.validation import confluences as cf
from fluxes.validation.confluences import (
    Confluence,
    EventCondition,
    Frozen,
    StateCondition,
    Verdict,
    Vocabulary,
    chain_problems,
    evaluate,
    frozen_from_dict,
    frozen_to_dict,
    holm,
    parse_confluence,
    problems,
)
from fluxes.validation.confluences_render import CSV_COLUMNS, WARNING, evaluation_csv, report_lines

ROOT = Path(__file__).resolve().parents[2]
FREEZE_DAY = date(2026, 12, 8)
FP = "0123456789abcdef"
HORIZON = "15 min"
SETTINGS = ConfluenceSettings(
    schema_version=1,
    status="PROVISIONAL",
    alpha=0.05,
    replicates=999,
    seed=11,
    confidence=0.9,
    default_evaluation_days=10,
    min_evaluation_days=5,
    max_evaluation_days=120,
    min_present=10,
    min_present_days=3,
    min_compared=10,
    ok_bars_only=True,
    candidates_file="research/private/confluences.yaml",
    register_file="research/private/confluences_gelees.jsonl",
)
ALL_DATA = {"prix": True, "agresseur": True, "carnet": True}


# ------------------------------------------------------------------------------------------- helpers
def after(k: int) -> date:
    """The k-th session after the freeze (1: the next day)."""
    return FREEZE_DAY + timedelta(days=k)


def row(
    day: date,
    minute: int,
    *,
    conditions: Iterable[tuple[str, str]] = (),
    events: Iterable[str] = (),
    degraded: Iterable[str] = (),
    complete: dict[str, bool] | None = None,
    stopped: tuple[str, ...] = (),
    buy: float | None = 0.0,
    sell: float | None = 0.0,
    status: str = "COMPLET",
    symbol: str = "MESZ6",
    instrument: str = "MES",
    fingerprint: str = FP,
    quality: str = "OK",
) -> FusionRow:
    start = (
        datetime_to_ns(datetime(day.year, day.month, day.day, 14, 30, tzinfo=UTC)) + minute * 60 * NS_PER_S
    )
    facts = BarFacts(
        symbol=symbol,
        instrument=instrument,
        day=day,
        bar_start_ns=start,
        known_ns=start + 62 * NS_PER_S,
        known_label="10:31:02 EST",
        bar_quality=quality,
        complete=ALL_DATA if complete is None else complete,
        stopped=stopped,
        costs="test",
        fingerprint=fingerprint,
        conditions=tuple(conditions),
        events=frozenset(events),
        degraded_events=frozenset(degraded),
        options_events=frozenset(),
    )

    def money(value: float | None) -> Decimal | None:
        return None if value is None else Decimal(f"{value:.2f}")

    return FusionRow(facts, {HORIZON: FutureCell(status, 0, 0, 0, money(buy), money(sell))})


def planted(days: Sequence[date], effect: float, seed: int = 3, bars: int = 40) -> list[FusionRow]:
    """Half the bars of each day with volatilite FORTE; bought, they earn ``effect`` dollars more than the
    others; structure is drawn at random and changes nothing. A shift per day, shared by all its bars."""
    rng = random.Random(seed)
    out: list[FusionRow] = []
    for day in days:
        shift = rng.gauss(0.0, 5.0)
        for i in range(bars):
            hot = i % 2 == 0
            value = shift + (effect if hot else 0.0) + rng.gauss(0.0, 10.0)
            out.append(
                row(
                    day,
                    i,
                    conditions=(
                        ("volatilite", "FORTE" if hot else "NORMALE"),
                        ("structure", rng.choice(("HAUSSIERE", "BAISSIERE"))),
                    ),
                    buy=value,
                    sell=-value - 5.0,
                )
            )
    return out


def confluence(
    name: str,
    *conditions: cf.Condition,
    sens: str = "ACHAT",
    days: int = 10,
    hypothesis: str = "hypothèse écrite avant (test)",
) -> Confluence:
    return Confluence(name, hypothesis, "MES", sens, HORIZON, tuple(conditions), days)


def register(*items: Confluence, day: date = FREEZE_DAY, fingerprint: str = FP) -> list[Frozen]:
    """Frozen one after the other, chained as the command line writes them."""
    out: list[Frozen] = []
    start = datetime_to_ns(datetime(day.year, day.month, day.day, 21, 0, tzinfo=UTC))
    for i, item in enumerate(items):
        out.append(Frozen(item, start + i, day, fingerprint, out[-1].seal if out else ""))
    return out


HOT = StateCondition("volatilite", "FORTE")
UP = StateCondition("structure", "HAUSSIERE")
TEN = [after(k) for k in range(1, 11)]


# ------------------------------------------------------------------------------------------- the protocol
def test_a_planted_effect_is_found_out_of_sample() -> None:
    [result] = evaluate(register(confluence("C1", HOT)), planted(TEN, effect=8.0), SETTINGS)
    assert result.verdict is Verdict.SUPERIEURE_HORS_ECHANTILLON
    assert result.days == tuple(TEN) and result.later_days == 0
    assert (result.present.n, result.present.days) == (200, 10)
    [absent] = result.comparisons
    assert absent.name == cf.ABSENT_GROUP and absent.group.n == 200
    assert absent.difference is not None and 6.0 < absent.difference < 10.0
    assert result.p_value == pytest.approx(1 / 1000) and result.adjusted_p == pytest.approx(1 / 1000)
    assert result.family == 1
    assert result.interval is not None and result.present.mean is not None
    assert result.interval[0] < result.present.mean < result.interval[1]
    assert absent.days_compared == 10 and absent.days_better >= 9


def test_a_condition_that_adds_nothing_fails_its_ablation() -> None:
    """With structure (drawn at random) added to the effective condition, the confluence is no better than
    itself without structure: NON SUPÉRIEURE, while the effective condition alone stays SUPÉRIEURE after
    Holm over both."""
    rows = planted(TEN, effect=12.0)
    alone, both = evaluate(register(confluence("C1", HOT), confluence("C2", HOT, UP)), rows, SETTINGS)
    assert alone.verdict is Verdict.SUPERIEURE_HORS_ECHANTILLON
    assert alone.adjusted_p == pytest.approx(2 / 1000) and alone.family == 2
    assert both.verdict is Verdict.NON_SUPERIEURE
    names = [c.name for c in both.comparisons]
    assert names == ["absente", "sans volatilite = FORTE", "sans structure = HAUSSIERE"]
    p = {c.name: c.p_value for c in both.comparisons}
    assert p["absente"] is not None and p["absente"] < 0.01
    assert p["sans volatilite = FORTE"] is not None and p["sans volatilite = FORTE"] < 0.01
    assert p["sans structure = HAUSSIERE"] is not None and p["sans structure = HAUSSIERE"] > 0.05
    assert both.p_value == p["sans structure = HAUSSIERE"]  # intersection-union: the largest


def test_pure_noise_is_never_superior_after_holm() -> None:
    items = [
        confluence(f"N{i}", StateCondition(dim, value), sens=sens)
        for i, (dim, value, sens) in enumerate(
            (dim, value, sens)
            for dim, values in (
                ("volatilite", ("FORTE", "NORMALE")),
                ("structure", ("HAUSSIERE", "BAISSIERE")),
            )
            for value in values
            for sens in ("ACHAT", "VENTE")
        )
    ]
    results = evaluate(register(*items), planted(TEN, effect=0.0, seed=5), SETTINGS)
    assert len(results) == 8 and all(r.family == 8 for r in results)
    assert {r.verdict for r in results} == {Verdict.NON_SUPERIEURE}


def test_only_the_fixed_sessions_after_the_freeze_are_judged() -> None:
    """The freeze day and those before never count; the sessions after the window fixed at the freeze never
    change the verdict (no stopping when the result looks good)."""
    before = planted([FREEZE_DAY - timedelta(days=1), FREEZE_DAY], effect=-50.0, seed=9)
    later = planted([after(11), after(12)], effect=-50.0, seed=9)
    rows = planted(TEN, effect=8.0)
    [plain] = evaluate(register(confluence("C1", HOT)), rows, SETTINGS)
    [mixed] = evaluate(register(confluence("C1", HOT)), before + rows + later, SETTINGS)
    assert mixed.days == tuple(TEN) and mixed.later_days == 2
    assert mixed.excluded == {"séance du gel ou antérieure": 80}
    assert (mixed.verdict, mixed.p_value, mixed.present, mixed.comparisons) == (
        plain.verdict,
        plain.p_value,
        plain.present,
        plain.comparisons,
    )


def test_the_verdict_waits_for_the_sessions_fixed_at_the_freeze() -> None:
    [waiting, judged] = evaluate(
        register(confluence("W", HOT, days=20), confluence("C1", HOT)), planted(TEN, effect=8.0), SETTINGS
    )
    assert waiting.verdict is Verdict.EN_ATTENTE
    assert waiting.reasons == ("10 séance(s) évaluable(s) après le gel sur les 20 fixées au gel",)
    assert waiting.p_value is None and waiting.adjusted_p is None
    assert waiting.present.n == 200  # described, never judged
    # the confluence waiting counts in the correction, as a p-value of 1
    assert judged.verdict is Verdict.SUPERIEURE_HORS_ECHANTILLON and judged.adjusted_p == pytest.approx(
        2 / 1000
    )


def test_too_rare_a_confluence_is_insufficient_not_failed() -> None:
    rows = planted(TEN, effect=8.0)
    rare = StateCondition("structure", "BAISSIERE")
    only_once = [
        r if r.facts.day == TEN[0] else _with(r, ("structure", "HAUSSIERE"), ("volatilite", "NORMALE"))
        for r in rows
    ]
    [result] = evaluate(register(confluence("R", rare)), only_once, SETTINGS)
    assert result.verdict is Verdict.ECHANTILLON_INSUFFISANT
    assert "présente sur 1 séance(s) (minimum 3)" in result.reasons
    assert result.p_value is None and result.interval is None


def _with(item: FusionRow, *conditions: tuple[str, str]) -> FusionRow:
    """The row with some conditions replaced."""
    merged = {**dict(item.facts.conditions), **dict(conditions)}
    return FusionRow(dataclasses.replace(item.facts, conditions=tuple(merged.items())), item.futures)


def test_rows_are_kept_only_when_comparable() -> None:
    """Another contract of the same root that day, other parameters of the engines, a bar of degraded
    quality, an incomplete result, an unknown condition: left out, each counted with its reason."""
    rows = planted(TEN, effect=8.0)
    extra = [
        row(TEN[0], 100, conditions=(("volatilite", "FORTE"),), symbol="MESH7"),
        row(TEN[0], 101, conditions=(("volatilite", "FORTE"),), fingerprint="autre"),
        row(TEN[0], 102, conditions=(("volatilite", "FORTE"),), quality="DEGRADED"),
        row(TEN[0], 103, conditions=(("volatilite", "FORTE"),), status="INCOMPLET", buy=None, sell=None),
        row(TEN[0], 104, conditions=(("volatilite", "INDETERMINE"),)),
        row(TEN[0], 105, conditions=()),
        row(TEN[0], 106, conditions=(("volatilite", "FORTE"),), instrument="ES", symbol="ESZ6"),
    ]
    [result] = evaluate(register(confluence("C1", HOT)), rows + extra, SETTINGS)
    assert result.excluded == {
        "autre contrat du même instrument le même jour": 1,
        "paramètres des moteurs différents de ceux du gel": 1,
        "barre de qualité autre que OK": 1,
        "résultat incomplet ou absent à 15 min": 1,
        "condition inconnue à cette barre (indéterminée, moteur arrêté, données incomplètes)": 2,
    }
    assert result.present.n == 200  # the ES row is another instrument: not even counted


def test_the_contract_with_the_most_bars_of_the_day_is_kept() -> None:
    day = [row(TEN[0], i, conditions=(("volatilite", "FORTE"),)) for i in range(3)]
    roll = [row(TEN[0], 10 + i, conditions=(("volatilite", "FORTE"),), symbol="MESH7") for i in range(5)]
    [result] = evaluate(register(confluence("C1", HOT)), day + roll, SETTINGS)
    assert result.excluded["autre contrat du même instrument le même jour"] == 3
    assert result.present.n == 5


def test_an_event_is_present_absent_or_unknown() -> None:
    absorbed = EventCondition("orderflow", "ABSORPTION_POTENTIELLE", "BID")
    pulled = EventCondition("orderflow", "RETRAIT_LIQUIDITE", None)
    held = EventCondition("structure", "CASSURE_TENUE", None)

    def test(condition: EventCondition, item: FusionRow) -> bool | None:
        return condition.test(cf.row_view(item))

    seen = row(TEN[0], 0, events=("orderflow/ABSORPTION_POTENTIELLE/BID", "structure/CASSURE_TENUE/HAUSSE"))
    assert test(absorbed, seen) is True and test(held, seen) is True  # no sens: either way
    assert test(absorbed, row(TEN[0], 1, events=("orderflow/ABSORPTION_POTENTIELLE/ASK",))) is False
    assert (
        test(
            EventCondition("orderflow", "CONTINUATION", None),
            row(TEN[0], 2, events=("orderflow/ECHEC_CONTINUATION/ACHAT",)),
        )
        is False
    )
    # on degraded data, with its engine stopped, or without the data its kind needs: unknown, never absent
    assert test(absorbed, row(TEN[0], 3, degraded=("orderflow/ABSORPTION_POTENTIELLE/BID",))) is None
    assert test(absorbed, row(TEN[0], 4, stopped=("orderflow",))) is None
    no_book = {"prix": True, "agresseur": True, "carnet": False}
    assert test(pulled, row(TEN[0], 5, complete=no_book)) is None  # liquidity events need the book
    assert test(absorbed, row(TEN[0], 6, complete=no_book)) is False  # absorption needs the aggressor
    assert test(held, row(TEN[0], 7, complete={"prix": False, "agresseur": True, "carnet": True})) is None


def test_holm_by_hand() -> None:
    assert holm([0.01, 0.04, 0.03, 0.5]) == pytest.approx([0.04, 0.09, 0.09, 0.5])
    assert holm([0.2, 0.9]) == pytest.approx([0.4, 0.9]) and holm([]) == []


def test_the_draws_are_reproducible() -> None:
    rows = planted(TEN, effect=2.0)
    first = evaluate(register(confluence("C1", HOT), confluence("C2", HOT, UP)), rows, SETTINGS)
    again = evaluate(register(confluence("C1", HOT), confluence("C2", HOT, UP)), rows, SETTINGS)
    assert first == again


# ------------------------------------------------------------------------------------------- the register
def test_a_frozen_confluence_cannot_be_changed_unnoticed() -> None:
    [frozen] = register(confluence("C1", HOT, UP))
    raw = json.loads(json.dumps(frozen_to_dict(frozen)))
    assert frozen_from_dict(raw) == frozen
    assert raw["precedent"] == "" and raw["gelee_utc"] == "2026-12-08T21:00:00.000000000Z"
    changed = {**raw, "confluence": {**raw["confluence"], "horizon": "30 min"}}
    with pytest.raises(ValueError, match="C1 : modifiée après son gel"):
        frozen_from_dict(changed)
    with pytest.raises(ValueError, match="ligne du registre illisible"):
        frozen_from_dict({k: v for k, v in raw.items() if k != "empreinte"})
    with pytest.raises(ValueError, match="ligne du registre illisible"):
        frozen_from_dict({**raw, "gelee_utc": "hier"})


def test_a_line_taken_out_of_the_register_breaks_its_chain() -> None:
    a, b, c = register(confluence("A", HOT), confluence("B", UP), confluence("C", HOT, UP))
    assert chain_problems([a, b, c]) == []
    assert chain_problems([a, c]) == [
        "ligne 2 (C) : ne suit pas la ligne précédente du registre (ligne retirée, déplacée ou ajoutée à "
        "la main)"
    ]
    assert len(chain_problems([b, a, c])) == 4  # B first, then A out of place and earlier, then C
    late = Frozen(confluence("A", HOT), a.frozen_ns - 1, FREEZE_DAY, FP, a.seal)
    assert chain_problems([a, late]) == [
        "ligne 2 (A) : gelée avant la ligne précédente",
        "ligne 2 : A déjà gelée plus haut dans le registre",
    ]


# ------------------------------------------------------------------------------------------- the candidates
VOCABULARY = Vocabulary(
    values={
        "volatilite": frozenset({"FAIBLE", "NORMALE", "FORTE"}),
        "structure": frozenset({"HAUSSIERE", "BAISSIERE", "INDETERMINEE"}),
    },
    event_kinds={
        "orderflow": frozenset({"ABSORPTION_POTENTIELLE", "DESEQUILIBRES_EMPILES"}),
        "structure": frozenset({"CASSURE_TENUE"}),
        "volatilite": frozenset(),
    },
    sens={
        "orderflow": frozenset({"ACHAT", "VENTE", "BID", "ASK"}),
        "orderflow/ABSORPTION_POTENTIELLE": frozenset({"BID", "ASK"}),
        "structure": frozenset({"HAUSSE", "BAISSE"}),
    },
    horizons=("5 min", "15 min"),
    instruments=frozenset({"ES", "MES"}),
    options_events={
        "greeks SPY": {
            "SIGNE_DEX_NEGATIF": frozenset(),
            "EXTREME_DEPLACE_DEX_POSITIF": frozenset({"HAUSSE", "BAISSE"}),
        }
    },
)


def _problems(raw: dict[str, Any], position: str | None = "MES") -> list[str]:
    base = {
        "id": "C1",
        "hypothese": "écrite avant",
        "instrument": "MES",
        "sens": "ACHAT",
        "horizon": "15 min",
        "conditions": [{"dimension": "volatilite", "valeur": "FORTE"}],
    }
    return problems(parse_confluence({**base, **raw}, 20, position), VOCABULARY, SETTINGS)


def test_a_candidate_is_checked_before_its_freeze() -> None:
    assert _problems({}) == []
    assert _problems({"conditions": [{"evenement": "orderflow/ABSORPTION_POTENTIELLE/BID"}]}) == []
    assert _problems({"id": "exemple-a"}) == [
        "identifiant d'exemple : un exemple ne se gèle pas ; écrivez votre hypothèse sous votre propre "
        "identifiant"
    ]
    assert _problems({"hypothese": "  "}) == [
        "hypothèse vide : écrivez pourquoi elle devrait fonctionner, avant de l'évaluer"
    ]
    assert _problems({"instrument": "NQ", "sens": "LONG", "horizon": "3 min", "jours_evaluation": 4}) == [
        "instrument 'NQ' inconnu (ES, MES)",
        "sens 'LONG' : ACHAT ou VENTE",
        "horizon '3 min' inconnu (5 min, 15 min)",
        "jours_evaluation 4 : entre 5 et 120 séances",
    ]
    assert _problems({"conditions": [{"dimension": "volatilite", "valeur": "FORT"}]}) == [
        "volatilite = FORT : valeur impossible (valeurs possibles : FAIBLE, FORTE, NORMALE)"
    ]
    assert _problems({"conditions": [{"dimension": "volatilite", "valeur": "INDETERMINE"}]}) == [
        "volatilite = INDETERMINE : une valeur inconnue n'est pas une condition"
    ]
    assert _problems({"conditions": [{"dimension": "f:15 min:statut", "valeur": "COMPLET"}]}) == [
        "f:15 min:statut : un résultat futur n'est jamais une condition"
    ]
    assert _problems({"conditions": [{"dimension": "gex", "valeur": "POSITIF"}]}) == [
        "dimension 'gex' inconnue du rejeu commun"
    ]
    assert _problems({"conditions": [{"evenement": "options/CHANGEMENT_REGIME"}]}) == [
        "événement options/CHANGEMENT_REGIME : source inconnue (flux ES : orderflow, structure, volatilite ; "
        "moteurs options : « moteur CANAL », par exemple greeks SPX)"
    ]
    # v2: the events of the options engines, by source <engine> <CHANNEL>, with the sens their kind carries
    assert _problems({"conditions": [{"evenement": "greeks SPY/SIGNE_DEX_NEGATIF"}]}) == []
    assert _problems({"conditions": [{"evenement": "greeks SPY/EXTREME_DEPLACE_DEX_POSITIF/HAUSSE"}]}) == []
    assert _problems({"conditions": [{"evenement": "greeks SPY/SIGNE_DEX_NEGATIF/BAISSE"}]}) == [
        "événement greeks SPY/SIGNE_DEX_NEGATIF/BAISSE : sens impossible pour ce genre (sens possibles : "
        "aucun : écrivez source/GENRE)"
    ]
    assert _problems({"conditions": [{"evenement": "greeks QQQ/SIGNE_DEX_NEGATIF"}]}) == [
        "événement greeks QQQ/SIGNE_DEX_NEGATIF : source options inconnue (sources possibles : greeks SPY)"
    ]
    assert _problems({"conditions": [{"evenement": "greeks SPY/SIGNE_DEX"}]}) == [
        "événement greeks SPY/SIGNE_DEX : genre d'événement inconnu de greeks SPY"
    ]
    # v2: the position judged is named (the command line fills in the discovery's when the file names none)
    assert _problems({}, position=None) == [
        "position : le contrat dont le résultat est jugé (MES), figé au gel avec ses coûts"
    ]
    assert _problems({"position": "NQ"}) == ["position 'NQ' inconnue (ES, MES)"]
    assert _problems({"conditions": [{"evenement": "orderflow/ABSORPTION"}]}) == [
        "événement orderflow/ABSORPTION : genre d'événement inconnu de orderflow"
    ]
    assert _problems({"conditions": [{"evenement": "orderflow/ABSORPTION_POTENTIELLE/ACHAT"}]}) == [
        "événement orderflow/ABSORPTION_POTENTIELLE/ACHAT : sens impossible pour ce genre (sens possibles : "
        "ASK, BID)"
    ]
    assert _problems({"conditions": []}) == ["0 condition(s) : de 1 à 4"]
    twice = [{"dimension": "volatilite", "valeur": "FORTE"}, {"dimension": "volatilite", "valeur": "FAIBLE"}]
    assert _problems({"conditions": twice}) == [
        "deux conditions portent sur la même dimension ou le même événement"
    ]


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"id": "C1"}, "champ(s) manquant(s) : hypothese, instrument, sens, horizon, conditions"),
        ({"id": "C1", "seuil": 3}, "champ(s) inconnu(s) : seuil"),
        ([], "chaque confluence est un bloc"),
    ],
)
def test_a_candidate_must_be_well_formed(raw: Any, message: str) -> None:
    with pytest.raises(ValueError, match=message.replace("(", r"\(").replace(")", r"\)")):
        parse_confluence(raw, 20)


def test_conditions_must_be_well_formed() -> None:
    with pytest.raises(ValueError, match="écrire source/GENRE ou source/GENRE/SENS"):
        cf.parse_condition({"evenement": "orderflow"})
    with pytest.raises(ValueError, match="clés attendues"):
        cf.parse_condition({"dimension": "volatilite"})
    with pytest.raises(ValueError, match="nombre entier"):
        parse_confluence(
            {
                "id": "C1",
                "hypothese": "h",
                "instrument": "MES",
                "sens": "ACHAT",
                "horizon": "15 min",
                "conditions": [],
                "jours_evaluation": "20",
            },
            20,
        )


# ------------------------------------------------------------------------------------------- the report
def test_the_report_never_says_profitable() -> None:
    rows = planted(TEN, effect=8.0)
    results = evaluate(
        register(confluence("C1", HOT), confluence("C2", HOT, UP), confluence("W", HOT, days=20)),
        rows,
        SETTINGS,
    )
    lines = report_lines(results, SETTINGS, "1 fichier(s)")
    text = "\n".join(lines)
    # « rentable » only ever in a denial
    assert WARNING in lines
    assert all(
        "ne dit « rentable »" in line or "ce n'est pas une rentabilité" in line
        for line in lines
        if "rentab" in line
    )
    assert lines[0] == (
        "Comparaison des confluences gelées : 3 confluence(s) au registre (EN ATTENTE 1 ; "
        "NON SUPÉRIEURE 1 ; SUPÉRIEURE HORS ÉCHANTILLON 1)."
    )
    assert "C1 — MES, ACHAT à 15 min — verdict : SUPÉRIEURE HORS ÉCHANTILLON (meilleure, hors" in text
    assert "    Comparée à « sans structure = HAUSSIERE » : " in text
    table = evaluation_csv(results).splitlines()
    assert table[0].split(";") == list(CSV_COLUMNS)
    assert len(table) == 1 + 1 + 3 + 1  # one row per comparison of each confluence


# ------------------------------------------------------------------------------------------- command line
@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


CANDIDATE = """\
confluences:
  - id: C1
    hypothese: >-
      Ecrite avant toute evaluation (test).
    instrument: MES
    sens: ACHAT
    horizon: 15 min
    conditions:
      - dimension: volatilite
        valeur: FORTE
"""
SECOND = """\
  - id: C2
    hypothese: Une deuxieme (test).
    instrument: ES
    sens: VENTE
    horizon: 5 min
    jours_evaluation: 30
    conditions:
      - evenement: orderflow/DESEQUILIBRES_EMPILES/VENTE
      - dimension: options_gex_vol
        valeur: NEGATIF
"""


def test_cli_freezes_all_or_nothing_and_never_changes_a_frozen_confluence(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    candidates = project / "research" / "private" / "confluences.yaml"
    register_path = project / "research" / "private" / "confluences_gelees.jsonl"
    assert cli.main(["confluences", "geler"]) == 1
    assert "Aucun fichier de confluences candidates" in capsys.readouterr().out
    candidates.parent.mkdir(parents=True)
    candidates.write_text(CANDIDATE + SECOND.replace("NEGATIF", "NEGATIVE"), encoding="utf-8")
    assert cli.main(["confluences", "geler"]) == 1
    out = capsys.readouterr().out
    assert "Aucune confluence gelée : corrigez d'abord ces points" in out
    assert (
        "C2 : options_gex_vol = NEGATIVE : valeur impossible (valeurs possibles : NEGATIF, NUL, POSITIF)"
        in out
    )
    assert not register_path.exists()
    candidates.write_text(CANDIDATE, encoding="utf-8")
    assert cli.main(["confluences", "geler"]) == 0
    out = capsys.readouterr().out
    assert "Confluence(s) gelée(s) le " in out and "  C1 : MES, ACHAT à 15 min, gelée le " in out
    assert "jugée sur les 20 séances suivantes ; empreinte des paramètres " in out
    [line] = register_path.read_text(encoding="utf-8").splitlines()
    first = frozen_from_dict(json.loads(line))
    assert first.previous == "" and first.confluence.evaluation_days == 20
    cfg = load_config()
    settings = cli._orderflow_settings(cfg, cli.build_parser().parse_args(["confluences", "geler"]))
    assert first.fingerprint == cli._parameters_fingerprint(cfg, settings)
    # unchanged: nothing written again
    assert cli.main(["confluences", "geler"]) == 0
    assert "Déjà gelée, inchangée : C1 (le " in capsys.readouterr().out
    # changed after its freeze: refused, a new version is a new identifier
    candidates.write_text(CANDIDATE.replace("(test)", "(test, revue)"), encoding="utf-8")
    assert cli.main(["confluences", "geler"]) == 1
    out = capsys.readouterr().out
    assert "C1 : déjà gelée le " in out and "(par exemple C1-v2)" in out
    candidates.write_text(CANDIDATE + SECOND, encoding="utf-8")
    assert cli.main(["confluences", "geler"]) == 0
    lines = register_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    second = frozen_from_dict(json.loads(lines[1]))
    assert second.previous == first.seal and second.confluence.evaluation_days == 30


def test_cli_refuses_to_freeze_the_example_but_nothing_else_in_it(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The example file uses only conditions, events, sides and horizons the replay knows: its identifiers
    are the only thing refused."""
    example = ROOT / "research" / "confluences_exemple.yaml"
    assert cli.main(["confluences", "geler", "--fichier", str(example)]) == 1
    errors = [line for line in capsys.readouterr().out.splitlines() if line.startswith("  - ")]
    assert len(errors) == 7  # A to F, and an options event (v2)
    assert all(
        line.endswith(
            " : identifiant d'exemple : un exemple ne se gèle pas ; écrivez votre hypothèse "
            "sous votre propre identifiant"
        )
        for line in errors
    )


def test_cli_vocabulary_is_the_replay_s() -> None:
    """Every condition of the fusion table, with the values its engine can give; the kinds of event of the
    ES stream."""
    cfg = load_config()
    vocabulary = cli._confluence_vocabulary(cfg)
    names = (*cli._CONTEXT_DIMENSIONS, *options_context_values(cfg.options), *cross_context_values())
    assert set(vocabulary.values) == set(names) and len(vocabulary.values) == 20
    assert vocabulary.values["periode"] == {
        "ASIE",
        "EUROPE",
        "OUVERTURE",
        "MATINEE",
        "MIDI",
        "APRES_MIDI",
        "CLOTURE",
        "APRES_SEANCE",
        "HORS_PERIODE",
    }
    assert vocabulary.values["options_variation_gex_vol_5min"] == {
        "NON_SIGNIFICATIVE",
        "HAUSSE_SIGNIFICATIVE",
        "BAISSE_SIGNIFICATIVE",
    }
    assert vocabulary.values["intermarche_es_zero_gamma"] == {"AU_DESSUS", "DANS_LA_ZONE", "AU_DESSOUS"}
    assert "NIVEAU" not in vocabulary.event_kinds["structure"]
    assert vocabulary.horizons[0] == "30 s" and vocabulary.horizons[-1] == "fin de séance"
    assert vocabulary.instruments == {"ES", "MES"}
    # each order-flow kind accepts the sides its detector gives, and those only
    sens, flow = vocabulary.sens, "orderflow/"
    assert {k.removeprefix(flow) for k in sens if k.startswith(flow)} == vocabulary.event_kinds["orderflow"]
    assert sens[f"{flow}CASSURE_REJETEE"] == sens[f"{flow}DIVERGENCE_DELTA_PRIX"] == {"HAUSSE", "BAISSE"}
    assert sens[f"{flow}SWEEP_POTENTIEL"] == sens[f"{flow}DESEQUILIBRES_EMPILES"] == {"ACHAT", "VENTE"}
    assert sens[f"{flow}ECHEC_CONTINUATION"] == sens[f"{flow}PRESSION_CARNET"] == {"BID", "ASK"}
    base = {"id": "V1", "hypothese": "h", "instrument": "MES", "sens": "ACHAT", "horizon": "5 min"}

    def found(event: str) -> list[str]:
        confluence = parse_confluence({**base, "conditions": [{"evenement": event}]}, 20, "MES")
        return problems(confluence, vocabulary, cfg.confluences)

    assert found("orderflow/CASSURE_REJETEE/BAISSE") == []
    # v2: every FederGEX channel of the configuration, each options engine with its own kinds
    assert set(vocabulary.options_events) == {
        f"{engine} {channel}" for engine in ("options", "gamma", "greeks") for channel in ("SPX", "SPY")
    }  # the channels FLUXES follows (config/sources/federgex.yaml, enabled), never a context one not polled
    assert vocabulary.options_events["greeks SPY"]["SIGNE_DEX_NEGATIF"] == frozenset()
    assert vocabulary.options_events["options SPY"]["CROISEMENT_ZERO_GAMMA"] == {"HAUSSE", "BAISSE"}
    assert found("greeks SPX/SIGNE_CHARM_NEGATIF") == []
    assert found("options SPY/NIVEAU_DEPLACE_MAJEUR_NEGATIF/HAUSSE") == []
    assert found("greeks SPX/SIGNE_CHARM") == [
        "événement greeks SPX/SIGNE_CHARM : genre d'événement inconnu de greeks SPX"
    ]
    assert found("orderflow/CASSURE_REJETEE/BID") == [
        "événement orderflow/CASSURE_REJETEE/BID : sens impossible pour ce genre (sens possibles : BAISSE, "
        "HAUSSE)"
    ]


def _write_table(path: Path, rows: Sequence[FusionRow]) -> None:
    dimensions, horizons = ("volatilite", "structure"), (HORIZON,)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        handle.write(fusion.csv_line(fusion.header(dimensions, horizons)))
        for item in rows:
            handle.write(fusion.csv_line(fusion.row_cells(item, dimensions, horizons)))


def _write_register(path: Path, frozen: Sequence[Frozen]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(frozen_to_dict(f)) + "\n" for f in frozen), encoding="utf-8")


def test_cli_evaluates_the_frozen_confluences_on_the_fusion_tables(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    register_path = project / "research" / "private" / "confluences_gelees.jsonl"
    tables = project / "reports" / "resultats"
    assert cli.main(["confluences", "evaluer"]) == 1
    assert "Aucune confluence gelée" in capsys.readouterr().out
    _write_register(register_path, register(confluence("C1", HOT), confluence("C2", HOT, UP)))
    assert cli.main(["confluences", "evaluer"]) == 1
    assert "Aucune table de fusion dans " in capsys.readouterr().out
    _write_table(tables / "fusion_rejeu_tout.csv", planted(TEN, effect=8.0))
    assert cli.main(["confluences", "evaluer"]) == 0
    out = capsys.readouterr().out
    assert "Comparaison des confluences gelées : 2 confluence(s) au registre (NON SUPÉRIEURE 1 ; " in out
    assert "Tables de fusion lues : 1 fichier(s), 400 barre(s), séances du 2026-12-09 au 2026-12-18" in out
    assert "C1 — MES, ACHAT à 15 min — verdict : SUPÉRIEURE HORS ÉCHANTILLON" in out
    assert "C2 — MES, ACHAT à 15 min — verdict : NON SUPÉRIEURE" in out
    reports = sorted((project / "reports" / "confluences").iterdir())
    assert [p.suffix for p in reports] == [".csv", ".md"]
    assert reports[1].read_text(encoding="utf-8").splitlines()[0].startswith("Comparaison des confluences")
    # the same bars in two tables: refused, a bar counts once
    shutil.copy(tables / "fusion_rejeu_tout.csv", tables / "fusion_rejeu_2026-12-09.csv")
    assert cli.main(["confluences", "evaluer", "--sans-fichier"]) == 1
    out = capsys.readouterr().out
    assert "fusion_rejeu_2026-12-09.csv et fusion_rejeu_tout.csv : 400 barre(s) en commun" in out
    assert f"--tables {tables / 'fusion_rejeu_tout.csv'}" in out
    assert (
        cli.main(
            ["confluences", "evaluer", "--sans-fichier", "--tables", str(tables / "fusion_rejeu_tout.csv")]
        )
        == 0
    )
    assert "verdict : SUPÉRIEURE HORS ÉCHANTILLON" in capsys.readouterr().out


def test_cli_refuses_an_altered_register(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    register_path = project / "research" / "private" / "confluences_gelees.jsonl"
    a, _, c = register(confluence("A", HOT), confluence("B", UP), confluence("C", HOT, UP))
    _write_register(register_path, [a, c])
    assert cli.main(["confluences", "evaluer"]) == 1
    out = capsys.readouterr().out
    assert "Registre des confluences gelées refusé" in out and "ligne 2 (C) : ne suit pas" in out
    raw = frozen_to_dict(a)
    raw["confluence"]["sens"] = "VENTE"
    register_path.write_text(json.dumps(raw) + "\n", encoding="utf-8")
    assert cli.main(["confluences", "evaluer"]) == 1
    assert "ligne 1 : A : modifiée après son gel (sceau différent) : refusée" in capsys.readouterr().out
    # nor can anything be frozen after an altered register
    candidates = project / "research" / "private" / "confluences.yaml"
    candidates.write_text(CANDIDATE, encoding="utf-8")
    assert cli.main(["confluences", "geler"]) == 1
    assert "rien n'est gelé" in capsys.readouterr().out
    assert len(register_path.read_text(encoding="utf-8").splitlines()) == 1
