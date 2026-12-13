"""Phase 4 (fluxes.discovery.interactions): support chosen without the results, conjunctions, the corrections
over the whole family, the levels, the order-flow measures placed without the future, the command."""

from __future__ import annotations

import hashlib
import json
import math
import random
import shutil
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import yaml

from discovery_synthetic import market, row, sessions, write_table
from fluxes import cli
from fluxes.discovery import event_stats, flow_render
from fluxes.discovery import flow_dimensions as fd
from fluxes.discovery import interactions as it
from fluxes.discovery.dataset import Literal, Observations, build
from fluxes.discovery.flow_dimensions import SIGNED, DimensionRow, Variable
from fluxes.validation.confluences import StateCondition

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
    # v2: each condition removed costs it something, it beats the same hour on the other days, it holds
    # without its best session, and the arithmetic of that last figure
    assert 0 < lead.ablation <= lead.increment + 1e-9
    assert math.isfinite(lead.same_hour) and lead.excess == pytest.approx(t.mean - lead.same_hour)
    assert lead.excess > 0
    _, best_count, best_total = max(t.by_session, key=lambda item: item[2])
    assert t.without_best == pytest.approx((t.total - best_total) / (t.count - best_count))
    assert len(t.rows) == t.count and list(t.rows) == sorted(t.rows)
    # a conjunction of the absorption with a structure that changes nothing is not promising
    for x in promising:
        name = it.label(result.obs, result.parts[x.hypothesis.literal])
        assert not (name.startswith("structure") and "ABSORPTION" in name and "FORTE" not in name)
    # the order flow (family B) brings information that ES alone (A) does not have, out of session
    by = {(m.family, m.horizon): m.correlation for m in result.models}
    assert any(by[("B", h)] > by[("A", h)] for h in result.obs.horizons)


def test_leads_taking_the_same_trades_form_one_group() -> None:
    obs = observations(30.0)
    j = next(k for k, lit in enumerate(obs.literals) if lit.condition.label == "volatilite = FORTE")
    twin = Literal(StateCondition("volatilite_copie", "FORTE"), "volatilite", "etat:volatilite_copie")
    obs = replace(
        obs,
        literals=(*obs.literals, twin),
        true=np.column_stack([obs.true, obs.true[:, j]]),
        known=np.column_stack([obs.known, obs.known[:, j]]),
    )
    result = it.run(obs, settings(), it.InteractionSettings(min_bars=10))
    copy = len(obs.literals) - 1
    planted = next(
        x
        for x in result.leads
        if x.level == it.PROMISING and it.label(result.obs, result.parts[x.hypothesis.literal]) == PLANTED
    )
    h = planted.hypothesis
    twins = [
        x
        for x in result.leads
        if copy in result.parts[x.hypothesis.literal]
        and len(result.parts[x.hypothesis.literal]) == 2
        and (x.hypothesis.horizon, x.hypothesis.side) == (h.horizon, h.side)
    ]
    assert twins and twins[0].group == planted.group and planted.variants >= 2
    keys = {(x.hypothesis.horizon, x.hypothesis.side, x.trades.rows): x.group for x in result.leads}
    assert len(set(keys.values())) == len(keys)  # one number per set of trades, one set per number
    assert [x.group for x in result.leads[:1]] == [1]


def test_the_same_hour_is_read_on_the_other_days_only() -> None:
    rows = [
        row(day, minute, buy=0.0, sell=10.0 if minute < 30 else -10.0, move=0)
        for day in sessions(3)
        for minute in range(60)
    ]
    obs = build(rows, "ES", None, True)
    slots = event_stats.time_slots(obs, "America/New_York")
    early = next(i for i, r in enumerate(obs.rows) if r.facts.day == obs.days[0] and slots[i] == slots[5])
    late = next(i for i, r in enumerate(obs.rows) if r.facts.day == obs.days[0] and slots[i] == slots[45])
    assert it._same_hour(obs, [early], 0, 1, slots, 900) == pytest.approx(10.0)
    assert it._same_hour(obs, [late], 0, 1, slots, 900) == pytest.approx(-10.0)
    assert it._same_hour(obs, [early, late], 0, 1, slots, 900) == pytest.approx(0.0)
    alone = build(rows[:60], "ES", None, True)  # a single session: no other day, nothing to compare
    assert math.isnan(it._same_hour(alone, [5], 0, 1, event_stats.time_slots(alone, "America/New_York"), 900))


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
    assert cli.main(["recherche", "interactions", "--sans-seance", "2030-01-01", "--sans-fichier"]) == 1
    assert "pas de séance le 2030-01-01" in capsys.readouterr().out
    assert cli.main(["recherche", "interactions", "--sans-seance", "hier", "--sans-fichier"]) == 1
    assert "date AAAA-MM-JJ attendue" in capsys.readouterr().out
    first = sessions(6)[0].isoformat()
    assert cli.main(["recherche", "heure", "--sans-seance", first, "--sans-fichier"]) == 0
    assert "de 5 séance(s)" in capsys.readouterr().out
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
    assert "il ne compte pas dans les niveaux" in report.split("## 9. Limites")[1]
    assert "## 2. Valeur ajoutée hors séance" in (folder / "6_sources.md").read_text(encoding="utf-8")
    leads = (folder / "5_pistes.csv").read_text(encoding="utf-8-sig").splitlines()
    assert leads[0].startswith("niveau;groupe;variantes;configuration;famille") and len(leads) > 1
    provenance = json.loads((folder / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["formule"] == it.FORMULA_ID and provenance["coeurs_calcul"] == 1
    assert "## 7. Candidates au gel" in report and "groupes de trades distincts" in report
    # the candidates are written in the format of the freeze, and the freeze accepts them as they are
    freeze = folder / "a_geler.yaml"
    items = yaml.safe_load(freeze.read_text(encoding="utf-8"))["confluences"]
    assert 1 <= len(items) <= it.FREEZE_MAX and provenance["candidates_au_gel"] == [i["id"] for i in items]
    assert any(len(i["conditions"]) == 2 for i in items)
    assert cli.main(["confluences", "geler", "--fichier", str(freeze)]) == 0
    capsys.readouterr()
    # once frozen, a later run never proposes them again: they are set aside as already frozen
    assert cli.main(["recherche", "interactions", "--tirages", "999", "--sans-fichier"]) == 0
    out = capsys.readouterr().out
    assert f"écartées au contrôle du gel : {len(items)}" in out
    assert not any(f"    {i['id']} :" in out for i in items)


def test_the_command_reads_the_bar_measures_without_a_session(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    table = market(sessions(6), 30.0, bars=60)
    write_table(project / "reports" / "resultats" / "fusion_rejeu_tout.csv", table)
    obs = build(table, "ES", None, True)
    rng = random.Random(4)
    rows = [
        DimensionRow(
            "ESZ6",
            r.facts.day,
            r.facts.bar_start_ns,
            i % 60,
            i % 60,
            None,
            None,
            True,
            {v.name: rng.gauss(0.0, 1.0) for v in fd.VARIABLES},
        )
        for i, r in enumerate(obs.rows)
    ]
    folder = project / "reports" / "recherche" / "mesures"
    folder.mkdir(parents=True)
    raw = flow_render.rows_csv(rows, "America/New_York").encode("utf-8")
    (folder / cli.RESEARCH_BARS_FILE).write_bytes(raw)
    provenance = {
        "formule": fd.FORMULA_ID,
        "barre_s": 60,
        "barres": len(rows),
        "sha256_par_barre": hashlib.sha256(raw).hexdigest(),
    }
    (folder / "provenance.json").write_text(json.dumps(provenance), encoding="utf-8")
    first = sessions(6)[0].isoformat()
    command = ["recherche", "interactions", "--barres", str(folder), "--sans-seance", first, "--sans-fichier"]
    assert cli.main(command) == 0
    out = capsys.readouterr().out
    kept = len(obs.rows) - sum(1 for r in obs.rows if r.facts.day == sessions(6)[0])
    assert f"Interactions sur {kept} barres de 5 séance(s)" in out
    assert f"{kept} barres appariées sur {kept}" in out and "Niveau 3 (validées) : 0" in out
