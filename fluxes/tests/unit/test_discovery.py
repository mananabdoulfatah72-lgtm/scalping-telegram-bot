"""Discovery engine v1 (SYNTHETIC_TEST rows only: the effects below are planted on purpose, never measured on
a market). The literals read only what a bar knew at its close; exploration, validation and test sessions
stay apart; a planted interaction is found and validated on sessions the search never saw, noise is not; the
library is append-only and chained; a validated candidate is frozen by the existing protocol."""

from __future__ import annotations

import itertools
import json
import random
import re
import shutil
from collections.abc import Iterable, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest
import yaml
from pydantic import ValidationError

from fluxes import cli
from fluxes.config.loader import load_config
from fluxes.config.models import DiscoverySettings
from fluxes.core.time import NS_PER_S, datetime_to_ns
from fluxes.discovery.dataset import DatasetRefusedError, Observations, build, split_days, vocabulary
from fluxes.discovery.library import (
    EXPLORATORY,
    VALIDATED,
    LibraryError,
    append_records,
    candidate_record,
    freeze_file,
    read_library,
    run_id,
    run_record,
    validate,
)
from fluxes.discovery.render import WARNING, report_lines
from fluxes.discovery.search import Rule, RuleStats, SearchResult, describe, rows_of, search
from fluxes.intelligence import fusion
from fluxes.intelligence.fusion import BarFacts, FusionRow, FutureCell
from fluxes.validation.confluences import EventCondition, StateCondition, parse_confluence

ROOT = Path(__file__).resolve().parents[2]
FP = "0123456789abcdef"
HORIZONS = ("5 min", "15 min")
ALL_DATA = {"prix": True, "agresseur": True, "carnet": True}
ABSORPTION = "orderflow/ABSORPTION_POTENTIELLE/BID"
HOT = StateCondition("volatilite", "FORTE")
ABSORBED = EventCondition("orderflow", "ABSORPTION_POTENTIELLE", "BID")
FIRST = date(2027, 1, 4)
SETTINGS = DiscoverySettings(
    schema_version=1,
    status="PROVISIONAL",
    instrument="ES",
    max_conditions=2,
    exploration_share=0.6,
    embargo_days=1,
    min_exploration_days=10,
    min_validation_days=10,
    min_present=30,
    min_present_days=5,
    min_compared=30,
    max_candidates=5,
    max_overlap=0.8,
    alpha=0.05,
    replicates=999,
    seed=7,
    confidence=0.9,
    prospective_days=20,
    ok_bars_only=True,
    library_dir="research/private/decouverte",
)


# ------------------------------------------------------------------------------------------- helpers
def sessions(n: int) -> list[date]:
    return [FIRST + timedelta(days=k) for k in range(n)]


def row(
    day: date,
    minute: int,
    *,
    conditions: Iterable[tuple[str, str]] = (),
    events: Iterable[str] = (),
    degraded: Iterable[str] = (),
    options_events: Iterable[str] = (),
    buy: float | None = 0.0,
    sell: float | None = 0.0,
    status: str = "COMPLET",
    symbol: str = "ESZ6",
    instrument: str = "ES",
    fingerprint: str = FP,
    quality: str = "OK",
    costs: str = "test",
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
        known_label="test",
        bar_quality=quality,
        complete=ALL_DATA,
        stopped=(),
        costs=costs,
        fingerprint=fingerprint,
        conditions=tuple(conditions),
        events=frozenset(events),
        degraded_events=frozenset(degraded),
        options_events=frozenset(options_events),
    )

    def money(value: float | None) -> Decimal | None:
        return None if value is None else Decimal(f"{value:.2f}")

    cell = FutureCell(status, 0, 6, 3, money(buy), money(sell))
    return FusionRow(facts, dict.fromkeys(HORIZONS, cell))


def market(days: Sequence[date], effect: float, seed: int = 5, bars: int = 60) -> list[FusionRow]:
    """volatilite FORTE on about half the bars and an absorption at the bid on about a third, drawn apart;
    bought, a bar with BOTH earns ``effect`` dollars more (one of them alone: nothing); the structure changes
    nothing. A shift per day, shared by its bars."""
    rng = random.Random(seed)
    out: list[FusionRow] = []
    for day in days:
        shift = rng.gauss(0.0, 5.0)
        for i in range(bars):
            hot, absorbed = rng.random() < 0.5, rng.random() < 0.3
            value = shift + (effect if hot and absorbed else 0.0) + rng.gauss(0.0, 10.0)
            out.append(
                row(
                    day,
                    i,
                    conditions=(
                        ("volatilite", "FORTE" if hot else "NORMALE"),
                        ("structure", rng.choice(("HAUSSIERE", "BAISSIERE"))),
                    ),
                    events=(ABSORPTION,) if absorbed else (),
                    buy=value,
                    sell=-value - 5.0,
                )
            )
    return out


def run(rows: Sequence[FusionRow]) -> tuple[Observations, list[RuleStats], SearchResult]:
    obs = build(rows, "ES", None, True)
    split = split_days(obs.days, 0.6, 1, 10, 10)
    result = search(obs, split.exploration, SETTINGS)
    return obs, list(result.retained), result


def literal_index(obs: Observations, condition: object) -> int:
    return next(i for i, literal in enumerate(obs.literals) if literal.condition == condition)


def find(obs: Observations, retained: Sequence[RuleStats], *conditions: object) -> RuleStats:
    wanted = tuple(sorted(literal_index(obs, c) for c in conditions))
    return next(s for s in retained if s.rule.literals == wanted and s.rule.side == 0)


def with_futures(rows: Sequence[FusionRow], days: set[date], shift: float) -> list[FusionRow]:
    """``rows`` with the results of the sessions ``days`` moved by ``shift`` dollars (nothing else)."""
    out: list[FusionRow] = []
    for r in rows:
        if r.facts.day not in days:
            out.append(r)
            continue
        cell = next(iter(r.futures.values()))
        moved = replace(
            cell,
            net_buy_usd=None if cell.net_buy_usd is None else cell.net_buy_usd + Decimal(str(shift)),
            net_sell_usd=None if cell.net_sell_usd is None else cell.net_sell_usd - Decimal(str(shift)),
        )
        out.append(FusionRow(r.facts, dict.fromkeys(HORIZONS, moved)))
    return out


# ------------------------------------------------------------------------------------------- dataset
def test_the_literals_read_only_what_the_bar_knew_at_its_close() -> None:
    rows = market(sessions(12), effect=30.0)
    obs = build(rows, "ES", None, True)
    shuffled = list(rows)
    futures = [r.futures for r in rows]
    random.Random(1).shuffle(futures)
    other = build([FusionRow(r.facts, f) for r, f in zip(shuffled, futures, strict=True)], "ES", None, True)
    assert other.literals == obs.literals
    assert np.array_equal(other.true, obs.true) and np.array_equal(other.known, obs.known)
    assert not np.array_equal(other.net, obs.net)
    labels = {literal.label for literal in obs.literals}
    assert labels == {
        "événement orderflow/ABSORPTION_POTENTIELLE/BID",
        "structure = BAISSIERE",
        "structure = HAUSSIERE",
        "volatilite = FORTE",
        "volatilite = NORMALE",
    }


def test_unknown_values_degraded_events_and_options_events_are_never_literals() -> None:
    day = FIRST
    rows = [
        row(day, 0, conditions=(("volatilite", "INDETERMINE"),), options_events=("options/GEX/HAUSSE",)),
        row(day, 1, conditions=(("volatilite", "FORTE"),), degraded=(ABSORPTION,)),
        row(day, 2, conditions=(("volatilite", "NORMALE"),), events=(ABSORPTION,)),
        row(day, 3, conditions=(("volatilite", "INDISPONIBLE"),)),
    ]
    obs = build(rows, "ES", None, True)
    assert [literal.label for literal in obs.literals] == [
        "volatilite = FORTE",
        "volatilite = NORMALE",
        "événement orderflow/ABSORPTION_POTENTIELLE/BID",
    ]
    assert vocabulary(rows) == obs.literals
    # rows 0 and 3: the volatility unknown; row 1: the event seen on degraded data, neither present nor absent
    assert obs.known.tolist() == [
        [False, False, True],
        [True, True, False],
        [True, True, True],
        [False, False, True],
    ]
    assert obs.true.tolist() == [[False] * 3, [True, False, False], [False, True, True], [False] * 3]


def test_the_dataset_refuses_mixed_parameters_or_costs_and_keeps_one_contract() -> None:
    days = sessions(3)
    rows = [row(d, i) for d in days for i in range(3)]
    rows += [row(days[0], i, fingerprint="fedcba9876543210") for i in range(5, 7)]
    with pytest.raises(DatasetRefusedError, match=r"plusieurs empreintes des moteurs .* \(--empreinte\)"):
        build(rows, "ES", None, True)
    obs = build(rows, "ES", FP, True)
    assert len(obs.rows) == 9 and obs.excluded == {"paramètres des moteurs différents": 2}
    with pytest.raises(DatasetRefusedError, match="aucune barre ES avec l'empreinte 0000000000000000"):
        build(rows, "ES", "0000000000000000", True)
    costly = [row(d, i, costs="test" if i else "autre") for d in days for i in range(3)]
    with pytest.raises(DatasetRefusedError, match="plusieurs hypothèses de coûts"):
        build(costly, "ES", None, True)
    roll = [row(days[0], i, symbol="ESZ6") for i in range(4)] + [row(days[0], 9, symbol="ESH7")]
    roll += [row(days[0], i, instrument="MES", symbol="MESZ6") for i in range(4)]
    roll += [row(days[1], i, quality="DEGRADEE") for i in range(2)] + [row(days[1], 5)]
    obs = build(roll, "ES", None, True)
    assert len(obs.rows) == 5 and {r.facts.symbol for r in obs.rows} == {"ESZ6"}
    assert obs.excluded == {
        "autre contrat du même instrument le même jour": 1,
        "barre de qualité autre que OK": 2,
    }
    with pytest.raises(DatasetRefusedError, match="aucune barre NQ"):
        build(roll, "NQ", None, True)


def test_the_sessions_are_split_in_time_order_and_never_mixed() -> None:
    days = sessions(30)
    shuffled = list(days)
    random.Random(2).shuffle(shuffled)
    split = split_days(shuffled, 0.6, 1, 10, 10)
    assert split.exploration == tuple(days[:18]) and split.embargo == (days[18],)
    assert split.validation == tuple(days[19:])
    assert max(split.exploration) < min(split.embargo) <= max(split.embargo) < min(split.validation)
    assert split.exploration_ready and split.validation_ready and split.reasons == ()
    few = split_days(days[:20], 0.6, 1, 10, 10)
    assert few.exploration_ready and not few.validation_ready
    assert few.reasons == ("validation : 7 séance(s), 10 au moins",)
    none = split_days(days[:5], 0.6, 1, 10, 10)
    assert not none.exploration_ready and not none.validation_ready
    assert none.reasons == ("exploration : 3 séance(s), 10 au moins", "validation : 1 séance(s), 10 au moins")


# ------------------------------------------------------------------------------------------- search
def test_the_search_pools_exactly_the_bars_it_names_after_costs() -> None:
    obs, retained, result = run(market(sessions(30), effect=30.0))
    pair = find(obs, retained, HOT, ABSORBED)
    explored = set(result.days)
    present, absent, without_hot, without_absorbed, every = [], [], [], [], []
    for r in obs.rows:
        if r.facts.day not in explored:
            continue
        net = float(r.futures[obs.horizons[pair.rule.horizon]].net_buy_usd or 0)
        hot = dict(r.facts.conditions)["volatilite"] == "FORTE"
        absorbed = ABSORPTION in r.facts.events
        every.append(net)
        (present if hot and absorbed else absent).append(net)
        if absorbed and not hot:
            without_hot.append(net)
        if hot and not absorbed:
            without_absorbed.append(net)
    assert (pair.present_n, pair.absent_n) == (len(present), len(absent))
    assert pair.present_mean == pytest.approx(sum(present) / len(present))
    assert pair.absent_mean == pytest.approx(sum(absent) / len(absent))
    assert pair.reference_mean == pytest.approx(sum(every) / len(every))
    without = {obs.literals[i].condition: (n, mean) for i, n, mean in pair.without}
    assert without[HOT][0] == len(without_hot)
    assert without[HOT][1] == pytest.approx(sum(without_hot) / len(without_hot))
    assert without[ABSORBED][1] == pytest.approx(sum(without_absorbed) / len(without_absorbed))
    assert pair.present_days == 18 and pair.score > 5
    assert (pair.favourable_median, pair.adverse_median) == (6.0, 3.0)  # bought: up 6 ticks, down 3
    assert result.examined == (5 + 8) * 2 * 2  # 5 single literals, 8 pairs of different groups
    assert len({(s.rule.literals, s.rule.side) for s in retained}) == len(retained)  # one horizon per finding


def test_the_contexts_say_where_a_rule_gave_what_without_testing() -> None:
    obs, _, result = run(market(sessions(30), effect=30.0))
    rows = rows_of(obs, result.days)
    by_horizon, by_regime = describe(obs, rows, Rule((literal_index(obs, ABSORBED),), 0, 1))
    assert [c.label for c in by_horizon] == list(HORIZONS)
    cells = {c.label: c for c in by_regime}
    assert set(cells) == {"volatilite = FORTE", "volatilite = NORMALE"}
    assert cells["volatilite = FORTE"].mean is not None and cells["volatilite = NORMALE"].mean is not None
    assert cells["volatilite = FORTE"].mean > cells["volatilite = NORMALE"].mean + 20  # the planted context


def test_the_exploration_never_reads_the_sessions_of_validation() -> None:
    rows = market(sessions(30), effect=30.0)
    obs, retained, result = run(rows)
    split = split_days(obs.days, 0.6, 1, 10, 10)
    later = set(split.embargo) | set(split.validation)
    moved = with_futures(rows, later, 1000.0)
    _, retained_moved, result_moved = run(moved)
    assert retained_moved == retained
    assert (result_moved.judgeable, result_moved.beating) == (result.judgeable, result.beating)
    # and the validation never reads the sessions of exploration
    name = run_id(obs, SETTINGS)
    first = validate(obs, split, result, rows, SETTINGS, name)
    second = validate(obs, split, result, with_futures(rows, set(split.exploration), -500.0), SETTINGS, name)
    assert [(c.status, c.evaluation) for c in first] == [(c.status, c.evaluation) for c in second]


# ------------------------------------------------------------------------------------------- validation
def test_a_planted_interaction_is_found_then_validated_on_unseen_sessions() -> None:
    rows = market(sessions(30), effect=30.0)
    obs, retained, result = run(rows)
    split = split_days(obs.days, 0.6, 1, 10, 10)
    name = run_id(obs, SETTINGS)
    assert name == run_id(obs, SETTINGS)  # the same data and conventions: the same run
    candidates = validate(obs, split, result, rows, SETTINGS, name)
    pair = find(obs, retained, HOT, ABSORBED)
    planted = next(c for c in candidates if c.stats == pair)
    assert planted.status == VALIDATED and planted.evaluation is not None
    assert planted.evaluation.days == split.validation and planted.evaluation.family == len(candidates)
    assert [c.name for c in planted.evaluation.comparisons] == [
        "absente",
        "sans volatilite = FORTE",
        "sans événement orderflow/ABSORPTION_POTENTIELLE/BID",
    ]
    assert re.fullmatch(r"DEC-[0-9a-f]{8}-0[1-5]", planted.confluence.confluence_id)
    assert "jamais un signal" in planted.confluence.hypothesis
    text = freeze_file(candidates, SETTINGS)
    assert text is not None
    items = yaml.safe_load(text)["confluences"]
    frozen = [parse_confluence(item, 0) for item in items]
    assert planted.confluence.confluence_id in {c.confluence_id for c in frozen}
    again = next(c for c in frozen if c.confluence_id == planted.confluence.confluence_id)
    assert again.evaluation_days == SETTINGS.prospective_days  # the test: sessions after the freeze
    assert set(again.conditions) == {HOT, ABSORBED} and (again.sens, again.instrument) == ("ACHAT", "ES")
    assert all(s.present_mean > 0 for s in retained)  # better than its absence but losing: never kept
    for candidate in candidates:
        if candidate.status == VALIDATED:
            assert candidate.evaluation is not None and (candidate.evaluation.present.mean or 0) > 0
    lines = report_lines(obs, split, result, candidates, SETTINGS, "test", name, diagnostic=False)
    assert lines[1] == WARNING
    assert f"Candidate {planted.confluence.confluence_id} : VALIDEE" in lines
    assert any(line.startswith("    p ") and "Holm sur" in line for line in lines)


def test_better_than_its_absence_but_losing_after_costs_is_rejected() -> None:
    """The planted effect stays on the sessions of validation, but every result there falls by 40 dollars:
    still better than its comparison groups, no longer positive after costs."""
    rows = market(sessions(30), effect=30.0)
    obs, retained, result = run(rows)
    split = split_days(obs.days, 0.6, 1, 10, 10)
    lower = with_futures(rows, set(split.validation), -40.0)
    candidates = validate(obs, split, result, lower, SETTINGS, run_id(obs, SETTINGS))
    pair = find(obs, retained, HOT, ABSORBED)
    planted = next(c for c in candidates if c.stats == pair)
    assert planted.evaluation is not None
    assert planted.evaluation.verdict.value == "SUPERIEURE_HORS_ECHANTILLON"
    assert planted.status == "REJETEE" and "pas positif sur la validation" in planted.note
    assert freeze_file(candidates, SETTINGS) is None


def test_noise_is_never_validated() -> None:
    rows = market(sessions(30), effect=0.0, seed=8)
    obs, retained, result = run(rows)
    split = split_days(obs.days, 0.6, 1, 10, 10)
    candidates = validate(obs, split, result, rows, SETTINGS, run_id(obs, SETTINGS))
    assert retained  # the best of noise always looks good in exploration
    assert candidates and all(c.status != VALIDATED for c in candidates)
    assert freeze_file(candidates, SETTINGS) is None


def test_without_enough_sessions_of_validation_the_rules_stay_exploratory() -> None:
    rows = market(sessions(20), effect=30.0)
    obs = build(rows, "ES", None, True)
    split = split_days(obs.days, 0.6, 1, 10, 10)
    result = search(obs, split.exploration, SETTINGS)
    candidates = validate(obs, split, result, rows, SETTINGS, run_id(obs, SETTINGS))
    assert candidates and all(c.status == EXPLORATORY and c.evaluation is None for c in candidates)
    assert candidates[0].note == "validation impossible : validation : 7 séance(s), 10 au moins"
    assert freeze_file(candidates, SETTINGS) is None


# ------------------------------------------------------------------------------------------- library
def test_the_library_is_append_only_and_chained(tmp_path: Path) -> None:
    rows = market(sessions(30), effect=30.0)
    obs, _, result = run(rows)
    split = split_days(obs.days, 0.6, 1, 10, 10)
    name = run_id(obs, SETTINGS)
    candidates = validate(obs, split, result, rows, SETTINGS, name)
    path = tmp_path / "bibliotheque.jsonl"
    records = [run_record(name, 0, obs, split, result, SETTINGS, "test")]
    records += [candidate_record(name, obs, c) for c in candidates]
    append_records(path, records[:2])
    append_records(path, records[2:])
    read, problems = read_library(path)
    assert problems == [] and len(read) == len(records)
    assert read[0]["precedent"] == ""
    assert all(b["precedent"] == a["sceau"] for a, b in itertools.pairwise(read))
    assert read[0]["parametres"]["seed"] == 7 and read[0]["exploration"]["seances"] == 18
    validated = next(r for r in read if r.get("statut") == VALIDATED)
    assert validated["validation"]["famille_holm"] == len(candidates)
    lines = path.read_text(encoding="utf-8").splitlines()
    changed = json.loads(lines[1])
    changed["statut"] = VALIDATED if changed["statut"] != VALIDATED else "REJETEE"
    path.write_text("\n".join([lines[0], json.dumps(changed), *lines[2:]]) + "\n", encoding="utf-8")
    assert read_library(path)[1] == ["ligne 2 : contenu modifié après son écriture"]
    with pytest.raises(LibraryError, match="rien n'est écrit"):
        append_records(path, records[:1])
    path.write_text("\n".join([lines[0], *lines[2:]]) + "\n", encoding="utf-8")
    assert read_library(path)[1] == ["ligne 2 : la chaîne est rompue (une ligne retirée ou déplacée)"]


def test_the_settings_are_read_from_config_and_checked() -> None:
    cfg = load_config()
    assert cfg.discovery.status == "PROVISIONAL" and cfg.discovery.instrument == "ES"
    assert cfg.discovery.min_present_days <= cfg.discovery.min_validation_days
    assert (
        cfg.confluences.min_evaluation_days
        <= cfg.discovery.prospective_days
        <= cfg.confluences.max_evaluation_days
    )
    with pytest.raises(ValidationError, match="min_present_days"):
        DiscoverySettings.model_validate({**SETTINGS.model_dump(), "min_present_days": 11})
    with pytest.raises(ValidationError):
        DiscoverySettings.model_validate({**SETTINGS.model_dump(), "max_conditions": 3})


# ------------------------------------------------------------------------------------------- CLI
@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    settings = tmp_path / "config" / "decouverte.yaml"
    text = settings.read_text(encoding="utf-8")
    text = re.sub(r"(?m)^replicates: \d+", "replicates: 999", text)
    text = re.sub(r"(?m)^max_candidates: \d+", "max_candidates: 5", text)
    settings.write_text(text, encoding="utf-8")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def _write_table(path: Path, rows: Sequence[FusionRow]) -> None:
    dimensions = ("volatilite", "structure")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        handle.write(fusion.csv_line(fusion.header(dimensions, HORIZONS)))
        for item in rows:
            handle.write(fusion.csv_line(fusion.row_cells(item, dimensions, HORIZONS)))


def test_cli_explores_validates_keeps_and_hands_over_to_the_freeze(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_table(project / "reports" / "resultats" / "fusion_rejeu_tout.csv", market(sessions(30), 30.0))
    assert cli.main(["decouverte", "explorer"]) == 0
    out = capsys.readouterr().out
    assert WARNING in out and "Découpage chronologique : exploration 18 séance(s)" in out
    assert re.search(r"Candidate DEC-[0-9a-f]{8}-0\d : VALIDEE", out)
    command = re.search(r"uv run fluxes confluences geler --fichier (\S+)", out)
    assert command is not None and "Attention : les tables étudiées ont l'empreinte des moteurs" in out
    library = project / "research" / "private" / "decouverte" / "bibliotheque.jsonl"
    lines = library.read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[0])["type"] == "execution" and len(lines) > 1
    assert len(list((project / "reports" / "decouverte").glob("decouverte_*.md"))) == 1
    # the same data, the same conventions: the same run, nothing added
    assert cli.main(["decouverte", "explorer"]) == 0
    assert "déjà dans la bibliothèque" in capsys.readouterr().out
    assert library.read_text(encoding="utf-8").splitlines() == lines
    # the validated candidates pass the checks of the existing freeze, unchanged
    assert cli.main(["confluences", "geler", "--fichier", str(project / command.group(1))]) == 0
    register = project / "research" / "private" / "confluences_gelees.jsonl"
    frozen = [json.loads(line) for line in register.read_text(encoding="utf-8").splitlines()]
    assert frozen and all(f["confluence"]["id"].startswith("DEC-") for f in frozen)
    assert all(f["confluence"]["jours_evaluation"] == 20 for f in frozen)


def test_cli_waits_for_enough_sessions_and_the_diagnostic_writes_nothing(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["decouverte", "explorer"]) == 1
    assert "Aucune table de fusion" in capsys.readouterr().out
    _write_table(project / "reports" / "resultats" / "fusion_rejeu_tout.csv", market(sessions(12), 30.0))
    assert cli.main(["decouverte", "explorer"]) == 1
    out = capsys.readouterr().out
    assert "Découverte impossible pour l'instant : 12 séance(s) ES enregistrée(s)." in out
    assert "  - exploration : 7 séance(s), 10 au moins" in out
    assert cli.main(["decouverte", "explorer", "--diagnostic"]) == 0
    out = capsys.readouterr().out
    assert "DIAGNOSTIC : rien n'est écrit, rien n'est validé" in out
    assert "Non jugée : diagnostic : aucune validation" in out
    assert not (project / "research").exists() and not (project / "reports" / "decouverte").exists()
