"""Recording and replay of the Quantower bridge stream: the EXACT received bytes, nothing else.

Lines are grouped per link into one raw record every ``batch_max_seconds`` (or ``batch_max_bytes``)
to keep the archive compact: the record body is the verbatim concatenation of the received lines
(newlines included) and ``meta.recv_offsets_us`` keeps each line's receive time (microseconds
after the record's ``ts_recv_ns``). Replay yields the same (link, line, receive time) triples.

``BridgeRecording`` decides which links are recorded (in LIVE mode, Rithmic connections only); the
acceptance test and the live order-flow follow both use it.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

from fluxes.config.models import QuantowerRecording, RawStorageSettings
from fluxes.core.enums import DataMode, Source
from fluxes.core.errors import IntegrityError
from fluxes.core.ids import IdSequence
from fluxes.core.time import NS_PER_S, NS_PER_US
from fluxes.ingestion.quantower.protocol import BridgeMessage, MessageType, is_rithmic_vendor
from fluxes.storage.compression import zstd_available
from fluxes.storage.raw_archive import RawArchiveWriter, RawRecord, iter_records, verify_sealed

STREAM: Final = "bridge"


@dataclass(slots=True)
class _Batch:
    first_recv_ns: int
    body: bytearray = field(default_factory=bytearray)
    offsets_us: list[int] = field(default_factory=list)


class BridgeRecorder:
    def __init__(
        self,
        writer: RawArchiveWriter,
        *,
        data_mode: DataMode,
        run_id: str,
        batch_max_seconds: float,
        batch_max_bytes: int,
        monotonic_ns: Callable[[], int] = time.monotonic_ns,
    ) -> None:
        self._writer = writer
        self._mode = DataMode(data_mode)
        self._ids = IdSequence("qtb", run_id)
        self._max_ns = int(batch_max_seconds * NS_PER_S)
        self._max_bytes = batch_max_bytes
        self._mono = monotonic_ns
        self._batches: dict[int, _Batch] = {}
        self.lines = 0
        self.records = 0

    def add(self, link_id: int, line: bytes, t_recv_ns: int) -> None:
        batch = self._batches.get(link_id)
        if batch is not None and (
            t_recv_ns - batch.first_recv_ns >= self._max_ns or len(batch.body) + len(line) > self._max_bytes
        ):
            self.flush_link(link_id)
            batch = None
        if batch is None:
            batch = _Batch(t_recv_ns)
            self._batches[link_id] = batch
        batch.body += line
        batch.offsets_us.append(max(0, (t_recv_ns - batch.first_recv_ns) // NS_PER_US))
        self.lines += 1

    def flush_link(self, link_id: int) -> None:
        batch = self._batches.pop(link_id, None)
        if batch is None or not batch.offsets_us:
            return
        self._writer.append(
            RawRecord(
                record_id=self._ids.next(),
                source=Source.QUANTOWER,
                stream=STREAM,
                data_mode=self._mode,
                ts_recv_ns=batch.first_recv_ns,
                ts_recv_mono_ns=self._mono(),
                body=bytes(batch.body),
                meta={"link": link_id, "lines": len(batch.offsets_us), "recv_offsets_us": batch.offsets_us},
            )
        )
        self.records += 1

    def flush_due(self, now_ns: int) -> None:
        for link_id, batch in list(self._batches.items()):
            if now_ns - batch.first_recv_ns >= self._max_ns:
                self.flush_link(link_id)

    def close(self) -> list[Path]:
        """Flush, seal and return the MANIFEST paths of the sealed segments."""
        for link_id in list(self._batches):
            self.flush_link(link_id)
        return self._writer.close()


class BridgeRecording:
    """Which bridge links are recorded, and their recording.

    A link is decided on its hello: in LIVE mode only a link whose Quantower connection is a Rithmic
    one is recorded (the storage rights cover the Apex/Rithmic data, and data of another nature never
    enters the live archive). Lines received before the hello are not recorded. The archive is opened
    at the first recorded link: a run that records nothing leaves nothing on disk."""

    def __init__(
        self,
        open_writer: Callable[[], RawArchiveWriter],
        *,
        data_mode: DataMode,
        run_id: str,
        batch_max_seconds: float,
        batch_max_bytes: int,
    ) -> None:
        self.data_mode = DataMode(data_mode)
        self.run_id = run_id
        self._open_writer = open_writer
        self._batch_max_seconds = batch_max_seconds
        self._batch_max_bytes = batch_max_bytes
        self._decisions: dict[int, bool] = {}
        self.recorder: BridgeRecorder | None = None
        self.not_recorded_vendors: set[str] = set()

    def _decide(self, hello: BridgeMessage) -> bool:
        vendor = hello.fields.get("conn_vendor")
        if self.data_mode is DataMode.LIVE and not is_rithmic_vendor(vendor):
            self.not_recorded_vendors.add(str(vendor or "") or "inconnu")
            return False
        if self.recorder is None:
            self.recorder = BridgeRecorder(
                self._open_writer(),
                data_mode=self.data_mode,
                run_id=self.run_id,
                batch_max_seconds=self._batch_max_seconds,
                batch_max_bytes=self._batch_max_bytes,
            )
        return True

    def line(self, link_id: int, raw: bytes, t_recv_ns: int, message: BridgeMessage | None) -> bool:
        """Record ``raw`` (exact bytes, rejected lines included) if its link is recorded: True then."""
        decision = self._decisions.get(link_id)
        if decision is None and message is not None and message.type is MessageType.HELLO:
            decision = self._decisions[link_id] = self._decide(message)
        if not decision or self.recorder is None:
            return False
        self.recorder.add(link_id, raw, t_recv_ns)
        return True

    def is_recorded(self, link_id: int) -> bool:
        return bool(self._decisions.get(link_id))

    def flush_link(self, link_id: int) -> None:
        if self.recorder is not None:
            self.recorder.flush_link(link_id)

    def flush_due(self, now_ns: int) -> None:
        if self.recorder is not None:
            self.recorder.flush_due(now_ns)

    def close(self) -> list[Path]:
        """Flush and seal; the MANIFEST paths of the sealed segments (none if nothing was recorded)."""
        return self.recorder.close() if self.recorder is not None else []


def open_bridge_recording(
    data_dir: Path,
    raw_storage: RawStorageSettings,
    recording: QuantowerRecording,
    *,
    data_mode: DataMode,
    run_id: str,
) -> BridgeRecording:
    """Recording of the bridge with the project's archive settings. zstd needs Python 3.14
    (``compression.zstd``): gzip is used otherwise, never an uncompressed archive by surprise."""
    compression = raw_storage.compression_on_seal
    if compression == "zstd" and not zstd_available():
        compression = "gzip"

    def open_writer() -> RawArchiveWriter:
        return RawArchiveWriter(
            data_dir,
            data_mode=data_mode,
            run_id=run_id,
            rotation=raw_storage.rotation,
            max_segment_bytes=raw_storage.max_segment_mb * 1024 * 1024,
            fsync_every_records=raw_storage.fsync_every_records,
            fsync_every_seconds=raw_storage.fsync_every_seconds,
            compression=compression,
        )

    return BridgeRecording(
        open_writer,
        data_mode=data_mode,
        run_id=run_id,
        batch_max_seconds=recording.batch_max_seconds,
        batch_max_bytes=recording.batch_max_bytes,
    )


def replay_lines(manifests: Iterable[Path]) -> Iterator[tuple[int, bytes, int]]:
    """(link id, exact line bytes, receive time ns) in archive order. Each sealed segment is
    verified against its manifest (file hash, record count) and every record body hash is checked."""
    for manifest_path in manifests:
        manifest = verify_sealed(manifest_path)
        for record in iter_records(manifest_path.with_name(manifest["segment"])):
            if record.source is not Source.QUANTOWER or record.stream != STREAM:
                continue
            offsets = record.meta.get("recv_offsets_us")
            link = record.meta.get("link")
            if not isinstance(offsets, list) or not isinstance(link, int):
                raise IntegrityError(f"{record.record_id}: bridge record without link/offsets")
            parts = record.body.split(b"\n")
            if record.body.endswith(b"\n"):
                parts = parts[:-1]
            if len(parts) != len(offsets):
                raise IntegrityError(
                    f"{record.record_id}: {len(parts)} line(s) in the body, {len(offsets)} receive time(s)"
                )
            for part, offset in zip(parts, offsets, strict=True):
                yield link, part + b"\n", record.ts_recv_ns + int(offset) * NS_PER_US
