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
from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest
import yaml
from pydantic import ValidationError

from discovery_synthetic import (
    ABSORBED,
    ABSORPTION,
    FIRST,
    FP,
    HORIZONS,
    HOT,
    SETTINGS,
    literal_index,
    market,
    row,
    sessions,
    write_table,
)
from fluxes import cli
from fluxes.config.loader import load_config
from fluxes.config.models import DiscoverySettings
from fluxes.discovery.dataset import (
    DatasetRefusedError,
    Observations,
    Pricing,
    build,
    reprice,
    split_days,
    vocabulary,
)
from fluxes.discovery.descriptive import effects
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
from fluxes.discovery.search import (
    SCORE_METHOD,
    Rule,
    RuleStats,
    SearchResult,
    describe,
    floored_variance,
    rows_of,
    search,
    student_scale,
)
from fluxes.intelligence.fusion import FusionRow, FutureCell
from fluxes.multi_horizon.outcomes import cost_assumption
from fluxes.multi_horizon.position import risk_stop_ticks
from fluxes.validation.confluences import parse_confluence

ROOT = Path(__file__).resolve().parents[2]


def run(rows: Sequence[FusionRow]) -> tuple[Observations, list[RuleStats], SearchResult]:
    obs = build(rows, "ES", None, True)
    split = split_days(obs.days, 0.6, 1, 10, 10)
    result = search(obs, split.exploration, SETTINGS)
    return obs, list(result.retained), result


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


def pricing_of(root: str) -> Pricing:
    cfg = load_config()
    spec = next(s for s in cfg.instruments.values() if s.root == root)
    costs = cost_assumption(cfg.costs, cfg.horizons, spec)
    return Pricing(costs, risk_stop_ticks(costs, Decimal(250)))


def test_the_results_are_those_of_the_traded_position_with_its_costs_and_risk_stop() -> None:
    """The rows give the move in ticks (ES); the result is that of one MES, with the MES commission and
    slippage, out at the risk stop of 250 dollars when the adverse excursion reaches it."""
    mes, es = pricing_of("MES"), pricing_of("ES")
    stop = mes.stop_ticks
    assert mes.costs.instrument == "MES" and stop is not None
    assert mes.costs.net_usd(-stop) >= Decimal(-250) > mes.costs.net_usd(-stop - 1)
    day = FIRST
    plain = row(day, 0, move=10, buy=999.0, sell=999.0, costs="table")
    facts = row(day, 1, costs="table").facts
    cell = FutureCell("COMPLET", -5, 2, stop, Decimal(0), Decimal(0))
    deep = FusionRow(facts, dict.fromkeys(HORIZONS, cell))
    blind = row(day, 2, move=None, costs="table")
    late = row(day, 3, move=4, status="HORS_SEANCE", costs="table")
    priced = reprice([plain, deep, blind, late], mes)
    first = priced[0].futures["5 min"]
    assert (first.net_buy_usd, first.net_sell_usd) == (mes.costs.net_usd(10), mes.costs.net_usd(-10))
    assert first.net_buy_usd != es.costs.net_usd(10)  # never the ES costs of the rows
    assert (first.move_ticks, first.up_ticks, first.down_ticks) == (10, 6, 3)
    bought, sold = priced[1].futures["5 min"].net("ACHAT"), priced[1].futures["5 min"].net("VENTE")
    assert bought == mes.costs.net_usd(-stop) and sold == mes.costs.net_usd(5)  # out at the stop, bought
    assert priced[2].futures["5 min"].net("ACHAT") is None  # no ticks: no result, never a guess
    assert priced[3].futures["5 min"].net("ACHAT") is None
    assert [r.facts.conditions for r in priced] == [r.facts.conditions for r in (plain, deep, blind, late)]
    text = priced[0].facts.costs
    assert text.startswith("position MES : commission") and f"stop de risque {stop} tick(s)" in text
    assert text.endswith("(entrée et mouvement en ticks de la table : table)")
    obs = build(priced, "ES", None, True)
    assert obs.costs == text and obs.eligible[:, 0].tolist() == [True, True, False, False]
    assert obs.net[0, 0, 0] == pytest.approx(float(mes.costs.net_usd(10)))
    as_es = build(reprice([plain, deep], es), "ES", None, True)
    assert as_es.digest != build(priced[:2], "ES", None, True).digest
    mixed = reprice([row(day, 0, costs="une"), row(day, 1, costs="autre")], mes)
    with pytest.raises(DatasetRefusedError, match="plusieurs hypothèses de coûts"):
        build(mixed, "ES", None, True)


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


def test_the_error_is_never_below_the_conventional_one_and_the_score_has_one_scale_by_student() -> None:
    one = np.array([1.0])

    def floor(clustered: float, n_p: float, squares_p: float) -> float:
        # present: n_p values of mean 5; absent: 4 and 6 (mean 5, conventional variance of the mean 1)
        got = floored_variance(
            np.array([clustered]), n_p * one, 5 * one, squares_p * one, 2 * one, 5 * one, 52 * one
        )
        return float(got[0])

    # present 0 and 10: conventional variance of the mean 25, plus 1 for the absent
    assert floor(0.0, 2, 100) == pytest.approx(26.0)  # a clustered error of zero by chance
    assert floor(1e-6, 2, 100) == pytest.approx(26.0)
    assert floor(40.0, 2, 100) == pytest.approx(40.0)  # the clustered one, larger, stays
    assert floor(float("nan"), 2, 100) == pytest.approx(26.0)
    assert floor(3.0, 1, 25) == pytest.approx(3.0)  # one value: no conventional error, the clustered stays
    scale = student_scale(np.array([0.0, 1.0, 2.0, 6.0, 31.0, 500.0]))
    assert np.isnan(scale[:2]).all()  # under two sessions compared: no score
    z = 1.959964
    assert scale[2:] == pytest.approx([z / 12.706, z / 2.571, z / 2.042, z / 2.042])


def test_the_search_and_the_laboratory_give_one_literal_the_same_score() -> None:
    obs = build(market(sessions(12), effect=30.0), "ES", None, True)
    settings = DiscoverySettings.model_validate({**SETTINGS.model_dump(), "max_conditions": 1})
    result = search(obs, obs.days, settings)
    found = {(e.literal, e.side, e.horizon): e for e in effects(obs, rows_of(obs, obs.days), settings)}
    assert result.retained
    for stats in result.retained:
        effect = found[(stats.rule.literals[0], stats.rule.side, stats.rule.horizon)]
        assert effect.score is not None and stats.score == pytest.approx(effect.score)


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
    assert again.position == SETTINGS.position == "MES"  # judged after its freeze as the discovery judged it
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
    assert read[0]["score"] == SCORE_METHOD  # a run of another way of scoring is another run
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


def test_cli_explores_validates_keeps_and_hands_over_to_the_freeze(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_table(project / "reports" / "resultats" / "fusion_rejeu_tout.csv", market(sessions(30), 30.0))
    assert cli.main(["decouverte", "explorer"]) == 0
    out = capsys.readouterr().out
    assert WARNING in out and "Découpage chronologique : exploration 18 séance(s)" in out
    assert "Coûts déduits de chaque résultat (hypothèse à calibrer) : position MES : commission" in out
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
    write_table(project / "reports" / "resultats" / "fusion_rejeu_tout.csv", market(sessions(12), 30.0))
    assert cli.main(["decouverte", "explorer"]) == 1
    out = capsys.readouterr().out
    assert "Découverte impossible pour l'instant : 12 séance(s) ES enregistrée(s)." in out
    assert "  - exploration : 7 séance(s), 10 au moins" in out
    assert cli.main(["decouverte", "explorer", "--diagnostic"]) == 0
    out = capsys.readouterr().out
    assert "DIAGNOSTIC : rien n'est écrit, rien n'est validé" in out
    assert "Non jugée : diagnostic : aucune validation" in out
    assert not (project / "research").exists() and not (project / "reports" / "decouverte").exists()
