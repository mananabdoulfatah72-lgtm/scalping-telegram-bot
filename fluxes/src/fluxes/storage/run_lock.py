"""Is a collection still writing? Asked before sealing what an interrupted one left open.

Every archive writer holds an exclusive lock on its own file,
``<data_dir>/locks/<mode>/<run_id>/<pid>-<token>.lock``, from its creation to the end of its
``close()``. The operating system frees such a lock when the process ends, however it ends: power
cut, crash, forced stop. So a lock file that can be locked again belongs to a collection that is
over, and one that cannot belongs to a collection still writing, whose segments are never touched.
"""

from __future__ import annotations

import contextlib
import enum
import os
import secrets
import sys
from pathlib import Path
from typing import IO, Final

from fluxes.core.enums import DataMode
from fluxes.core.errors import StorageError
from fluxes.storage.layout import run_locks_dir, safe_component

LOCK_SUFFIX: Final = ".lock"


class RunState(enum.StrEnum):
    RUNNING = "EN_COURS"
    """At least one writer of the run holds its lock."""
    ENDED = "TERMINEE"
    """Lock files are left (the run was interrupted) but none is held any more."""
    NO_LOCK = "SANS_VERROU"
    """No lock file: the run closed cleanly, or was written by a FLUXES version without locks."""


def _try_lock(handle: IO[bytes]) -> bool:
    """Exclusive lock, without waiting."""
    if sys.platform == "win32":
        import msvcrt

        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True
    import fcntl

    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def _unlock(handle: IO[bytes]) -> None:
    if sys.platform == "win32":
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _remove_empty(folder: Path) -> None:
    with contextlib.suppress(OSError):  # not empty (another writer of the run) or already gone
        folder.rmdir()


class RunLock:
    """The lock of ONE archive writer, held until ``release()``."""

    def __init__(self, data_dir: Path, mode: DataMode, run_id: str) -> None:
        folder = run_locks_dir(data_dir, mode) / safe_component(run_id)
        self.path = folder / f"{os.getpid()}-{secrets.token_hex(4)}{LOCK_SUFFIX}"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            handle = self.path.open("xb")
        except OSError as exc:
            raise StorageError(f"cannot create the lock of this collection ({self.path}): {exc}") from exc
        if not _try_lock(handle):
            handle.close()
            raise StorageError(f"{self.path}: already locked")
        self._handle: IO[bytes] | None = handle

    def release(self) -> None:
        handle, self._handle = self._handle, None
        if handle is None:
            return
        try:
            _unlock(handle)
        finally:
            handle.close()
        self.path.unlink(missing_ok=True)
        _remove_empty(self.path.parent)


def run_state(data_dir: Path, mode: DataMode, run_id: str) -> RunState:
    """State of a run from its lock files. Lock files no longer held are left in place: see
    ``remove_stale_locks``."""
    folder = run_locks_dir(data_dir, mode) / safe_component(run_id)
    paths = sorted(folder.glob("*" + LOCK_SUFFIX)) if folder.is_dir() else []
    if not paths:
        return RunState.NO_LOCK
    for path in paths:
        try:
            handle = path.open("rb+")
        except FileNotFoundError:
            continue  # released between the listing and now
        except OSError:
            return RunState.RUNNING  # cannot even be opened: assume a live writer
        try:
            if not _try_lock(handle):
                return RunState.RUNNING
            _unlock(handle)
        finally:
            handle.close()
    return RunState.ENDED


def remove_stale_locks(data_dir: Path, mode: DataMode, run_id: str) -> None:
    """Remove the lock files of a run whose state is ENDED (their writers no longer exist)."""
    folder = run_locks_dir(data_dir, mode) / safe_component(run_id)
    if not folder.is_dir():
        return
    for path in folder.glob("*" + LOCK_SUFFIX):
        path.unlink(missing_ok=True)
    _remove_empty(folder)
