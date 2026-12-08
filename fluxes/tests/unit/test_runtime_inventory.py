"""Day inventory (``fluxes inventaire``, end of ``fluxes seance``): read from SYNTHETIC_TEST archives
whose receive times, gaps and verdicts are chosen here."""

from __future__ import annotations

import json
import os
import shutil
import time
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from fluxes import cli
from fluxes.core.enums import DataMode, Source
from fluxes.core.time import NS_PER_S, datetime_to_ns
from fluxes.ingestion.quantower.recorder import BridgeRecorder
from fluxes.runtime.inventory import (
    DayInventory,
    Interval,
    InventorySettings,
    Status,
    build_inventory,
    complement,
    held,
    overlap_ns,
    render_lines,
    write_inventory,
)
from fluxes.storage.compression import zstd_available
from fluxes.storage.raw_archive import MANIFEST_SUFFIX, RawArchiveWriter, RawRecord, iter_records
from quantower_synthetic import SyntheticBridge

TZ = "America/New_York"
DAY = date(2026, 12, 7)
MODE = DataMode.SYNTHETIC_TEST
CODEC = "zstd" if zstd_available() else "gzip"
S = NS_PER_S
SETTINGS = InventorySettings(
    timezone=TZ,
    session_start="10:00",
    session_end="10:10",
    federgex_channels=("SPX", "SPY"),
    federgex_max_gap_s=20.0,
    bridge_heartbeat_timeout_s=3.0,
    bridge_market_gap_s=5.0,
)


def ny(hour: int, minute: int, second: int = 0, day: date = DAY) -> int:
    return datetime_to_ns(datetime(day.year, day.month, day.day, hour, minute, second, tzinfo=ZoneInfo(TZ)))


# ================================================================================= intervals
def test_each_event_keeps_the_stream_alive_for_the_threshold() -> None:
    assert held([0, 5, 30], 10) == [(0, 15), (30, 40)]
    window = Interval(0, 50)
    gaps = complement(held([0, 5, 30], 10), window, "trou")
    assert gaps == [Interval(15, 30, "trou"), Interval(40, 50, "trou")]
    assert complement([], window, "vide") == [Interval(0, 50, "vide")]
    assert overlap_ns([Interval(10, 20), Interval(15, 30), Interval(45, 70)], window) == 25


# =================================================================================== archives
def _federgex(data_dir: Path, report_dir: Path, *, verdicts: bool = True) -> None:
    times = [t for t in range(ny(9, 59, 50), ny(10, 10, 10), 5 * S) if not ny(10, 3) <= t < ny(10, 5)]
    lines = []
    with RawArchiveWriter(data_dir, data_mode=MODE, run_id="fgxrun", compression=CODEC) as writer:
        for i, t in enumerate(times):
            meta = {"classification": "SNAPSHOT", "duplicate_of_previous": i == 1}
            writer.append(RawRecord(f"fgx-{i}", Source.FEDERGEX, "SPX", MODE, t, i + 1, b'{"test": 1}', meta))
            frozen = ny(10, 7) <= t < ny(10, 8)
            lines.append(
                json.dumps({"t_recv_ns": t, "canal": "SPX", "fraicheur": "FIGE" if frozen else "FRAIS"})
            )
        writer.append(
            RawRecord("fgx-err", Source.FEDERGEX, "SPX.http-error", MODE, ny(10, 3, 30), 9999, b"busy", {})
        )
        evening = ny(20, 30)  # same New York day, next UTC folder
        writer.append(RawRecord("fgx-late", Source.FEDERGEX, "SPX", MODE, evening, 10_000, b"{}", {}))
        tomorrow = ny(1, 0, day=date(2026, 12, 8))
        writer.append(RawRecord("fgx-next", Source.FEDERGEX, "SPX", MODE, tomorrow, 10_001, b"{}", {}))
    if verdicts:
        folder = report_dir / "federgex"
        folder.mkdir(parents=True)
        (folder / "fraicheur_direct_fgxrun.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _bridge(data_dir: Path) -> int:
    """ESZ6, one link: trades and heartbeats every second; heartbeats without trades 10:03:00-10:03:20,
    nothing at all 10:06:00-10:06:30. Returns the number of heartbeats."""
    b = SyntheticBridge()
    writer = RawArchiveWriter(data_dir, data_mode=MODE, run_id="ofrun", compression=CODEC)
    recorder = BridgeRecorder(
        writer, data_mode=MODE, run_id="ofrun", batch_max_seconds=1.0, batch_max_bytes=1 << 20
    )
    recorder.add(1, b.hello(ny(9, 59, 58)), ny(9, 59, 58))
    beats = 0
    for t in range(ny(9, 59, 59), ny(10, 10, 6), S):
        if ny(10, 6) <= t < ny(10, 6, 30):
            continue
        recorder.add(1, b.heartbeat(t), t)
        beats += 1
        if not ny(10, 3) <= t < ny(10, 3, 20):
            recorder.add(1, b.trade(t + 1000), t + 1000)
    recorder.close()
    return beats


def _build(data_dir: Path, report_dir: Path) -> DayInventory:
    return build_inventory(
        data_dir, report_dir, DAY, SETTINGS, mode=MODE, built_at_ns=1, fluxes_version="test"
    )


def test_federgex_gaps_errors_and_frozen_content(tmp_path: Path) -> None:
    _federgex(tmp_path / "data", tmp_path / "reports")
    inv = _build(tmp_path / "data", tmp_path / "reports")
    spx, spy = inv.streams[0], inv.streams[1]
    assert (spx.name, spx.status, spx.runs) == ("SPX", Status.PARTIELLE, ("fgxrun",))
    assert spx.gaps == (Interval(ny(10, 3, 15), ny(10, 5), "aucune réponse valide pendant plus de 20 s"),)
    assert spx.unusable == (Interval(ny(10, 7), ny(10, 8), "FIGE"),)
    assert spx.usable_ns == (600 - 105 - 60) * S
    assert spx.counts["erreurs_http"] == 1 and spx.counts["identiques_a_la_precedente"] == 1
    assert spx.counts["verdict_FIGE"] == 12
    assert (
        spx.events == len(range(ny(9, 59, 50), ny(10, 10, 10), 5 * S)) - 24 + 1
    )  # evening kept, next day not
    assert spx.last_ns == ny(20, 30)
    assert (spy.status, spy.usable_ns, spy.runs) == (Status.ABSENTE, 0, ())


def test_a_follow_without_verdicts_is_reported_not_judged(tmp_path: Path) -> None:
    _federgex(tmp_path / "data", tmp_path / "reports", verdicts=False)
    spx = _build(tmp_path / "data", tmp_path / "reports").streams[0]
    assert spx.unusable == ()
    assert spx.notes == (
        "suivi fgxrun : verdicts de fraîcheur du direct absents (suivi antérieur) : contenu non jugé",
    )


def test_bridge_gaps_say_whether_the_bridge_itself_was_silent(tmp_path: Path) -> None:
    beats = _bridge(tmp_path / "data")
    inv = _build(tmp_path / "data", tmp_path / "reports")
    (esz6,) = [s for s in inv.streams if s.source == "Quantower"]
    assert (esz6.name, esz6.status, esz6.runs) == ("ESZ6", Status.PARTIELLE, ("ofrun",))
    market = "aucune donnée de marché pendant plus de 5 s : "
    assert esz6.gaps == (
        Interval(
            ny(10, 3, 4) + 1000, ny(10, 3, 20) + 1000, market + "battements reçus, aucune donnée de marché"
        ),
        Interval(
            ny(10, 6, 4) + 1000,
            ny(10, 6, 30) + 1000,
            market + "passerelle muette (aucun battement pendant plus de 3 s)",
        ),
    )
    assert esz6.usable_ns == (600 - 16 - 26) * S
    assert esz6.counts["liaisons"] == 1 and esz6.counts["battements_etat_Connected"] == beats


def test_nothing_from_the_bridge_is_absent_not_hidden(tmp_path: Path) -> None:
    inv = _build(tmp_path / "data", tmp_path / "reports")
    bridge = inv.streams[-1]
    assert (bridge.source, bridge.name, bridge.status) == ("Quantower", "ES/MES", Status.ABSENTE)


def test_unsealed_and_corrupt_segments_are_listed_and_not_used(tmp_path: Path) -> None:
    data = tmp_path / "data"
    _federgex(data, tmp_path / "reports")
    folder = data / "raw" / "synthetic_test" / "FEDERGEX" / "SPX" / DAY.isoformat()
    (folder / "SPX_20261207T15_crashed_p0001.jsonl").write_bytes(b'{"partial"')
    for segment in folder.glob("*.jsonl.*"):
        if not segment.name.endswith(".manifest.json"):
            content = segment.read_bytes()  # flip the last byte (gzip's is often already 0)
            segment.write_bytes(content[:-1] + bytes([content[-1] ^ 0xFF]))
    inv = _build(data, tmp_path / "reports")
    assert inv.unsealed == ("raw/synthetic_test/FEDERGEX/SPX/2026-12-07/SPX_20261207T15_crashed_p0001.jsonl",)
    assert len(inv.corrupt) == 2  # the 14:xx and 15:xx UTC segments of the day
    assert all("file hash differs from its manifest" in c for c in inv.corrupt)
    assert inv.streams[0].status is Status.ABSENTE


def test_inventory_file_and_french_summary(tmp_path: Path) -> None:
    _federgex(tmp_path / "data", tmp_path / "reports")
    _bridge(tmp_path / "data")
    inv = _build(tmp_path / "data", tmp_path / "reports")
    path = write_inventory(inv, tmp_path / "inventory")
    content = json.loads(path.read_text(encoding="utf-8"))
    assert path.name == "2026-12-07.json" and content["mode"] == "SYNTHETIC_TEST"
    assert [(f["source"], f["nom"], f["etat"]) for f in content["flux"]] == [
        ("FederGEX", "SPX", "PARTIELLE"),
        ("FederGEX", "SPY", "ABSENTE"),
        ("Quantower", "ESZ6", "PARTIELLE"),
    ]
    assert content["flux"][0]["trous"][0]["secondes"] == 105.0
    text = "\n".join(render_lines(inv))
    assert (
        "Inventaire du 2026-12-07 : séance régulière 10:00:00-10:10:00 (New York) - DONNÉES DE TEST" in text
    )
    assert "FederGEX SPX : PARTIELLE - utilisable 72.5 % de la séance" in text
    assert "10:03:15 → 10:05:00 (105 s) : aucune réponse valide pendant plus de 20 s" in text
    assert "10:07:00 → 10:08:00 (60 s) : FIGE" in text
    assert "Quantower ESZ6 : PARTIELLE - utilisable 93.0 % de la séance" in text


# ======================================================================================== CLI
def test_cli_inventory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = Path(__file__).resolve().parents[2]
    shutil.copytree(root / "config", tmp_path / "config")
    shutil.copy(root / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    _bridge(tmp_path / "data")
    assert cli.main(["inventaire", "--jour", "2026-12-07", "--donnees-de-test"]) == 0
    out = capsys.readouterr().out
    assert "Inventaire du 2026-12-07 : séance régulière 09:30:00-16:00:00 (New York) - DONNÉES DE TEST" in out
    assert "Quantower ESZ6 : PARTIELLE" in out
    assert (tmp_path / "data" / "inventory" / "synthetic_test" / "2026-12-07.json").is_file()
    assert cli.main(["inventaire", "--jour", "07/12/2026"]) == 1
    assert "Date invalide" in capsys.readouterr().out


def test_cli_seals_a_segment_left_open_and_the_inventory_uses_it_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A power cut leaves the 15:xx UTC FederGEX segment open, its last line cut in the middle:
    the inventory sets it aside, « fluxes sceller » checks and seals it, the inventory uses it again."""
    root = Path(__file__).resolve().parents[2]
    shutil.copytree(root / "config", tmp_path / "config")
    shutil.copy(root / "pyproject.toml", tmp_path / "pyproject.toml")
    if CODEC != "zstd":  # Python 3.13: no compression.zstd
        main = tmp_path / "config" / "fluxes.yaml"
        main.write_text(main.read_text(encoding="utf-8").replace("on_seal: zstd", "on_seal: gzip"), "utf-8")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    data = tmp_path / "data"
    _federgex(data, tmp_path / "reports")
    inventory = ["inventaire", "--jour", "2026-12-07", "--donnees-de-test"]

    def spx_line() -> str:
        assert cli.main(inventory) == 0
        out = capsys.readouterr().out
        return next(line for line in out.splitlines() if "FederGEX SPX :" in line) + out

    before = spx_line().splitlines()[0]
    folder = data / "raw" / "synthetic_test" / "FEDERGEX" / "SPX" / DAY.isoformat()
    manifest = next(folder.glob("SPX_20261207T15_*" + MANIFEST_SUFFIX))
    sealed = manifest.with_name(json.loads(manifest.read_text(encoding="utf-8"))["segment"])
    active = Path(str(manifest).removesuffix(MANIFEST_SUFFIX))
    active.write_bytes(b"".join(r.to_line() for r in iter_records(sealed)) + b'{"cut by the')
    manifest.unlink()
    sealed.unlink()
    old = time.time() - 3600
    os.utime(active, (old, old))

    out = spx_line()
    assert "1 segment(s) NON scellé(s)" in out and "« fluxes sceller »" in out
    assert out.splitlines()[0] != before  # the 15:xx UTC answers are missing

    assert cli.main(["sceller", "--donnees-de-test"]) == 0
    out = capsys.readouterr().out
    assert (
        "SCELLÉ : raw/synthetic_test/FEDERGEX/SPX/2026-12-07/SPX_20261207T15_fgxrun_p0001.jsonl - "
        "98 ligne(s), chacune vérifiée, reçues de 10:00:00 à 10:10:05 (New York)"
    ) in out
    assert "dernière ligne coupée par l'interruption (12 octet(s))" in out

    out = spx_line()
    assert out.splitlines()[0] == before  # the same day as before the cut
    assert "NON scellé" not in out
    assert "1 segment(s) récupéré(s) après une interruption" in out
    assert "(fin coupée par l'interruption : 12 octet(s) mis de côté)" in out
    content = json.loads((data / "inventory" / "synthetic_test" / "2026-12-07.json").read_text("utf-8"))
    assert len(content["segments_recuperes_apres_interruption"]) == 1

    assert cli.main(["sceller", "--donnees-de-test"]) == 0
    assert "aucun segment laissé ouvert" in capsys.readouterr().out
