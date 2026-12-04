"""Successive FederGEX snapshots of one channel: freshness verdict, comparison, field audit.

Freshness (spec 3.1 « détection des données périmées »). Real responses showed (2026-12-03) that
neither ``status`` = ``live`` nor a recent ``timestamp`` prove new information: after 16:00 New
York the content froze while ``status`` stayed ``live`` for 2 min 30 s and ``timestamp``,
``fetchedAt`` and ``age_ms`` kept changing. The verdict therefore rests on, in order:

1. the regular US session (FederGEX only computes during it);
2. the provider's own status and announced age;
3. the age of the Greek blocks' ``sourceTimestamp`` (it stops at the freeze), SPX and SPY;
4. the content fingerprint: unchanged for longer than ``frozen_after`` means FROZEN.

The verdict sets the quality of every metric of the snapshot: only FRAIS and INCHANGE give OK.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import time as clock_time
from enum import StrEnum
from types import MappingProxyType
from typing import Final
from zoneinfo import ZoneInfo

from fluxes.contracts.options import OptionsExposureSnapshot, PulseState
from fluxes.contracts.quality import QualityAssessment
from fluxes.core.enums import DataMode, Provenance, QualityStatus
from fluxes.core.ids import IdSequence
from fluxes.core.metrics import MetricValue
from fluxes.core.time import NS_PER_MS, NS_PER_S, ns_to_zone
from fluxes.normalization.federgex import ParsedSnapshot, build_snapshot, parse_snapshot
from fluxes.normalization.federgex_mapping import FederGexMapping

TOP_STRIKE_MOVES: Final = 3


class Freshness(StrEnum):
    FRAIS = "FRAIS"
    """Content changed since the previous response (or first response with recent Greek time)."""
    INCHANGE = "INCHANGE"
    """Same content as the previous response, but it changed less than ``frozen_after`` ago."""
    FIGE = "FIGE"
    """Same content for longer than ``frozen_after``: no new information, whatever ``status`` says."""
    PERIME = "PERIME"
    """The provider says so (status, announced age) or the Greek source time is too old."""
    HORS_SEANCE = "HORS_SEANCE"
    """Outside the regular US session: FederGEX computes nothing new."""
    A_CONFIRMER = "A_CONFIRMER"
    """First response without Greek source time: novelty cannot be checked before the next one."""
    INVALIDE = "INVALIDE"
    """Not a snapshot (not JSON, not an object, another ticker)."""


QUALITY_OF: Final[Mapping[Freshness, QualityStatus]] = MappingProxyType(
    {
        Freshness.FRAIS: QualityStatus.OK,
        Freshness.INCHANGE: QualityStatus.OK,
        Freshness.FIGE: QualityStatus.STALE,
        Freshness.PERIME: QualityStatus.STALE,
        Freshness.HORS_SEANCE: QualityStatus.STALE,
        Freshness.A_CONFIRMER: QualityStatus.DEGRADED,
        Freshness.INVALIDE: QualityStatus.INVALID,
    }
)


@dataclass(frozen=True, slots=True)
class MonitorSettings:
    max_age_ns: int
    frozen_after_ns: int
    session_timezone: str
    session_start: clock_time
    session_end: clock_time

    def in_session(self, ts_ns: int) -> bool:
        """Weekday and regular hours. Exchange holidays are NOT known (no verified calendar)."""
        local = ns_to_zone(ts_ns, self.session_timezone)
        return local.weekday() < 5 and self.session_start <= local.time() < self.session_end


def settings_from_hhmm(
    max_age_s: float, frozen_after_s: float, timezone: str, start: str, end: str
) -> MonitorSettings:
    ZoneInfo(timezone)  # fail early on an unknown zone
    return MonitorSettings(
        max_age_ns=int(max_age_s * NS_PER_S),
        frozen_after_ns=int(frozen_after_s * NS_PER_S),
        session_timezone=timezone,
        session_start=clock_time.fromisoformat(start),
        session_end=clock_time.fromisoformat(end),
    )


# ================================================================================ comparison
@dataclass(frozen=True, slots=True)
class StrikeMove:
    strike: float
    metric: str
    change: float


@dataclass(frozen=True, slots=True)
class SnapshotDelta:
    """What changed between two successive snapshots of one channel (provider values as sent)."""

    elapsed_ns: int
    content_changed: bool
    metric_changes: Mapping[str, float]
    strikes_added: tuple[float, ...]
    strikes_removed: tuple[float, ...]
    strike_moves: tuple[StrikeMove, ...]
    new_pulses: Mapping[str, tuple[float, ...]]
    """Price levels whose last pulse time advanced, per tracker (flow, build)."""
    greek_time_advance_ns: Mapping[str, int]


def _number(metric: MetricValue | None) -> float | None:
    if metric is None or metric.provenance is not Provenance.SOURCE_PROVIDED:
        return None
    value = metric.value
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _changes(old: Mapping[str, MetricValue], new: Mapping[str, MetricValue]) -> dict[str, float]:
    out = {}
    for name, metric in new.items():
        a, b = _number(old.get(name)), _number(metric)
        if a is not None and b is not None:
            out[name] = b - a
    return out


def _pulse_times(state: PulseState | None) -> dict[float, float]:
    if state is None:
        return {}
    return {
        level.price: t
        for level in state.levels
        if level.has_price and (t := _number(level.metrics.get("last_pulse_time"))) is not None
    }


def compare(old: OptionsExposureSnapshot, new: OptionsExposureSnapshot) -> SnapshotDelta:
    old_strikes = {s.strike: s for s in old.strikes}
    new_strikes = {s.strike: s for s in new.strikes}
    moves = [
        StrikeMove(strike, name, change)
        for strike in sorted(old_strikes.keys() & new_strikes.keys())
        for name, change in _changes(old_strikes[strike].metrics, new_strikes[strike].metrics).items()
        if change != 0 and name == "gamma_vol"
    ]
    moves.sort(key=lambda m: abs(m.change), reverse=True)
    pulses = {}
    for kind, a, b in (("flow", old.flow, new.flow), ("build", old.build, new.build)):
        before, after = _pulse_times(a), _pulse_times(b)
        pulses[kind] = tuple(sorted(p for p, t in after.items() if t > before.get(p, float("-inf"))))
    advance: dict[str, int] = {}
    for name, greek in new.greeks.items():
        earlier = old.greeks.get(name)
        if earlier is not None and greek.ts_source_ns is not None and earlier.ts_source_ns is not None:
            advance[name] = greek.ts_source_ns - earlier.ts_source_ns
    return SnapshotDelta(
        elapsed_ns=new.header.ts_recv_ns - old.header.ts_recv_ns,
        content_changed=new.content_sha256 != old.content_sha256,
        metric_changes=MappingProxyType(_changes(old.metrics, new.metrics)),
        strikes_added=tuple(sorted(new_strikes.keys() - old_strikes.keys())),
        strikes_removed=tuple(sorted(old_strikes.keys() - new_strikes.keys())),
        strike_moves=tuple(moves[:TOP_STRIKE_MOVES]),
        new_pulses=MappingProxyType(pulses),
        greek_time_advance_ns=MappingProxyType(advance),
    )


# =================================================================================== monitor
@dataclass(frozen=True, slots=True)
class SnapshotObservation:
    channel: str
    ts_recv_ns: int
    freshness: Freshness
    assessment: QualityAssessment
    snapshot: OptionsExposureSnapshot | None
    delta: SnapshotDelta | None
    unchanged_for_ns: int | None
    issues: tuple[str, ...]
    missing_paths: tuple[str, ...]
    unknown_paths: tuple[str, ...]
    error: str | None = None


class ChannelMonitor:
    """Feed it every response of ONE channel, in receipt order (live or replay alike)."""

    def __init__(
        self,
        channel: str,
        mapping: FederGexMapping,
        settings: MonitorSettings,
        *,
        ids: IdSequence,
        data_mode: DataMode,
    ) -> None:
        self.channel = channel
        self._mapping = mapping
        self._settings = settings
        self._ids = ids
        self._mode = data_mode
        self._previous: OptionsExposureSnapshot | None = None
        self._content_since_ns: int | None = None
        self.feed_id = f"federgex:{channel}"

    def _verdict(
        self, parsed: ParsedSnapshot, ts_recv_ns: int, unchanged_for_ns: int | None
    ) -> tuple[Freshness, list[str]]:
        s = self._settings
        if not s.in_session(ts_recv_ns):
            return Freshness.HORS_SEANCE, [
                "hors séance régulière US (09:30-16:00 New York) : contenu figé attendu"
            ]
        stale = []
        if parsed.provider_status != "live":
            stale.append(f"statut annoncé par FederGEX : {parsed.provider_status!r}")
        if parsed.provider_age_ms is None:
            stale.append("âge annoncé (age_ms) absent")
        elif parsed.provider_age_ms * NS_PER_MS > s.max_age_ns:
            stale.append(
                f"âge annoncé {parsed.provider_age_ms / 1000:.1f} s > limite {s.max_age_ns / NS_PER_S:g} s"
            )
        if parsed.greeks_oldest_source_ns is not None:
            greek_age = ts_recv_ns - parsed.greeks_oldest_source_ns
            if greek_age > s.max_age_ns:
                stale.append(
                    f"heure source des Greeks vieille de {greek_age / NS_PER_S:.0f} s (limite "
                    f"{s.max_age_ns / NS_PER_S:g} s ; dépend de l'heure du PC)"
                )
        if stale:
            return Freshness.PERIME, stale
        if unchanged_for_ns is not None and unchanged_for_ns > s.frozen_after_ns:
            unchanged_s, limit_s = unchanged_for_ns / NS_PER_S, s.frozen_after_ns / NS_PER_S
            return Freshness.FIGE, [f"contenu identique depuis {unchanged_s:.1f} s (limite {limit_s:g} s)"]
        if self._previous is None:
            if parsed.greeks_oldest_source_ns is not None:
                return Freshness.FRAIS, ["première réponse : heure source des Greeks récente"]
            return Freshness.A_CONFIRMER, ["première réponse : nouveauté vérifiable à la suivante"]
        if parsed.content_sha256 != self._previous.content_sha256:
            return Freshness.FRAIS, []
        return Freshness.INCHANGE, ["contenu identique à la réponse précédente"]

    def observe(
        self, body: bytes, *, ts_recv_ns: int, ts_recv_mono_ns: int, raw_ref: str | None = None
    ) -> SnapshotObservation:
        parsed = parse_snapshot(body, self.channel, self._mapping)
        if parsed.data is None:
            reason = parsed.error or "réponse illisible"
            assessment = QualityAssessment(self.feed_id, QualityStatus.INVALID, ts_recv_ns, (reason,))
            return SnapshotObservation(
                self.channel, ts_recv_ns, Freshness.INVALIDE, assessment, None, None, None, (), (), (), reason
            )
        previous = self._previous
        if (
            previous is None
            or parsed.content_sha256 != previous.content_sha256
            or self._content_since_ns is None
        ):
            self._content_since_ns = ts_recv_ns
            unchanged_for = None if previous is None else 0
        else:
            unchanged_for = ts_recv_ns - self._content_since_ns
        verdict, reasons = self._verdict(parsed, ts_recv_ns, unchanged_for)
        quality = QUALITY_OF[verdict]
        snapshot, value_issues = build_snapshot(
            parsed,
            self._mapping,
            quality=quality,
            event_id=self._ids.next(),
            data_mode=self._mode,
            ts_recv_ns=ts_recv_ns,
            ts_recv_mono_ns=ts_recv_mono_ns,
            raw_ref=raw_ref,
        )
        age_ns = ts_recv_ns - parsed.ts_source_ns if parsed.ts_source_ns is not None else None
        if quality is not QualityStatus.OK and not reasons:
            reasons = [verdict.value]
        assessment = QualityAssessment(self.feed_id, quality, ts_recv_ns, tuple(reasons), age_ns=age_ns)
        delta = compare(previous, snapshot) if previous is not None else None
        self._previous = snapshot
        return SnapshotObservation(
            channel=self.channel,
            ts_recv_ns=ts_recv_ns,
            freshness=verdict,
            assessment=assessment,
            snapshot=snapshot,
            delta=delta,
            unchanged_for_ns=unchanged_for,
            issues=parsed.issues + value_issues,
            missing_paths=parsed.missing_paths,
            unknown_paths=parsed.unknown_paths,
        )


# ================================================================================ field audit
@dataclass
class ChannelAudit:
    snapshots: int = 0
    verdicts: Counter[str] = field(default_factory=Counter)
    issues: Counter[str] = field(default_factory=Counter)
    missing: Counter[str] = field(default_factory=Counter)
    unknown: Counter[str] = field(default_factory=Counter)
    unavailable: Counter[str] = field(default_factory=Counter)
    """Metric -> count of UNAVAILABLE / INVALID values (top level, per strike, Flow/Build, Greeks)."""
    strike_counts: Counter[int] = field(default_factory=Counter)
    greeks_seen: Counter[str] = field(default_factory=Counter)


def _count_unavailable(snapshot: OptionsExposureSnapshot, into: Counter[str]) -> None:
    def scan(prefix: str, metrics: Mapping[str, MetricValue]) -> None:
        for name, metric in metrics.items():
            if metric.provenance in (Provenance.UNAVAILABLE, Provenance.INVALID):
                into[f"{prefix}{name} ({metric.provenance.value} : {metric.note})"] += 1

    scan("", snapshot.metrics)
    for strike in snapshot.strikes:
        scan("strikes[].", strike.metrics)
    for state in (snapshot.flow, snapshot.build):
        if state is not None:
            for level in state.levels:
                scan(f"{state.kind}[].", level.metrics)
    for name, greek in snapshot.greeks.items():
        scan(f"{name}.summary.", greek.summary)
        scan(f"{name}.niveaux.", greek.provider_levels)
        for gs in greek.strikes:
            scan(f"{name}.strikes[].", gs.metrics)


class FieldAudit:
    """Accumulates observations of every channel; ``render`` gives the field audit in French."""

    def __init__(self) -> None:
        self.channels: dict[str, ChannelAudit] = {}

    def add(self, obs: SnapshotObservation) -> None:
        audit = self.channels.setdefault(obs.channel, ChannelAudit())
        audit.snapshots += 1
        audit.verdicts[obs.freshness.value] += 1
        audit.issues.update(obs.issues + ((obs.error,) if obs.error else ()))
        audit.missing.update(obs.missing_paths)
        audit.unknown.update(obs.unknown_paths)
        if obs.snapshot is not None:
            _count_unavailable(obs.snapshot, audit.unavailable)
            audit.strike_counts[len(obs.snapshot.strikes)] += 1
            audit.greeks_seen.update(obs.snapshot.greeks.keys())

    def render(self, mapping_version: str) -> str:
        lines = [f"Audit des champs (correspondance {mapping_version})"]
        for channel, a in sorted(self.channels.items()):
            verdicts = ", ".join(f"{k} {v}" for k, v in sorted(a.verdicts.items()))
            strikes = f"{min(a.strike_counts)}-{max(a.strike_counts)}" if a.strike_counts else "aucun"
            greeks = ", ".join(f"{k} {v}" for k, v in sorted(a.greeks_seen.items())) or "absents"
            lines.append(f"  {channel} : {a.snapshots} réponse(s) ; fraîcheur : {verdicts}")
            lines.append(f"      strikes par réponse : {strikes} ; blocs Greeks : {greeks}")
            lines.append(
                "      champs de la correspondance absents : "
                + (", ".join(f"{p} ({n})" for p, n in sorted(a.missing.items())) or "aucun")
            )
            lines.append(
                "      champs reçus inconnus de la correspondance : "
                + (", ".join(f"{p} ({n})" for p, n in sorted(a.unknown.items())) or "aucun")
            )
            for issue, n in sorted(a.issues.items()):
                lines.append(f"      anomalie : {issue} ({n})")
            for what, n in sorted(a.unavailable.items(), key=lambda kv: (-kv[1], kv[0]))[:12]:
                lines.append(f"      valeur non disponible : {what} : {n}")
            if len(a.unavailable) > 12:
                lines.append(
                    f"      ... et {len(a.unavailable) - 12} autre(s) type(s) de valeur non disponible"
                )
        return "\n".join(lines)
