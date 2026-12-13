"""Confluences v2 (docs/formulas/confluences_v2.md): the events of the options engines of the FederGEX
channels as conditions, read exactly as the laboratory reads them, and the position judged frozen with each
confluence; the lines frozen under v1 keep their seal and their rows' own results (SYNTHETIC_TEST rows only:
every effect below is planted on purpose, never measured on a market)."""

from __future__ import annotations

import json
import re
import shutil
from collections.abc import Iterable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from fluxes import cli
from fluxes.config.loader import load_config
from fluxes.config.models import ConfluenceSettings
from fluxes.core.time import NS_PER_S, datetime_to_ns
from fluxes.discovery import laboratory
from fluxes.discovery.dataset import build
from fluxes.discovery.lab_render import _candidate_id
from fluxes.intelligence.fusion import BarFacts, FusionRow, FutureCell
from fluxes.validation.confluences import (
    FORMULA_V1,
    FORMULA_V2,
    Confluence,
    EventCondition,
    Frozen,
    PositionPricing,
    StateCondition,
    Verdict,
    evaluate,
    frozen_from_dict,
    frozen_to_dict,
    options_event_test,
    row_view,
)

ROOT = Path(__file__).resolve().parents[2]
FREEZE_DAY = date(2026, 12, 13)
FP = "0123456789abcdef"
HORIZON = "5 min"
FRESH = ("options_fraicheur", "OK")
DEX_NEG = EventCondition("greeks SPY", "SIGNE_DEX_NEGATIF", None)
DEX_NEG_TOKEN = "greeks SPY/SIGNE_DEX_NEGATIF/-"
DEX_POS_TOKEN = "greeks SPY/SIGNE_DEX_POSITIF/-"
PRICING = PositionPricing(
    "MES", "reference_v1", Decimal("1.02"), Decimal("1"), Decimal("1.25"), "market", 197, Decimal("250")
)
"""One MES as the repository's configuration prices it: Rithmic round turn, one tick of slippage per side,
the widest stop whose loss stays within the 250 $ of the risk policy, costs included."""
V1_SEAL = "08aaec843b612ff88efb3723e5450e801ff885dff35bdf9724f744f8c46436a9"
"""Seal of ``v1_frozen()`` computed by the version before v2: a register written then is still read."""
SETTINGS = ConfluenceSettings(
    schema_version=1,
    status="PROVISIONAL",
    alpha=0.05,
    replicates=999,
    seed=11,
    confidence=0.9,
    default_evaluation_days=20,
    min_evaluation_days=5,
    max_evaluation_days=120,
    min_present=10,
    min_present_days=3,
    min_compared=10,
    ok_bars_only=True,
    candidates_file="research/private/confluences.yaml",
    register_file="research/private/confluences_gelees.jsonl",
)


# ------------------------------------------------------------------------------------------- helpers
def after(k: int) -> date:
    return FREEZE_DAY + timedelta(days=k)


def row(
    day: date,
    minute: int,
    *,
    options_events: Iterable[str] = (),
    conditions: Iterable[tuple[str, str]] = (FRESH,),
    stopped: tuple[str, ...] = (),
    move: int | None = 0,
    up: int | None = 0,
    down: int | None = 0,
    buy: float = 0.0,
    sell: float = 0.0,
) -> FusionRow:
    start = (
        datetime_to_ns(datetime(day.year, day.month, day.day, 14, 30, tzinfo=UTC)) + minute * 60 * NS_PER_S
    )
    facts = BarFacts(
        symbol="ESZ6",
        instrument="ES",
        day=day,
        bar_start_ns=start,
        known_ns=start + 62 * NS_PER_S,
        known_label="test",
        bar_quality="OK",
        complete={"prix": True, "agresseur": True, "carnet": True},
        stopped=stopped,
        costs="test",
        fingerprint=FP,
        conditions=tuple(conditions),
        events=frozenset(),
        degraded_events=frozenset(),
        options_events=frozenset(options_events),
    )
    cell = FutureCell("COMPLET", move, up, down, Decimal(f"{buy:.2f}"), Decimal(f"{sell:.2f}"))
    return FusionRow(facts, {HORIZON: cell})


def v1_frozen() -> Frozen:
    confluence = Confluence(
        "H1",
        "hypothese ecrite avant (test)",
        "MES",
        "VENTE",
        "15 min",
        (StateCondition("volatilite", "FORTE"), EventCondition("orderflow", "ABSORPTION_POTENTIELLE", "BID")),
        20,
    )
    return Frozen(confluence, 1_796_000_000_123_456_789, date(2026, 12, 8), FP, "")


def v2_frozen(days: int = 5) -> Frozen:
    confluence = Confluence(
        "SPY-DEX-NEG-VENTE-5",
        "hypothese ecrite avant (test)",
        "ES",
        "VENTE",
        HORIZON,
        (DEX_NEG,),
        days,
        "MES",
    )
    start = datetime_to_ns(datetime(2026, 12, 13, 21, 0, tzinfo=UTC))
    return Frozen(confluence, start, FREEZE_DAY, FP, "", FORMULA_V2, PRICING)


# ------------------------------------------------------------------------------------------- options events
def test_an_options_event_is_seen_on_its_bar_and_absent_only_when_it_could_have_been_seen() -> None:
    def test(condition: EventCondition, **kwargs: object) -> bool | None:
        return condition.test(row_view(row(after(1), 0, **kwargs)))  # type: ignore[arg-type]

    assert test(DEX_NEG, options_events=(DEX_NEG_TOKEN,)) is True
    assert test(DEX_NEG) is False  # the options context fresh at the close, nothing received
    # the other sign and the other channel are other events, never merged with it
    assert test(DEX_NEG, options_events=(DEX_POS_TOKEN, "greeks SPX/SIGNE_DEX_NEGATIF/-")) is False
    # unknown, never absent: the context stale, absent or not written; the event seen on data of another
    # quality; the options engines stopped
    assert test(DEX_NEG, conditions=(("options_fraicheur", "PERIME"),)) is None
    assert test(DEX_NEG, conditions=(("options_fraicheur", "ABSENTE"),)) is None
    assert test(DEX_NEG, conditions=()) is None
    assert test(DEX_NEG, options_events=(f"{DEX_NEG_TOKEN} (DEGRADE)",)) is None
    assert test(DEX_NEG, stopped=("options",)) is None
    # received on data of quality OK: present, whatever the context at the close
    assert test(DEX_NEG, options_events=(DEX_NEG_TOKEN, f"{DEX_NEG_TOKEN} (DEGRADE)")) is True
    assert test(DEX_NEG, options_events=(DEX_NEG_TOKEN,), conditions=(("options_fraicheur", "PERIME"),))
    # a kind with a sens: the condition names one, or none (either)
    up = "options SPY/CROISEMENT_ZERO_GAMMA/HAUSSE"
    crossing = EventCondition("options SPY", "CROISEMENT_ZERO_GAMMA", "HAUSSE")
    assert test(crossing, options_events=(up,)) is True
    assert test(replace(crossing, sens="BAISSE"), options_events=(up,)) is False
    assert test(replace(crossing, sens=None), options_events=(up,)) is True


def test_the_laboratory_reads_the_options_events_as_a_frozen_confluence_does() -> None:
    day = after(1)
    rows = [
        row(day, 0, options_events=(DEX_NEG_TOKEN,)),
        row(day, 1),
        row(day, 2, conditions=(("options_fraicheur", "PERIME"),)),
        row(day, 3, options_events=(f"{DEX_NEG_TOKEN} (DEGRADE)",)),
        row(day, 4, stopped=("options",)),
        row(day, 5, options_events=(DEX_POS_TOKEN,)),
    ]
    obs, added = laboratory.with_options_events(build(rows, "ES", None, True))
    conditions = {obs.literals[j].condition for j in added}
    assert conditions == {DEX_NEG, EventCondition("greeks SPY", "SIGNE_DEX_POSITIF", None)}
    for j in added:
        condition = obs.literals[j].condition
        assert isinstance(condition, EventCondition)
        for i, item in enumerate(obs.rows):
            state = options_event_test(condition, row_view(item))
            assert (bool(obs.known[i, j]), bool(obs.true[i, j])) == (state is not None, state is True)
    negative = next(j for j in added if obs.literals[j].condition == DEX_NEG)
    assert obs.known[:, negative].tolist() == [True, True, False, False, False, True]


# ------------------------------------------------------------------------------------------- the register
def test_a_line_frozen_under_v1_keeps_its_seal_its_format_and_its_rows_own_results() -> None:
    frozen = v1_frozen()
    assert frozen.formula == FORMULA_V1 and frozen.pricing is None
    assert frozen.seal == V1_SEAL
    raw = json.loads(json.dumps(frozen_to_dict(frozen)))
    assert (
        raw["formule"] == FORMULA_V1 and "position_jugee" not in raw and "position" not in raw["confluence"]
    )
    assert frozen_from_dict(raw) == frozen
    cell = FutureCell("COMPLET", -8, 2, 10, Decimal("-40.10"), Decimal("37.40"))
    assert frozen.result(cell, "VENTE") == Decimal("37.40")  # the row's own result, its own costs
    with pytest.raises(ValueError, match="une ligne v1 ne porte pas de position jugée"):
        frozen_from_dict({**raw, "position_jugee": PRICING.to_dict()})


def test_a_line_frozen_under_v2_carries_its_position_and_cannot_be_changed_unnoticed() -> None:
    frozen = v2_frozen()
    raw = json.loads(json.dumps(frozen_to_dict(frozen)))
    assert raw["formule"] == FORMULA_V2 and raw["confluence"]["position"] == "MES"
    assert raw["position_jugee"] == {
        "contrat": "MES",
        "modele_couts": "reference_v1",
        "commission_aller_retour_usd": "1.02",
        "glissement_ticks_par_cote": "1",
        "valeur_tick_usd": "1.25",
        "ordre": "market",
        "stop_risque_ticks": 197,
        "risque_max_usd": "250",
    }
    assert frozen_from_dict(raw) == frozen
    # the seal covers the position: a wider stop or a lower commission written after the freeze is refused
    for key, value in (("stop_risque_ticks", 400), ("commission_aller_retour_usd", "0.50")):
        with pytest.raises(ValueError, match="SPY-DEX-NEG-VENTE-5 : modifiée après son gel"):
            frozen_from_dict({**raw, "position_jugee": {**raw["position_jugee"], key: value}})
    with pytest.raises(ValueError, match="une ligne v2 porte sa position jugée"):
        frozen_from_dict({k: v for k, v in raw.items() if k != "position_jugee"})
    with pytest.raises(ValueError, match="une ligne v2 porte sa position jugée"):
        frozen_from_dict({**raw, "position_jugee": {**raw["position_jugee"], "contrat": "ES"}})
    with pytest.raises(ValueError, match="protocole 'confluences_v9' inconnu"):
        frozen_from_dict({**raw, "formule": "confluences_v9"})
    assert replace(frozen, formula=FORMULA_V1, pricing=None).seal != frozen.seal  # the protocol is sealed


# ------------------------------------------------------------------------------------------- the position
def test_the_position_of_the_repository_s_configuration_is_one_mes_within_250_dollars() -> None:
    assert cli._position_pricing(load_config(), "ES", "MES") == PRICING
    assert PRICING.describe() == (
        "1 MES : commission 1,02 $ aller-retour, glissement 1 tick(s) par côté, tick 1,25 $, ordre market, "
        "stop de risque 197 ticks (250 $ coûts compris)"
    )


def test_the_v2_result_is_the_frozen_position_s() -> None:
    sold = FutureCell("COMPLET", -8, 2, 10, Decimal("999"), Decimal("999"))
    # 8 ticks lower: (8 - 2 ticks of slippage) x 1.25 $ - 1.02 $ of commission
    assert PRICING.result(sold, "VENTE") == Decimal("6.48")
    assert PRICING.result(sold, "ACHAT") == Decimal("-13.52")  # (-8 - 2) x 1.25 - 1.02
    # the adverse excursion reached the risk stop: out at the stop, costs included, within the 250 $
    squeezed = FutureCell("COMPLET", -8, 197, 10, Decimal("0"), Decimal("0"))
    assert PRICING.result(squeezed, "VENTE") == Decimal("-249.77")  # (-197 - 2) x 1.25 - 1.02
    assert PRICING.result(squeezed, "ACHAT") == Decimal("-13.52")  # bought, its adverse side is the low
    assert PRICING.result(FutureCell("INCOMPLET", -8, 2, 10, None, None), "VENTE") is None
    assert PRICING.result(FutureCell("COMPLET", None, None, None, None, None), "VENTE") is None


def test_a_v2_confluence_is_judged_on_its_frozen_position_never_on_the_rows_own_results() -> None:
    rows = [
        row(
            after(k),
            minute,
            options_events=(DEX_NEG_TOKEN,) if minute % 3 == 0 else (),
            move=-8 if minute % 3 == 0 else 2,
            up=2,
            down=10,
            buy=-999.0,
            sell=999.0,
        )
        for k in range(1, 6)
        for minute in range(12)
    ]
    frozen = v2_frozen()
    [judged] = evaluate([frozen], rows, SETTINGS)
    assert judged.present.n == 20 and judged.present.mean == pytest.approx(6.48)
    [absent] = judged.comparisons
    assert absent.group.mean == pytest.approx(-6.02)  # sold 2 ticks higher: (-2 - 2) x 1.25 - 1.02
    assert judged.verdict is Verdict.SUPERIEURE_HORS_ECHANTILLON
    own = replace(
        frozen, confluence=replace(frozen.confluence, position=None), formula=FORMULA_V1, pricing=None
    )
    [as_v1] = evaluate([own], rows, SETTINGS)
    assert as_v1.present.mean == pytest.approx(999.0)  # v1: the rows' own results


# ------------------------------------------------------------------------------------------- laboratory
def test_a_laboratory_candidate_has_a_readable_and_stable_identifier() -> None:
    charm = EventCondition("greeks SPX", "SIGNE_CHARM_NEGATIF", None)
    first = _candidate_id(charm, "VENTE", "1 h")
    assert re.fullmatch(r"SPX-SIGNE-CHARM-NEGATIF-VENTE-1H-[0-9a-f]{6}", first)
    assert _candidate_id(charm, "VENTE", "1 h") == first
    negative = _candidate_id(DEX_NEG, "VENTE", "5 min")
    positive = _candidate_id(EventCondition("greeks SPY", "SIGNE_DEX_POSITIF", None), "VENTE", "5 min")
    assert negative.startswith("SPY-SIGNE-DEX-NEGATIF-VENTE-5MIN-") and len(negative) == 39
    assert positive.startswith("SPY-SIGNE-DEX-POSITIF-VENTE-5MIN-") and positive[-6:] != negative[-6:]
    long = _candidate_id(
        EventCondition("orderflow", "ABSORPTION_POTENTIELLE", "BID"), "ACHAT", "fin de séance"
    )
    assert long.startswith("ABSORPTION-POTE-ACHAT-FINDESEANCE-") and len(long) == 40
    state = _candidate_id(StateCondition("volatilite", "FORTE"), "ACHAT", "15 min")
    assert state.startswith("VOLATILITE-FORTE-ACHAT-15MIN-")


# ------------------------------------------------------------------------------------------- command line
@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


CANDIDATES = """\
confluences:
  - id: SPY-DEX-NEG-VENTE-5
    hypothese: Ecrite avant toute evaluation (test).
    instrument: ES
    sens: VENTE
    horizon: 5 min
    conditions:
      - evenement: greeks SPY/SIGNE_DEX_NEGATIF
  - id: SPX-CHARM-NEG-VENTE-1H
    hypothese: Ecrite avant toute evaluation (test).
    instrument: ES
    position: MES
    sens: VENTE
    horizon: 1 h
    jours_evaluation: 30
    conditions:
      - evenement: greeks SPX/SIGNE_CHARM_NEGATIF
"""
REFUSED = """\
confluences:
  - id: R1
    hypothese: h (test).
    instrument: ES
    position: NQ
    sens: VENTE
    horizon: 5 min
    conditions:
      - evenement: greeks SPY/SIGNE_DEX
  - id: R2
    hypothese: h (test).
    instrument: ES
    sens: VENTE
    horizon: 5 min
    conditions:
      - evenement: greeks SPY/SIGNE_DEX_NEGATIF/BAISSE
      - evenement: greeks QQQ/SIGNE_DEX_NEGATIF
"""


def test_cli_freezes_options_events_with_their_position_under_v2(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    candidates = project / "research" / "private" / "confluences.yaml"
    register_path = project / "research" / "private" / "confluences_gelees.jsonl"
    candidates.parent.mkdir(parents=True)
    candidates.write_text(REFUSED, encoding="utf-8")
    assert cli.main(["confluences", "geler"]) == 1
    out = capsys.readouterr().out
    assert "R1 : position 'NQ' inconnue (ES, MES)" in out
    assert "R1 : événement greeks SPY/SIGNE_DEX : genre d'événement inconnu de greeks SPY" in out
    assert (
        "R2 : événement greeks SPY/SIGNE_DEX_NEGATIF/BAISSE : sens impossible pour ce genre "
        "(sens possibles : aucun : écrivez source/GENRE)"
    ) in out
    assert (
        "R2 : événement greeks QQQ/SIGNE_DEX_NEGATIF : source options inconnue (sources possibles : "
        "gamma SPX, gamma SPY, greeks SPX, greeks SPY, options SPX, options SPY)"
    ) in out
    assert not register_path.exists()
    candidates.write_text(CANDIDATES, encoding="utf-8")
    assert cli.main(["confluences", "geler"]) == 0
    out = capsys.readouterr().out
    assert "(confluences_v2) :" in out
    assert "    Conditions : événement greeks SPY/SIGNE_DEX_NEGATIF" in out
    assert out.count(f"    Position jugée : {PRICING.describe()}") == 2
    lines = [frozen_from_dict(json.loads(line)) for line in register_path.read_text("utf-8").splitlines()]
    assert [(f.formula, f.confluence.position, f.pricing) for f in lines] == [
        (FORMULA_V2, "MES", PRICING)
    ] * 2
    cfg = load_config()
    assert [f.confluence.evaluation_days for f in lines] == [cfg.confluences.default_evaluation_days, 30]
    assert lines[1].previous == lines[0].seal
    # the same file again: nothing new; a frozen hypothesis never changes
    assert cli.main(["confluences", "geler"]) == 0
    out = capsys.readouterr().out
    assert "Déjà gelée, inchangée : SPY-DEX-NEG-VENTE-5" in out and "Rien de nouveau à geler." in out
    candidates.write_text(CANDIDATES.replace("horizon: 5 min", "horizon: 15 min"), encoding="utf-8")
    assert cli.main(["confluences", "geler"]) == 1
    assert "SPY-DEX-NEG-VENTE-5 : déjà gelée le " in capsys.readouterr().out
    assert len(register_path.read_text("utf-8").splitlines()) == 2


def test_cli_still_finds_a_v1_line_unchanged(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A confluence frozen before v2, written again as it was (no position), is the same; with a position it
    is another one, which needs its own identifier."""
    frozen = v1_frozen()
    register_path = project / "research" / "private" / "confluences_gelees.jsonl"
    register_path.parent.mkdir(parents=True)
    register_path.write_text(json.dumps(frozen_to_dict(frozen)) + "\n", encoding="utf-8")
    item = """\
confluences:
  - id: H1
    hypothese: hypothese ecrite avant (test)
    instrument: MES
    sens: VENTE
    horizon: 15 min
    jours_evaluation: 20
    conditions:
      - dimension: volatilite
        valeur: FORTE
      - evenement: orderflow/ABSORPTION_POTENTIELLE/BID
"""
    candidates = project / "research" / "private" / "confluences.yaml"
    candidates.write_text(item, encoding="utf-8")
    assert cli.main(["confluences", "geler"]) == 0
    assert "Déjà gelée, inchangée : H1 (le 2026-12-08)." in capsys.readouterr().out
    candidates.write_text(
        item.replace("    instrument: MES\n", "    instrument: MES\n    position: MES\n"), "utf-8"
    )
    assert cli.main(["confluences", "geler"]) == 1
    assert "(par exemple H1-v2)" in capsys.readouterr().out
    assert register_path.read_text("utf-8").count("\n") == 1
