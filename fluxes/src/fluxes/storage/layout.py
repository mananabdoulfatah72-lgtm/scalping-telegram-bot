"""On-disk layout contract (see docs/03_stockage_journalisation.md).

    <data_dir>/raw/<mode>/<SOURCE>/<stream>/<YYYY-MM-DD>/...     exact bytes received
    <data_dir>/quarantine/<mode>/<SOURCE>/<stream>/<date>/...    invalid / incomplete payloads + reasons
    <data_dir>/normalized/<mode>/<dataset>/date=<YYYY-MM-DD>/... validated, normalised records (Parquet)
    <data_dir>/analytics/<mode>/<dataset>/run=<run_id>/...       features, events, scenarios
    <data_dir>/audit/<mode>/<YYYY-MM-DD>.audit.jsonl             hash-chained decision journal
    <data_dir>/inventory/<mode>/<YYYY-MM-DD>.json                what a trading day holds, its gaps
    <data_dir>/locks/<mode>/<run_id>/<pid>-<token>.lock          one per archive writer still running
    <data_dir>/historical/<provider>/<dataset>/...               imported history + provenance manifest

Raw data is, by definition, data actually received: only LIVE (and unit-test fixtures) may be
written there. Replays read raw data; they never write it.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Final

from fluxes.core.enums import DataMode, Source
from fluxes.core.errors import ContractViolationError, DataModeError

_NAME_RE: Final = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
RAW_MODES: Final = frozenset({DataMode.LIVE, DataMode.SYNTHETIC_TEST})


def safe_component(name: str) -> str:
    """Path component portable to Windows (no ':' '\\' '/' '*' '?' etc.)."""
    if not _NAME_RE.match(name) or name.endswith("."):
        raise ContractViolationError(f"unsafe path component {name!r}")
    return name


def mode_dir(mode: DataMode) -> str:
    return DataMode(mode).value.lower()


def raw_stream_dir(data_dir: Path, mode: DataMode, source: Source, stream: str) -> Path:
    if mode not in RAW_MODES:
        raise DataModeError(f"the raw archive only stores received data (LIVE) or test fixtures, not {mode}")
    return data_dir / "raw" / mode_dir(mode) / Source(source).value / safe_component(stream)


def quarantine_stream_dir(data_dir: Path, mode: DataMode, source: Source, stream: str) -> Path:
    return data_dir / "quarantine" / mode_dir(mode) / Source(source).value / safe_component(stream)


def normalized_dir(data_dir: Path, mode: DataMode, dataset: str) -> Path:
    return data_dir / "normalized" / mode_dir(mode) / safe_component(dataset)


def analytics_dir(data_dir: Path, mode: DataMode, dataset: str) -> Path:
    return data_dir / "analytics" / mode_dir(mode) / safe_component(dataset)


def audit_dir(data_dir: Path, mode: DataMode) -> Path:
    return data_dir / "audit" / mode_dir(mode)


def inventory_dir(data_dir: Path, mode: DataMode) -> Path:
    """Day inventories (``fluxes inventaire``): one JSON file per New York trading day."""
    return data_dir / "inventory" / mode_dir(mode)


def raw_mode_dir(data_dir: Path, mode: DataMode) -> Path:
    """Every raw stream of one data mode."""
    if mode not in RAW_MODES:
        raise DataModeError(f"the raw archive only stores received data (LIVE) or test fixtures, not {mode}")
    return data_dir / "raw" / mode_dir(mode)


def run_locks_dir(data_dir: Path, mode: DataMode) -> Path:
    """Locks of the archive writers (``storage.run_lock``): one folder per collection run."""
    return data_dir / "locks" / mode_dir(mode)
