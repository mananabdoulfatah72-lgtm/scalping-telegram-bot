"""Day profiles of the volatility engine on disk: one JSON file per instrument (ES, MES) and trading day.

    <data_dir>/analytics/live/volatility/jours/<ROOT>_<YYYY-MM-DD>.json

The profiles of an instrument are its reference across contracts (ESZ6, then ESH7...): volatility in
ticks and volume compare from one front month to the next, unlike price levels. Real market data are
kept together, whether a day was computed live or by replaying the raw archive of a live recording: the
same bars give the same profile. Synthetic test data keep their own folder, simulated data theirs.

A profile replaces the stored one of the same day unless the stored one has more known values (a partial
run never erases a fuller day). A profile is only ever read for the sessions BEFORE the day being
computed: a stored profile of a later day never leaks into an earlier one.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Final

from fluxes.core.enums import DataMode
from fluxes.core.errors import ContractViolationError
from fluxes.storage.layout import analytics_dir, safe_component
from fluxes.volatility.engine import DayProfile

DATASET: Final = "volatility"
_REAL: Final = frozenset({DataMode.LIVE, DataMode.REPLAY})


def profiles_dir(data_dir: Path, mode: DataMode) -> Path:
    """Folder of the day profiles for data of ``mode`` (LIVE and REPLAY share the real-data one)."""
    return analytics_dir(data_dir, DataMode.LIVE if mode in _REAL else mode, DATASET) / "jours"


def profile_path(folder: Path, instrument: str, day: date) -> Path:
    return folder / f"{safe_component(instrument)}_{day.isoformat()}.json"


def _read(path: Path) -> DayProfile:
    return DayProfile.from_dict(json.loads(path.read_text(encoding="utf-8")))


def load_profiles(folder: Path, instrument: str) -> tuple[list[DayProfile], list[str]]:
    """Every stored profile of ``instrument``, and why some files could not be read (they are skipped)."""
    profiles: list[DayProfile] = []
    problems: list[str] = []
    if not folder.is_dir():
        return profiles, problems
    for path in sorted(folder.glob(f"{safe_component(instrument)}_*.json")):
        try:
            profile = _read(path)
        except (OSError, ValueError, KeyError, TypeError, ContractViolationError) as exc:
            problems.append(f"{path.name} : {type(exc).__name__} ({exc})")
            continue
        if profile.instrument != instrument or path != profile_path(folder, instrument, profile.trading_day):
            problems.append(f"{path.name} : contenu d'un autre instrument ou d'une autre journée")
            continue
        profiles.append(profile)
    return profiles, problems


def save_profile(folder: Path, profile: DayProfile) -> str:
    """Store ``profile`` unless the stored one of that day is fuller; says what was done."""
    path = profile_path(folder, profile.instrument, profile.trading_day)
    day = f"{profile.instrument} {profile.trading_day.isoformat()} ({profile.symbol})"
    new = profile.values
    if path.is_file():
        try:
            stored = _read(path).values
        except (OSError, ValueError, KeyError, TypeError, ContractViolationError):
            stored = -1
        if stored > new:
            return (
                f"profil de volatilité {day} conservé : celui déjà enregistré a plus de valeurs connues "
                f"({stored} contre {new})"
            )
    folder.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(profile.to_dict(), ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)
    return f"profil de volatilité {day} enregistré ({new} valeurs, {len(profile.periods)} périodes) : {path}"
