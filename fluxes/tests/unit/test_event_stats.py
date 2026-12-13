"""Event studies of phase 3 with strengthened statistics (SYNTHETIC_TEST rows only: every effect below is
planted on purpose, never measured on a market). The écart is the laboratory's own; the placebo p-values,
the max-T over the family and the swap of the sessions are recomputed by brute force on small cases; the
draws do not depend on how they are batched; chance alone retains nothing; a planted effect is retained over
the whole family; an effect of the time of day alone does not survive the swap of the sessions; the
reports say EXPLORATOIRE - NON VALIDÉ, show the frozen hypotheses read only, and can be run again."""

from __future__ import annotations

import csv
import io
import json
import math
import random
import shutil
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from threadpoolctl import threadpool_info

from discovery_synthetic import (
    ABSORBED,
    ABSORPTION,
    SETTINGS,
    literal_index,
    market,
    row,
    sessions,
    write_table,
)
from fluxes import cli
from fluxes.discovery import event_render, event_stats
from fluxes.discovery.dataset import Observations, build
from fluxes.discovery.descriptive import effects
from fluxes.intelligence.fusion import FusionRow

ROOT = Path(__file__).resolve().parents[2]
SEED = 5
FROZEN_FILE = """confluences:
  - id: ESSAI-ABSORPTION
    hypothese: >-
      Essai synthétique : une absorption au bid serait suivie d'une hausse à 5 minutes.
    instrument: ES
    position: MES
    sens: ACHAT
    horizon: 5 min
    jours_evaluation: 20
    conditions:
      - evenement: orderflow/ABSORPTION_POTENTIELLE/BID
"""


def observations(rows: list[FusionRow]) -> Observations:
    return build(rows, "ES", None, True)


def planted(
    days: list[date],
    bars: int,
    effect: float,
    *,
    seed: int = 3,
    hour: float = 0.0,
    event_at: Callable[[int, random.Random], bool] | None = None,
) -> list[FusionRow]:
    """An absorption at the bid on about one bar in five (or where ``event_at`` says), earning ``effect``
    dollars more when bought; the first sixth of every session earns ``hour`` more, event or not; volatility
    FORTE or NORMALE drawn apart (no effect); a shift per session shared by its bars."""
    rng = random.Random(seed)
    out: list[FusionRow] = []
    for day in days:
        shift = rng.gauss(0.0, 5.0)
        for i in range(bars):
            absorbed = rng.random() < 0.2 if event_at is None else event_at(i, rng)
            hot = rng.random() < 0.5
            early = i < bars // 6
            value = shift + (effect if absorbed else 0.0) + (hour if early else 0.0) + rng.gauss(0.0, 10.0)
            out.append(
                row(
                    day,
                    i,
                    conditions=(("volatilite", "FORTE" if hot else "NORMALE"),),
                    events=(ABSORPTION,) if absorbed else (),
                    buy=value,
                    sell=-value - 5.0,
                    move=round(value),
                )
            )
    return out


def settings(draws: int = 499, **changes: int) -> event_stats.EventSettings:
    return event_stats.EventSettings(draws=draws, seed=SEED, bootstrap=299, **changes)


def hypothesis(
    result: event_stats.EventResult, literal: int, side: int = 0, horizon: int = 0
) -> event_stats.Hypothesis:
    return next(h for h in result.hypotheses if (h.literal, h.side, h.horizon) == (literal, side, horizon))


# ------------------------------------------------------------------------------------------- statistic
def test_the_ecart_is_the_laboratory_difference() -> None:
    obs = observations(market(sessions(6), effect=30.0, bars=40))
    result = event_stats.run(obs, settings(199))
    found = {(e.literal, e.side, e.horizon): e for e in effects(obs, np.arange(len(obs.rows)), SETTINGS)}
    assert len(result.hypotheses) == len(obs.literals) * len(obs.horizons) * 2
    for h in result.hypotheses:
        effect = found[(h.literal, h.side, h.horizon)]
        if effect.difference is None:
            assert not math.isfinite(h.difference)
        else:
            assert h.difference == pytest.approx(effect.difference, abs=1e-9)
            assert h.net_mean == pytest.approx(effect.present_mean, abs=1e-9)
        assert h.bars == effect.present_n and h.absent == effect.absent_n


def test_the_placebo_and_the_family_correction_by_brute_force() -> None:
    days = sessions(2)
    values = [3.0, -1.0, 4.0, 1.0, -5.0, 9.0, 2.0, -6.0, 5.0, 3.0, -5.0, 8.0, 9.0, -7.0, 9.0, 3.0]
    events = {0, 2, 5, 9, 10, 13}
    rows = [
        row(
            day,
            i,
            events=(ABSORPTION,) if 8 * d + i in events else (),
            buy=values[8 * d + i],
            sell=-values[8 * d + i] - 1.0,
        )
        for d, day in enumerate(days)
        for i in range(8)
    ]
    obs = observations(rows)
    draws = 60
    result = event_stats.run(obs, settings(draws))
    j = literal_index(obs, ABSORBED)
    true = obs.true[:, j]

    def ecart(order: np.ndarray, side: int) -> float:
        y = obs.net[order, 0, side]
        return float(y[true].mean() - y[~true].mean())

    starts, sizes = event_stats.sessions_of(obs)
    assert starts.tolist() == [0, 8] and sizes.tolist() == [8, 8]
    steps = event_stats.shift_steps(sizes, np.random.default_rng([SEED, 1]), draws)
    assert ((steps >= 2) & (steps <= 6)).all()
    orders = [
        np.array([s0 + (i + int(steps[b, d])) % 8 for d, s0 in enumerate((0, 8)) for i in range(8)])
        for b in range(draws)
    ]
    identity = np.arange(16)
    z_draws: list[list[float]] = []
    for side in (0, 1):
        observed = ecart(identity, side)
        null = np.array([ecart(order, side) for order in orders])
        h = hypothesis(result, j, side)
        assert h.difference == pytest.approx(observed)
        assert h.p_value == pytest.approx((1 + (null >= observed - 1e-9).sum()) / (1 + draws))
        mean, spread = null.mean(), null.std()
        assert h.z == pytest.approx((observed - mean) / spread)
        z_draws.append(((null - mean) / spread).tolist())
        # the other session's bars at the same minute: two permutations of two sessions, both listed
        swapped = np.r_[np.arange(8, 16), np.arange(8)]
        assert h.hour_p == pytest.approx(((ecart(swapped, side) >= observed - 1e-9) + 1) / 2)
    # both horizons carry the same results: four hypotheses, two distinct statistics
    top = np.maximum(z_draws[0], z_draws[1])
    for side in (0, 1):
        h = hypothesis(result, j, side)
        assert h.family_p == pytest.approx((1 + (top >= h.z - 1e-9).sum()) / (1 + draws))
    assert result.shift is not None and result.shift.draws == draws and result.shift.tested == 4
    assert result.swap is not None and result.swap.exact and result.swap.draws == 2


def test_the_progress_is_told_and_changes_nothing() -> None:
    obs = observations(planted(sessions(5), 30, 4.0))
    heard: list[tuple[str, int, int]] = []
    told = event_stats.run(obs, settings(150), progress=lambda *call: heard.append(call))
    silent = event_stats.run(obs, settings(150))
    assert event_render.hypotheses_csv(told) == event_render.hypotheses_csv(silent)
    assert event_render.draws_csv(told) == event_render.draws_csv(silent)
    last = {name: (done, total) for name, done, total in heard}
    assert last == {event_stats.SHIFT: (150, 150), event_stats.SWAP: (120, 120)}
    assert all(0 < done <= total for _, done, total in heard)


def test_the_draws_do_not_depend_on_their_batches_and_repeat_with_the_seed() -> None:
    obs = observations(planted(sessions(5), 30, 4.0))
    one = event_stats.run(obs, settings(150, batch=7))
    two = event_stats.run(obs, settings(150, batch=64))
    again = event_stats.run(obs, settings(150, batch=7))
    assert event_render.hypotheses_csv(one) == event_render.hypotheses_csv(two)
    assert event_render.draws_csv(one) == event_render.draws_csv(two) == event_render.draws_csv(again)
    other = event_stats.run(obs, event_stats.EventSettings(draws=150, seed=SEED + 1, bootstrap=299))
    assert event_render.draws_csv(other) != event_render.draws_csv(one)


def test_the_shift_stays_in_its_session_between_a_quarter_and_three_quarters() -> None:
    sizes = np.array([12, 3, 40], dtype=np.int64)
    starts = np.array([0, 12, 15], dtype=np.int64)
    steps = event_stats.shift_steps(sizes, np.random.default_rng(1), 500)
    assert ((steps[:, 0] >= 3) & (steps[:, 0] <= 9)).all() and (steps[:, 1] == 0).all()
    assert ((steps[:, 2] >= 10) & (steps[:, 2] <= 30)).all()
    orders = event_stats.shift_orders(starts, sizes, steps)
    for order in orders:
        for start, size in ((0, 12), (12, 3), (15, 40)):
            part = order[start : start + size]
            assert sorted(part.tolist()) == list(range(start, start + size))
    assert (orders[:, 12:15] == np.arange(12, 15)).all()


def test_every_permutation_of_up_to_eight_sessions_else_random_ones() -> None:
    perms, exact = event_stats.permutations(6, settings())
    assert exact and perms.shape == (720, 6) and len({tuple(p) for p in perms.tolist()}) == 720
    assert perms[0].tolist() == list(range(6))
    perms, exact = event_stats.permutations(9, settings(300))
    assert not exact and perms.shape == (300, 9)
    assert all(sorted(p) == list(range(9)) for p in perms.tolist())


# ------------------------------------------------------------------------------------------- verdicts
def test_chance_alone_retains_nothing() -> None:
    obs = observations(planted(sessions(6), 60, 0.0, seed=11))
    result = event_stats.run(obs, settings(999))
    assert result.tested and all(h.verdict == event_stats.CHANCE for h in result.tested)
    assert result.shift is not None and result.swap is not None
    for family in (result.shift, result.swap):
        assert family.family_retained == 0 and family.fdr_retained == 0 and family.global_p > 0.05
    assert result.shift.observed_hits <= np.quantile(result.shift.hits, 0.95)


def test_a_planted_effect_is_retained_over_the_family() -> None:
    obs = observations(planted(sessions(6), 60, 8.0))
    result = event_stats.run(obs, settings(999), stop_ticks=197)
    j = literal_index(obs, ABSORBED)
    bought, sold = hypothesis(result, j, 0), hypothesis(result, j, 1)
    assert bought.verdict == event_stats.BEYOND_FAMILY and sold.verdict == event_stats.CHANCE
    assert bought.p_value == pytest.approx(1 / 1000) and bought.family_p == pytest.approx(1 / 1000)
    assert bought.hour_p <= 0.01 and bought.sign_stable and bought.better_sessions == 6
    assert bought.difference_low > 0 and bought.net_low <= bought.net_mean <= bought.net_high
    assert bought.loso_low <= bought.difference <= bought.loso_high and bought.stopped == 0
    assert bought.min_detectable > 0 and bought.sessions_needed is not None
    assert bought.independent <= bought.bars and bought.sessions == 6
    assert event_render.retained(result)[0].literal == j


def test_an_effect_of_the_time_of_day_alone_does_not_survive_the_swap_of_the_sessions() -> None:
    rows = planted(sessions(6), 60, 0.0, hour=12.0, event_at=lambda i, _: i < 8)
    obs = observations(rows)
    result = event_stats.run(obs, settings(999))
    bought = hypothesis(result, literal_index(obs, ABSORBED), 0)
    assert bought.p_value <= 0.01 and bought.verdict == event_stats.BEYOND_FAMILY
    # defined by the time of day: every swap of the sessions leaves its écart as it is (not a rounding
    # residue taken for spread), so it leaves the family of that placebo
    assert bought.hour_p == 1.0 and math.isnan(bought.hour_q) and math.isnan(bought.hour_family_p)
    assert len(result.tested) == 12 and result.swap is not None and result.swap.tested == 8
    text = "\n".join(
        event_render.events_report(result, ["en-tête"], [], "uv run fluxes recherche evenements")
    )
    assert "* **2** hypothèse(s) retenue(s) au décalage ne battent pas le placebo de la même heure" in text
    console = "\n".join(event_render.console_lines(result, []))
    assert "-> AU-DELÀ DU HASARD (contrôle d'ensemble) ; l'heure seule peut l'expliquer" in console
    stats = "\n".join(event_render.statistics_report(result, [], "c"))
    assert "* séances permutées à la même heure : 4 des 12 hypothèses testées ont le même écart" in stats


def test_a_condition_fixed_over_whole_sessions_is_not_moved_by_the_shift() -> None:
    rng = random.Random(4)
    rows = [
        row(
            day,
            i,
            conditions=(("regime", "CALME" if d % 2 else "AGITE"),),
            events=(ABSORPTION,) if rng.random() < 0.3 else (),
            buy=rng.gauss(0.0, 10.0),
            sell=rng.gauss(0.0, 10.0),
        )
        for d, day in enumerate(sessions(4))
        for i in range(20)
    ]
    result = event_stats.run(observations(rows), settings(199))
    reasons = {(result.literal(h).label, h.side, h.horizon): h.reason for h in result.hypotheses}
    assert {r for (label, _, _), r in reasons.items() if label.startswith("regime")} == {event_stats.FLAT}
    assert all(not r for (label, _, _), r in reasons.items() if label.startswith("événement"))


def test_a_retained_hypothesis_that_still_loses_says_so() -> None:
    rng = random.Random(7)
    rows = []
    for day in sessions(6):
        for i in range(60):
            absorbed = rng.random() < 0.2
            value = -30.0 + (12.0 if absorbed else 0.0) + rng.gauss(0.0, 4.0)
            events = (ABSORPTION,) if absorbed else ()
            rows.append(row(day, i, events=events, buy=value, sell=-value - 5.0, move=round(value)))
    obs = observations(rows)
    result = event_stats.run(obs, settings(999))
    bought = hypothesis(result, literal_index(obs, ABSORBED), 0)
    assert bought.verdict == event_stats.BEYOND_FAMILY and bought.net_mean < 0 < bought.difference
    console = "\n".join(event_render.console_lines(result, []))
    assert "-> AU-DELÀ DU HASARD (contrôle d'ensemble) ; perd quand même après coûts" in console
    report = "\n".join(event_render.events_report(result, [], [], "c"))
    assert "* **2** hypothèse(s) retenue(s) ont un net moyen nul ou négatif après coûts" in report


def test_hypotheses_that_cannot_be_tested_say_why_and_stay_out_of_the_family() -> None:
    days = sessions(3)
    rows = [
        row(
            day,
            i,
            conditions=(("structure", "HAUSSIERE"),),
            events=(("orderflow/SEUL/BID",) if d == 0 and i % 3 == 0 else ()),
            buy=float((i * 7 + d) % 5),
            sell=-1.0,
        )
        for d, day in enumerate(days)
        for i in range(12)
    ]
    obs = observations(rows)
    result = event_stats.run(obs, settings(199))
    reasons = {result.literal(h).label: h.reason for h in result.hypotheses}
    assert reasons["structure = HAUSSIERE"] == event_stats.NO_CONTROL
    assert reasons["événement orderflow/SEUL/BID"] == event_stats.ONE_SESSION
    assert not result.tested and all(h.verdict == event_stats.IMPOSSIBLE for h in result.hypotheses)
    assert result.shift is not None and result.shift.tested == 0
    text = "\n".join(event_render.events_report(result, [], [], "c"))
    assert f"| {event_stats.ONE_SESSION} | 4 |" in text and f"| {event_stats.NO_CONTROL} | 4 |" in text


def test_one_session_gives_no_interval_and_no_swap() -> None:
    obs = observations(planted(sessions(1), 40, 6.0))
    result = event_stats.run(obs, settings(99))
    assert result.swap is None and "une seule séance" in result.swap_note
    assert all(not math.isfinite(h.net_low) for h in result.hypotheses)
    assert all(h.reason == event_stats.ONE_SESSION for h in result.hypotheses if h.bars and h.absent)


def test_the_session_left_out_and_the_bootstrap_by_hand() -> None:
    days = sessions(3)
    values = {0: [4.0, 1.0, 2.0, 0.0], 1: [1.0, 5.0, 3.0, 1.0], 2: [-2.0, 2.0, 0.0, 6.0]}
    events = {0: {0, 2}, 1: {1}, 2: {3}}
    rows = [
        row(day, i, events=(ABSORPTION,) if i in events[d] else (), buy=values[d][i], sell=-values[d][i])
        for d, day in enumerate(days)
        for i in range(4)
    ]
    obs = observations(rows)
    result = event_stats.run(obs, settings(99))
    h = hypothesis(result, literal_index(obs, ABSORBED), 0)
    present = {0: [4.0, 2.0], 1: [5.0], 2: [6.0]}
    absent = {0: [1.0, 0.0], 1: [1.0, 3.0, 1.0], 2: [-2.0, 2.0, 0.0]}

    def gap(kept: list[int]) -> float:
        p = [v for d in kept for v in present[d]]
        a = [v for d in kept for v in absent[d]]
        return sum(p) / len(p) - sum(a) / len(a)

    assert h.difference == pytest.approx(gap([0, 1, 2]))
    left = [gap([1, 2]), gap([0, 2]), gap([0, 1])]
    assert h.loso_low == pytest.approx(min(left)) and h.loso_high == pytest.approx(max(left))
    assert h.sign_stable is True and h.better_sessions == 3 and h.compared_sessions == 3
    # bootstrap: whole sessions drawn with replacement, the same seed
    weights = np.random.default_rng([SEED, 3]).multinomial(3, [1 / 3] * 3, size=299)
    net = [
        sum(w[d] * sum(present[d]) for d in range(3)) / sum(w[d] * len(present[d]) for d in range(3))
        for w in weights
    ]
    low, high = np.quantile(net, (0.025, 0.975))
    assert h.net_low == pytest.approx(low) and h.net_high == pytest.approx(high)
    # three sessions: 6 permutations, too few for Benjamini-Hochberg to retain one hypothesis alone
    stats = "\n".join(event_render.statistics_report(result, [], "c"))
    assert (
        "| séances permutées à la même heure | 0,1667 | impossible d'en tirer plus : les 6 permutations "
        "des 3 séances sont déjà toutes là ; il faudrait 5 séances |" in stats
    )


# ------------------------------------------------------------------------------------------- reports
def test_the_reports_the_tables_and_the_frozen_hypotheses() -> None:
    obs = observations(planted(sessions(6), 60, 8.0))
    result = event_stats.run(obs, settings(999))
    frozen = [
        event_render.FrozenRef(
            "ESSAI-ACHAT-5MIN", "événement orderflow/ABSORPTION_POTENTIELLE/BID", "ACHAT", "5 min"
        ),
        event_render.FrozenRef("ESSAI-ABSENTE", "événement greeks SPX/SIGNE_DEX_NEGATIF", "VENTE", "1 h"),
    ]
    status = event_render.frozen_status(result, frozen)
    assert status[0][1] is not None and status[0][1].verdict == event_stats.BEYOND_FAMILY
    assert status[1][1] is None
    command = "uv run fluxes recherche evenements --tirages 999 --graine 5"
    report = "\n".join(event_render.events_report(result, ["Commande : x"], frozen, command))
    for part in (
        "# Rapport 3 : études d'événements (phase 3 de la directive)",
        "**EXPLORATOIRE - NON VALIDÉ.**",
        "## 3. Hypothèses gelées (lecture seule)",
        "| ESSAI-ACHAT-5MIN | événement orderflow/ABSORPTION_POTENTIELLE/BID | ACHAT | 5 min |",
        "| ESSAI-ABSENTE | événement greeks SPX/SIGNE_DEX_NEGATIF | VENTE | 1 h | absente de ces tables",
        "## 4. Hypothèses au-delà du hasard",
        "## 6. Résultats négatifs",
        f"`{command}`",
    ):
        assert part in report
    stats = "\n".join(event_render.statistics_report(result, [], command))
    assert (
        "| décalage dans la séance | 999 | " in stats
        and "| séances permutées à la même heure | 720 (toutes) |" in stats
    )
    assert "Avec 20 tirages (l'ancien placebo du laboratoire)" in stats
    assert "| décalage dans la séance | 0,0010 | 239 (tirés : 999) |" in stats
    assert (
        "| séances permutées à la même heure | 0,0014 | atteint : toutes les permutations des 6 séances "
        "(720) |" in stats
    )
    table = list(csv.reader(io.StringIO(event_render.hypotheses_csv(result)), delimiter=";"))
    assert table[0] == list(event_render.HYPOTHESES_HEADER) and len(table) == 1 + len(result.hypotheses)
    draws = list(csv.reader(io.StringIO(event_render.draws_csv(result)), delimiter=";"))
    assert len(draws) == 1 + 999 + 720
    console = "\n".join(event_render.console_lines(result, frozen))
    assert "Gelée ESSAI-ACHAT-5MIN : événement orderflow/ABSORPTION_POTENTIELLE/BID ACHAT 5 min" in console
    assert "Gelée ESSAI-ABSENTE : absente de ces tables." in console


# ------------------------------------------------------------------------------------------- CLI
def test_the_progress_line(capsys: pytest.CaptureFixture[str]) -> None:
    quiet = cli._progress_printer(every=3600.0)
    quiet("décalage dans la séance", 10, 40)
    assert capsys.readouterr().out == ""
    show = cli._progress_printer(every=0.0)
    show("décalage dans la séance", 10, 40)
    line = capsys.readouterr().out
    assert line.startswith("  ... placebo « décalage dans la séance » : 25 % des tirages (")


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def test_cli_writes_reports_3_and_4_and_reads_the_frozen_hypotheses(
    project: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert cli.main(["recherche", "evenements"]) == 1
    assert "Aucune table de fusion" in capsys.readouterr().out
    table = project / "reports" / "resultats" / "fusion_rejeu_tout.csv"
    write_table(table, planted(sessions(6), 60, 30.0))
    assert cli.main(["recherche", "evenements", "--tirages", "10"]) == 1
    assert "--tirages : au moins 999" in capsys.readouterr().out
    assert cli.main(["recherche", "evenements", "--coeurs", "0"]) == 1
    assert "--coeurs : au moins 1" in capsys.readouterr().out
    # the calculation runs on one core by default: numpy's matrix products are held to one thread
    threads: list[int] = []
    computed = event_stats.run

    def watched(*args: Any, **kwargs: Any) -> event_stats.EventResult:
        threads.extend(i["num_threads"] for i in threadpool_info() if i["user_api"] == "blas")
        return computed(*args, **kwargs)

    monkeypatch.setattr(event_stats, "run", watched)
    assert cli.main(["recherche", "evenements", "--tirages", "999", "--sans-fichier"]) == 0
    out = capsys.readouterr().out
    assert "EXPLORATOIRE - NON VALIDÉ" in out and "999 tirages du placebo, aucun rejeu" in out
    assert "  Calcul sur 1 cœur du processeur (charge limitée : le PC reste frais)" in out
    assert threads and set(threads) == {1}
    monkeypatch.setattr(event_stats, "run", computed)
    assert not (project / "reports" / "recherche").exists()
    # by default: 20 draws per hypothesis, at least 9999 (enough for Benjamini-Hochberg to retain one alone)
    assert cli.main(["recherche", "evenements", "--sans-fichier"]) == 0
    assert "9999 tirages du placebo" in capsys.readouterr().out
    # one hypothesis frozen as the user freezes one, then read (never changed) by the research
    candidates = project / "research" / "private" / "confluences.yaml"
    candidates.parent.mkdir(parents=True, exist_ok=True)
    candidates.write_text(FROZEN_FILE, encoding="utf-8")
    assert cli.main(["confluences", "geler", "--fichier", str(candidates)]) == 0
    capsys.readouterr()
    register = project / "research" / "private" / "confluences_gelees.jsonl"
    before = register.read_bytes()
    assert cli.main(["recherche", "evenements", "--tirages", "999"]) == 0
    out = capsys.readouterr().out
    assert register.read_bytes() == before
    assert "  Gelée ESSAI-ABSORPTION : événement orderflow/ABSORPTION_POTENTIELLE/BID ACHAT 5 min : " in out
    folder = next((project / "reports" / "recherche").iterdir())
    names = {p.name for p in folder.iterdir()}
    assert names == {
        "3_etudes_evenements.md",
        "3_etudes_evenements.csv",
        "4_statistiques_placebo.md",
        "4_placebo_tirages.csv",
        "provenance.json",
    }
    record = json.loads((folder / "provenance.json").read_text(encoding="utf-8"))
    assert record["formule"] == event_stats.FORMULA_ID and record["parametres"]["tirages_decalage"] == 999
    assert record["commande"] == "uv run fluxes recherche evenements --tirages 999 --graine 20261213"
    assert len(record["jours"]) == 6 and record["testees"] <= record["hypotheses"]
    text = (folder / "3_etudes_evenements.md").read_text(encoding="utf-8")
    assert "## 3. Hypothèses gelées (lecture seule)" in text and "| ESSAI-ABSORPTION | " in text
    # a second run in the same second never writes over the first
    assert cli.main(["recherche", "evenements", "--tirages", "999"]) == 0
    assert len(list((project / "reports" / "recherche").iterdir())) == 2
