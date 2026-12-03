"""Hash-chained, append-only decision journal (trade audit, section 11; shadow mode, section 9).

Every entry stores ``prev_hash`` (hash of the previous entry) and ``entry_hash`` =
SHA-256 of the canonical JSON of the entry without its own hash. Editing, deleting,
inserting or reordering any entry breaks the chain, which :func:`verify_chain` reports
with the first bad sequence number. A journal whose chain is broken is never appended to.

Files are daily; the first entry of a file (CHAIN_START) records the head hash of the
previous file, and :func:`verify_directory` checks those links too.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path
from typing import Any, Final

from fluxes.core.canonical import canonical_json, sha256_hex, to_jsonable
from fluxes.core.enums import DataMode
from fluxes.core.errors import ContractViolationError, IntegrityError

GENESIS_HASH: Final = "0" * 64


class AuditKind(StrEnum):
    CHAIN_START = "CHAIN_START"
    RUN_START = "RUN_START"
    RUN_END = "RUN_END"
    CONFIG_SNAPSHOT = "CONFIG_SNAPSHOT"
    MODEL_VERSION = "MODEL_VERSION"
    SCENARIO = "SCENARIO"
    REJECTION = "REJECTION"
    RISK_ASSESSMENT = "RISK_ASSESSMENT"
    SHADOW_OUTCOME = "SHADOW_OUTCOME"
    QUALITY_EVENT = "QUALITY_EVENT"
    NOTE = "NOTE"


@dataclass(frozen=True, slots=True)
class AuditEntry:
    seq: int
    ts_ns: int
    kind: AuditKind
    data_mode: DataMode
    payload: Mapping[str, Any]
    prev_hash: str
    entry_hash: str

    @staticmethod
    def compute_hash(seq: int, ts_ns: int, kind: str, data_mode: str, payload: Any, prev_hash: str) -> str:
        body = {
            "seq": seq,
            "ts_ns": ts_ns,
            "kind": kind,
            "data_mode": data_mode,
            "payload": payload,
            "prev_hash": prev_hash,
        }
        return sha256_hex(canonical_json(body))

    def to_line(self) -> bytes:
        record = {
            "seq": self.seq,
            "ts_ns": self.ts_ns,
            "kind": self.kind,
            "data_mode": self.data_mode,
            "payload": self.payload,
            "prev_hash": self.prev_hash,
            "entry_hash": self.entry_hash,
        }
        return (canonical_json(record) + "\n").encode("utf-8")


@dataclass(frozen=True, slots=True)
class ChainReport:
    path: Path
    ok: bool
    entries: int
    head_hash: str
    first_bad_seq: int | None = None
    reason: str | None = None
    previous_head: str | None = None


def verify_chain(path: Path) -> ChainReport:
    """Walk the whole file and check numbering, links and hashes."""
    prev_hash, expected_seq, previous_head = GENESIS_HASH, 1, None
    if not path.exists():
        return ChainReport(path, True, 0, GENESIS_HASH)
    raw = path.read_bytes()
    if raw and not raw.endswith(b"\n"):
        return ChainReport(path, False, expected_seq - 1, prev_hash, expected_seq, "truncated last line")
    for line in raw.splitlines():
        try:
            entry = json.loads(line)
            seq, entry_hash = int(entry["seq"]), entry["entry_hash"]
            recomputed = AuditEntry.compute_hash(
                seq,
                int(entry["ts_ns"]),
                entry["kind"],
                entry["data_mode"],
                entry["payload"],
                entry["prev_hash"],
            )
        except (ValueError, KeyError, TypeError) as exc:
            return ChainReport(
                path, False, expected_seq - 1, prev_hash, expected_seq, f"unreadable entry: {exc}"
            )
        if seq != expected_seq:
            return ChainReport(
                path, False, expected_seq - 1, prev_hash, expected_seq, f"sequence jumps to {seq}"
            )
        if entry["prev_hash"] != prev_hash:
            return ChainReport(path, False, seq - 1, prev_hash, seq, "previous-hash link broken")
        if recomputed != entry_hash:
            return ChainReport(path, False, seq - 1, prev_hash, seq, "entry content altered (hash mismatch)")
        if seq == 1 and entry["kind"] == AuditKind.CHAIN_START:
            previous_head = entry["payload"].get("previous_head")
        prev_hash, expected_seq = entry_hash, seq + 1
    return ChainReport(path, True, expected_seq - 1, prev_hash, previous_head=previous_head)


def verify_directory(directory: Path) -> list[ChainReport]:
    """Verify every daily file AND the links between consecutive files (sorted by name)."""
    reports = [verify_chain(p) for p in sorted(directory.glob("*.audit.jsonl"))]
    checked = list(reports)
    for index in range(1, len(reports)):
        earlier, later = reports[index - 1], reports[index]
        if earlier.ok and later.ok and later.previous_head not in (None, earlier.head_hash):
            checked[index] = replace(
                later,
                ok=False,
                first_bad_seq=1,
                reason=f"CHAIN_START does not reference the head of {earlier.path.name}",
            )
    return checked


class AuditLog:
    """Append-only writer. Refuses to open a file whose chain is broken."""

    def __init__(self, path: Path, *, data_mode: DataMode, fsync: bool = True) -> None:
        report = verify_chain(path)
        if not report.ok:
            raise IntegrityError(f"{path}: audit chain broken at seq {report.first_bad_seq}: {report.reason}")
        self._path = path
        self._mode = DataMode(data_mode)
        self._fsync = fsync
        self._seq = report.entries
        self._head = report.head_hash
        path.parent.mkdir(parents=True, exist_ok=True)

    @property
    def head(self) -> tuple[int, str]:
        return self._seq, self._head

    def start_chain(self, ts_ns: int, previous_head: str | None) -> AuditEntry:
        """First entry of a new daily file, linking it to the previous file's head hash."""
        if self._seq != 0:
            raise ContractViolationError("CHAIN_START must be the first entry of a file")
        return self.append(AuditKind.CHAIN_START, {"previous_head": previous_head}, ts_ns)

    def append(self, kind: AuditKind, payload: Mapping[str, Any], ts_ns: int) -> AuditEntry:
        kind = AuditKind(kind)
        if kind is AuditKind.CHAIN_START and self._seq != 0:
            raise ContractViolationError("CHAIN_START is only valid as the first entry")
        clean = to_jsonable(dict(payload))
        seq = self._seq + 1
        entry_hash = AuditEntry.compute_hash(seq, ts_ns, kind.value, self._mode.value, clean, self._head)
        entry = AuditEntry(seq, ts_ns, kind, self._mode, clean, self._head, entry_hash)
        with self._path.open("ab") as handle:
            handle.write(entry.to_line())
            handle.flush()
            if self._fsync:
                os.fsync(handle.fileno())
        self._seq, self._head = seq, entry_hash
        return entry
