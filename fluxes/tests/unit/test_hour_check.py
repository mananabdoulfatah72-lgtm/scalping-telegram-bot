"""Diagnostic of the same-hour placebo (fluxes.discovery.hour_check): coverage, bars kept by the
permutations, the same placebo on the hours every session has, the rule of reading, the command."""

from __future__ import annotations

import json
import random
import shutil
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from discovery_synthetic import ABSORPTION, row, sessions, write_table
from fluxes import cli
from fluxes.discovery import event_stats, hour_check
from fluxes.discovery.dataset import Observations, build
from fluxes.intelligence.fusion import FusionRow

ROOT = Path(__file__).resolve().parents[2]


def chance(
    days: list[date], bars: int, *, first_half_missing: int | None = None, seed: int = 4
) -> list[FusionRow]:
    """No effect anywhere; session ``first_half_missing`` has only the second half of its bars."""
    rng = random.Random(seed)
    out: list[FusionRow] = []
    for d, day in enumerate(days):
        start = bars // 2 if d == first_half_missing else 0
        for i in range(start, bars):
            value = rng.gauss(0.0, 10.0)
            out.append(
                row(
                    day,
                    i,
                    conditions=(("volatilite", "FORTE" if rng.random() < 0.5 else "NORMALE"),),
                    events=(ABSORPTION,) if rng.random() < 0.2 else (),
                    buy=value,
                    sell=-value - 5.0,
                    move=round(value),
                )
            )
    return out


def observations(rows: list[FusionRow]) -> Observations:
    return build(rows, "ES", None, True)


def settings() -> event_stats.EventSettings:
    return event_stats.EventSettings(draws=999, seed=7, bootstrap=99)


def test_the_subset_keeps_its_rows_and_renumbers_its_sessions() -> None:
    obs = observations(chance(sessions(3), 20))
    whole = hour_check.subset(obs, np.ones(len(obs.rows), dtype=bool))
    assert whole.days == obs.days and np.array_equal(whole.net, obs.net, equal_nan=True)
    keep = obs.day_of_row != 0
    rest = hour_check.subset(obs, keep)
    assert rest.days == obs.days[1:]
    assert rest.day_of_row.tolist() == (obs.day_of_row[keep] - 1).tolist()
    assert np.array_equal(rest.true, obs.true[keep]) and len(rest.rows) == int(keep.sum())


def test_a_partial_session_loses_bars_in_the_permutations_and_not_on_the_common_hours() -> None:
    obs = observations(chance(sessions(6), 40, first_half_missing=0))
    check = hour_check.run(obs, settings())
    assert [c.bars for c in check.coverage] == [20, 40, 40, 40, 40, 40]
    assert [c.common for c in check.coverage] == [20] * 6
    # 720 permutations, every one drawn; the identity keeps every bar, a permutation moving the partial
    # session loses the first half of the session it receives from or gives to
    assert check.exact and check.kept.size == 720
    assert check.kept.max() == pytest.approx(1.0) and check.kept.min() < 1.0
    whole, common, without = check.variants
    assert whole.name == hour_check.ALL and whole.bars == 220
    assert common.name == hour_check.COMMON and common.bars == 120 and len(common.days) == 6
    assert without.name == f"{hour_check.WITHOUT} ({obs.days[0].isoformat()})"
    assert without.bars == 200 and len(without.days) == 5
    assert without.family is not None and without.family.draws == 120
    # on the common hours no permutation loses a bar
    tz = "America/New_York"
    shared = hour_check.subset(obs, hour_check.common_rows(obs, event_stats.time_slots(obs, tz), range(6)))
    kept, _ = hour_check.kept_shares(shared, event_stats.time_slots(shared, tz), settings())
    assert kept.min() == 1.0


def test_on_all_the_bars_it_is_the_placebo_of_the_event_studies() -> None:
    obs = observations(chance(sessions(5), 30, seed=9))
    check = hour_check.run(obs, settings())
    phase3 = event_stats.run(obs, settings())
    assert phase3.swap is not None and check.variants[0].family is not None
    mine = check.variants[0].family
    assert mine.observed_hits == phase3.swap.observed_hits
    assert np.array_equal(mine.hits, phase3.swap.hits)
    assert mine.global_p == phase3.swap.global_p
    shares = check.variants[0].horizons
    assert [s.horizon for s in shares] == list(obs.horizons)
    assert sum(s.tested for s in shares) == mine.tested


def family(global_p: float, hits: list[int], observed: int) -> event_stats.NullFamily:
    return event_stats.NullFamily(
        name="x",
        draws=len(hits),
        exact=True,
        tested=100,
        observed_hits=observed,
        hits=np.array(hits, dtype=np.int64),
        max_z=np.zeros(len(hits)),
        global_p=global_p,
        below_level=0,
        fdr_retained=0,
        family_retained=0,
    )


def check_of(*families: event_stats.NullFamily | None) -> hour_check.HourCheck:
    variants = tuple(
        hour_check.Variant(name, (), 0, f, (), "" if f is not None else "impossible")
        for name, f in zip((hour_check.ALL, hour_check.COMMON, hour_check.WITHOUT), families, strict=False)
    )
    return hour_check.HourCheck((), np.zeros(0), True, variants)


def test_the_rule_of_reading() -> None:
    calm = family(1.0, [5, 6, 7], 1)
    usual = family(0.4, [5, 6, 7], 6)
    assert "Rien d'anormal" in hour_check.verdict(check_of(usual, calm))
    assert "la couverture inégale" in hour_check.verdict(check_of(calm, usual))
    assert "ne l'explique pas" in hour_check.verdict(check_of(calm, calm))
    assert "ne peut pas être isolée" in hour_check.verdict(check_of(calm, None))
    assert "impossible" in hour_check.verdict(check_of(None))
    assert hour_check.deficit(calm)[:2] == (1.0, 6.0)


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def test_the_command_writes_report_4_bis(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["recherche", "heure"]) == 1
    assert "Aucune table de fusion" in capsys.readouterr().out
    write_table(
        project / "reports" / "resultats" / "fusion_rejeu_tout.csv",
        chance(sessions(6), 40, first_half_missing=0),
    )
    assert cli.main(["recherche", "heure", "--coeurs", "0"]) == 1
    assert "--coeurs : au moins 1" in capsys.readouterr().out
    assert cli.main(["recherche", "heure", "--sans-fichier"]) == 0
    out = capsys.readouterr().out
    assert "Diagnostic du placebo à heure identique" in out and "dont 20 aux heures communes" in out
    assert not (project / "reports" / "recherche").exists()
    assert cli.main(["recherche", "heure"]) == 0
    folders = list((project / "reports" / "recherche").iterdir())
    assert len(folders) == 1
    report = (folders[0] / "4bis_diagnostic_heure.md").read_text(encoding="utf-8")
    assert "## 1. Couverture des séances" in report and "## 4. Lecture" in report
    assert "| toutes les barres (comme la phase 3) | 6 |" in report
    table = (folders[0] / "4bis_diagnostic_heure.csv").read_text(encoding="utf-8-sig")
    assert table.splitlines()[0].startswith("barres;seances;nombre_barres")
    provenance = json.loads((folders[0] / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["formule"] == hour_check.FORMULA_ID and provenance["coeurs_calcul"] == 1
