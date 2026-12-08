from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

import fluxes
from fluxes.core.enums import DataMode, Source
from fluxes.core.errors import ConfigurationError, ContractViolationError, DataModeError, IntegrityError
from fluxes.storage import compression, raw_archive
from fluxes.storage.audit_log import AuditKind, AuditLog, verify_chain, verify_directory
from fluxes.storage.layout import raw_stream_dir, run_locks_dir, safe_component
from fluxes.storage.raw_archive import (
    MANIFEST_SUFFIX,
    RawArchiveWriter,
    RawRecord,
    iter_records,
    recover_unsealed,
    verify_sealed,
)
from fluxes.storage.recovery import seal_interrupted
from fluxes.storage.run_lock import RunState, run_state
from fluxes_testkit import NS, T0

pytestmark = pytest.mark.unit
RUN = "SYNTHETIC_TEST-20261203T143000Z-0000abcd"


def rec(
    n: int,
    *,
    ts: int = T0,
    body: bytes = b'{"synthetic": true}',
    mode: DataMode = DataMode.SYNTHETIC_TEST,
    stream: str = "SPX",
) -> RawRecord:
    return RawRecord(f"raw-{n}", Source.FEDERGEX, stream, mode, ts, n, body, {"status": 200, "attempt": 1})


CODEC = "zstd" if compression.zstd_available() else "gzip"
"""zstd on Python 3.14 (the target); gzip on 3.13, where the configuration must say so too."""


def writer(tmp_path: Path, **kwargs: object) -> RawArchiveWriter:
    params: dict[str, object] = {"data_mode": DataMode.SYNTHETIC_TEST, "run_id": RUN, "compression": CODEC}
    params.update(kwargs)
    return RawArchiveWriter(tmp_path, **params)  # type: ignore[arg-type]


# ===================================================================== raw archive
def test_roundtrip_preserves_exact_bytes(tmp_path: Path) -> None:
    bodies = [b'{"a": 1,  "spaces kept": "\\u00e9"}', "é ü 中".encode(), b"\xff\xfe\x00binary"]
    with writer(tmp_path) as w:
        refs = [w.append(rec(i, ts=T0 + i, body=b)) for i, b in enumerate(bodies, start=1)]
    assert refs[0].endswith("#1") and refs[2].endswith("#3")
    manifests = list(tmp_path.rglob("*" + MANIFEST_SUFFIX))
    assert len(manifests) == 1
    manifest = verify_sealed(manifests[0])
    assert manifest["records"] == 3 and manifest["codec"] == CODEC
    assert 0 < manifest["seal_started_ns"] <= manifest["sealed_at_ns"]  # PC clock: when it was sealed
    segment = manifests[0].with_name(manifest["segment"])
    assert [r.body for r in iter_records(segment)] == bodies
    assert not list(tmp_path.rglob("*.jsonl"))  # active file removed after sealing


def test_hourly_rotation_and_size_rotation(tmp_path: Path) -> None:
    with writer(tmp_path) as w:
        w.append(rec(1, ts=T0 + 29 * 60 * NS))  # 14:59
        w.append(rec(2, ts=T0 + 30 * 60 * NS))  # 15:00 -> new hour, new segment
    assert len(list(tmp_path.rglob("*" + MANIFEST_SUFFIX))) == 2
    small = tmp_path / "small"
    with writer(small, max_segment_bytes=400) as w:
        for i in range(5):
            w.append(rec(i + 1, ts=T0 + i))
    names = sorted(p.name for p in small.rglob("*" + MANIFEST_SUFFIX))
    assert len(names) >= 2 and "_p0002" in names[1]


def test_modes_never_mix(tmp_path: Path) -> None:
    with writer(tmp_path) as w, pytest.raises(ContractViolationError):
        w.append(rec(1, mode=DataMode.LIVE))
    for mode in (DataMode.REPLAY, DataMode.SIMULATED):
        with pytest.raises(DataModeError):
            raw_stream_dir(tmp_path, mode, Source.FEDERGEX, "SPX")


def test_tampering_is_detected(tmp_path: Path) -> None:
    with writer(tmp_path, compression="none") as w:
        w.append(rec(1))
    manifest = next(tmp_path.rglob("*" + MANIFEST_SUFFIX))
    segment = manifest.with_name(json.loads(manifest.read_text())["segment"])
    segment.write_bytes(segment.read_bytes().replace(b"synthetic", b"SYNTHETIC"))
    with pytest.raises(IntegrityError):
        verify_sealed(manifest)
    line = rec(1).to_line().replace(b"synthetic", b"modified!")
    with pytest.raises(IntegrityError, match="hash mismatch"):
        RawRecord.from_line(line)


def test_crash_recovery_keeps_valid_records_and_isolates_partial_tail(tmp_path: Path) -> None:
    directory = raw_stream_dir(tmp_path, DataMode.SYNTHETIC_TEST, Source.FEDERGEX, "SPX") / "2026-12-03"
    directory.mkdir(parents=True)
    active = directory / f"SPX_20261203T14_{RUN}_p0001.jsonl"
    full, partial = rec(1).to_line(), rec(2).to_line()[:25]
    active.write_bytes(full + partial)
    manifests = recover_unsealed(directory, "gzip")
    assert len(manifests) == 1
    assert verify_sealed(manifests[0])["records"] == 1
    assert Path(str(active) + ".corrupt-tail").read_bytes() == partial


def test_complete_last_record_without_newline_is_kept(tmp_path: Path) -> None:
    directory = tmp_path / "s"
    directory.mkdir()
    active = directory / "SPX_x_p0001.jsonl"
    active.write_bytes(rec(1).to_line() + rec(2).to_line().rstrip(b"\n"))
    manifest = recover_unsealed(directory, "none")[0]
    assert verify_sealed(manifest)["records"] == 2


def test_clock_stepping_back_never_reopens_a_sealed_segment(tmp_path: Path) -> None:
    with writer(tmp_path) as w:
        w.append(rec(1, ts=T0 + 29 * 60 * NS))  # 14:59
        w.append(rec(2, ts=T0 + 30 * 60 * NS))  # 15:00 seals 14h
        w.append(rec(3, ts=T0 + 29 * 60 * NS + 1))  # clock stepped back into 14h
    names = sorted(p.name for p in tmp_path.rglob("*" + MANIFEST_SUFFIX))
    assert any("T14_" in n and "_p0002" in n for n in names)


def test_rotation_never_waits_for_the_seal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Checking and compressing a segment takes seconds: a live receiver calling ``append`` must not
    wait for it (a synchronous seal froze the Quantower reception for 2.95 s at 10:00:00 New York)."""
    release = threading.Event()
    real_seal = raw_archive.seal_written_segment

    def slow_seal(*args: Any) -> Path:
        assert release.wait(10), "the test never released the seal"
        return real_seal(*args)

    monkeypatch.setattr(raw_archive, "seal_written_segment", slow_seal)
    with writer(tmp_path) as w:
        w.append(rec(1, ts=T0 + 29 * 60 * NS))  # 14:59
        w.append(rec(2, ts=T0 + 30 * 60 * NS))  # 15:00: the 14h segment is sealed in the background...
        w.append(rec(3, ts=T0 + 30 * 60 * NS + 1))  # ... while recording goes on
        assert not list(tmp_path.rglob("*" + MANIFEST_SUFFIX))  # the seal is still waiting
        release.set()
        manifests = w.close()  # waits for it, then seals the 15h segment
    assert [m.name.split("_")[1] for m in manifests] == ["20261203T14", "20261203T15"]
    assert [verify_sealed(m)["records"] for m in manifests] == [1, 2]
    assert not list(tmp_path.rglob("*.jsonl"))


def test_a_failed_background_seal_is_raised(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken_seal(path: Path, *args: Any) -> Path:
        raise IntegrityError(f"{path.name}: unreadable (synthetic failure)")

    monkeypatch.setattr(raw_archive, "seal_written_segment", broken_seal)
    w = writer(tmp_path)
    w.append(rec(1, ts=T0 + 29 * 60 * NS))
    w.append(rec(2, ts=T0 + 30 * 60 * NS))  # rotation: the failure must not cost this record
    w.append(rec(3, ts=T0 + 90 * 60 * NS))  # 16:00: another rotation, still no exception here
    with pytest.raises(IntegrityError, match="synthetic failure"):
        w.close()
    assert len(w.seal_failures) == 3  # 14h and 15h in the background, 16h at close
    active = sorted(tmp_path.rglob("*.jsonl"))  # all left on disk for recover_unsealed
    assert [sum(1 for _ in iter_records(path)) for path in active] == [1, 1, 1]


def test_a_segment_altered_after_writing_is_never_sealed(tmp_path: Path) -> None:
    """The seal checks the file against the hash of what was written: an alteration is refused."""
    w = writer(tmp_path)
    w.append(rec(1))
    (active,) = tmp_path.rglob("*.jsonl")
    w._open[(Source.FEDERGEX, "SPX")].handle.flush()
    active.write_bytes(active.read_bytes().replace(b"synthetic", b"SYNTHETIC"))
    with pytest.raises(IntegrityError, match="differs from what was written"):
        w.close()
    assert active.exists() and not list(tmp_path.rglob("*" + MANIFEST_SUFFIX))


# ============================================================ interrupted collections
MODE = DataMode.SYNTHETIC_TEST
QUIET_S = 600.0


def crashed_segment(tmp_path: Path, run: str, lines: bytes, *, age_s: float = 3600.0) -> Path:
    """An active segment as an interrupted collection leaves it: no manifest, last change ``age_s`` ago."""
    folder = raw_stream_dir(tmp_path, MODE, Source.FEDERGEX, "SPX") / "2026-12-03"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"SPX_20261203T14_{run}_p0001.jsonl"
    path.write_bytes(lines)
    old = time.time() - age_s
    os.utime(path, (old, old))
    return path


def test_a_writer_holds_the_lock_of_its_collection_until_closed(tmp_path: Path) -> None:
    w = writer(tmp_path)
    assert run_state(tmp_path, MODE, RUN) is RunState.RUNNING
    w.append(rec(1))
    w.close()
    assert run_state(tmp_path, MODE, RUN) is RunState.NO_LOCK
    assert not (run_locks_dir(tmp_path, MODE) / RUN).exists()  # nothing left behind by a clean close


def test_the_segment_of_a_running_collection_is_never_touched(tmp_path: Path) -> None:
    with writer(tmp_path) as w:
        w.append(rec(1))
        report = seal_interrupted(tmp_path, MODE, CODEC, quiet_s=0.0)
        assert [p.name for p in report.running] == [f"SPX_20261203T14_{RUN}_p0001.jsonl"]
        assert not report.sealed and not list(tmp_path.rglob("*" + MANIFEST_SUFFIX))
        w.append(rec(2))  # the collection goes on, unaware
    manifests = list(tmp_path.rglob("*" + MANIFEST_SUFFIX))
    assert len(manifests) == 1 and verify_sealed(manifests[0])["records"] == 2
    assert "recovered_after_interruption" not in verify_sealed(manifests[0])  # an ordinary seal


def test_a_collection_killed_while_writing_is_sealed_afterwards(tmp_path: Path) -> None:
    """A real interruption: a process writes, then dies without closing anything (like a PC that
    switches off). The operating system frees its lock; what it had written is sealed, marked."""
    code = (
        "import os, sys\n"
        "from fluxes.core.enums import DataMode, Source\n"
        "from fluxes.storage.raw_archive import RawArchiveWriter, RawRecord\n"
        "w = RawArchiveWriter(__import__('pathlib').Path(sys.argv[1]), data_mode=DataMode.SYNTHETIC_TEST,\n"
        f"    run_id={RUN!r}, compression={CODEC!r}, fsync_every_records=1)\n"
        "for n in range(1, 4):\n"
        "    w.append(RawRecord(f'raw-{n}', Source.FEDERGEX, 'SPX', DataMode.SYNTHETIC_TEST,\n"
        f"        {T0} + n, n, b'{{\"synthetic\": true}}', {{}}))\n"
        "os._exit(9)\n"
    )
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(Path(fluxes.__file__).parents[1]), *sys.path])}
    argv = [sys.executable, "-c", code, str(tmp_path)]  # this test's own code, nothing external
    done = subprocess.run(argv, env=env, timeout=60, check=False)  # noqa: S603
    assert done.returncode == 9
    assert run_state(tmp_path, MODE, RUN) is RunState.ENDED  # its lock file is left, but free
    report = seal_interrupted(tmp_path, MODE, CODEC, quiet_s=QUIET_S)
    assert not (report.running or report.recent or report.failed)
    [item] = report.sealed
    assert (item.records, item.first_ts_ns, item.last_ts_ns, item.cut_bytes) == (3, T0 + 1, T0 + 3, 0)
    manifest = verify_sealed(item.manifest)
    assert manifest["recovered_after_interruption"] is True and manifest["records"] == 3
    assert [r.record_id for r in iter_records(item.manifest.with_name(manifest["segment"]))] == [
        "raw-1",
        "raw-2",
        "raw-3",
    ]
    assert run_state(tmp_path, MODE, RUN) is RunState.NO_LOCK  # stale lock removed
    assert seal_interrupted(tmp_path, MODE, CODEC, quiet_s=QUIET_S).nothing_found


def test_a_line_cut_by_the_interruption_is_set_aside_and_counted(tmp_path: Path) -> None:
    partial = rec(3).to_line()[:40]
    path = crashed_segment(tmp_path, "crashed", rec(1).to_line() + rec(2).to_line() + partial)
    [item] = seal_interrupted(tmp_path, MODE, CODEC, quiet_s=QUIET_S).sealed
    assert (item.segment, item.records, item.cut_bytes) == (path, 2, len(partial))
    assert Path(str(path) + ".corrupt-tail").read_bytes() == partial


def test_without_a_lock_to_ask_a_recent_segment_waits(tmp_path: Path) -> None:
    """No lock file (a FLUXES version without locks): only the file's age can tell, so a file changed
    less than ``quiet_s`` ago is left for later."""
    path = crashed_segment(tmp_path, "older-version", rec(1).to_line(), age_s=60.0)
    report = seal_interrupted(tmp_path, MODE, CODEC, quiet_s=QUIET_S)
    assert report.recent == (path,) and not report.sealed and path.exists()
    old = time.time() - 2 * QUIET_S
    os.utime(path, (old, old))
    assert len(seal_interrupted(tmp_path, MODE, CODEC, quiet_s=QUIET_S).sealed) == 1


def test_an_unreadable_segment_is_left_untouched_and_reported(tmp_path: Path) -> None:
    damaged = rec(1).to_line() + rec(2).to_line().replace(b"synthetic", b"modified!") + rec(3).to_line()
    bad = crashed_segment(tmp_path, "damaged", damaged)
    good = crashed_segment(tmp_path, "crashed", rec(4).to_line())
    report = seal_interrupted(tmp_path, MODE, CODEC, quiet_s=QUIET_S)
    assert [item.segment for item in report.sealed] == [good]
    [(path, why)] = report.failed
    assert path == bad and "line 2" in why and "hash mismatch" in why
    assert bad.read_bytes() == damaged and not Path(str(bad) + MANIFEST_SUFFIX).exists()


def test_a_file_that_is_not_a_segment_is_never_sealed(tmp_path: Path) -> None:
    folder = raw_stream_dir(tmp_path, MODE, Source.FEDERGEX, "SPX") / "2026-12-03"
    folder.mkdir(parents=True)
    (folder / "notes.jsonl").write_bytes(rec(1).to_line())
    report = seal_interrupted(tmp_path, MODE, CODEC, quiet_s=0.0)
    assert [(p.name, why) for p, why in report.failed] == [("notes.jsonl", "nom de segment inattendu")]
    assert not report.sealed


def test_undecodable_bytes_are_an_integrity_error() -> None:
    with pytest.raises(IntegrityError, match="unreadable raw record"):
        RawRecord.from_line(b"\xff\xfe" + rec(1).to_line())


def test_missing_zstd_is_an_explicit_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(compression, "zstd_available", lambda: False)
    with pytest.raises(ConfigurationError, match="gzip"):
        compression.require_codec("zstd")
    with pytest.raises(ConfigurationError):
        compression.require_codec("lz4")


def test_unsafe_path_components_are_refused() -> None:
    for bad in ("../etc", "a:b", "x/y", "", "dot."):
        with pytest.raises(ContractViolationError):
            safe_component(bad)


def test_bytes_written_are_platform_independent(tmp_path: Path) -> None:
    with writer(tmp_path, compression="none") as w:
        w.append(rec(1))
    segment = next(p for p in tmp_path.rglob("*.jsonl") if not p.name.endswith(MANIFEST_SUFFIX))
    assert b"\r\n" not in segment.read_bytes()


# ===================================================================== audit chain
def _log(tmp_path: Path, name: str = "2026-12-03.audit.jsonl") -> AuditLog:
    return AuditLog(tmp_path / name, data_mode=DataMode.SYNTHETIC_TEST, fsync=False)


def test_chain_append_verify_and_reopen(tmp_path: Path) -> None:
    log = _log(tmp_path)
    log.start_chain(T0, previous_head=None)
    log.append(AuditKind.SCENARIO, {"scenario_id": "sc-1", "risk_usd": Decimal("100.00")}, T0 + 1)
    log.append(AuditKind.REJECTION, {"scenario_id": "sc-2", "reason": "stale options snapshot"}, T0 + 2)
    report = verify_chain(tmp_path / "2026-12-03.audit.jsonl")
    assert report.ok and report.entries == 3 and report.head_hash == log.head[1]
    reopened = _log(tmp_path)
    assert reopened.head == log.head
    assert reopened.append(AuditKind.NOTE, {"text": "continues"}, T0 + 3).seq == 4
    with pytest.raises(ContractViolationError):
        reopened.start_chain(T0, None)


def _lines(path: Path) -> list[bytes]:
    return path.read_bytes().splitlines(keepends=True)


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda ls: [ls[0], ls[1].replace(b"sc-1", b"sc-9"), *ls[2:]], "altered"),
        (lambda ls: [ls[0], *ls[2:]], "sequence"),
        (lambda ls: [ls[0], ls[2], ls[1], *ls[3:]], "sequence"),
        (lambda ls: [*ls[:-1], ls[-1][:-10]], "truncated"),
    ],
)
def test_any_retroactive_change_is_detected(tmp_path: Path, mutate: object, reason: str) -> None:
    log = _log(tmp_path)
    for i in range(4):
        log.append(AuditKind.SCENARIO, {"scenario_id": f"sc-{i}"}, T0 + i)
    path = tmp_path / "2026-12-03.audit.jsonl"
    path.write_bytes(b"".join(mutate(_lines(path))))  # type: ignore[operator]
    report = verify_chain(path)
    assert not report.ok and reason in (report.reason or "")
    with pytest.raises(IntegrityError):
        _log(tmp_path)


def test_daily_files_are_linked(tmp_path: Path) -> None:
    day1 = _log(tmp_path, "2026-12-02.audit.jsonl")
    day1.start_chain(T0, None)
    day1.append(AuditKind.NOTE, {"n": 1}, T0)
    day2 = _log(tmp_path, "2026-12-03.audit.jsonl")
    day2.start_chain(T0 + NS, previous_head=day1.head[1])
    assert all(r.ok for r in verify_directory(tmp_path))
    forged = _log(tmp_path, "2026-12-04.audit.jsonl")
    forged.start_chain(T0 + 2 * NS, previous_head="f" * 64)
    reports = verify_directory(tmp_path)
    assert not reports[-1].ok and "CHAIN_START" in (reports[-1].reason or "")
