"""Seal the segments an interrupted collection left open (power cut, crash, forced stop).

A segment without a manifest is never read: its integrity cannot be checked. This module seals it,
so that it is used like the others, only when no collection can still be writing in it:

* its run holds no lock any more (``storage.run_lock``: the operating system frees the lock of a
  process that ended, however it ended), or
* its run has no lock file at all (written by a FLUXES version without locks, or a writer that
  could not seal at its ``close()``) and the file has not changed for ``quiet_s`` seconds.

Every line is checked again (body hash) before sealing; an incomplete last line, cut by the
interruption, is moved to ``.corrupt-tail`` and counted, never used; a segment with an unreadable
line elsewhere is left untouched and reported. The manifest of a recovered segment says so
(``recovered_after_interruption``). Nothing is invented: what was not written to disk before the
interruption is simply absent, and the inventory shows it as a gap.
"""

from __future__ import annotations

import json
import re
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from fluxes.core.enums import DataMode
from fluxes.core.errors import IntegrityError
from fluxes.core.time import NS_PER_S
from fluxes.storage.compression import require_codec
from fluxes.storage.layout import raw_mode_dir
from fluxes.storage.raw_archive import MANIFEST_SUFFIX, seal_segment
from fluxes.storage.run_lock import RunState, remove_stale_locks, run_state

SEGMENT_RE: Final = re.compile(r"^(?P<stream>.+?)_(?P<period>\d{8}(?:T\d{2})?)_(?P<run>.+)_p\d{4}\.jsonl$")


@dataclass(frozen=True, slots=True)
class Recovered:
    segment: Path
    """The active file as it was found (now replaced by its sealed copy)."""
    manifest: Path
    records: int
    first_ts_ns: int | None
    last_ts_ns: int | None
    cut_bytes: int
    """Incomplete last line, cut by the interruption: moved to ``.corrupt-tail``, never used."""


@dataclass(frozen=True, slots=True)
class RecoveryReport:
    sealed: tuple[Recovered, ...]
    running: tuple[Path, ...]
    """A collection still holds the lock of their run: left alone."""
    recent: tuple[Path, ...]
    """No lock to ask, and changed less than ``quiet_s`` ago: maybe still written, left for later."""
    failed: tuple[tuple[Path, str], ...]
    """Unreadable (or not a FLUXES segment name): left untouched, never used."""

    @property
    def nothing_found(self) -> bool:
        return not (self.sealed or self.running or self.recent or self.failed)


def open_segments(data_dir: Path, mode: DataMode) -> list[Path]:
    """Active segments (``.jsonl`` without a manifest) of every raw stream of ``mode``."""
    root = raw_mode_dir(data_dir, mode)
    if not root.is_dir():
        return []
    return [
        path
        for path in sorted(root.rglob("*.jsonl"))
        if path.is_file() and not Path(str(path) + MANIFEST_SUFFIX).exists()
    ]


def seal_interrupted(
    data_dir: Path,
    mode: DataMode,
    codec: str,
    *,
    quiet_s: float,
    now_ns: int | None = None,
) -> RecoveryReport:
    resolved = require_codec(codec)
    now = time.time_ns() if now_ns is None else now_ns
    by_run: dict[str, list[Path]] = defaultdict(list)
    failed: list[tuple[Path, str]] = []
    for path in open_segments(data_dir, mode):
        match = SEGMENT_RE.match(path.name)
        if match is None:
            failed.append((path, "nom de segment inattendu"))
        else:
            by_run[match["run"]].append(path)
    sealed: list[Recovered] = []
    running: list[Path] = []
    recent: list[Path] = []
    for run, paths in sorted(by_run.items()):
        state = run_state(data_dir, mode, run)
        if state is RunState.RUNNING:
            running += paths
            continue
        for path in paths:
            if state is RunState.NO_LOCK and now - path.stat().st_mtime_ns < quiet_s * NS_PER_S:
                recent.append(path)
                continue
            try:
                manifest_path = seal_segment(path, resolved)
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            except (IntegrityError, OSError, ValueError) as exc:
                failed.append((path, str(exc)))
                continue
            sealed.append(
                Recovered(
                    segment=path,
                    manifest=manifest_path,
                    records=int(manifest["records"]),
                    first_ts_ns=manifest["first_ts_recv_ns"],
                    last_ts_ns=manifest["last_ts_recv_ns"],
                    cut_bytes=int(manifest["corrupt_tail_bytes"]),
                )
            )
        if state is RunState.ENDED:
            remove_stale_locks(data_dir, mode, run)
    return RecoveryReport(tuple(sealed), tuple(running), tuple(recent), tuple(failed))
