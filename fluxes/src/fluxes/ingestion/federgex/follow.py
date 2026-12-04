"""Real FederGEX snapshots through the engine: live (``fluxes federgex suivre``) or from the archive
(``fluxes federgex rejouer``). One screen line per response, then the field audit.

Live: every response is archived byte for byte (raw), then normalised and graded by the channel
monitor. Replay: the same monitor reads the local archive in receipt order, so that the verdicts
and comparisons are those that FLUXES would have produced live. Values shown are the provider's,
in its own units; they stay on this machine (FederGEX data are not to be redistributed).
"""

from __future__ import annotations

import asyncio
import heapq
import time
from collections.abc import Awaitable, Callable, Iterable, Iterator, Mapping
from pathlib import Path
from typing import Final

from fluxes.core.enums import DataMode, Source
from fluxes.core.errors import AuthenticationError, SourceError
from fluxes.core.ids import IdSequence
from fluxes.core.metrics import MetricValue
from fluxes.core.time import NS_PER_S, ns_to_zone
from fluxes.ingestion.federgex.capture import SnapshotCapture
from fluxes.ingestion.federgex.client import FederGexClient
from fluxes.normalization.federgex_mapping import FederGexMapping
from fluxes.normalization.federgex_monitor import (
    ChannelMonitor,
    FieldAudit,
    Freshness,
    MonitorSettings,
    SnapshotObservation,
)
from fluxes.storage.layout import raw_stream_dir
from fluxes.storage.raw_archive import RawRecord, iter_records

DISPLAY_TZ: Final = "America/New_York"
_SEGMENT_SUFFIXES: Final = (".jsonl", ".jsonl.zst", ".jsonl.gz")

Printer = Callable[[str], None]


# ==================================================================================== display
def compact(value: float) -> str:
    """Provider magnitudes (GEX...) in a short form: 1.23 G, -45.6 M, 7.8 k."""
    size = abs(value)
    for limit, suffix in ((1e9, " G"), (1e6, " M"), (1e3, " k")):
        if size >= limit:
            return f"{value / limit:.2f}{suffix}"
    return f"{value:.2f}"


def _value(metrics: Mapping[str, MetricValue], name: str) -> float | None:
    metric = metrics.get(name)
    if metric is None or metric.value is None or isinstance(metric.value, (bool, str)):
        return None
    return float(metric.value)


def _level(obs: SnapshotObservation, name: str, label: str, *, big: bool = False) -> str:
    snap = obs.snapshot
    value = _value(snap.metrics, name) if snap is not None else None
    if value is None:
        return f"{label} n/d"
    text = compact(value) if big else f"{value:.2f}"
    change = obs.delta.metric_changes.get(name) if obs.delta is not None else None
    if change is None:
        return f"{label} {text}"
    if change == 0:
        return f"{label} {text} (=)"
    return f"{label} {text} ({'+' if change > 0 else ''}{compact(change) if big else f'{change:.2f}'})"


def format_observation(obs: SnapshotObservation) -> str:
    when = ns_to_zone(obs.ts_recv_ns, DISPLAY_TZ).strftime("%H:%M:%S")
    head = f"{when} {obs.channel:<4} {obs.freshness.value:<11}"
    snap = obs.snapshot
    if snap is None:
        return f"{head} {obs.error}"
    age = f"âge {snap.provider_age_ms / 1000:.1f} s" if snap.provider_age_ms is not None else "âge n/d"
    parts = [
        age,
        _level(obs, "underlying.spot", "spot"),
        _level(obs, "gamma.zero_gamma", "zéro γ"),
        _level(obs, "gamma.major_positive_vol", "maj+"),
        _level(obs, "gamma.major_negative_vol", "maj-"),
        _level(obs, "gamma.net_gex_vol", "GEX vol", big=True),
        _level(obs, "gamma.net_gex_oi", "GEX OI", big=True),
        f"{len(snap.strikes)} strikes",
    ]
    for state in (snap.flow, snap.build):
        if state is None:
            continue
        pulses = len(obs.delta.new_pulses.get(state.kind, ())) if obs.delta is not None else 0
        label = "Flow" if state.kind == "flow" else "Build"
        parts.append(f"{label} {len(state.levels)} niv." + (f" ({pulses} impulsion(s))" if pulses else ""))
    if snap.greeks:
        if obs.delta is not None and obs.delta.greek_time_advance_ns:
            advance = min(obs.delta.greek_time_advance_ns.values()) / NS_PER_S
            parts.append(f"Greeks +{advance:.0f} s")
        else:
            parts.append(f"Greeks {len(snap.greeks)}")
    line = f"{head} " + " | ".join(parts)
    if obs.freshness is not Freshness.FRAIS and obs.assessment.reasons:
        line += " -- " + "; ".join(obs.assessment.reasons)
    alerts = list(obs.issues)
    if obs.missing_paths:
        alerts.append(f"{len(obs.missing_paths)} champ(s) de la correspondance absent(s)")
    if obs.unknown_paths:
        alerts.append(f"{len(obs.unknown_paths)} champ(s) inconnu(s) : schéma changé ?")
    if alerts:
        line += " !! " + "; ".join(alerts)
    return line


# ===================================================================================== replay
def archived_records(
    data_dir: Path, channel: str, day: str | None = None, *, mode: DataMode = DataMode.LIVE
) -> Iterator[RawRecord]:
    """Valid snapshot records of ``channel`` (stream without suffix), in file order."""
    stream_dir = raw_stream_dir(data_dir, mode, Source.FEDERGEX, channel)
    if not stream_dir.is_dir():
        return
    days = [stream_dir / day] if day else sorted(p for p in stream_dir.iterdir() if p.is_dir())
    for folder in days:
        if not folder.is_dir():
            continue
        for segment in sorted(
            p for p in folder.iterdir() if p.is_file() and p.name.endswith(_SEGMENT_SUFFIXES)
        ):
            for record in iter_records(segment):
                if record.stream == channel:
                    yield record


def replay(
    records: Mapping[str, Iterable[RawRecord]],
    monitors: Mapping[str, ChannelMonitor],
    *,
    out: Printer,
    quiet: bool = False,
) -> FieldAudit:
    """Feed archived responses of every channel to their monitor, merged by receipt time."""
    audit = FieldAudit()
    streams = [sorted(recs, key=lambda r: r.ts_recv_ns) for recs in records.values()]
    for record in heapq.merge(*streams, key=lambda r: r.ts_recv_ns):
        channel = record.stream
        obs = monitors[channel].observe(
            record.body,
            ts_recv_ns=record.ts_recv_ns,
            ts_recv_mono_ns=record.ts_recv_mono_ns,
            raw_ref=record.record_id,
        )
        audit.add(obs)
        if not quiet:
            out(format_observation(obs))
    return audit


# ======================================================================================= live
async def follow(
    client: FederGexClient,
    capture: SnapshotCapture,
    monitors: Mapping[str, ChannelMonitor],
    *,
    duration_s: float,
    interval_s: float,
    out: Printer,
    mono_ns: Callable[[], int] = time.monotonic_ns,
    sleep: Callable[[float], Awaitable[object]] = asyncio.sleep,
    audit: FieldAudit | None = None,
) -> FieldAudit:
    """Poll every channel each ``interval_s`` until ``duration_s`` elapses (the client's rate
    limiter still decides when a request may leave). Stops at the first authentication error.

    Pass ``audit`` to keep what was observed when the run is interrupted (Ctrl+C)."""
    audit = audit if audit is not None else FieldAudit()
    deadline = mono_ns() + int(duration_s * NS_PER_S)
    interval_ns = int(interval_s * NS_PER_S)
    while mono_ns() < deadline:
        started = mono_ns()
        for channel, monitor in monitors.items():
            try:
                result = await client.fetch(channel)
            except AuthenticationError:
                raise
            except SourceError as exc:
                out(f"{channel:<4} ERREUR : {exc}")
                continue
            record_ref = capture.captured[-1].record_ref if capture.captured else None
            obs = monitor.observe(
                result.body,
                ts_recv_ns=result.ts_recv_ns,
                ts_recv_mono_ns=result.ts_recv_mono_ns,
                raw_ref=record_ref,
            )
            audit.add(obs)
            out(format_observation(obs))
        remaining = started + interval_ns - mono_ns()
        if remaining > 0 and mono_ns() + remaining < deadline:
            await sleep(remaining / NS_PER_S)
        elif remaining > 0:
            break
    return audit


def build_monitors(
    channels: Iterable[str],
    mapping: FederGexMapping,
    settings: MonitorSettings,
    *,
    run_id: str,
    data_mode: DataMode,
) -> dict[str, ChannelMonitor]:
    ids = IdSequence("fgxn", run_id)
    return {ch: ChannelMonitor(ch, mapping, settings, ids=ids, data_mode=data_mode) for ch in channels}
