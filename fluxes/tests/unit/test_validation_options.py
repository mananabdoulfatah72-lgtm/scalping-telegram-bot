"""Checks of the options engines v1 on archived FederGEX responses (``fluxes valider options``).

Every response here is SYNTHETIC_TEST (tests/federgex_synthetic.py): the field NAMES of real responses with
fictitious values, some of them made incoherent on purpose to see each rule fail. Nothing here represents,
imitates or replaces real FederGEX data, and no expected value comes from a real session.
"""

from __future__ import annotations

import shutil
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

from federgex_synthetic import MS, NS, body, payload, record
from fluxes import cli
from fluxes.config.loader import load_config
from fluxes.config.models import OptionsSettings
from fluxes.contracts.events import Sens
from fluxes.core.enums import DataMode
from fluxes.core.ids import IdSequence
from fluxes.core.time import datetime_to_ns
from fluxes.normalization.federgex_mapping import FederGexMapping, load_mapping
from fluxes.normalization.federgex_monitor import ChannelMonitor, settings_from_hhmm
from fluxes.options.engine import OptionsEngine
from fluxes.options.events import EventIds, OptionsFamily, make_event
from fluxes.options.render import clock_label
from fluxes.options.store import profiles_dir
from fluxes.storage.compression import zstd_available
from fluxes.storage.raw_archive import RawArchiveWriter, RawRecord
from fluxes.validation.federgex_checks import (
    Check,
    CheckStatus,
    OptionsValidation,
    RunDigest,
    changes_csv,
    checks_csv,
    csv_text,
    determinism_check,
    holes_csv,
    reason_key,
    regime_series,
    report_lines,
    spread,
    spread_text,
)

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
ZONE = "America/New_York"
MONITOR = settings_from_hhmm(30.0, 30.0, ZONE, "09:30", "16:00")
OPEN = datetime_to_ns(datetime(2026, 12, 3, 14, 30, tzinfo=UTC))  # Thursday 09:30 New York (UTC-5)
LABEL = clock_label(ZONE)
CODEC = "zstd" if zstd_available() else "gzip"


def at(minute: int, second: int = 0) -> int:
    return OPEN + minute * 60 * NS + second * NS


def response(at_ns: int, *, channel: str = "SPX", spot: float = 6000.0, **fields: Any) -> dict[str, Any]:
    """Provider time 0.4 s before the receipt, fetched 0.3 s after it, Greeks 1 s before it."""
    data = payload(channel, ts_ms=at_ns // MS - 400, spot=spot)
    data.update(fields)
    return data


@pytest.fixture(scope="module")
def mapping() -> FederGexMapping:
    return load_mapping(ROOT / "config/mappings/federgex_snapshot_v1.yaml")


@pytest.fixture(scope="module")
def settings() -> OptionsSettings:
    return load_config(ROOT, environ={}).options


class Run:
    """The monitor, the options engines and the checks, fed like ``fluxes valider options`` does."""

    def __init__(self, mapping: FederGexMapping, settings: OptionsSettings) -> None:
        self.mapping = mapping
        self.monitors: dict[str, ChannelMonitor] = {}
        self.engine = OptionsEngine(settings, MONITOR, mapping.underlying_unit, clock=LABEL)
        self.validation = OptionsValidation(MONITOR, LABEL)
        self.digest = RunDigest()
        self.sent = 0

    def send(self, at_ns: int, data: dict[str, Any]) -> None:
        channel = data["ticker"]
        monitor = self.monitors.get(channel)
        if monitor is None:
            monitor = self.monitors[channel] = ChannelMonitor(
                channel, self.mapping, MONITOR, ids=IdSequence("v", "t"), data_mode=DataMode.SYNTHETIC_TEST
            )
        self.sent += 1
        obs = monitor.observe(body(data), ts_recv_ns=at_ns, ts_recv_mono_ns=at_ns, raw_ref=f"ref-{self.sent}")
        step = self.engine.on_observation(obs)
        self.validation.on_observation(obs)
        self.validation.on_step(step)
        self.digest.observation(obs)
        self.digest.step(step)

    def finish(self) -> dict[str, Check]:
        step = self.engine.finish()
        self.validation.on_step(step)
        self.digest.step(step)
        self.validation.finish()
        return {f"{c.channel}/{c.code}": c for c in self.validation.checks()}


# ================================================================================ shared rules
def test_spread_uses_the_nearest_rank_and_french_numbers() -> None:
    s = spread([5.0, 1.0, 3.0, 2.0, 4.0, 10.0, 6.0, 7.0, 8.0, 9.0])
    assert (s.n, s.low, s.median, s.p90, s.high) == (10, 1.0, 5.5, 9.0, 10.0)
    assert spread_text(s, "ms") == "min 1 ms, médiane 6 ms, 90 % sous 9 ms, max 10 ms (10 mesure(s))"
    assert spread_text(spread([1234.5]), "s", 1) == (
        "min 1 234,5 s, médiane 1 234,5 s, 90 % sous 1 234,5 s, max 1 234,5 s (1 mesure(s))"
    )
    assert spread_text(spread([]), "ms") == "aucune mesure"
    assert (
        reason_key("contenu identique depuis 35.0 s (limite 30 s)")
        == "contenu identique depuis # s (limite # s)"
    )


def test_regime_series_reads_crossings_and_signs_only() -> None:
    ids = EventIds("SPX")

    def event(family: OptionsFamily, code: str, sens: Sens | None = None) -> Any:
        return make_event(ids, engine="options", family=family, code=code, at_ns=at(5), text="t", facts=(),
                          parameters={}, raw_refs=(), sens=sens)  # fmt: skip

    assert regime_series(event(OptionsFamily.CROISEMENT, "ZERO_GAMMA", Sens.HAUSSE)) == (
        "CROISEMENT_ZERO_GAMMA",
        "AU_DESSUS",
    )
    assert regime_series(event(OptionsFamily.CROISEMENT, "MAJEUR_POSITIF", Sens.BAISSE)) == (
        "CROISEMENT_MAJEUR_POSITIF",
        "AU_DESSOUS",
    )
    assert regime_series(event(OptionsFamily.SIGNE, "GEX_VOL_NEGATIF")) == ("SIGNE_GEX_VOL", "NEGATIF")
    assert regime_series(event(OptionsFamily.SIGNE, "DEX_POSITIF")) == ("SIGNE_DEX", "POSITIF")
    assert regime_series(event(OptionsFamily.NIVEAU_DEPLACE, "MAJEUR_POSITIF", Sens.HAUSSE)) is None
    assert regime_series(event(OptionsFamily.PULSATION, "FLOW_AJOUT")) is None


def test_csv_quotes_what_would_break_a_semicolon_table() -> None:
    text = csv_text(("a", "b"), [("x;y", 'il dit "oui"'), (None, 3)])
    assert text == 'a;b\n"x;y";"il dit ""oui"""\n;3\n'


# ================================================================================ timestamps
def test_coherent_responses_pass_every_timestamp_rule(
    mapping: FederGexMapping, settings: OptionsSettings
) -> None:
    run = Run(mapping, settings)
    for i in range(12):  # 10:00:05 to 10:01:00, every 5 s
        t = at(30, 5 + 5 * i)
        run.send(t, response(t))
    checks = run.finish()
    for code in (
        "timestamp_present",
        "fetchedAt_apres_timestamp",
        "reception_apres_timestamp",
        "reception_apres_fetchedAt",
        "timestamp_ne_recule_pas",
        "session_id_egal_date",
        "greeks_avant_snapshot",
        "greeks_recus_apres_calcul",
        "greeks_ne_reculent_pas",
        "impulsions_avant_snapshot",
    ):
        check = checks[f"SPX/{code}"]
        assert check.status is CheckStatus.OK, (code, check)
        assert check.examples == ()
    assert checks["SPX/fetchedAt_apres_timestamp"].value == "0 écart(s) sur 12 réponse(s) vérifiée(s)"
    assert checks["SPX/fetchedAt_moins_timestamp"].value == (
        "min 300 ms, médiane 300 ms, 90 % sous 300 ms, max 300 ms (12 mesure(s))"
    )
    assert checks["SPX/reception_moins_timestamp"].value.startswith("min 400 ms, médiane 400 ms")
    assert checks["SPX/cadence_timestamp"].value.startswith("min 5,0 s, médiane 5,0 s")
    assert checks["SPX/retard_greeks_delta"].value.startswith("min 1,0 s, médiane 1,0 s")
    assert checks["SPX/age_ms_moins_fetchedAt"].value.startswith("min 100 ms")
    assert "SPX/impulsions_apres_snapshot" not in checks
    assert checks["SPX/timestamp_repete"].value == "0 réponse(s) avec le même timestamp que la précédente"


def test_each_incoherent_time_is_shown_with_its_example(
    mapping: FederGexMapping, settings: OptionsSettings
) -> None:
    run = Run(mapping, settings)
    times = [at(30, 5 + 5 * i) for i in range(8)]
    data = [response(t) for t in times]
    data[1]["fetchedAt"] = data[1]["timestamp"] - 200  # fetched before it was computed
    data[2]["timestamp"] = data[1]["timestamp"] - 1_000  # the provider time goes back one second...
    data[2]["flow"][0]["lastPulseTime"] = data[2]["timestamp"] - 2_000  # ...with its pulses...
    del data[2]["state"]  # ...and without Greek blocks (their own times would then look ahead of it)
    data[3]["session_id"] = "2026-12-02"
    data[4]["state"]["charm"]["sourceTimestamp"] = data[4]["timestamp"] + 500
    data[4]["state"]["charm"]["receivedAt"] = data[4]["timestamp"] + 600
    data[5]["state"]["vanna"]["receivedAt"] = data[5]["state"]["vanna"]["sourceTimestamp"] - 50
    data[6]["flow"][0]["lastPulseTime"] = data[6]["timestamp"] + 250
    data[7]["timestamp"] = times[7] // MS + 100  # computed after FLUXES received it: PC clock behind
    data[7]["fetchedAt"] = data[7]["timestamp"] + 300
    for t, d in zip(times, data, strict=True):
        run.send(t, d)
    checks = run.finish()

    def failed(code: str) -> tuple[str, ...]:
        check = checks[f"SPX/{code}"]
        assert check.status is CheckStatus.A_EXAMINER, (code, check)
        return check.examples

    assert failed("fetchedAt_apres_timestamp") == ("10:00:10 EST : fetchedAt -200 ms",)
    assert failed("timestamp_ne_recule_pas") == ("10:00:15 EST : timestamp recule de 1000 ms",)
    assert failed("session_id_egal_date") == ("10:00:20 EST : session_id '2026-12-02', attendu 2026-12-03",)
    assert failed("greeks_avant_snapshot") == (
        "10:00:25 EST : charm.sourceTimestamp +500 ms après timestamp",
    )
    assert failed("greeks_recus_apres_calcul") == (
        "10:00:30 EST : vanna.receivedAt -50 ms après sourceTimestamp",
    )
    assert failed("impulsions_avant_snapshot") == (
        "10:00:35 EST : flow 6000 lastPulseTime +250 ms après timestamp",
    )
    assert failed("reception_apres_timestamp") == ("10:00:40 EST : reçue -100 ms après timestamp",)
    assert failed("reception_apres_fetchedAt") == ("10:00:40 EST : reçue -400 ms après fetchedAt",)
    assert checks["SPX/impulsions_apres_snapshot"].value.startswith("min 250 ms")
    assert checks["SPX/greeks_ne_reculent_pas"].status is CheckStatus.OK
    assert checks["SPX/fetchedAt_apres_timestamp"].value == "1 écart(s) sur 8 réponse(s) vérifiée(s)"
    lines = report_lines(list(checks.values()))
    assert "  [A_EXAMINER] fetchedAt_apres_timestamp : 1 écart(s) sur 8 réponse(s) vérifiée(s)" in lines
    assert "      exemple : 10:00:10 EST : fetchedAt -200 ms" in lines
    assert lines[-1].startswith("Bilan : 8 A_EXAMINER, ")


# ================================================================================ freshness
def test_holes_and_coverage_of_the_session(mapping: FederGexMapping, settings: OptionsSettings) -> None:
    run = Run(mapping, settings)
    sent = [at(30, 5 + 5 * i) for i in range(6)]  # 10:00:05 to 10:00:30
    sent += [at(31, 40 + 5 * i) for i in range(4)]  # nothing from 10:00:30 to 10:01:40 (70 s)
    for t in sent:
        run.send(t, response(t))
    run.send(at(32, 0), response(at(32, 0)))
    run.send(at(32, 5), payload("SPX", ts_ms=at(32, 5) // MS - 400, status="stale"))  # PERIME
    run.send(at(35, 0), response(at(35, 0), channel="SPX"))
    checks = run.finish()
    holes = run.validation.holes()
    assert [(LABEL(h.start_ns), LABEL(h.end_ns), h.seen) for h in holes] == [
        ("09:30:00 EST", "10:00:05 EST", "aucune réponse archivée"),
        ("10:00:30 EST", "10:01:40 EST", "aucune réponse archivée"),
        ("10:02:00 EST", "10:05:00 EST", "PERIME 1"),
    ]
    assert (
        checks["SPX/trous"].value
        == "3 trou(s) de plus de 30 s, le plus long 1805 s de 09:30:00 EST à 10:00:05 EST"
    )
    assert checks["SPX/verdicts_seance"].value == "FRAIS 12, PERIME 1 (92,3 % utilisables)"
    assert "statut annoncé par FederGEX : 'stale' (1)" in checks["SPX/raisons_non_utilisables"].value
    assert checks["SPX/couverture_2026-12-03"].value == (
        "première réponse utilisable 10:00:05 EST, dernière 10:05:00 EST"
    )
    minutes = checks["SPX/minutes_fraiches"]
    assert minutes.value == "2 sur 5 minute(s) fermée(s) (40,0 %)"  # 10:00 and 10:01 only
    text = holes_csv(holes, LABEL).splitlines()
    assert text[0] == "canal;seance;debut;fin;duree_s;recu_entre_temps"
    assert text[3] == "SPX;2026-12-03;10:02:00 EST;10:05:00 EST;180.0;PERIME 1"


# ================================================================================ regimes
def test_raw_and_confirmed_changes_of_a_side(mapping: FederGexMapping, settings: OptionsSettings) -> None:
    """The spot above the zero gamma, one isolated response below (raw back-and-forth, never confirmed),
    then below for 4 responses (confirmed at the 3rd, 10:01:00) and above again for 5 (confirmed at the
    3rd, 10:01:20)."""
    run = Run(mapping, settings)
    sides = ["+"] * 5 + ["-"] + ["+"] * 3 + ["-"] * 4 + ["+"] * 5
    for i, where in enumerate(sides):
        t = at(30, 5 + 5 * i)
        run.send(t, response(t, zeroGamma=5985.0 if where == "+" else 6015.0))
    checks = run.finish()
    zero = checks["SPX/CROISEMENT_ZERO_GAMMA"]
    assert zero.value == (
        "4 changement(s) brut(s) sur 18 réponse(s) utilisable(s), 2 confirmé(s) sur 1 séance(s)"
    )
    assert zero.detail == (
        "durée d'un état confirmé entre deux changements : min 0,3 min, médiane 0,3 min, 90 % sous 0,3 min, "
        "max 0,3 min (1 mesure(s))"
    )
    changes = run.validation.changes()
    assert [(c.series, c.state, LABEL(c.at_ns), c.held_seconds) for c in changes] == [
        ("CROISEMENT_ZERO_GAMMA", "AU_DESSOUS", "10:01:00 EST", None),
        ("CROISEMENT_ZERO_GAMMA", "AU_DESSUS", "10:01:20 EST", 20.0),
    ]
    assert checks["SPX/SIGNE_GEX_VOL"].value == (
        "0 changement(s) brut(s) sur 18 réponse(s) utilisable(s), 0 confirmé(s)"
    )
    assert checks["SPX/SIGNE_DEX"].value.startswith("0 changement(s) brut(s) sur 18")
    assert checks["SPX/evenements"].value == "CROISEMENT_ZERO_GAMMA 2"
    table = changes_csv(changes, LABEL).splitlines()
    assert table[2].startswith("SPX;CROISEMENT_ZERO_GAMMA;AU_DESSUS;10:01:20 EST;20;SPX-20261203T150120Z-")


def test_a_hole_breaks_the_raw_series(mapping: FederGexMapping, settings: OptionsSettings) -> None:
    run = Run(mapping, settings)
    run.send(at(30, 5), response(at(30, 5), zeroGamma=5985.0))
    run.send(at(31, 5), response(at(31, 5), zeroGamma=6015.0))  # 60 s later: what happened is unknown
    run.send(at(31, 10), response(at(31, 10), zeroGamma=6015.0))
    checks = run.finish()
    assert checks["SPX/CROISEMENT_ZERO_GAMMA"].value.startswith("0 changement(s) brut(s) sur 3")


# ================================================================================ determinism
def test_two_identical_passes_agree_and_a_difference_is_shown(
    mapping: FederGexMapping, settings: OptionsSettings
) -> None:
    digests = []
    for spot in (6000.0, 6000.0, 6001.0):
        run = Run(mapping, settings)
        for i in range(6):
            t = at(30, 5 + 5 * i)
            run.send(t, response(t, spot=spot))
        run.finish()
        digests.append(run.digest)
    same = determinism_check(digests[0], digests[1])
    assert same.status is CheckStatus.OK
    assert same.value.startswith(f"{digests[0].items} élément(s), empreinte {digests[0].hexdigest()[:16]}")
    different = determinism_check(digests[0], digests[2])
    assert different.status is CheckStatus.A_EXAMINER
    assert "contre" in different.value
    assert checks_csv([same]).splitlines()[1].startswith("tous;determinisme;deux_passes_identiques;OK;")


# ======================================================================================== CLI
@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def archive(data_dir: Path, records: list[RawRecord]) -> None:
    with RawArchiveWriter(data_dir, data_mode=DataMode.SYNTHETIC_TEST, run_id="test", compression=CODEC) as w:
        for item in records:
            w.append(item)


def test_cli_validates_the_archive_without_writing_any_profile(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    records = []
    for i in range(24):  # SPX and SPY every 5 s from 10:00:05; the SPX spot goes below the zero gamma
        t = at(30, 5 + 5 * (i // 2))
        if i % 2 == 0:
            records.append(record("SPX", response(t, zeroGamma=6015.0 if i >= 12 else 5985.0), t, i + 1))
        else:
            records.append(record("SPY", response(t + MS, channel="SPY", spot=600.0), t + MS, i + 1))
    archive(project / "data", records)
    assert cli.main(["valider", "options", "--donnees-de-test"]) == 0
    out = capsys.readouterr().out
    assert (
        "Validation des moteurs options v1 sur vos réponses FederGEX archivées : toutes les journées, " in out
    )
    assert "  [OK] fetchedAt_apres_timestamp : 0 écart(s) sur 12 réponse(s) vérifiée(s)" in out
    assert "  [OK] deux_passes_identiques : " in out
    assert "  [OK] greeks_avant_snapshot : 0 écart(s) sur 36 bloc(s) Greek vérifié(s)" in out
    detail = "      le système d'API récupère le snapshot après son calcul"
    assert detail not in out  # compact on the console, easy to copy...
    zero = "  [INFO] CROISEMENT_ZERO_GAMMA : 1 changement(s) brut(s) sur 12 réponse(s) utilisable(s), "
    assert zero + "1 confirmé(s) sur 1 séance(s)" in out
    assert "Profils de journée en référence, lus sans être modifiés : SPX 0, SPY 0." in out
    assert out.rstrip().endswith(
        "Ces lignes décrivent vos données FederGEX : usage personnel, ne pas les publier."
    )
    folder = project / "reports" / "validation"
    assert sorted(p.name for p in folder.iterdir()) == [
        "options_tout.txt",
        "options_tout_controles.csv",
        "options_tout_regimes.csv",
        "options_tout_trous.csv",
    ]
    assert detail in (folder / "options_tout.txt").read_text(encoding="utf-8-sig")  # ...detailed in the file
    assert (folder / "options_tout_regimes.csv").read_text(encoding="utf-8-sig").count("\n") == 2
    # read-only: no day profile is stored (the next replays keep the same reference)
    assert not profiles_dir(project / "data", DataMode.SYNTHETIC_TEST).exists()
    assert date(2026, 12, 3).isoformat() in (folder / "options_tout_trous.csv").read_text(
        encoding="utf-8-sig"
    )


def test_cli_without_archive_says_what_to_do(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        cli.main(["valider", "options", "--donnees-de-test", "--jour", "2026-12-03", "--sans-fichier"]) == 1
    )
    out = capsys.readouterr().out
    assert "aucune réponse FederGEX archivée pour SPX, SPY le 2026-12-03" in out
    assert not (project / "reports" / "validation").exists()
