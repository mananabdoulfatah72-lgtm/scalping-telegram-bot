"""Append-only archive of the EXACT bytes received from a source, with receipt metadata.

* One JSON line per received payload; the body is stored verbatim (UTF-8 text, or base64
  when it is not valid UTF-8) together with its SHA-256, so the original is always recoverable.
* Files are written in binary mode: bytes and hashes are identical on Windows and Linux.
* Active segments (``.jsonl``) rotate by UTC hour/day or size, then are SEALED: compressed,
  hashed and described by a manifest. Segments left open by an interrupted collection (power cut,
  crash, forced stop) are sealed afterwards by ``storage.recovery`` (``fluxes sceller``, end of
  ``fluxes seance``); a truncated last line is moved to ``.corrupt-tail`` (never silently dropped).
* Each writer holds the lock of its collection (``storage.run_lock``) until ``close()`` ends: the
  operating system frees it when the process dies, which tells an interrupted run from a live one.
* A segment written by this writer is sealed in a background thread, without parsing its lines
  again: its count, times and SHA-256 are known from the writing, and the file is checked against
  that hash while it is compressed. The writer is called from live receivers that must never wait
  (a synchronous seal froze the Quantower reception for 2.95 s at the top of an hour). Segments
  left by a crash are fully re-validated, line by line (``recover_unsealed``).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import time
from collections.abc import Callable, Iterator, Mapping
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import IO, Any, Final

from fluxes.core.canonical import canonical_json, sha256_hex, to_jsonable
from fluxes.core.enums import DataMode, Source
from fluxes.core.errors import ContractViolationError, IntegrityError, StorageError
from fluxes.core.time import NS_PER_S, ns_to_datetime
from fluxes.storage.compression import SUFFIX, Codec, compress_file, open_read, require_codec, sha256_file
from fluxes.storage.layout import raw_stream_dir, safe_component
from fluxes.storage.run_lock import RunLock

SCHEMA_VERSION: Final = 1
MANIFEST_SUFFIX: Final = ".manifest.json"


@dataclass(frozen=True, slots=True)
class RawRecord:
    record_id: str
    source: Source
    stream: str
    data_mode: DataMode
    ts_recv_ns: int
    ts_recv_mono_ns: int
    body: bytes
    meta: Mapping[str, Any] = field(default_factory=dict)
    """Transport metadata (status, latency, attempt, REDACTED url...). Never secrets."""

    def __post_init__(self) -> None:
        if not self.record_id:
            raise ContractViolationError("record_id is mandatory")
        safe_component(self.stream)
        if self.ts_recv_ns <= 0:
            raise ContractViolationError("ts_recv_ns must be positive")
        object.__setattr__(self, "meta", MappingProxyType(dict(self.meta)))

    @property
    def body_sha256(self) -> str:
        return sha256_hex(self.body)

    def to_line(self) -> bytes:
        try:
            body_text, encoding = self.body.decode("utf-8"), "utf-8"
        except UnicodeDecodeError:
            body_text, encoding = base64.b64encode(self.body).decode("ascii"), "base64"
        payload = {
            "v": SCHEMA_VERSION,
            "record_id": self.record_id,
            "source": self.source,
            "stream": self.stream,
            "data_mode": self.data_mode,
            "ts_recv_ns": self.ts_recv_ns,
            "ts_recv_mono_ns": self.ts_recv_mono_ns,
            "meta": to_jsonable(dict(self.meta)),
            "body_encoding": encoding,
            "body": body_text,
            "body_sha256": self.body_sha256,
        }
        return (canonical_json(payload) + "\n").encode("utf-8")

    @classmethod
    def from_line(cls, line: bytes | str) -> RawRecord:
        try:
            text = line.decode("utf-8") if isinstance(line, bytes) else line
            data = json.loads(text)
            encoding = data["body_encoding"]
            body = data["body"].encode("utf-8") if encoding == "utf-8" else base64.b64decode(data["body"])
            record = cls(
                record_id=data["record_id"],
                source=Source(data["source"]),
                stream=data["stream"],
                data_mode=DataMode(data["data_mode"]),
                ts_recv_ns=int(data["ts_recv_ns"]),
                ts_recv_mono_ns=int(data["ts_recv_mono_ns"]),
                body=body,
                meta=data.get("meta", {}),
            )
        except (KeyError, ValueError, TypeError) as exc:
            raise IntegrityError(f"unreadable raw record: {exc}") from exc
        if record.body_sha256 != data["body_sha256"]:
            raise IntegrityError(f"{record.record_id}: body hash mismatch (record altered or corrupted)")
        return record


@dataclass(slots=True)
class _Segment:
    path: Path
    handle: IO[bytes]
    period: str
    part: int
    records: int = 0
    bytes_written: int = 0
    unsynced: int = 0
    last_sync_mono: int = 0
    first_ts: int | None = None
    last_ts: int | None = None
    digest: Any = field(default_factory=hashlib.sha256)
    """SHA-256 of every byte written, checked against the file when it is sealed."""


def _period(ts_ns: int, rotation: str) -> tuple[str, str]:
    dt = ns_to_datetime(ts_ns)
    day = dt.strftime("%Y-%m-%d")
    return day, (dt.strftime("%Y%m%dT%H") if rotation == "hourly" else dt.strftime("%Y%m%d"))


class RawArchiveWriter:
    """Writes RawRecords of ONE data mode. Use as a context manager so segments get sealed."""

    def __init__(
        self,
        data_dir: Path,
        *,
        data_mode: DataMode,
        run_id: str,
        rotation: str = "hourly",
        max_segment_bytes: int = 256 * 1024 * 1024,
        fsync_every_records: int = 50,
        fsync_every_seconds: float = 2.0,
        compression: str = "zstd",
        monotonic_ns: Callable[[], int] = time.monotonic_ns,
    ) -> None:
        if rotation not in ("hourly", "daily"):
            raise ContractViolationError(f"unknown rotation {rotation!r}")
        self._data_dir = data_dir
        self._mode = DataMode(data_mode)
        self._run_id = safe_component(run_id)
        self._rotation = rotation
        self._max_bytes = max_segment_bytes
        self._fsync_records = fsync_every_records
        self._fsync_ns = int(fsync_every_seconds * NS_PER_S)
        self._codec: Codec = require_codec(compression)
        self._mono = monotonic_ns
        self._open: dict[tuple[Source, str], _Segment] = {}
        self._sealed: list[Path] = []
        self._sealer: ThreadPoolExecutor | None = None
        self._pending: list[Future[Path]] = []
        self._failures: list[Exception] = []
        self._lock: RunLock | None = RunLock(data_dir, self._mode, self._run_id)  # last: may raise

    def __enter__(self) -> RawArchiveWriter:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def append(self, record: RawRecord) -> str:
        """Persist one record; returns its reference ``<relative segment path>#<line number>``."""
        if record.data_mode is not self._mode:
            raise ContractViolationError(
                f"writer for {self._mode} refuses a {record.data_mode} record (modes never mix)"
            )
        key = (record.source, record.stream)
        day, period = _period(record.ts_recv_ns, self._rotation)
        line = record.to_line()
        segment = self._open.get(key)
        if segment is not None and (
            segment.period != period or segment.bytes_written + len(line) > self._max_bytes
        ):
            next_part = segment.part + 1 if segment.period == period else 1
            self._rotate(key)
            segment = None
        else:
            next_part = 1
        if segment is None:
            segment = self._open_segment(record, day, period, next_part)
            self._open[key] = segment
        segment.handle.write(line)
        segment.digest.update(line)
        if segment.first_ts is None:
            segment.first_ts = record.ts_recv_ns
        segment.last_ts = record.ts_recv_ns
        segment.records += 1
        segment.bytes_written += len(line)
        segment.unsynced += 1
        self._maybe_sync(segment)
        return f"{segment.path.relative_to(self._data_dir).as_posix()}#{segment.records}"

    def _open_segment(self, record: RawRecord, day: str, period: str, part: int) -> _Segment:
        directory = raw_stream_dir(self._data_dir, self._mode, record.source, record.stream) / day
        directory.mkdir(parents=True, exist_ok=True)
        # A sealed segment is never reopened. If the wall clock stepped back into an already
        # sealed period (NTP correction), continue with the next free part number; the clock
        # anomaly itself is reported by the data-quality monitors, not hidden here.
        for candidate in range(part, part + 10_000):
            path = directory / f"{record.stream}_{period}_{self._run_id}_p{candidate:04d}.jsonl"
            if not path.exists() and not Path(str(path) + MANIFEST_SUFFIX).exists():
                handle = path.open("ab")
                return _Segment(path, handle, period, candidate, last_sync_mono=self._mono())
        raise StorageError(f"no free segment name left in {directory}")

    def _maybe_sync(self, segment: _Segment) -> None:
        now = self._mono()
        if segment.unsynced >= self._fsync_records or now - segment.last_sync_mono >= self._fsync_ns:
            segment.handle.flush()
            os.fsync(segment.handle.fileno())
            segment.unsynced = 0
            segment.last_sync_mono = now

    def _close_segment(self, key: tuple[Source, str]) -> _Segment:
        segment = self._open.pop(key)
        segment.handle.flush()
        os.fsync(segment.handle.fileno())
        segment.handle.close()
        return segment

    def _seal_args(self, segment: _Segment) -> tuple[Path, Codec, int, int | None, int | None, str]:
        return (
            segment.path,
            self._codec,
            segment.records,
            segment.first_ts,
            segment.last_ts,
            segment.digest.hexdigest(),
        )

    def _rotate(self, key: tuple[Source, str]) -> None:
        """Close the active segment and seal it in the background. A failed seal never interrupts
        the recording: it is kept, raised by ``close()``, and its active file stays on disk for
        ``recover_unsealed``."""
        args = self._seal_args(self._close_segment(key))
        if self._sealer is None:
            self._sealer = ThreadPoolExecutor(max_workers=1, thread_name_prefix="fluxes-seal")
        self._pending.append(self._sealer.submit(seal_written_segment, *args))
        self._harvest(wait=False)

    def _harvest(self, *, wait: bool) -> None:
        """Collect the finished background seals, oldest first."""
        while self._pending and (wait or self._pending[0].done()):
            future = self._pending.pop(0)
            try:
                self._sealed.append(future.result())
            except Exception as exc:  # noqa: BLE001 - kept, raised by close()
                self._failures.append(exc)

    @property
    def seal_failures(self) -> tuple[Exception, ...]:
        """Seals that failed so far; ``close()`` raises the first one."""
        return tuple(self._failures)

    def close(self) -> list[Path]:
        """Wait for the background seals, seal the open segments, return the manifests (oldest
        first). The first failed seal is raised once every segment has been dealt with."""
        try:
            self._harvest(wait=True)
            for key in list(self._open):
                try:
                    self._sealed.append(seal_written_segment(*self._seal_args(self._close_segment(key))))
                except Exception as exc:  # noqa: BLE001 - raised below, once the others are sealed
                    self._failures.append(exc)
        finally:
            if self._sealer is not None:
                self._sealer.shutdown(wait=True)
                self._sealer = None
            if self._lock is not None:
                self._lock.release()
                self._lock = None
        if self._failures:
            raise self._failures[0]
        return list(self._sealed)


def seal_segment(path: Path, codec: Codec) -> Path:
    """Validate, compress and describe a segment left open by an interrupted run (its manifest says
    so: ``recovered_after_interruption``). Returns the manifest path.

    The segment is read line by line, never whole: sealing runs beside live receivers, and one
    operation over a whole segment (hundreds of MB) would hold the interpreter for a long time."""
    started_ns = time.time_ns()
    digest = hashlib.sha256()  # of the segment as sealed (every record followed by a newline)
    records = 0
    first_ts = last_ts = None
    tail = b""  # bytes after the last newline: b"" when the file ends cleanly
    complete_bytes = 0
    with path.open("rb") as handle:
        for number, raw_line in enumerate(handle, start=1):
            if not raw_line.endswith(b"\n"):
                tail = raw_line
                break
            try:
                record = RawRecord.from_line(raw_line[:-1])
            except IntegrityError as exc:
                raise IntegrityError(f"{path} line {number}: {exc}") from exc
            first_ts = record.ts_recv_ns if first_ts is None else first_ts
            last_ts = record.ts_recv_ns
            digest.update(raw_line)
            records += 1
            complete_bytes += len(raw_line)
    if tail:
        try:  # a complete record whose newline was not written is still a valid record
            record = RawRecord.from_line(tail)
        except IntegrityError:
            Path(str(path) + ".corrupt-tail").write_bytes(tail)
            os.truncate(path, complete_bytes)
        else:
            first_ts = record.ts_recv_ns if first_ts is None else first_ts
            last_ts = record.ts_recv_ns
            with path.open("ab") as handle:
                handle.write(b"\n")
            digest.update(tail + b"\n")
            records += 1
            tail = b""
    final = Path(str(path) + SUFFIX[codec])
    if codec != "none" and compress_file(path, final, codec) != digest.hexdigest():
        final.unlink(missing_ok=True)
        raise IntegrityError(f"{path}: content changed while it was being sealed")
    return _finish_seal(
        path,
        final,
        codec,
        records,
        first_ts,
        last_ts,
        digest.hexdigest(),
        len(tail),
        started_ns,
        recovered=True,
    )


def seal_written_segment(
    path: Path,
    codec: Codec,
    records: int,
    first_ts: int | None,
    last_ts: int | None,
    sha256_uncompressed: str,
) -> Path:
    """Seal a segment this writer has just closed. Its count, times and hash are known from the
    writing; the file is checked against that hash in the same pass as its compression (nothing
    is parsed again), so the file sealed is exactly what was written, or IntegrityError."""
    started_ns = time.time_ns()
    final = Path(str(path) + SUFFIX[codec])
    read = compress_file(path, final, codec) if codec != "none" else sha256_file(path)
    if read != sha256_uncompressed:
        if final != path:
            final.unlink(missing_ok=True)
        raise IntegrityError(f"{path}: content differs from what was written (hash mismatch)")
    return _finish_seal(path, final, codec, records, first_ts, last_ts, sha256_uncompressed, 0, started_ns)


def _finish_seal(
    path: Path,
    final: Path,
    codec: Codec,
    records: int,
    first_ts: int | None,
    last_ts: int | None,
    sha256_uncompressed: str,
    corrupt_tail_bytes: int,
    started_ns: int,
    *,
    recovered: bool = False,
) -> Path:
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "segment": final.name,
        "codec": codec,
        "records": records,
        "first_ts_recv_ns": first_ts,
        "last_ts_recv_ns": last_ts,
        "sha256_uncompressed": sha256_uncompressed,
        "sha256_file": sha256_file(final),
        "corrupt_tail_bytes": corrupt_tail_bytes,
        "seal_started_ns": started_ns,
        "sealed_at_ns": time.time_ns(),
    }
    if recovered:
        manifest["recovered_after_interruption"] = True
    manifest_path = Path(str(path) + MANIFEST_SUFFIX)
    tmp = Path(str(manifest_path) + ".tmp")
    tmp.write_bytes((canonical_json(manifest) + "\n").encode("utf-8"))
    tmp.replace(manifest_path)
    if codec != "none":
        path.unlink()
    return manifest_path


def recover_unsealed(stream_root: Path, codec: str = "zstd") -> list[Path]:
    """Seal every active segment under ``stream_root`` (no manifest next to it), WITHOUT asking
    whether a collection still writes in it: ``storage.recovery.seal_interrupted`` does."""
    resolved = require_codec(codec)
    manifests = []
    for active in sorted(stream_root.rglob("*.jsonl")):
        if not Path(str(active) + MANIFEST_SUFFIX).exists():
            manifests.append(seal_segment(active, resolved))
    return manifests


def verify_sealed(manifest_path: Path) -> dict[str, Any]:
    """Recompute hashes and counts of a sealed segment; raises IntegrityError on any mismatch."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    segment = manifest_path.with_name(manifest["segment"])
    if sha256_file(segment) != manifest["sha256_file"]:
        raise IntegrityError(f"{segment}: file hash differs from its manifest")
    count = sum(1 for _ in iter_records(segment))
    if count != manifest["records"]:
        raise IntegrityError(f"{segment}: {count} records found, manifest says {manifest['records']}")
    return dict(manifest)


def iter_records(segment: Path) -> Iterator[RawRecord]:
    """Read records back (any codec), verifying every body hash."""
    with open_read(segment) as handle:
        for raw_line in handle:
            if raw_line.strip():
                yield RawRecord.from_line(raw_line.rstrip(b"\n"))
