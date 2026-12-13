"""Options engines v1 of the FederGEX channels (spec 4.1 Options Intelligence, 4.2 Gamma Dynamics, 4.3
Greeks Intelligence): the three engines of each channel, snapshot by snapshot and minute by minute.

Fed with the observations of the channel monitors in receipt order, live or from the archive alike
(docs/formulas/options_v1.md):

* a usable snapshot (verdict FRAIS or INCHANGE) received during the regular session goes to the three
  engines: the facts they confirm (crossings, levels moved, signs, extremes moved, unusual pulses) are
  events known at its receipt;
* each minute of the regular session is closed once its end has passed (a later observation, or the end
  of an ES bar in the common replay): the value of every measure at its end, from the last usable
  snapshot received before it if that one is not older than the maximum age; the rank of its changes
  and of its levels among the previous sessions of the channel; an event when a change becomes
  significant or a level unusual;
* the day profile, at the end of the session or of the stream: the reference of the next sessions.

A minute is never computed from a stale snapshot nor from anything received after its end. The minutes
of a session before its first observation are not closed: the channel was not followed then. Pure: the
clock is never read; times are receipt times (PC clock) and the provider's own.
"""

from __future__ import annotations

import math
from collections import Counter, deque
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from statistics import median
from typing import Any, Final, Protocol
from zoneinfo import ZoneInfo

from fluxes.config.models import OptionsSettings
from fluxes.contracts.options import OptionsExposureSnapshot
from fluxes.core.enums import QualityStatus
from fluxes.core.errors import ContractViolationError
from fluxes.core.metrics import MetricValue
from fluxes.core.text import magnitude, signed
from fluxes.core.time import NS_PER_S, datetime_to_ns, ns_to_zone
from fluxes.core.units import Unit
from fluxes.gamma.engine import GammaDynamics
from fluxes.gamma.engine import event_kinds as gamma_kinds
from fluxes.greeks.engine import GREEKS, GreeksIntelligence
from fluxes.greeks.engine import event_kinds as greeks_kinds
from fluxes.normalization.federgex_monitor import MonitorSettings, SnapshotObservation
from fluxes.options.events import (
    EventIds,
    OptionsEvent,
    OptionsFamily,
    computed_fact,
    make_event,
    provider_fact,
    way,
)
from fluxes.options.inputs import SnapshotInput, level_text
from fluxes.options.intelligence import OptionsIntelligence
from fluxes.options.intelligence import event_kinds as options_kinds
from fluxes.options.series import (
    NOT_SIGNIFICANT,
    SIGNIFICANT,
    UNDERLYING,
    UNDETERMINED,
    UNUSUALLY_HIGH,
    UNUSUALLY_LOW,
    USUAL,
    OptionsDayProfile,
    RankKind,
    Reading,
    Reference,
    SeriesRank,
    SeriesSpec,
    horizon_name,
    rank_change,
    rank_level,
)

NS_PER_MIN: Final = 60 * NS_PER_S
STATES_KEPT: Final = 64
"""Closed minutes kept per channel: the context of an ES bar is the minute ended by the bar's end."""
ABSENT: Final = "ABSENTE"
"""No closed minute of the context channel for that time (not followed, outside the session...)."""
STALE: Final = "PERIME"
FRESH: Final = "OK"
POSITIONS: Final = ("AU_DESSUS", "AU_DESSOUS", "AU_NIVEAU")
"""Spot against a level: above, below, on it."""
BETWEEN: Final = ("AU_DESSUS_DES_DEUX", "AU_DESSOUS_DES_DEUX", "ENTRE_LES_DEUX")
"""Spot against the two major levels."""
SIGNS: Final = ("POSITIF", "NEGATIF", "NUL")
VARIATIONS: Final = ("HAUSSE_SIGNIFICATIVE", "BAISSE_SIGNIFICATIVE")
"""Significant change of the net GEX (volume) over the first horizon; else NON_SIGNIFICATIVE."""

Context = tuple[tuple[str, str], ...]


def context_dimensions(settings: OptionsSettings) -> tuple[str, ...]:
    """Conditions of the context channel attached to each ES observation of the common replay."""
    first = horizon_name(settings.horizons_minutes[0])
    return (
        "options_fraicheur",
        "options_spot_zero_gamma",
        "options_niveaux_majeurs",
        "options_gex_vol",
        "options_gex_oi",
        "options_dex",
        "options_vanna",
        "options_charm",
        f"options_variation_gex_vol_{first}",
    )


def context_values(settings: OptionsSettings) -> dict[str, frozenset[str]]:
    """Every known value each condition of :func:`context_dimensions` can take (INDETERMINE aside)."""
    names = context_dimensions(settings)
    values = (
        frozenset({FRESH, STALE, ABSENT}),
        frozenset(POSITIONS),
        frozenset(BETWEEN),
        *(frozenset(SIGNS) for _ in range(5)),
        frozenset({NOT_SIGNIFICANT, *VARIATIONS}),
    )
    return dict(zip(names, values, strict=True))


def event_kinds(settings: OptionsSettings) -> dict[str, dict[str, frozenset[str]]]:
    """Per engine (``options``, ``gamma``, ``greeks``), every kind of event it can give on a channel, with
    the sens each can carry (empty: none): the facts of the snapshots (crossings, levels moved, signs,
    extremes moved, pulses) and those of the minutes (significant changes over each horizon, unusual levels
    on each side). What a confluence may name (protocol ``confluences_v2``): nothing else is ever emitted."""
    ways = frozenset({"HAUSSE", "BAISSE"})
    out: dict[str, dict[str, frozenset[str]]] = {
        OptionsIntelligence.engine: options_kinds(),
        GammaDynamics.engine: gamma_kinds(),
        GreeksIntelligence.engine: greeks_kinds(),
    }
    horizons = (
        *(horizon_name(m) for m in settings.horizons_minutes),
        *((horizon_name(None),) if settings.since_open else ()),
    )
    for engine in (OptionsIntelligence, GammaDynamics, GreeksIntelligence):
        for spec in engine.series:
            if not spec.code:
                continue
            kinds = out[spec.engine]
            if spec.rank is RankKind.VARIATION:
                for horizon in horizons:
                    kinds[f"{OptionsFamily.VARIATION.value}_{spec.code}_{horizon.upper()}"] = ways
            elif spec.rank is RankKind.NIVEAU:
                for side in sorted(spec.sides):
                    code = "HAUT" if side == UNUSUALLY_HIGH else "BAS"
                    kinds[f"{OptionsFamily.INHABITUEL.value}_{spec.code}_{code}"] = frozenset()
    return out


def absent_context(names: Sequence[str]) -> Context:
    return ((names[0], ABSENT), *((name, UNDETERMINED) for name in names[1:]))


def cadence_stats(values: Sequence[float]) -> dict[str, float]:
    """Count, median and 90th percentile (nearest rank) of intervals in seconds."""
    if not values:
        return {"n": 0.0}
    ordered = sorted(values)
    rank = max(1, math.ceil(0.9 * len(ordered)))
    return {
        "n": float(len(ordered)),
        "mediane_s": round(float(median(ordered)), 3),
        "p90_s": round(ordered[rank - 1], 3),
    }


# ======================================================================================= records
@dataclass(frozen=True, slots=True)
class OptionsState:
    """Everything known about one channel at the end of one minute of the regular session."""

    channel: str
    trading_day: date
    minute: int
    start_ns: int
    end_ns: int
    stale: str | None
    """Why the minute has no usable snapshot; None when it has one."""
    snapshot_ref: str | None
    snapshot_at_ns: int | None
    """Receipt time of the snapshot the values come from."""
    readings: Mapping[str, Reading]
    ranks: tuple[SeriesRank, ...]
    details: Mapping[str, Mapping[str, Any]]
    """Per engine: where the measures were taken (strikes, pulses, block ages...)."""
    context: Context

    @property
    def fresh(self) -> bool:
        return self.stale is None


@dataclass(frozen=True, slots=True)
class OptionsStep:
    """What one observation (or the end of an ES bar) made known."""

    events: tuple[OptionsEvent, ...] = ()
    states: tuple[OptionsState, ...] = ()
    closed_days: tuple[OptionsDayProfile, ...] = ()
    ignored: str | None = None
    """Why the observation's snapshot was not given to the engines."""

    def __add__(self, other: OptionsStep) -> OptionsStep:
        return OptionsStep(
            self.events + other.events,
            self.states + other.states,
            self.closed_days + other.closed_days,
            self.ignored or other.ignored,
        )


@dataclass(slots=True)
class OptionsTotals:
    observations: int = 0
    usable: int = 0
    """Snapshots given to the engines (verdict FRAIS or INCHANGE, regular session)."""
    ignored: Counter[str] = field(default_factory=Counter)
    gaps: int = 0
    """Holes longer than the maximum age between two usable snapshots of a session."""
    days: int = 0
    minutes: int = 0
    fresh_minutes: int = 0
    ranks: Counter[tuple[str, str]] = field(default_factory=Counter)
    """(VARIATION or NIVEAU, label) -> count, every minute."""
    events: Counter[tuple[str, str]] = field(default_factory=Counter)
    """(engine, kind) -> count."""
    history_sessions: int | None = None
    """Previous sessions in the reference of the first session read."""
    cadence: dict[str, list[float]] = field(default_factory=dict)
    """Family (gamma, delta, vanna, charm) -> seconds between two updates (provider time), every day read."""
    ages: dict[str, list[float]] = field(default_factory=dict)
    """Greek block -> its age at receipt in seconds, every day read."""


class _Engine(Protocol):
    engine: str
    series: tuple[SeriesSpec, ...]

    def open_day(self, reference: Reference) -> None: ...

    def gap(self) -> None: ...

    def on_snapshot(self, s: SnapshotInput) -> list[OptionsEvent]: ...

    def minute(self, minute: int, fresh: SnapshotInput | None, stale: str) -> dict[str, Reading]: ...

    def details(self) -> dict[str, Any]: ...


@dataclass(slots=True)
class _Day:
    day: date
    start_ns: int
    end_ns: int
    minutes: int
    reference: Reference
    next_minute: int
    """Next minute to close; the minutes before the first observation are never closed."""
    columns: dict[str, list[float | None]]
    refs: dict[str, list[str | None]]
    memory: dict[tuple[str, str], str] = field(default_factory=dict)
    """(measure, horizon or "niveau") -> last label determined since the last hole: events on changes."""


# ======================================================================================= channel
class ChannelOptions:
    """The three options engines of ONE channel, fed with its observations in receipt order."""

    def __init__(
        self,
        channel: str,
        settings: OptionsSettings,
        monitor: MonitorSettings,
        underlying: Unit,
        *,
        clock: Callable[[int], str],
        history: Iterable[OptionsDayProfile] = (),
    ) -> None:
        """``clock``: receipt time -> local clock text; ``history``: the stored day profiles."""
        self.channel = channel
        self.settings = settings
        self.monitor = monitor
        self.underlying = underlying
        self.clock = clock
        self.ids = EventIds(channel)
        self.options = OptionsIntelligence(settings, self.ids, clock)
        self.gamma = GammaDynamics(settings, self.ids, clock)
        self.greeks = GreeksIntelligence(settings, self.ids, clock, monitor.max_age_ns)
        self.engines: tuple[_Engine, ...] = (self.options, self.gamma, self.greeks)
        self.specs: tuple[SeriesSpec, ...] = tuple(spec for engine in self.engines for spec in engine.series)
        names = [spec.name for spec in self.specs]
        if len(set(names)) != len(names):
            raise ContractViolationError("deux mesures des moteurs options portent le même nom")
        self.history: dict[date, OptionsDayProfile] = {}
        for profile in history:
            if profile.channel == channel:
                known = self.history.get(profile.trading_day)
                if known is None or known.values <= profile.values:
                    self.history[profile.trading_day] = profile
        self.context_names = context_dimensions(settings)
        self.totals = OptionsTotals()
        self.states: deque[OptionsState] = deque(maxlen=STATES_KEPT)
        self._zone = ZoneInfo(monitor.session_timezone)
        self._horizons: tuple[int | None, ...] = (
            *settings.horizons_minutes,
            *((None,) if settings.since_open else ()),
        )
        self._day: _Day | None = None
        self._last: SnapshotInput | None = None
        self._seen_ns: int | None = None
        """Latest receipt time read or closed until: an earlier observation is out of order."""

    # ------------------------------------------------------------------ entry points
    def on_observation(self, obs: SnapshotObservation) -> OptionsStep:
        if obs.channel != self.channel:
            raise ContractViolationError(
                f"observation {obs.channel} donnée aux moteurs options de {self.channel}"
            )
        t = obs.ts_recv_ns
        self.totals.observations += 1
        if self._seen_ns is not None and t < self._seen_ns:
            reason = "reçue avant une réponse déjà lue (heure du PC reculée ?)"
            self.totals.ignored[reason] += 1
            return OptionsStep(ignored=reason)
        events: list[OptionsEvent] = []
        states: list[OptionsState] = []
        closed: list[OptionsDayProfile] = []
        self._close_until(t, events, states, closed)
        self._seen_ns = t
        in_session = self.monitor.in_session(t)
        if in_session:
            day = ns_to_zone(t, self.monitor.session_timezone).date()
            if self._day is None or self._day.day != day:
                if self._day is not None:
                    closed.append(self._close_day())
                self._open_day(day, t)
        ignored: str | None = None
        if obs.snapshot is None or obs.assessment.status is not QualityStatus.OK:
            ignored = f"verdict {obs.freshness.value}"
        elif not in_session:
            ignored = "hors séance régulière"
        else:
            events.extend(self._snapshot(obs.snapshot, t))
        if ignored is not None:
            self.totals.ignored[ignored] += 1
        return self._step(events, states, closed, ignored)

    def close_until(self, until_ns: int) -> OptionsStep:
        """Close the minutes ended by ``until_ns`` (and the session if it is over). The common replay calls
        it at the end of each ES bar, once every observation received before that end was read."""
        events: list[OptionsEvent] = []
        states: list[OptionsState] = []
        closed: list[OptionsDayProfile] = []
        self._close_until(until_ns, events, states, closed)
        if self._seen_ns is None or until_ns > self._seen_ns:
            self._seen_ns = until_ns
        return self._step(events, states, closed, None)

    def finish(self) -> OptionsStep:
        """End of the stream: the session under way is stored as far as its minutes were closed (the
        minute in progress is not: what followed in it was not received)."""
        if self._day is None:
            return OptionsStep()
        return OptionsStep(closed_days=(self._close_day(),))

    def state_at(self, at_ns: int) -> OptionsState | None:
        """The state of the last minute ended by ``at_ns``; None if that minute was not closed."""
        for state in reversed(self.states):
            if state.end_ns <= at_ns:
                return state if at_ns - state.end_ns < NS_PER_MIN else None
        return None

    def _step(
        self,
        events: list[OptionsEvent],
        states: list[OptionsState],
        closed: list[OptionsDayProfile],
        ignored: str | None,
    ) -> OptionsStep:
        for event in events:
            self.totals.events[(event.engine, event.kind)] += 1
        return OptionsStep(tuple(events), tuple(states), tuple(closed), ignored)

    # ------------------------------------------------------------------ snapshots
    def _snapshot(self, snapshot: OptionsExposureSnapshot, t: int) -> list[OptionsEvent]:
        day = self._day
        if day is None:  # pragma: no cover - opened above for any time of the session
            raise ContractViolationError("réponse de séance sans séance ouverte")
        self.totals.usable += 1
        last = self._last
        previous = (
            replace(last, previous=None)
            if last is not None and t - last.at_ns <= self.monitor.max_age_ns
            else None
        )
        if last is not None and previous is None:
            self.totals.gaps += 1
            for engine in self.engines:
                engine.gap()
            day.memory.clear()
        ref = snapshot.header.raw_ref or snapshot.header.event_id
        s = SnapshotInput(
            channel=self.channel,
            snapshot=snapshot,
            at_ns=t,
            ref=ref,
            minute=(t - day.start_ns) // NS_PER_MIN,
            previous=previous,
            underlying=self.underlying,
        )
        events: list[OptionsEvent] = []
        for engine in self.engines:
            events.extend(engine.on_snapshot(s))
        self._last = s
        return events

    # ------------------------------------------------------------------ days
    def _open_day(self, day: date, t: int) -> None:
        start = datetime_to_ns(datetime.combine(day, self.monitor.session_start, tzinfo=self._zone))
        end = datetime_to_ns(datetime.combine(day, self.monitor.session_end, tzinfo=self._zone))
        minutes = (end - start) // NS_PER_MIN
        previous = sorted(
            (p for d, p in self.history.items() if d < day and p.minutes == minutes),
            key=lambda p: p.trading_day,
        )[-self.settings.reference.sessions :]
        if self.totals.history_sessions is None:
            self.totals.history_sessions = len(previous)
        reference = Reference(previous, minutes, self.settings.reference.minutes)
        for engine in self.engines:
            engine.open_day(reference)
        self._day = _Day(
            day=day,
            start_ns=start,
            end_ns=end,
            minutes=minutes,
            reference=reference,
            next_minute=(t - start) // NS_PER_MIN,
            columns={spec.name: [None] * minutes for spec in self.specs},
            refs={spec.name: [None] * minutes for spec in self.specs},
        )
        self._last = None
        self.totals.days += 1

    def _close_day(self) -> OptionsDayProfile:
        day = self._day
        if day is None:  # pragma: no cover - called with a day open
            raise ContractViolationError("aucune séance ouverte")
        intervals = {
            "gamma": self.gamma.cadence,
            **{block: self.greeks.cadence[block] for block, _, _ in GREEKS},
        }
        cadence = {family: cadence_stats(values) for family, values in intervals.items()}
        for family, values in intervals.items():
            self.totals.cadence.setdefault(family, []).extend(values)
        for block, values in self.greeks.ages.items():
            self.totals.ages.setdefault(block, []).extend(values)
        profile = OptionsDayProfile(
            channel=self.channel,
            trading_day=day.day,
            minutes=day.minutes,
            series={
                name: tuple((m, v) for m, v in enumerate(column) if v is not None)
                for name, column in day.columns.items()
            },
            pulses={tracker: tuple(pairs) for tracker, pairs in self.gamma.pulses_seen.items()},
            cadence=cadence,
        )
        known = self.history.get(day.day)
        if known is None or known.values <= profile.values:
            self.history[day.day] = profile
        self._day = None
        self._last = None
        return profile

    def _close_until(
        self,
        t: int,
        events: list[OptionsEvent],
        states: list[OptionsState],
        closed: list[OptionsDayProfile],
    ) -> None:
        day = self._day
        if day is None:
            return
        while day.next_minute < day.minutes and day.start_ns + (day.next_minute + 1) * NS_PER_MIN <= t:
            state = self._close_minute(day, day.next_minute, events)
            states.append(state)
            self.states.append(state)
            day.next_minute += 1
        if t >= day.end_ns:
            closed.append(self._close_day())

    # ------------------------------------------------------------------ minutes
    def _hhmm(self, day: _Day, minute: int) -> str:
        return f"{ns_to_zone(day.start_ns + minute * NS_PER_MIN, self.monitor.session_timezone):%H:%M}"

    def _close_minute(self, day: _Day, minute: int, events: list[OptionsEvent]) -> OptionsState:
        end = day.start_ns + (minute + 1) * NS_PER_MIN
        last = self._last
        fresh: SnapshotInput | None = None
        stale: str | None
        max_age = self.monitor.max_age_ns
        if last is None:
            stale = "aucune réponse utilisable reçue dans cette séance"
        elif end - last.at_ns > max_age:
            stale = (
                f"dernière réponse utilisable reçue {(end - last.at_ns) / NS_PER_S:.0f} s avant la fin de la "
                f"minute (âge maximal {max_age / NS_PER_S:g} s)"
            )
        else:
            fresh, stale = last, None
        readings: dict[str, Reading] = {}
        details: dict[str, Mapping[str, Any]] = {}
        for engine in self.engines:
            readings.update(engine.minute(minute, fresh, stale or ""))
            details[engine.engine] = engine.details()
        for spec in self.specs:
            reading = readings.setdefault(spec.name, Reading(None, "mesure non calculée"))
            day.columns[spec.name][minute] = reading.value
            day.refs[spec.name][minute] = reading.ref
        ranks: list[SeriesRank] = []
        quantiles, minimum = self.settings.quantiles, self.settings.reference.min_values
        for spec in self.specs:
            reading = readings[spec.name]
            if spec.rank is RankKind.VARIATION:
                for horizon in self._horizons:
                    rank = self._change_rank(day, spec, minute, horizon, reading)
                    ranks.append(rank)
                    event = self._on_change(day, spec, minute, end, horizon, rank)
                    if event is not None:
                        events.append(event)
            elif spec.rank is RankKind.NIVEAU:
                rank = rank_level(
                    day.reference, spec, minute, reading.value, reading.reason, quantiles, minimum
                )
                ranks.append(rank)
                event = self._on_level(day, spec, minute, end, rank)
                if event is not None:
                    events.append(event)
        self.totals.minutes += 1
        self.totals.fresh_minutes += fresh is not None
        for rank in ranks:
            self.totals.ranks[("NIVEAU" if rank.horizon is None else "VARIATION", rank.label)] += 1
        return OptionsState(
            channel=self.channel,
            trading_day=day.day,
            minute=minute,
            start_ns=end - NS_PER_MIN,
            end_ns=end,
            stale=stale,
            snapshot_ref=None if fresh is None else fresh.ref,
            snapshot_at_ns=None if fresh is None else fresh.at_ns,
            readings=readings,
            ranks=tuple(ranks),
            details=details,
            context=self._context(readings, ranks, stale),
        )

    def _change_rank(
        self, day: _Day, spec: SeriesSpec, minute: int, horizon: int | None, reading: Reading
    ) -> SeriesRank:
        base = 0 if horizon is None else minute - horizon
        change: float | None = None
        why: str | None = None
        if base < 0:
            why = f"moins de {horizon} min depuis l'ouverture de la séance"
        elif base >= minute:
            why = "première minute de la séance"
        elif reading.value is None:
            why = reading.reason
        else:
            then = day.columns[spec.name][base]
            if then is None:
                why = f"valeur inconnue à la fin de la minute de {self._hhmm(day, base)}"
            else:
                change = reading.value - then
        return rank_change(
            day.reference,
            spec,
            minute,
            horizon,
            change,
            why,
            self.settings.quantiles,
            self.settings.reference.min_values,
            base if change is not None else None,
        )

    # ------------------------------------------------------------------ minute events
    def _format(self, spec: SeriesSpec, value: float) -> str:
        if spec.unit == UNDERLYING:
            return level_text(value)
        if spec.unit == Unit.RATIO.value:
            return f"{100 * value:.1f} %"
        if spec.unit == Unit.COUNT.value:
            return f"{value:.0f}"
        return magnitude(value)

    def _format_change(self, spec: SeriesSpec, change: float) -> str:
        if spec.unit == Unit.RATIO.value:
            return signed(change, f"{100 * change:.1f} pt")
        return signed(change, self._format(spec, change))

    def _value_fact(
        self, spec: SeriesSpec, name: str, value: float, at_ns: int, ref: str | None
    ) -> MetricValue:
        unit = spec.unit_for(self.underlying)
        if spec.provided and ref is not None:
            return provider_fact(name, value, unit, at_ns, None, ref)
        return computed_fact(name, value, unit, at_ns, (ref,) if ref else ())

    def _note(self, spec: SeriesSpec) -> str:
        if spec.engine != self.gamma.engine:
            return ""
        note = self.gamma.note(spec.name)
        return f" ; {note}" if note else ""

    def _reference_facts(self, rank: SeriesRank, at_ns: int, refs: tuple[str, ...]) -> list[MetricValue]:
        assert rank.rank is not None  # noqa: S101 - a determined label has a rank
        return [
            computed_fact("rang", rank.rank, Unit.RATIO, at_ns, refs),
            computed_fact("valeurs_de_reference", rank.reference_values, Unit.COUNT, at_ns, refs),
            computed_fact("seances_de_reference", rank.reference_sessions, Unit.COUNT, at_ns, refs),
        ]

    def _parameters(self, horizon: str | None) -> dict[str, float | int | str]:
        out: dict[str, float | int | str] = {
            "reference_sessions": self.settings.reference.sessions,
            "reference_minutes": self.settings.reference.minutes,
            "min_values": self.settings.reference.min_values,
        }
        if horizon is None:
            out["unusual_low"] = self.settings.quantiles.unusual_low
            out["unusual_high"] = self.settings.quantiles.unusual_high
        else:
            out["significant"] = self.settings.quantiles.significant
            out["horizon"] = horizon
        return out

    def _on_change(
        self, day: _Day, spec: SeriesSpec, minute: int, end: int, horizon: int | None, rank: SeriesRank
    ) -> OptionsEvent | None:
        if rank.label not in (SIGNIFICANT, NOT_SIGNIFICANT) or rank.value is None:
            return None
        way_of = way(rank.value)
        state = (
            rank.label if rank.label == NOT_SIGNIFICANT or way_of is None else f"{rank.label}_{way_of.value}"
        )
        key = (spec.name, rank.horizon or "")
        before = day.memory.get(key)
        day.memory[key] = state
        if rank.label != SIGNIFICANT or not spec.code or state == before or rank.base_minute is None:
            return None
        base = rank.base_minute
        value, then = day.columns[spec.name][minute], day.columns[spec.name][base]
        if value is None or then is None:  # pragma: no cover - a change needs both values
            return None
        ref_now, ref_then = day.refs[spec.name][minute], day.refs[spec.name][base]
        refs = tuple(r for r in (ref_then, ref_now) if r)
        span = "depuis l'ouverture" if horizon is None else f"sur {horizon} min"
        text = (
            f"variation significative du {spec.label} {span} : {self._format_change(spec, rank.value)} "
            f"(de {self._format(spec, then)} à {self._format(spec, value)}, fin de la minute de "
            f"{self._hhmm(day, base)} à celle de {self._hhmm(day, minute)}), rang {rank.rank:.2f} parmi "
            f"{rank.reference_values} variations de {rank.reference_sessions} séance(s) précédente(s) aux "
            f"mêmes heures{self._note(spec)}"
        )
        unit = spec.unit_for(self.underlying)
        facts = [
            self._value_fact(spec, spec.name, value, end, ref_now),
            self._value_fact(spec, f"{spec.name}_debut", then, end, ref_then),
            computed_fact("variation", rank.value, unit, end, refs),
            *self._reference_facts(rank, end, refs),
        ]
        return make_event(
            self.ids,
            engine=spec.engine,
            family=OptionsFamily.VARIATION,
            code=f"{spec.code}_{(rank.horizon or '').upper()}",
            at_ns=end,
            text=text,
            facts=tuple(facts),
            parameters=self._parameters(rank.horizon),
            raw_refs=refs,
            sens=way_of,
            from_minute=True,
            extra={
                "mesure": spec.name,
                "horizon": rank.horizon,
                "minute_debut": base,
                "minute": minute,
                "court": f"{spec.label} {span} {self._format_change(spec, rank.value)} "
                f"(rang {rank.rank:.2f})",
            },
        )

    def _on_level(
        self, day: _Day, spec: SeriesSpec, minute: int, end: int, rank: SeriesRank
    ) -> OptionsEvent | None:
        if rank.label not in (UNUSUALLY_LOW, USUAL, UNUSUALLY_HIGH) or rank.value is None:
            return None
        key = (spec.name, "niveau")
        before = day.memory.get(key)
        day.memory[key] = rank.label
        if rank.label not in spec.sides or not spec.code or rank.label == before:
            return None
        high = rank.label == UNUSUALLY_HIGH
        ref = day.refs[spec.name][minute]
        refs = (ref,) if ref else ()
        side = "haut" if high else "bas"
        shown = self._format(spec, rank.value)
        text = (
            f"{spec.label} inhabituellement {side} : {shown} à la fin de la minute de "
            f"{self._hhmm(day, minute)}, rang {rank.rank:.2f} parmi {rank.reference_values} valeurs de "
            f"{rank.reference_sessions} séance(s) précédente(s) aux mêmes heures{self._note(spec)}"
        )
        facts = [
            self._value_fact(spec, spec.name, rank.value, end, ref),
            *self._reference_facts(rank, end, refs),
        ]
        return make_event(
            self.ids,
            engine=spec.engine,
            family=OptionsFamily.INHABITUEL,
            code=f"{spec.code}_{'HAUT' if high else 'BAS'}",
            at_ns=end,
            text=text,
            facts=tuple(facts),
            parameters=self._parameters(None),
            raw_refs=refs,
            from_minute=True,
            extra={
                "mesure": spec.name,
                "minute": minute,
                "court": f"{spec.label} inhabituellement {side} {shown} (rang {rank.rank:.2f})",
            },
        )

    # ------------------------------------------------------------------ context
    def _context(
        self, readings: Mapping[str, Reading], ranks: Sequence[SeriesRank], stale: str | None
    ) -> Context:
        names = self.context_names
        if stale is not None:
            return ((names[0], STALE), *((name, UNDETERMINED) for name in names[1:]))
        spot = readings["spot"].value
        first = horizon_name(self.settings.horizons_minutes[0])
        variation = next((r for r in ranks if r.series == "gex_vol_net" and r.horizon == first), None)
        values = (
            FRESH,
            _position(spot, readings["zero_gamma"].value),
            _between(spot, readings["major_pos"].value, readings["major_neg"].value),
            _sign_label(readings["gex_vol_net"].value),
            _sign_label(readings["gex_oi_net"].value),
            _sign_label(readings["dex_net"].value),
            _sign_label(readings["vanna_net"].value),
            _sign_label(readings["charm_net"].value),
            _variation_label(variation),
        )
        return tuple(zip(names, values, strict=True))


def _position(spot: float | None, level: float | None) -> str:
    if spot is None or level is None:
        return UNDETERMINED
    if spot > level:
        return POSITIONS[0]
    if spot < level:
        return POSITIONS[1]
    return POSITIONS[2]


def _between(spot: float | None, first: float | None, second: float | None) -> str:
    if spot is None or first is None or second is None:
        return UNDETERMINED
    if spot > max(first, second):
        return BETWEEN[0]
    if spot < min(first, second):
        return BETWEEN[1]
    return BETWEEN[2]


def _sign_label(value: float | None) -> str:
    if value is None:
        return UNDETERMINED
    if value > 0:
        return SIGNS[0]
    if value < 0:
        return SIGNS[1]
    return SIGNS[2]


def _variation_label(rank: SeriesRank | None) -> str:
    if rank is None or rank.value is None or rank.label not in (SIGNIFICANT, NOT_SIGNIFICANT):
        return UNDETERMINED
    if rank.label == NOT_SIGNIFICANT:
        return NOT_SIGNIFICANT
    return VARIATIONS[0] if rank.value > 0 else VARIATIONS[1]


# ======================================================================================= engine
class OptionsEngine:
    """One ``ChannelOptions`` per channel, created on its first observation with its stored days."""

    def __init__(
        self,
        settings: OptionsSettings,
        monitor: MonitorSettings,
        units: Callable[[str], Unit | None],
        *,
        clock: Callable[[int], str],
        history: Callable[[str], Iterable[OptionsDayProfile]] | None = None,
    ) -> None:
        """``units``: price unit of a channel (mapping ``underlying_units``); ``history``: the stored day
        profiles of a channel."""
        self.settings = settings
        self.monitor = monitor
        self.units = units
        self.clock = clock
        self.history = history
        self.channels: dict[str, ChannelOptions] = {}
        self.context_names = context_dimensions(settings)

    def channel(self, name: str) -> ChannelOptions:
        found = self.channels.get(name)
        if found is None:
            found = self.channels[name] = ChannelOptions(
                name,
                self.settings,
                self.monitor,
                self.units(name) or Unit.UNKNOWN,
                clock=self.clock,
                history=self.history(name) if self.history is not None else (),
            )
        return found

    def on_observation(self, obs: SnapshotObservation) -> OptionsStep:
        return self.channel(obs.channel).on_observation(obs)

    def advance(self, until_ns: int) -> OptionsStep:
        """Close the minutes of every channel ended by ``until_ns``."""
        step = OptionsStep()
        for name in sorted(self.channels):
            step = step + self.channels[name].close_until(until_ns)
        return step

    def context(self, at_ns: int) -> Context:
        """Conditions of the context channel at the end of the last minute ended by ``at_ns``."""
        found = self.channels.get(self.settings.context_channel)
        state = found.state_at(at_ns) if found is not None else None
        return state.context if state is not None else absent_context(self.context_names)

    def finish(self) -> OptionsStep:
        step = OptionsStep()
        for name in sorted(self.channels):
            step = step + self.channels[name].finish()
        return step
