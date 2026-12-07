"""Day summaries of the market-structure engine on disk: one JSON file per contract and trading day.

    <data_dir>/analytics/live/market_structure/jours/<SYMBOL>_<YYYY-MM-DD>.json

The summaries of real market data are kept together, whether a day was computed live or by replaying
the raw archive of a live recording: the same bars give the same summary. Synthetic test data keep
their own folder (``analytics/synthetic_test/...``), simulated data theirs: modes are never mixed.

A summary replaces the stored one of the same day unless the stored one has more complete levels (a
partial run, e.g. restarted in the afternoon, never erases a fuller day). Replaying every recording of
the day at once (``fluxes orderflow rejouer --jour``) gives the fullest summary.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Final

from fluxes.core.enums import DataMode
from fluxes.core.errors import ContractViolationError
from fluxes.market_structure.engine import DaySummary
from fluxes.storage.layout import analytics_dir, safe_component

DATASET: Final = "market_structure"
_REAL: Final = frozenset({DataMode.LIVE, DataMode.REPLAY})


def days_dir(data_dir: Path, mode: DataMode) -> Path:
    """Folder of the day summaries for data of ``mode`` (LIVE and REPLAY share the real-data one)."""
    return analytics_dir(data_dir, DataMode.LIVE if mode in _REAL else mode, DATASET) / "jours"


def summary_path(folder: Path, symbol: str, day: date) -> Path:
    return folder / f"{safe_component(symbol)}_{day.isoformat()}.json"


def _read(path: Path) -> DaySummary:
    return DaySummary.from_dict(json.loads(path.read_text(encoding="utf-8")))


def load_history(folder: Path, symbol: str) -> tuple[list[DaySummary], list[str]]:
    """Every stored summary of ``symbol``, and why some files could not be read (they are skipped)."""
    summaries: list[DaySummary] = []
    problems: list[str] = []
    if not folder.is_dir():
        return summaries, problems
    for path in sorted(folder.glob(f"{safe_component(symbol)}_*.json")):
        try:
            summary = _read(path)
        except (OSError, ValueError, KeyError, TypeError, ContractViolationError) as exc:
            problems.append(f"{path.name} : {type(exc).__name__} ({exc})")
            continue
        if summary.symbol != symbol or path != summary_path(folder, symbol, summary.trading_day):
            problems.append(f"{path.name} : contenu d'un autre contrat ou d'une autre journée")
            continue
        summaries.append(summary)
    return summaries, problems


def save_summary(folder: Path, summary: DaySummary) -> str:
    """Store ``summary`` unless the stored one of that day is more complete; says what was done."""
    path = summary_path(folder, summary.symbol, summary.trading_day)
    day = f"{summary.symbol} {summary.trading_day.isoformat()}"
    new = summary.complete_levels
    total = len(summary.levels)
    if path.is_file():
        try:
            stored = _read(path).complete_levels
        except (OSError, ValueError, KeyError, TypeError, ContractViolationError):
            stored = -1
        if stored > new:
            return (
                f"résumé de journée {day} conservé : celui déjà enregistré a plus de niveaux complets "
                f"({stored}/{total} contre {new}/{total})"
            )
    folder.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(summary.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
    return f"résumé de journée {day} enregistré ({new}/{total} niveaux complets) : {path}"
