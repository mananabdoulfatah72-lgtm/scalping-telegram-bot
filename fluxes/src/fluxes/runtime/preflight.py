"""Checks made before a session collection starts (``fluxes seance``).

A BLOQUANT check stops the launch (nothing is collected half-configured: you fix it, then launch
again); an ATTENTION check is printed and written to the session report, and the collection
starts. No check changes anything on the PC.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final

from fluxes.core.enums import DataMode, Source
from fluxes.core.errors import ContractViolationError
from fluxes.core.time import NS_PER_S, datetime_to_ns, ns_to_zone
from fluxes.storage.layout import raw_stream_dir
from fluxes.storage.raw_archive import MANIFEST_SUFFIX

NS_PER_HOUR: Final = 3600 * NS_PER_S


class CheckStatus(StrEnum):
    OK = "OK"
    ATTENTION = "ATTENTION"
    BLOQUANT = "BLOQUANT"


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    status: CheckStatus
    detail: str


def end_of_day_ns(now_ns: int, hhmm: str, timezone: str) -> int:
    """Today's ``hhmm`` in ``timezone`` (daylight saving time included), as UTC nanoseconds."""
    try:
        hour, minute = (int(part) for part in hhmm.split(":"))
        local = ns_to_zone(now_ns, timezone).replace(hour=hour, minute=minute, second=0, microsecond=0)
    except ValueError as exc:
        raise ContractViolationError(f"invalid time {hhmm!r}: HH:MM expected") from exc
    return datetime_to_ns(local)


def check_port(host: str, port: int) -> Check:
    """The bridge port must be free: otherwise another follow (or acceptance test) is listening."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if os.name == "posix":  # as asyncio does there; on Windows this option would hide a listener
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
        except OSError as exc:
            return Check(
                "Port de la passerelle",
                CheckStatus.BLOQUANT,
                f"{host}:{port} déjà occupé ({exc.strerror or exc}) : un suivi order flow ou une recette "
                "tourne-t-il déjà ? Arrêtez-le, puis relancez.",
            )
    return Check("Port de la passerelle", CheckStatus.OK, f"{host}:{port} libre")


# ------------------------------------------------------------------------------------- disk
@dataclass(frozen=True, slots=True)
class StreamRate:
    label: str
    bytes_per_hour: float | None
    """Compressed archive size per hour of reception, over every sealed segment of the stream;
    None when there is none yet (nothing to estimate from)."""
    segments: int


def archive_rate(stream_dir: Path, label: str) -> StreamRate:
    total_bytes = total_ns = segments = 0
    if stream_dir.is_dir():
        for manifest_path in stream_dir.rglob("*" + MANIFEST_SUFFIX):
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                first, last = manifest["first_ts_recv_ns"], manifest["last_ts_recv_ns"]
                size = manifest_path.with_name(manifest["segment"]).stat().st_size
            except (OSError, ValueError, KeyError, TypeError):
                continue
            if isinstance(first, int) and isinstance(last, int) and last > first:
                total_bytes += size
                total_ns += last - first
                segments += 1
    rate = total_bytes * NS_PER_HOUR / total_ns if total_ns else None
    return StreamRate(label, rate, segments)


def free_bytes(path: Path) -> int | None:
    folder = path
    while not folder.exists() and folder != folder.parent:
        folder = folder.parent
    try:
        return shutil.disk_usage(folder).free
    except OSError:
        return None


def check_disk(
    data_dir: Path,
    streams: Iterable[tuple[Source, str]],
    *,
    hours: float,
    max_segment_bytes: int,
    mode: DataMode = DataMode.LIVE,
) -> Check:
    """Free space against what this collection should write: the archive rate measured on YOUR
    previous recordings times the hours to collect, plus one uncompressed active segment per
    stream (written in full before its compression, at most ``max_segment_bytes``)."""
    rates = [archive_rate(raw_stream_dir(data_dir, mode, source, name), name) for source, name in streams]
    free = free_bytes(data_dir)
    transient = len(rates) * max_segment_bytes
    known = sum(r.bytes_per_hour or 0.0 for r in rates) * hours
    need = known + transient
    unknown = [r.label for r in rates if r.bytes_per_hour is None]
    rates_text = ", ".join(
        f"{r.label} {r.bytes_per_hour / 1e6:.0f} Mo/h" for r in rates if r.bytes_per_hour is not None
    )
    if free is None:
        return Check("Espace disque", CheckStatus.ATTENTION, f"espace libre illisible sous {data_dir}")
    head = f"{free / 1e9:.1f} Go libres ; besoin estimé {need / 1e9:.1f} Go pour {hours:.1f} h"
    if rates_text:
        head += f" (débit de vos archives : {rates_text})"
    if free < need:
        return Check(
            "Espace disque",
            CheckStatus.BLOQUANT,
            f"{head} : libérez de la place (ou déplacez data/ avec FLUXES_DATA_DIR), puis relancez.",
        )
    if unknown:
        return Check(
            "Espace disque",
            CheckStatus.ATTENTION,
            f"{head} ; aucune archive antérieure pour {', '.join(unknown)} : besoin non estimable "
            "pour ce flux",
        )
    return Check("Espace disque", CheckStatus.OK, head)


def check_secret(present: bool, name: str) -> Check:
    if present:
        return Check("Clé FederGEX", CheckStatus.OK, f"{name} présente (valeur jamais affichée)")
    return Check(
        "Clé FederGEX",
        CheckStatus.BLOQUANT,
        f"{name} absente de .env : ajoutez-la (ou lancez avec --sans-federgex), puis relancez.",
    )


def blocking(checks: Iterable[Check]) -> list[Check]:
    return [c for c in checks if c.status is CheckStatus.BLOQUANT]
