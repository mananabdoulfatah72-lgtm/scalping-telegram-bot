"""Recording and replay of the Quantower bridge stream: the EXACT received bytes, nothing else.

Lines are grouped per link into one raw record every ``batch_max_seconds`` (or ``batch_max_bytes``)
to keep the archive compact: the record body is the verbatim concatenation of the received lines
(newlines included) and ``meta.recv_offsets_us`` keeps each line's receive time (microseconds
after the record's ``ts_recv_ns``). Replay yields the same (link, line, receive time) triples.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

from fluxes.core.enums import DataMode, Source
from fluxes.core.errors import IntegrityError
from fluxes.core.ids import IdSequence
from fluxes.core.time import NS_PER_S, NS_PER_US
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
