"""Identifiers for runs and records.

* A run id identifies one process execution (live) or one replay. Replays use a
  deterministic id derived from their inputs so that results are reproducible.
* Record ids are ``<prefix>-<run_id>-<counter>``: unique, sortable within a run, and
  deterministic in replay.
"""

from __future__ import annotations

import re
import secrets
from typing import Final

from fluxes.core.canonical import sha256_hex
from fluxes.core.enums import DataMode
from fluxes.core.errors import ContractViolationError
from fluxes.core.time import ns_to_datetime

_PREFIX_RE: Final = re.compile(r"^[a-z][a-z0-9_]{0,31}$")


def _stamp(started_ns: int) -> str:
    return ns_to_datetime(started_ns).strftime("%Y%m%dT%H%M%SZ")


def new_run_id(mode: DataMode, started_ns: int) -> str:
    """Run id for a live process: mode, UTC start time and 32 random bits."""
    return f"{DataMode(mode).value}-{_stamp(started_ns)}-{secrets.token_hex(4)}"


def deterministic_run_id(mode: DataMode, started_ns: int, *inputs: str) -> str:
    """Run id for a replay: identical inputs (dataset, config hash, code version) give the same id."""
    if not inputs:
        raise ContractViolationError("a deterministic run id needs at least one input")
    digest = sha256_hex("\x1f".join(inputs))[:8]
    return f"{DataMode(mode).value}-{_stamp(started_ns)}-{digest}"


class IdSequence:
    """Monotonic record ids within one run."""

    __slots__ = ("_counter", "_prefix", "_run_id")

    def __init__(self, prefix: str, run_id: str) -> None:
        if not _PREFIX_RE.match(prefix):
            raise ContractViolationError(f"invalid id prefix {prefix!r} (lowercase, digits, underscore)")
        if not run_id:
            raise ContractViolationError("run_id is empty")
        self._prefix = prefix
        self._run_id = run_id
        self._counter = 0

    def next(self) -> str:
        self._counter += 1
        return f"{self._prefix}-{self._run_id}-{self._counter:010d}"

    @property
    def issued(self) -> int:
        return self._counter
