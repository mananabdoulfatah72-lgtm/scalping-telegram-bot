"""Phase 4 (fluxes.discovery.interactions): support chosen without the results, conjunctions, the corrections
over the whole family, the levels, the order-flow measures placed without the future, the command."""

from __future__ import annotations

import json
import math
import random
import shutil
from pathlib import Path

import numpy as np
import pytest

from discovery_synthetic import market, row, sessions, write_table
from fluxes import cli
from fluxes.discovery import event_stats
from fluxes.discovery import interactions as it
from fluxes.discovery.dataset import Observations, build
from fluxes.discovery.flow_dimensions import SIGNED, DimensionRow, Variable

ROOT = Path(__file__).resolve().parents[2]
PLANTED = "volatilite = FORTE ET événement orderflow/ABSORPTION_POTENTIELLE/BID"


def observations(effect: float, seed: int = 5) -> Observations:
    return build(market(sessions(6), effect, seed=seed, bars=60), "ES", None, True)


def settings(draws: int = 999) -> event_stats.EventSettings:
    return event_stats.EventSettings(draws=draws, seed=3, bootstrap=199)


def labels(obs: Observations, conjunctions: list[it.Conjunction]) -> set[str]:
    return {it.label(obs, c.parts) for c in conjunctions}


def test_the_support_never_pairs_one_dimension_and_never_keeps_a_copy_of_a_part() -> None:
    obs = observations(30.0)
    found = it.supported(obs, it.InteractionSettings(min_bars=10))
    names = labels(obs, found)
    assert PLANTED in names
    assert not any("FORTE ET volatilite = NORMALE" in n or "BAISSIERE ET structure" in n for n in names)
    for c in found:
        groups = {obs.literals[j].group for j in c.parts}
        assert len(groups) == len(c.parts) and c.bars >= 10 and c.sessions >= 3
        holds = np.logical_and.reduce([obs.true[:, j] for j in c.parts])
        assert int(holds.sum()) == c.bars
        assert all(int(holds.sum()) < int(obs.true[:, j].sum()) for j in c.parts)
    assert any(len(c.parts) == 3 for c in found)
    assert not any(
        len(c.parts) == 3 for c in it.supported(obs, it.InteractionSettings(min_bars=10, triplets=False))
    )


def test_the_choice_shares_the_cap_between_families_two_pairs_for_one_triplet() -> None:
    obs = observations(30.0)
    found = it.supported(obs, it.InteractionSettings(min_bars=10))
    chosen, table = it.select(found, 3)
    assert len(chosen) == 3
    assert {c.family for c in chosen} == {"A", "B"}  # both families served before a third from either
    assert sum(s.tested for s in table) == 3 and sum(s.supported for s in table) == len(found)
    every, _ = it.select(found, 10_000)
    assert len(every) == len(found)
    many = it.supported(many_sources(), it.InteractionSettings(min_bars=5, min_sessions=2))
    chosen, table = it.select(many, 90)
    for family in {c.family for c in chosen}:
        sizes = [len(c.parts) for c in chosen if c.family == family]
        if sizes.count(2) >= 2 and any(len(c.parts) == 3 and c.family == family for c in many):
            assert sizes.count(3) >= 1  # triplets are tested too, not only once the pairs run out
            assert sizes.count(2) >= sizes.count(3)  # two pairs for one triplet


def many_sources(seed: int = 2) -> Observations:
    """States of ES, of the options (SPX) and order-flow events that change at random: many triplets."""
    rng = random.Random(seed)
    dims = ["structure", "volatilite", "options_dex", "options_vanna", "options_charm", "periode_x"]
    rows = []
    for day in sessions(6):
        state = {d: rng.choice("ABC") for d in dims}
        for i in range(80):
            for d in dims:
                if rng.random() < 0.08:
                    state[d] = rng.choice("ABC")
            events = tuple(f"orderflow/K{j}/BID" for j in range(4) if rng.random() < 0.3)
            v = rng.gauss(0, 10)
            rows.append(
                row(day, i, conditions=tuple(state.items()), events=events, buy=v, sell=-v - 5, move=round(v))
            )
    return build(rows, "ES", None, True)


def test_keeping_only_the_selectable_triplets_changes_nothing_to_the_choice() -> None:
    obs = many_sources()
    unbounded = it.InteractionSettings(min_bars=5, min_sessions=2)
    every = it.supported(obs, unbounded)
    triplets = [c for c in every if len(c.parts) == 3]
    assert len(triplets) > 500 and len({c.family for c in triplets}) >= 3  # the cut matters
    for cap in (1, 7, 40, 10_000):
        trimmed, totals = it.candidates(obs, unbounded, keep=cap)
        assert sum(len(c.parts) == 3 for c in trimmed) <= cap * len(it.FAMILY_TEXT)
        assert it.select(trimmed, cap, totals) == it.select(every, cap)


def test_a_conjunction_holds_where_all_its_parts_hold() -> None:
    obs = observations(30.0)
    found = it.supported(obs, it.InteractionSettings(min_bars=10))
    derived, parts = it.derive(obs, found[:4])
    assert len(derived.literals) == len(obs.literals) + 4
    for j in range(len(obs.literals), len(derived.literals)):
        expected = np.logical_and.reduce([obs.true[:, p] for p in parts[j]])
        assert np.array_equal(derived.true[:, j], expected)
        assert np.array_equal(derived.known[:, j], np.logical_and.reduce([obs.known[:, p] for p in parts[j]]))


def test_the_planted_interaction_is_promising_and_its_parts_bring_nothing_more() -> None:
    result = it.run(observations(30.0), settings(), it.InteractionSettings(min_bars=10))
    promising = [x for x in result.leads if x.level == it.PROMISING]
    planted = [x for x in promising if it.label(result.obs, result.parts[x.hypothesis.literal]) == PLANTED]
    assert planted and planted[0].hypothesis.side == 0
    lead = planted[0]
    assert lead.increment > 0 and lead.increment_z >= it.L2_INCREMENT_Z and lead.hypothesis.family_p <= 0.05
    t = lead.trades
    assert t.total == pytest.approx(t.mean * t.count) and 0 <= t.win_rate <= 1 and t.profit_factor > 1
    assert sum(n for _, n, _ in t.by_session) == t.count
    # a conjunction of the absorption with a structure that changes nothing is not promising
    for x in promising:
        name = it.label(result.obs, result.parts[x.hypothesis.literal])
        assert not (name.startswith("structure") and "ABSORPTION" in name and "FORTE" not in name)
    # the order flow (family B) brings information that ES alone (A) does not have, out of session
    by = {(m.family, m.horizon): m.correlation for m in result.models}
    assert any(by[("B", h)] > by[("A", h)] for h in result.obs.horizons)


def test_chance_alone_gives_no_promising_configuration() -> None:
    result = it.run(observations(0.0, seed=11), settings(), it.InteractionSettings(min_bars=10))
    assert not [x for x in result.leads if x.level == it.PROMISING]
    assert result.shift is not None and result.shift.family_retained == 0


def test_the_corrections_do_not_depend_on_the_blocks() -> None:
    obs = observations(30.0)
    whole = it.run(obs, settings(), it.InteractionSettings(min_bars=10, block=400))
    split = it.run(obs, settings(), it.InteractionSettings(min_bars=10, block=3))
    assert len(whole.hypotheses) == len(split.hypotheses)
    for a, b in zip(whole.hypotheses, split.hypotheses, strict=True):
        assert (a.literal, a.horizon, a.side, a.verdict) == (b.literal, b.horizon, b.side, b.verdict)
        for x, y in (
            (a.p_value, b.p_value),
            (a.q_value, b.q_value),
            (a.family_p, b.family_p),
            (a.hour_p, b.hour_p),
        ):
            assert (math.isnan(x) and math.isnan(y)) or x == pytest.approx(y)
    assert whole.shift is not None and split.shift is not None
    assert whole.shift.observed_hits == split.shift.observed_hits
    assert np.array_equal(whole.shift.hits, split.shift.hits)


def test_the_order_flow_measures_are_placed_in_the_terciles_of_the_past_only() -> None:
    obs = observations(0.0)
    variable = Variable("ofi_test", 3, "contrats", "CALCULEE", "", SIGNED, "", "")
    rows = [
        DimensionRow("ESZ6", r.facts.day, r.facts.bar_start_ns, i, i, 0, 0, True, {"ofi_test": float(i % 7)})
        for i, r in enumerate(obs.rows)
    ]
    out, matched, used = it.with_flow_measures(obs, rows, [variable], min_history=30)
    assert matched == len(obs.rows) and used == (variable,)
    high = out.true[:, len(obs.literals)]
    known = out.known[:, len(obs.literals)]
    assert not known[:30].any() and known[30:].all()
    assert high[30:].sum() > 0 and out.literals[-1].label == "mesure_ofi_test = BAS"
    # changing a later value never changes an earlier label
    rows[-1].values["ofi_test"] = 1e9
    again, _, _ = it.with_flow_measures(obs, rows, [variable], min_history=30)
    assert np.array_equal(again.true[:-1, len(obs.literals)], high[:-1])


def test_the_es_reading_of_a_mes_trade() -> None:
    terms = it.EsTerms(tick_mes=1.25, cost_mes=3.52, tick_es=12.5, cost_es=29.52)
    # +10 ticks on MES: 12,50 $ gross, 8,98 $ net; on ES: 125 $ gross, 95,48 $ net
    assert terms.es(12.5 - 3.52) == pytest.approx(125.0 - 29.52)


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def test_the_command_writes_reports_5_and_6(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["recherche", "interactions"]) == 1
    assert "Aucune table de fusion" in capsys.readouterr().out
    write_table(
        project / "reports" / "resultats" / "fusion_rejeu_tout.csv", market(sessions(6), 30.0, bars=60)
    )
    assert cli.main(["recherche", "interactions", "--tirages", "10"]) == 1
    assert "--tirages : au moins 999" in capsys.readouterr().out
    assert cli.main(["recherche", "interactions", "--coeurs", "0"]) == 1
    assert cli.main(["recherche", "interactions", "--barres", str(project / "nulle_part")]) == 1
    assert "Dossier sans barres mesurées" in capsys.readouterr().out
    assert cli.main(["recherche", "interactions", "--tirages", "999", "--sans-fichier"]) == 0
    out = capsys.readouterr().out
    assert "Niveau 3 (validées) : 0" in out and "conjonctions" in out
    assert "Repère du hasard" in out and "en médiane sous le hasard seul" in out
    assert not (project / "reports" / "recherche").exists()
    assert cli.main(["recherche", "interactions", "--tirages", "999"]) == 0
    folder = next((project / "reports" / "recherche").iterdir())
    report = (folder / "5_interactions.md").read_text(encoding="utf-8")
    for title in ("## 2. Ce que le hasard donne", "## 3. Niveau 3", "## 4. Niveau 2", "## 5. Niveau 1"):
        assert title in report
    assert "Repère du hasard" in report.split("## 5. Niveau 1")[1]
    assert "il ne compte pas dans les niveaux" in report.split("## 8. Limites")[1]
    assert "## 2. Valeur ajoutée hors séance" in (folder / "6_sources.md").read_text(encoding="utf-8")
    leads = (folder / "5_pistes.csv").read_text(encoding="utf-8-sig").splitlines()
    assert leads[0].startswith("niveau;configuration;famille") and len(leads) > 1
    provenance = json.loads((folder / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["formule"] == it.FORMULA_ID and provenance["coeurs_calcul"] == 1
