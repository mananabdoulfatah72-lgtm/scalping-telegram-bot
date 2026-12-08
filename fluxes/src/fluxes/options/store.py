"""Day profiles of the options engines on disk: one JSON file per FederGEX channel and trading day.

    <data_dir>/analytics/live/options/jours/<CHANNEL>_<YYYY-MM-DD>.json

Real market data are kept together, whether a day was computed live or by replaying the raw archive of a
live collection: the same responses give the same profile. Synthetic test data keep their own folder.
These files hold values derived from your FederGEX data: personal use only, never to be redistributed.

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
from fluxes.options.series import OptionsDayProfile
from fluxes.storage.layout import analytics_dir, safe_component

DATASET: Final = "options"
_REAL: Final = frozenset({DataMode.LIVE, DataMode.REPLAY})


def profiles_dir(data_dir: Path, mode: DataMode) -> Path:
    """Folder of the day profiles for data of ``mode`` (LIVE and REPLAY share the real-data one)."""
    return analytics_dir(data_dir, DataMode.LIVE if mode in _REAL else mode, DATASET) / "jours"


def profile_path(folder: Path, channel: str, day: date) -> Path:
    return folder / f"{safe_component(channel)}_{day.isoformat()}.json"


def _read(path: Path) -> OptionsDayProfile:
    return OptionsDayProfile.from_dict(json.loads(path.read_text(encoding="utf-8")))


def load_profiles(folder: Path, channel: str) -> tuple[list[OptionsDayProfile], list[str]]:
    """Every stored profile of ``channel``, and why some files could not be read (they are skipped)."""
    profiles: list[OptionsDayProfile] = []
    problems: list[str] = []
    if not folder.is_dir():
        return profiles, problems
    for path in sorted(folder.glob(f"{safe_component(channel)}_*.json")):
        try:
            profile = _read(path)
        except (OSError, ValueError, KeyError, TypeError, ContractViolationError) as exc:
            problems.append(f"{path.name} : {type(exc).__name__} ({exc})")
            continue
        if profile.channel != channel or path != profile_path(folder, channel, profile.trading_day):
            problems.append(f"{path.name} : contenu d'un autre canal ou d'une autre journée")
            continue
        profiles.append(profile)
    return profiles, problems


def save_profile(folder: Path, profile: OptionsDayProfile) -> str:
    """Store ``profile`` unless the stored one of that day is fuller; says what was done."""
    path = profile_path(folder, profile.channel, profile.trading_day)
    day = f"{profile.channel} {profile.trading_day.isoformat()}"
    new = profile.values
    if path.is_file():
        try:
            stored = _read(path).values
        except (OSError, ValueError, KeyError, TypeError, ContractViolationError):
            stored = -1
        if stored > new:
            return (
                f"profil options {day} conservé : celui déjà enregistré a plus de valeurs connues "
                f"({stored} contre {new})"
            )
    folder.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(profile.to_dict(), ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)
    minutes = len({m for pairs in profile.series.values() for m, _ in pairs})
    return f"profil options {day} enregistré ({new} valeurs, {minutes} minute(s) avec une valeur) : {path}"
