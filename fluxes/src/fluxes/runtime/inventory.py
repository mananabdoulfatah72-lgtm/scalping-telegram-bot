"""Inventory of one New York trading day: what the local archive holds, from which runs, and the
time windows that cannot be used for research.

Read from the disk (sealed archive segments, each verified against its manifest), so it holds
whatever command collected the day. For each source, during the regular session:

* FederGEX, per channel: a GAP is a period of more than ``max_receive_gap_seconds`` without a
  valid snapshot (config/quality.yaml); the content is UNUSABLE while the live verdict of the
  engine was FIGE, PERIME or INVALIDE (verdicts written live by ``federgex suivre``; a follow
  without that file is reported, its content is then not judged here).
* Quantower bridge, per symbol: a GAP is a period of more than ``max_market_data_gap_seconds``
  without a market-data message (config/sources/quantower.yaml), with its cause: bridge silent
  (no heartbeat for ``heartbeat_timeout_seconds``) or heartbeats without market data.

These thresholds are the existing SAFETY thresholds of the configuration, nothing new: a day is
COMPLETE when nothing is missing, PARTIELLE otherwise (its gaps listed, to be masked by research),
ABSENTE when the source sent nothing during the session. No market value is read or written:
times and counts only.
"""

from __future__ import annotations

import json
import re
from array import array
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Any, Final
from zoneinfo import ZoneInfo

from fluxes.core.enums import DataMode, Source
from fluxes.core.errors import IntegrityError
from fluxes.core.time import NS_PER_S, datetime_to_ns, ns_to_zone
from fluxes.ingestion.quantower.protocol import MARKET_DATA_TYPES, MessageType
from fluxes.ingestion.quantower.recorder import STREAM as BRIDGE_STREAM
from fluxes.storage.compression import sha256_file
from fluxes.storage.layout import raw_stream_dir
from fluxes.storage.raw_archive import MANIFEST_SUFFIX, RawRecord, iter_records

SCHEMA_VERSION: Final = 1
UNUSABLE_VERDICTS: Final = frozenset({"FIGE", "PERIME", "INVALIDE"})
"""Live FederGEX verdicts whose content brings no usable information (see federgex_monitor)."""
_SEGMENT_RE: Final = re.compile(r"^(?P<stream>.+?)_(?P<period>\d{8}(?:T\d{2})?)_(?P<run>.+)_p\d{4}\.jsonl")
_MARKET_TYPES: Final = frozenset(t.value for t in MARKET_DATA_TYPES)
_HEAD_RE: Final = re.compile(rb'^\{"v":1,"type":"([a-z0-9]+)","sid":"[^"\\]*","sym":"([^"\\]*)"')
"""Start of every line the bridge writes (v, type, sid, sym, in this order): read without parsing the
whole line. Any other line (and hello / heartbeat, whose fields are needed) is parsed as JSON."""
_PARSED_TYPES: Final = frozenset({b"hello", b"hb"})


# ================================================================================= intervals
@dataclass(frozen=True, slots=True)
class Interval:
    start_ns: int
    end_ns: int
    reason: str = ""

    @property
    def seconds(self) -> float:
        return (self.end_ns - self.start_ns) / NS_PER_S


def held(times: Iterable[int], hold_ns: int) -> list[tuple[int, int]]:
    """Union of ``[t, t + hold_ns)`` over SORTED times: each event keeps the stream alive for
    ``hold_ns`` (the threshold of the configuration), merged into disjoint periods."""
    out: list[tuple[int, int]] = []
    for t in times:
        if out and t <= out[-1][1]:
            if t + hold_ns > out[-1][1]:
                out[-1] = (out[-1][0], t + hold_ns)
        else:
            out.append((t, t + hold_ns))
    return out


def complement(periods: Sequence[tuple[int, int]], window: Interval, reason: str) -> list[Interval]:
    """Parts of ``window`` outside the (sorted, disjoint) ``periods``."""
    gaps: list[Interval] = []
    cursor = window.start_ns
    for start, end in periods:
        if end <= cursor:
            continue
        if start >= window.end_ns:
            break
        if start > cursor:
            gaps.append(Interval(cursor, start, reason))
        cursor = max(cursor, end)
    if cursor < window.end_ns:
        gaps.append(Interval(cursor, window.end_ns, reason))
    return gaps


def overlap_ns(intervals: Iterable[Interval], window: Interval) -> int:
    """Total time of the window covered by the intervals (their overlaps counted once)."""
    clipped = sorted(
        (max(i.start_ns, window.start_ns), min(i.end_ns, window.end_ns))
        for i in intervals
        if i.end_ns > window.start_ns and i.start_ns < window.end_ns
    )
    total, cursor = 0, window.start_ns
    for start, end in clipped:
        start = max(start, cursor)
        if end > start:
            total += end - start
            cursor = end
    return total


# ================================================================================= inventory
class Status(StrEnum):
    COMPLETE = "COMPLETE"
    PARTIELLE = "PARTIELLE"
    ABSENTE = "ABSENTE"


@dataclass(frozen=True, slots=True)
class StreamInventory:
    source: str
    name: str
    runs: tuple[str, ...]
    events: int
    """Valid snapshots (FederGEX) or market-data messages (bridge) of the day."""
    events_in_session: int
    first_ns: int | None
    last_ns: int | None
    gaps: tuple[Interval, ...]
    unusable: tuple[Interval, ...]
    usable_ns: int
    counts: Mapping[str, int]
    notes: tuple[str, ...]
    status: Status


@dataclass(frozen=True, slots=True)
class DayInventory:
    day: str
    timezone: str
    session: Interval
    data_mode: DataMode
    streams: tuple[StreamInventory, ...]
    unsealed: tuple[str, ...]
    """Segments without a manifest (interrupted run): not verifiable, never used."""
    corrupt: tuple[str, ...]
    """Sealed segments that no longer match their manifest: not used."""
    thresholds_s: Mapping[str, float]
    built_at_ns: int
    fluxes_version: str
    recovered: tuple[str, ...] = ()
    """Segments sealed AFTER an interruption (``fluxes sceller``): verified line by line, used."""

    def to_dict(self) -> dict[str, Any]:
        def interval(i: Interval) -> dict[str, Any]:
            return {
                "debut_ns": i.start_ns,
                "fin_ns": i.end_ns,
                "secondes": round(i.seconds, 3),
                "cause": i.reason,
            }

        return {
            "schema_version": SCHEMA_VERSION,
            "jour": self.day,
            "fuseau": self.timezone,
            "seance": {"debut_ns": self.session.start_ns, "fin_ns": self.session.end_ns},
            "mode": self.data_mode.value,
            "seuils_s": dict(self.thresholds_s),
            "flux": [
                {
                    "source": s.source,
                    "nom": s.name,
                    "etat": s.status.value,
                    "suivis": list(s.runs),
                    "evenements": s.events,
                    "evenements_en_seance": s.events_in_session,
                    "premier_ns": s.first_ns,
                    "dernier_ns": s.last_ns,
                    "utilisable_s": round(s.usable_ns / NS_PER_S, 3),
                    "trous": [interval(i) for i in s.gaps],
                    "inutilisable": [interval(i) for i in s.unusable],
                    "comptes": dict(s.counts),
                    "notes": list(s.notes),
                }
                for s in self.streams
            ],
            "segments_non_scelles": list(self.unsealed),
            "segments_recuperes_apres_interruption": list(self.recovered),
            "segments_corrompus": list(self.corrupt),
            "construit_ns": self.built_at_ns,
            "version_fluxes": self.fluxes_version,
        }


@dataclass(frozen=True, slots=True)
class InventorySettings:
    timezone: str
    session_start: str
    session_end: str
    federgex_channels: tuple[str, ...]
    federgex_max_gap_s: float
    bridge_heartbeat_timeout_s: float
    bridge_market_gap_s: float


def session_window(day: date, settings: InventorySettings) -> Interval:
    tz = ZoneInfo(settings.timezone)

    def at(hhmm: str) -> int:
        hour, minute = (int(x) for x in hhmm.split(":"))
        return datetime_to_ns(datetime(day.year, day.month, day.day, hour, minute, tzinfo=tz))

    return Interval(at(settings.session_start), at(settings.session_end))


# ============================================================================== archive read
@dataclass(slots=True)
class _Scan:
    unsealed: list[str] = field(default_factory=list)
    corrupt: list[str] = field(default_factory=list)
    recovered: list[str] = field(default_factory=list)


def _day_folders(day: date) -> tuple[str, str]:
    """UTC folders that can hold records of the New York day ``day``."""
    return day.isoformat(), (day + timedelta(days=1)).isoformat()


def _segments(stream_dir: Path, day: date, data_dir: Path, scan: _Scan) -> list[Path]:
    manifests: list[Path] = []
    for folder_name in _day_folders(day):
        folder = stream_dir / folder_name
        if not folder.is_dir():
            continue
        for path in sorted(folder.iterdir()):
            if path.name.endswith(MANIFEST_SUFFIX):
                manifests.append(path)
                _note_recovered(path, data_dir, scan)
            elif path.name.endswith(".jsonl") and not Path(str(path) + MANIFEST_SUFFIX).exists():
                scan.unsealed.append(path.relative_to(data_dir).as_posix())
    return manifests


def _note_recovered(manifest: Path, data_dir: Path, scan: _Scan) -> None:
    try:
        content = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return  # listed as corrupt when its segment is read
    if isinstance(content, dict) and content.get("recovered_after_interruption") is True:
        cut = content.get("corrupt_tail_bytes") or 0
        note = f" (fin coupée par l'interruption : {cut} octet(s) mis de côté)" if cut else ""
        scan.recovered.append(manifest.relative_to(data_dir).as_posix() + note)


def run_of(manifest: Path) -> str:
    match = _SEGMENT_RE.match(manifest.name)
    return match["run"] if match else "?"


def iter_verified(manifest_path: Path) -> Iterator[RawRecord]:
    """Every record of a sealed segment, read ONCE: the file hash is checked before, every body hash
    while reading, the count against the manifest at the end (IntegrityError otherwise: the
    caller then discards what it read from this segment)."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    segment = manifest_path.with_name(manifest["segment"])
    if sha256_file(segment) != manifest["sha256_file"]:
        raise IntegrityError(f"{segment.name}: file hash differs from its manifest")
    count = 0
    for record in iter_records(segment):
        count += 1
        yield record
    if count != manifest["records"]:
        raise IntegrityError(f"{segment.name}: {count} records, manifest says {manifest['records']}")


def day_bounds(day: date, tz: str) -> tuple[int, int]:
    """[start, end) of the calendar day ``day`` in ``tz``, in UTC nanoseconds (23 or 25 hours on a
    daylight saving change): records are attributed to a New York day by their receive time."""
    zone = ZoneInfo(tz)
    following = day + timedelta(days=1)
    return (
        datetime_to_ns(datetime(day.year, day.month, day.day, tzinfo=zone)),
        datetime_to_ns(datetime(following.year, following.month, following.day, tzinfo=zone)),
    )


def _build_stream(
    source: str,
    name: str,
    *,
    runs: Iterable[str],
    times: Sequence[int],
    window: Interval,
    gaps: list[Interval],
    unusable: list[Interval],
    counts: Mapping[str, int],
    notes: Iterable[str],
) -> StreamInventory:
    in_session = sum(1 for t in times if window.start_ns <= t < window.end_ns)
    missing = overlap_ns([*gaps, *unusable], window)
    usable = window.end_ns - window.start_ns - missing
    if in_session == 0:
        status = Status.ABSENTE
        usable = 0
    elif gaps or unusable:
        status = Status.PARTIELLE
    else:
        status = Status.COMPLETE
    return StreamInventory(
        source=source,
        name=name,
        runs=tuple(sorted(set(runs))),
        events=len(times),
        events_in_session=in_session,
        first_ns=times[0] if times else None,
        last_ns=times[-1] if times else None,
        gaps=tuple(gaps),
        unusable=tuple(unusable),
        usable_ns=usable,
        counts=dict(counts),
        notes=tuple(notes),
        status=status,
    )


# ==================================================================================== FederGEX
def _freshness_verdicts(report_dir: Path, run: str, channel: str) -> list[tuple[int, str]] | None:
    path = report_dir / "federgex" / f"fraicheur_direct_{run}.jsonl"
    if not path.is_file():
        return None
    out: list[tuple[int, str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if item.get("canal") == channel:
            out.append((int(item["t_recv_ns"]), str(item["fraicheur"])))
    return out


def federgex_channel(
    data_dir: Path,
    report_dir: Path,
    channel: str,
    day: date,
    window: Interval,
    settings: InventorySettings,
    *,
    mode: DataMode,
    scan: _Scan,
) -> StreamInventory:
    lo, hi = day_bounds(day, settings.timezone)
    times: list[int] = []
    runs: set[str] = set()
    counts: Counter[str] = Counter()
    for suffix, key in (("", "valides"), (".http-error", "erreurs_http"), (".invalid", "invalides")):
        stream_dir = raw_stream_dir(data_dir, mode, Source.FEDERGEX, channel + suffix)
        for manifest in _segments(stream_dir, day, data_dir, scan):
            kept: list[int] = []
            duplicates = 0
            try:
                for record in iter_verified(manifest):
                    if lo <= record.ts_recv_ns < hi:
                        kept.append(record.ts_recv_ns)
                        duplicates += record.meta.get("duplicate_of_previous") is True
            except (IntegrityError, OSError, ValueError, KeyError) as exc:
                scan.corrupt.append(f"{manifest.relative_to(data_dir).as_posix()} ({exc})")
                continue
            if kept:
                runs.add(run_of(manifest))
            counts[key] += len(kept)
            if key == "valides":
                times.extend(kept)
                counts["identiques_a_la_precedente"] += duplicates
    times.sort()
    hold = int(settings.federgex_max_gap_s * NS_PER_S)
    gaps = complement(
        held(times, hold), window, f"aucune réponse valide pendant plus de {settings.federgex_max_gap_s:g} s"
    )
    unusable: list[Interval] = []
    notes: list[str] = []
    for run in sorted(runs):
        verdicts = _freshness_verdicts(report_dir, run, channel)
        if verdicts is None:
            notes.append(
                f"suivi {run} : verdicts de fraîcheur du direct absents (suivi antérieur) : contenu non jugé"
            )
            continue
        verdicts = sorted(v for v in verdicts if lo <= v[0] < hi)
        counts.update(f"verdict_{v}" for _, v in verdicts)
        for (t, verdict), nxt in zip(verdicts, [*verdicts[1:], None], strict=True):
            if verdict not in UNUSABLE_VERDICTS:
                continue
            end = min(nxt[0], t + hold) if nxt is not None else t + hold
            if unusable and unusable[-1].end_ns >= t and unusable[-1].reason == verdict:
                unusable[-1] = Interval(unusable[-1].start_ns, max(end, unusable[-1].end_ns), verdict)
            else:
                unusable.append(Interval(t, end, verdict))
    unusable = [
        Interval(max(i.start_ns, window.start_ns), min(i.end_ns, window.end_ns), i.reason)
        for i in unusable
        if i.end_ns > window.start_ns and i.start_ns < window.end_ns
    ]
    return _build_stream(
        "FederGEX",
        channel,
        runs=runs,
        times=times,
        window=window,
        gaps=gaps,
        unusable=unusable,
        counts=counts,
        notes=notes,
    )


# ====================================================================================== bridge
@dataclass(slots=True)
class _Symbol:
    lines: array[int] = field(default_factory=lambda: array("q"))
    market: array[int] = field(default_factory=lambda: array("q"))
    links: set[tuple[str, int]] = field(default_factory=set)
    runs: set[str] = field(default_factory=set)
    counts: Counter[str] = field(default_factory=Counter)


def _bridge_lines(record: RawRecord) -> Iterator[tuple[int, bytes, int]]:
    offsets = record.meta.get("recv_offsets_us")
    link = record.meta.get("link")
    if not isinstance(offsets, list) or not isinstance(link, int):
        raise IntegrityError(f"{record.record_id}: bridge record without link/offsets")
    parts = record.body.split(b"\n")
    if record.body.endswith(b"\n"):
        parts = parts[:-1]
    if len(parts) != len(offsets):
        raise IntegrityError(f"{record.record_id}: {len(parts)} line(s), {len(offsets)} receive time(s)")
    for part, offset in zip(parts, offsets, strict=True):
        yield link, part, record.ts_recv_ns + int(offset) * 1_000


def bridge_symbols(
    data_dir: Path,
    day: date,
    window: Interval,
    settings: InventorySettings,
    *,
    mode: DataMode,
    scan: _Scan,
) -> list[StreamInventory]:
    lo, hi = day_bounds(day, settings.timezone)
    symbols: defaultdict[str, _Symbol] = defaultdict(_Symbol)
    link_symbol: dict[tuple[str, int], str] = {}
    unreadable = 0
    stream_dir = raw_stream_dir(data_dir, mode, Source.QUANTOWER, BRIDGE_STREAM)
    for manifest in _segments(stream_dir, day, data_dir, scan):
        run = run_of(manifest)
        found: defaultdict[str, _Symbol] = defaultdict(_Symbol)
        names = dict(link_symbol)
        bad = 0
        try:
            for record in iter_verified(manifest):
                for link, raw, t in _bridge_lines(record):
                    head = _HEAD_RE.match(raw)
                    message: object = None
                    if head is not None and head[1] not in _PARSED_TYPES:
                        kind, sym = head[1].decode("ascii"), head[2].decode("utf-8", errors="replace")
                    else:
                        try:
                            message = json.loads(raw)
                        except ValueError:
                            message = None
                        if not isinstance(message, dict):
                            bad += 1
                            continue
                        kind, sym = message.get("type"), message.get("sym")
                    key = (run, link)
                    if kind == MessageType.HELLO.value and isinstance(sym, str):
                        names[key] = sym
                    if not lo <= t < hi:
                        continue
                    entry = found[sym if isinstance(sym, str) and sym else names.get(key, "?")]
                    entry.lines.append(t)
                    entry.links.add(key)
                    entry.runs.add(run)
                    if kind in _MARKET_TYPES:
                        entry.market.append(t)
                    elif kind == MessageType.HEARTBEAT.value and isinstance(message, dict):
                        entry.counts[f"battements_etat_{message.get('conn_state')}"] += 1
                    elif kind == MessageType.BYE.value:
                        entry.counts["arrets_propres_de_la_passerelle"] += 1
        except (IntegrityError, OSError, ValueError, KeyError) as exc:
            scan.corrupt.append(f"{manifest.relative_to(data_dir).as_posix()} ({exc})")
            continue
        link_symbol.update(names)
        unreadable += bad
        for name, part in found.items():
            entry = symbols[name]
            entry.lines.extend(part.lines)
            entry.market.extend(part.market)
            entry.links |= part.links
            entry.runs |= part.runs
            entry.counts.update(part.counts)
    market_s, beat_s = settings.bridge_market_gap_s, settings.bridge_heartbeat_timeout_s
    out: list[StreamInventory] = []
    for name, entry in sorted(symbols.items()):
        lines, market = sorted(entry.lines), sorted(entry.market)
        alive = held(lines, int(beat_s * NS_PER_S))
        silent = complement(alive, window, "")
        gaps = []
        for gap in complement(held(market, int(market_s * NS_PER_S)), window, ""):
            dead = overlap_ns(silent, gap)
            cause = (
                f"passerelle muette (aucun battement pendant plus de {beat_s:g} s)"
                if dead * 2 >= gap.end_ns - gap.start_ns
                else "battements reçus, aucune donnée de marché"
            )
            gaps.append(
                Interval(
                    gap.start_ns,
                    gap.end_ns,
                    f"aucune donnée de marché pendant plus de {market_s:g} s : {cause}",
                )
            )
        counts = Counter(entry.counts)
        counts["lignes"] = len(lines)
        counts["liaisons"] = len(entry.links)
        notes = [f"{unreadable} ligne(s) illisible(s) dans l'archive de ce jour"] if unreadable else []
        out.append(
            _build_stream(
                "Quantower",
                name,
                runs=entry.runs,
                times=market,
                window=window,
                gaps=gaps,
                unusable=[],
                counts=counts,
                notes=notes,
            )
        )
    return out


# ======================================================================================= build
def build_inventory(
    data_dir: Path,
    report_dir: Path,
    day: date,
    settings: InventorySettings,
    *,
    mode: DataMode,
    built_at_ns: int,
    fluxes_version: str,
) -> DayInventory:
    window = session_window(day, settings)
    scan = _Scan()
    streams = [
        federgex_channel(data_dir, report_dir, ch, day, window, settings, mode=mode, scan=scan)
        for ch in settings.federgex_channels
    ]
    bridge = bridge_symbols(data_dir, day, window, settings, mode=mode, scan=scan)
    if not bridge:
        bridge = [
            _build_stream(
                "Quantower",
                "ES/MES",
                runs=(),
                times=(),
                window=window,
                gaps=[Interval(window.start_ns, window.end_ns, "aucun message de la passerelle enregistré")],
                unusable=[],
                counts={},
                notes=(),
            )
        ]
    return DayInventory(
        day=day.isoformat(),
        timezone=settings.timezone,
        session=window,
        data_mode=mode,
        streams=(*streams, *bridge),
        unsealed=tuple(scan.unsealed),
        corrupt=tuple(scan.corrupt),
        recovered=tuple(dict.fromkeys(scan.recovered)),
        thresholds_s={
            "federgex_sans_reponse_valide": settings.federgex_max_gap_s,
            "passerelle_sans_battement": settings.bridge_heartbeat_timeout_s,
            "passerelle_sans_donnee_de_marche": settings.bridge_market_gap_s,
        },
        built_at_ns=built_at_ns,
        fluxes_version=fluxes_version,
    )


# ====================================================================================== render
_STATUS_FR: Final = {Status.COMPLETE: "COMPLÈTE", Status.PARTIELLE: "PARTIELLE", Status.ABSENTE: "ABSENTE"}


def _hms(ns: int, tz: str) -> str:
    return ns_to_zone(ns, tz).strftime("%H:%M:%S")


def _duration(seconds: float) -> str:
    if seconds < 120:
        return f"{seconds:.0f} s"
    minutes, rest = divmod(round(seconds), 60)
    return f"{minutes} min {rest:02d} s" if minutes < 60 else f"{minutes // 60} h {minutes % 60:02d} min"


def _intervals(items: Sequence[Interval], tz: str, limit: int = 12) -> list[str]:
    lines = [
        f"    - {_hms(i.start_ns, tz)} → {_hms(i.end_ns, tz)} ({_duration(i.seconds)}) : {i.reason}"
        for i in items[:limit]
    ]
    if len(items) > limit:
        lines.append(f"    - ... et {len(items) - limit} autre(s)")
    return lines


def render_lines(inv: DayInventory) -> list[str]:
    tz = inv.timezone
    span = inv.session.end_ns - inv.session.start_ns
    test = "" if inv.data_mode is DataMode.LIVE else " - DONNÉES DE TEST"
    lines = [
        f"Inventaire du {inv.day} : séance régulière {_hms(inv.session.start_ns, tz)}-"
        f"{_hms(inv.session.end_ns, tz)} (New York){test}",
    ]
    for s in inv.streams:
        share = 100.0 * s.usable_ns / span if span else 0.0
        what = "réponse(s) valide(s)" if s.source == "FederGEX" else "message(s) de marché"
        lines.append(
            f"  {s.source} {s.name} : {_STATUS_FR[s.status]} - utilisable {share:.1f} % de la séance ; "
            f"{s.events_in_session} {what} en séance ; suivi(s) : {', '.join(s.runs) or 'aucun'}"
        )
        if s.first_ns is not None and s.last_ns is not None:
            lines.append(f"    réception du jour : {_hms(s.first_ns, tz)} → {_hms(s.last_ns, tz)}")
        extra = {k: v for k, v in sorted(s.counts.items()) if v and k != "valides"}
        if extra:
            lines.append("    comptes : " + ", ".join(f"{k} {v}" for k, v in extra.items()))
        if s.gaps:
            lines.append(f"    trous ({len(s.gaps)}) :")
            lines += _intervals(s.gaps, tz)
        if s.unusable:
            lines.append(f"    contenu inutilisable ({len(s.unusable)}) :")
            lines += _intervals(s.unusable, tz)
        lines += [f"    note : {n}" for n in s.notes]
    if inv.unsealed:
        lines.append(
            f"  {len(inv.unsealed)} segment(s) NON scellé(s) (collecte interrompue : intégrité non "
            "vérifiable, non utilisés ; « fluxes sceller » les vérifie ligne par ligne et les scelle) : "
            + ", ".join(inv.unsealed[:5])
            + (" ..." if len(inv.unsealed) > 5 else "")
        )
    if inv.recovered:
        lines.append(
            f"  {len(inv.recovered)} segment(s) récupéré(s) après une interruption (chaque ligne vérifiée "
            "avant scellement ; ce qui n'était pas encore écrit sur le disque au moment de la coupure "
            "manque, et apparaît comme un trou) : "
            + ", ".join(inv.recovered[:5])
            + (" ..." if len(inv.recovered) > 5 else "")
        )
    if inv.corrupt:
        lines.append(
            f"  {len(inv.corrupt)} segment(s) CORROMPU(S), non utilisés : " + "; ".join(inv.corrupt[:5])
        )
    lines.append(
        "  Seuils : ceux de la configuration (FederGEX "
        f"{inv.thresholds_s['federgex_sans_reponse_valide']:g} s sans réponse valide ; passerelle "
        f"{inv.thresholds_s['passerelle_sans_donnee_de_marche']:g} s sans donnée de marché, "
        f"{inv.thresholds_s['passerelle_sans_battement']:g} s sans battement)."
    )
    return lines


def write_inventory(inv: DayInventory, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{inv.day}.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(inv.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path
