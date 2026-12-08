"""Checks of the options engines v1 on REAL FederGEX responses (docs/formulas/validation_options_v1.md).

``fluxes valider options`` feeds the archived responses of one or more sessions, in receipt order, to the
same freshness monitor and the same options engines as the live follow and the replay, then answers four
questions without changing anything in them:

1. timestamps: are the provider's times coherent with each other and with the receipt (PC clock)?
2. freshness: which share of the regular session had a usable value, and where are the holes?
3. regime changes: how often do the sides (spot against a provider level) and the signs (net exposures)
   change, raw (from one usable response to the next) and confirmed by the engines, and how long does a
   confirmed state last?
4. determinism: do two passes over the same responses give the same verdicts, events and minute states?

A rule is checked on every response it applies to: an order of times the provider's documentation and the
observed responses lead to expect (fetched after computed, received by the provider after computed, a
provider time that never goes back...) is A_EXAMINER as soon as it fails once, with the first examples. A
measured duration or count is INFO: described, never judged against a threshold invented for the occasion.
Nothing here is a statistical validation of the engines' events (phase 6). Pure: time is an input, nothing
is written.
"""

from __future__ import annotations

import hashlib
import math
import re
import statistics
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum
from typing import Final
from zoneinfo import ZoneInfo

from fluxes.contracts.options import OptionsExposureSnapshot
from fluxes.core.enums import Provenance, QualityStatus
from fluxes.core.time import NS_PER_MS, NS_PER_S, datetime_to_ns, ns_to_zone
from fluxes.normalization.federgex_monitor import Freshness, MonitorSettings, SnapshotObservation
from fluxes.options.engine import OptionsState, OptionsStep
from fluxes.options.events import OptionsEvent, OptionsFamily
from fluxes.options.inputs import number, side, sign

FORMULA_ID: Final = "validation_options_v1"
EXAMPLES: Final = 5
"""Examples kept per rule that failed (the first ones, in receipt order)."""

LEVELS: Final = (
    ("ZERO_GAMMA", "gamma.zero_gamma"),
    ("MAJEUR_POSITIF", "gamma.major_positive_vol"),
    ("MAJEUR_NEGATIF", "gamma.major_negative_vol"),
)
"""Provider levels whose crossing by the spot the options engine 4.1 announces (same codes)."""
SIGNS: Final = (("GEX_VOL", "gamma.net_gex_vol"), ("GEX_OI", "gamma.net_gex_oi"))
"""Net exposures whose sign change the options engine 4.1 announces (same codes)."""
GREEK_SIGNS: Final = (("delta", "DEX"), ("vanna", "VANNA"), ("charm", "CHARM"))
"""Greek blocks whose net sign change the Greeks engine 4.3 announces (block, code)."""
_SIDE: Final = {1: "AU_DESSUS", -1: "AU_DESSOUS"}
_SIGN: Final = {1: "POSITIF", -1: "NEGATIF"}

TOPICS: Final = ("horodatages", "fraicheur", "regimes", "evenements", "determinisme")
_NUMBER: Final = re.compile(r"-?\d+(?:[.,]\d+)?")


def reason_key(reason: str) -> str:
    """A reason with its numbers replaced by #, so that the same cause is counted once."""
    return _NUMBER.sub("#", reason)[:160]


class CheckStatus(StrEnum):
    OK = "OK"
    """The rule held for every response it applies to."""
    A_EXAMINER = "A_EXAMINER"
    """The rule failed at least once: the examples say where to look. Nothing is invalidated by it alone."""
    INFO = "INFO"
    """A measure, described, never judged."""
    NON_MESURABLE = "NON_MESURABLE"
    """Nothing the rule or the measure applies to (no response, no value)."""


@dataclass(frozen=True, slots=True)
class Check:
    channel: str
    """FederGEX channel, or ``tous`` for a check of the whole run."""
    topic: str
    code: str
    """Stable identifier of the check (docs/formulas/validation_options_v1.md)."""
    status: CheckStatus
    value: str
    detail: str
    examples: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Spread:
    """Minimum, median, 90th percentile (nearest rank) and maximum of a list of measures."""

    n: int
    low: float | None = None
    median: float | None = None
    p90: float | None = None
    high: float | None = None


def spread(values: Iterable[float]) -> Spread:
    ordered = sorted(values)
    if not ordered:
        return Spread(0)
    rank = max(1, math.ceil(0.9 * len(ordered)))
    return Spread(len(ordered), ordered[0], float(statistics.median(ordered)), ordered[rank - 1], ordered[-1])


def _number_text(value: float, digits: int) -> str:
    text = f"{value:,.{digits}f}".replace(",", " ")
    return text.replace(".", ",") if digits else text


def spread_text(s: Spread, unit: str, digits: int = 0) -> str:
    if not s.n or s.low is None or s.median is None or s.p90 is None or s.high is None:
        return "aucune mesure"
    return (
        f"min {_number_text(s.low, digits)} {unit}, médiane {_number_text(s.median, digits)} {unit}, "
        f"90 % sous {_number_text(s.p90, digits)} {unit}, max {_number_text(s.high, digits)} {unit} "
        f"({s.n} mesure(s))"
    )


@dataclass(slots=True)
class _Rule:
    """A rule checked on every item it applies to (a response, a Greek block, a pulse level), with the first
    examples of its failures."""

    counted: str = "réponse(s) vérifiée(s)"
    checked: int = 0
    failed: int = 0
    examples: list[str] = field(default_factory=list)

    def check(self, ok: bool) -> bool:
        """Count one response; True when it failed and an example of it is still wanted (``example``)."""
        self.checked += 1
        if ok:
            return False
        self.failed += 1
        return len(self.examples) < EXAMPLES

    def example(self, text: str) -> None:
        self.examples.append(text)

    def result(self, channel: str, topic: str, code: str, detail: str) -> Check:
        if not self.checked:
            return Check(channel, topic, code, CheckStatus.NON_MESURABLE, "rien à vérifier", detail)
        status = CheckStatus.A_EXAMINER if self.failed else CheckStatus.OK
        return Check(
            channel,
            topic,
            code,
            status,
            f"{self.failed} écart(s) sur {self.checked} {self.counted}",
            detail,
            tuple(self.examples),
        )


# ================================================================================ records
@dataclass(frozen=True, slots=True)
class Hole:
    """A stretch of the regular session without a usable response of a channel, longer than the maximum
    age of a snapshot (config/sources/federgex.yaml): the engines have no fresh value during it."""

    channel: str
    day: date
    start_ns: int
    """Receipt of the last usable response before it, or the opening of the session."""
    end_ns: int
    """Receipt of the next usable response, or the close of the session."""
    seen: str
    """What was received in between (verdicts), or ``aucune réponse archivée``."""

    @property
    def seconds(self) -> float:
        return (self.end_ns - self.start_ns) / NS_PER_S


@dataclass(frozen=True, slots=True)
class RegimeChange:
    """A side or sign change confirmed by an engine (its event), with the time since the previous one."""

    channel: str
    series: str
    """CROISEMENT_<level> or SIGNE_<measure>: the event code without the new state."""
    state: str
    """New state: AU_DESSUS / AU_DESSOUS (spot against the level), POSITIF / NEGATIF (sign)."""
    at_ns: int
    """Receipt time of the confirming response (PC clock), as the event."""
    previous_ns: int | None
    """Time of the previous confirmed change of the same series and day; None for the first one."""
    event_id: str

    @property
    def held_seconds(self) -> float | None:
        """How long the previous confirmed state lasted (None for the first change of a day)."""
        return None if self.previous_ns is None else (self.at_ns - self.previous_ns) / NS_PER_S


def regime_series(event: OptionsEvent) -> tuple[str, str] | None:
    """(series, new state) of a crossing or sign event; None for any other event."""
    if event.family is OptionsFamily.CROISEMENT:
        state = "AU_DESSUS" if event.sens is not None and event.sens.value == "HAUSSE" else "AU_DESSOUS"
        return f"CROISEMENT_{event.code}", state
    if event.family is OptionsFamily.SIGNE:
        base, _, new = event.code.rpartition("_")
        if base and new in ("POSITIF", "NEGATIF"):
            return f"SIGNE_{base}", new
    return None


def raw_states(snapshot: OptionsExposureSnapshot) -> dict[str, str | None]:
    """The side of the spot against each provider level and the sign of each net exposure in ONE response,
    with the codes of the engines' events. None where a value is missing (the series is interrupted)."""
    metrics = snapshot.metrics
    spot, _ = number(metrics, "underlying.spot")
    out: dict[str, str | None] = {}
    for code, name in LEVELS:
        where = side(spot, number(metrics, name)[0])
        out[f"CROISEMENT_{code}"] = None if where is None else _SIDE[where]
    for code, name in SIGNS:
        s = sign(number(metrics, name)[0])
        out[f"SIGNE_{code}"] = None if s is None else _SIGN[s]
    for block, code in GREEK_SIGNS:
        greek = snapshot.greeks.get(block)
        s = sign(number(greek.summary, "net")[0]) if greek is not None else None
        out[f"SIGNE_{code}"] = None if s is None else _SIGN[s]
    return out


# ================================================================================ one channel
@dataclass(slots=True)
class _Day:
    day: date
    open_ns: int
    close_ns: int
    last_usable_ns: int | None = None
    seen_since: Counter[str] = field(default_factory=Counter)
    """Verdicts received since the last usable response (what fills a hole)."""
    first_usable_ns: int | None = None


class _Channel:
    def __init__(self, channel: str, monitor: MonitorSettings, clock: Callable[[int], str]) -> None:
        self.channel = channel
        self.monitor = monitor
        self.clock = clock
        self.zone = ZoneInfo(monitor.session_timezone)
        self.responses = 0
        self.invalid: Counter[str] = Counter()
        self.verdicts: Counter[str] = Counter()
        """Verdicts of the responses received during the regular session."""
        self.outside = 0
        self.stale_reasons: Counter[str] = Counter()
        # ---- timestamps
        self.source_present = _Rule()
        self.fetched_after_source = _Rule()
        self.received_after_source = _Rule()
        self.received_after_fetched = _Rule()
        self.source_forward = _Rule()
        self.session_id = _Rule()
        self.greek_source_before_snapshot = _Rule("bloc(s) Greek vérifié(s)")
        self.greek_received_after_source = _Rule("bloc(s) Greek vérifié(s)")
        self.greek_forward = _Rule("bloc(s) Greek vérifié(s)")
        self.pulse_before_snapshot = _Rule("niveau(x) Flow ou Build vérifié(s)")
        self.repeated_source = 0
        self.fetch_ms: list[float] = []
        self.receipt_ms: list[float] = []
        self.age_ms: list[float] = []
        self.age_minus_fetch_ms: list[float] = []
        self.source_step_s: list[float] = []
        self.greek_lag_s: dict[str, list[float]] = {}
        self.pulse_ahead_ms: list[float] = []
        self._last_source: int | None = None
        self._last_greek: dict[str, int] = {}
        # ---- freshness
        self.days: dict[date, _Day] = {}
        self._current: _Day | None = None
        self.holes: list[Hole] = []
        self.content_step_s: list[float] = []
        self._last_content_ns: int | None = None
        self.spot_move: list[float] = []
        self._last_spot: float | None = None
        self.minutes = 0
        self.fresh_minutes = 0
        self.minute_reasons: Counter[str] = Counter()
        # ---- regimes
        self.raw_flips: Counter[str] = Counter()
        self.raw_seen: Counter[str] = Counter()
        self._raw: dict[str, str] = {}
        self.changes: list[RegimeChange] = []
        self._last_change: dict[tuple[str, date], int] = {}
        self.events: Counter[tuple[str, str]] = Counter()

    # ------------------------------------------------------------------ helpers
    def _at(self, ns: int) -> str:
        return self.clock(ns)

    def _session(self, day: date) -> tuple[int, int]:
        open_ = datetime.combine(day, self.monitor.session_start, tzinfo=self.zone)
        close = datetime.combine(day, self.monitor.session_end, tzinfo=self.zone)
        return datetime_to_ns(open_), datetime_to_ns(close)

    def _day(self, at_ns: int) -> _Day:
        day = ns_to_zone(at_ns, self.monitor.session_timezone).date()
        if self._current is None or self._current.day != day:
            if self._current is not None:
                self._close_day(self._current, None)
            found = self.days.get(day)
            if found is None:
                open_ns, close_ns = self._session(day)
                found = self.days[day] = _Day(day, open_ns, close_ns)
            self._current = found
            self._raw.clear()
            self._last_spot = None
            self._last_content_ns = None
        return self._current

    def _hole(self, day: _Day, start_ns: int, end_ns: int) -> None:
        if end_ns - start_ns > self.monitor.max_age_ns:
            seen = ", ".join(f"{name} {n}" for name, n in sorted(day.seen_since.items()))
            self.holes.append(
                Hole(self.channel, day.day, start_ns, end_ns, seen or "aucune réponse archivée")
            )
            self._raw.clear()  # what changed during the hole was not observed
            self._last_spot = None
            self._last_content_ns = None

    def _close_day(self, day: _Day, end_ns: int | None) -> None:
        """The end of a session read: the hole up to its close (or to the end of the archive)."""
        stop = day.close_ns if end_ns is None else min(end_ns, day.close_ns)
        start = day.last_usable_ns if day.last_usable_ns is not None else day.open_ns
        if stop > start:
            self._hole(day, start, stop)
        day.seen_since.clear()

    # ------------------------------------------------------------------ observations
    def add(self, obs: SnapshotObservation) -> None:
        self.responses += 1
        at = obs.ts_recv_ns
        in_session = self.monitor.in_session(at)
        snapshot = obs.snapshot
        if snapshot is None:
            self.invalid[obs.error or "réponse illisible"] += 1
        else:
            self._times(snapshot, at, in_session)
        if not in_session:
            self.outside += 1
            return
        day = self._day(at)
        self.verdicts[obs.freshness.value] += 1
        usable = snapshot is not None and obs.assessment.status is QualityStatus.OK
        if not usable:
            day.seen_since[obs.freshness.value] += 1
            for reason in obs.assessment.reasons:
                self.stale_reasons[reason_key(reason)] += 1
            return
        assert snapshot is not None  # noqa: S101 - usable implies a snapshot
        previous = day.last_usable_ns if day.last_usable_ns is not None else day.open_ns
        self._hole(day, previous, at)
        day.last_usable_ns = at
        day.seen_since.clear()
        if day.first_usable_ns is None:
            day.first_usable_ns = at
        if obs.freshness is Freshness.FRAIS:
            if self._last_content_ns is not None:
                self.content_step_s.append((at - self._last_content_ns) / NS_PER_S)
            self._last_content_ns = at
        spot, _ = number(snapshot.metrics, "underlying.spot")
        if spot is not None and self._last_spot is not None:
            self.spot_move.append(abs(spot - self._last_spot))
        self._last_spot = spot
        for series, state in raw_states(snapshot).items():
            if state is None:
                self._raw.pop(series, None)
                continue
            self.raw_seen[series] += 1
            before = self._raw.get(series)
            if before is not None and before != state:
                self.raw_flips[series] += 1
            self._raw[series] = state

    def _times(self, snapshot: OptionsExposureSnapshot, at: int, in_session: bool) -> None:
        source = snapshot.header.ts_source_ns
        fetched = snapshot.fetched_at_ns
        label = self._at(at)
        if self.source_present.check(source is not None):
            self.source_present.example(f"{label} : timestamp absent ou invalide")
        if source is None:
            return
        if fetched is not None:
            gap = fetched - source
            if self.fetched_after_source.check(gap >= 0):
                self.fetched_after_source.example(f"{label} : fetchedAt {gap / NS_PER_MS:+.0f} ms")
            self.fetch_ms.append(gap / NS_PER_MS)
            late = at - fetched
            if self.received_after_fetched.check(late >= 0):
                self.received_after_fetched.example(
                    f"{label} : reçue {late / NS_PER_MS:+.0f} ms après fetchedAt"
                )
            if snapshot.provider_age_ms is not None:
                self.age_minus_fetch_ms.append(snapshot.provider_age_ms - gap / NS_PER_MS)
        receipt = at - source
        if self.received_after_source.check(receipt >= 0):
            self.received_after_source.example(
                f"{label} : reçue {receipt / NS_PER_MS:+.0f} ms après timestamp"
            )
        self.receipt_ms.append(receipt / NS_PER_MS)
        if snapshot.provider_age_ms is not None:
            self.age_ms.append(float(snapshot.provider_age_ms))
        last = self._last_source
        if last is not None:
            if self.source_forward.check(source >= last):
                self.source_forward.example(
                    f"{label} : timestamp recule de {(last - source) / NS_PER_MS:.0f} ms"
                )
            if source == last:
                self.repeated_source += 1
            elif source > last:
                self.source_step_s.append((source - last) / NS_PER_S)
        self._last_source = source
        if self.monitor.in_session(source):
            expected = ns_to_zone(source, self.monitor.session_timezone).date().isoformat()
            got = snapshot.session_id
            if self.session_id.check(got == expected):
                self.session_id.example(f"{label} : session_id {got!r}, attendu {expected}")
        for name in sorted(snapshot.greeks):
            self._greek_times(
                name,
                snapshot.greeks[name].ts_source_ns,
                snapshot.greeks[name].ts_provider_recv_ns,
                source,
                label,
                in_session,
            )
        for tracker in (snapshot.flow, snapshot.build):
            if tracker is None:
                continue
            for level in tracker.levels:
                metric = level.metrics.get("last_pulse_time")
                if (
                    not level.has_price
                    or metric is None
                    or metric.provenance is not Provenance.SOURCE_PROVIDED
                    or not isinstance(metric.value, int)
                ):
                    continue
                ahead = metric.value - source
                if self.pulse_before_snapshot.check(ahead <= 0):
                    self.pulse_before_snapshot.example(
                        f"{label} : {tracker.kind} {level.price:g} lastPulseTime {ahead / NS_PER_MS:+.0f} ms "
                        "après timestamp"
                    )
                if ahead > 0:
                    self.pulse_ahead_ms.append(ahead / NS_PER_MS)

    def _greek_times(
        self, name: str, g_source: int | None, g_recv: int | None, source: int, label: str, in_session: bool
    ) -> None:
        if g_source is None:
            return
        if self.greek_source_before_snapshot.check(g_source <= source):
            self.greek_source_before_snapshot.example(
                f"{label} : {name}.sourceTimestamp {(g_source - source) / NS_PER_MS:+.0f} ms après timestamp"
            )
        if in_session:
            self.greek_lag_s.setdefault(name, []).append((source - g_source) / NS_PER_S)
        if g_recv is not None and self.greek_received_after_source.check(g_recv >= g_source):
            self.greek_received_after_source.example(
                f"{label} : {name}.receivedAt {(g_recv - g_source) / NS_PER_MS:+.0f} ms après sourceTimestamp"
            )
        before = self._last_greek.get(name)
        if before is not None and self.greek_forward.check(g_source >= before):
            self.greek_forward.example(
                f"{label} : {name}.sourceTimestamp recule de {(before - g_source) / NS_PER_MS:.0f} ms"
            )
        self._last_greek[name] = g_source

    # ------------------------------------------------------------------ engines
    def on_state(self, state: OptionsState) -> None:
        self.minutes += 1
        if state.fresh:
            self.fresh_minutes += 1
        else:
            self.minute_reasons[reason_key(state.stale or "?")] += 1

    def on_event(self, event: OptionsEvent) -> None:
        self.events[(event.engine, event.kind)] += 1
        found = regime_series(event)
        if found is None:
            return
        series, state = found
        day = ns_to_zone(event.at_ns, self.monitor.session_timezone).date()
        previous = self._last_change.get((series, day))
        self.changes.append(RegimeChange(self.channel, series, state, event.at_ns, previous, event.event_id))
        self._last_change[(series, day)] = event.at_ns

    def finish(self, end_ns: int | None) -> None:
        if self._current is not None:
            self._close_day(self._current, end_ns)
            self._current = None

    # ------------------------------------------------------------------ checks
    def checks(self) -> list[Check]:
        return [*self._timestamps(), *self._freshness(), *self._regimes()]

    def _info(self, topic: str, code: str, value: str, detail: str) -> Check:
        return Check(self.channel, topic, code, CheckStatus.INFO, value, detail)

    def _timestamps(self) -> list[Check]:
        ch, t = self.channel, "horodatages"
        out = [
            self.source_present.result(ch, t, "timestamp_present", "heure du snapshot (timestamp) lisible"),
            self.fetched_after_source.result(
                ch, t, "fetchedAt_apres_timestamp", "le système d'API récupère le snapshot après son calcul"
            ),
            self._info(
                t,
                "fetchedAt_moins_timestamp",
                spread_text(spread(self.fetch_ms), "ms"),
                "délai entre le calcul du snapshot et sa récupération (horloges du fournisseur)",
            ),
            self.received_after_source.result(
                ch,
                t,
                "reception_apres_timestamp",
                "reçue par FLUXES après l'heure du snapshot ; un écart négatif vient d'une horloge du PC en "
                "retard sur celle du fournisseur",
            ),
            self._info(
                t,
                "reception_moins_timestamp",
                spread_text(spread(self.receipt_ms), "ms"),
                "réception (heure du PC) - heure du snapshot : transport, attente du sondage et décalage de "
                "l'horloge du PC mêlés",
            ),
            self.received_after_fetched.result(
                ch,
                t,
                "reception_apres_fetchedAt",
                "reçue par FLUXES après la récupération par le système d'API",
            ),
            self._info(t, "age_ms", spread_text(spread(self.age_ms), "ms"), "âge annoncé par le fournisseur"),
            self._info(
                t,
                "age_ms_moins_fetchedAt",
                spread_text(spread(self.age_minus_fetch_ms), "ms"),
                "age_ms - (fetchedAt - timestamp) : nul partout si age_ms mesure ce délai, sinon age_ms "
                "mesure autre chose (sens non documenté)",
            ),
            self.source_forward.result(
                ch, t, "timestamp_ne_recule_pas", "l'heure du snapshot ne recule jamais"
            ),
            self._info(
                t,
                "timestamp_repete",
                f"{self.repeated_source} réponse(s) avec le même timestamp que la précédente",
                "le même snapshot servi deux fois (pas recalculé entre deux sondages)",
            ),
            self._info(
                t,
                "cadence_timestamp",
                spread_text(spread(self.source_step_s), "s", 1),
                "écart entre deux heures de snapshot successives (bornée par le sondage de FLUXES)",
            ),
            self.session_id.result(
                ch, t, "session_id_egal_date", "session_id = date New York du snapshot (séance régulière)"
            ),
            self.greek_source_before_snapshot.result(
                ch,
                t,
                "greeks_avant_snapshot",
                "l'heure source de chaque bloc Greek précède celle du snapshot",
            ),
            self.greek_received_after_source.result(
                ch, t, "greeks_recus_apres_calcul", "receivedAt de chaque bloc Greek suit son sourceTimestamp"
            ),
            self.greek_forward.result(
                ch, t, "greeks_ne_reculent_pas", "l'heure source de chaque bloc Greek ne recule jamais"
            ),
        ]
        out.extend(
            self._info(
                t,
                f"retard_greeks_{name}",
                spread_text(spread(lags), "s", 1),
                f"timestamp - sourceTimestamp du bloc {name} (séance régulière)",
            )
            for name, lags in sorted(self.greek_lag_s.items())
        )
        out.append(
            self.pulse_before_snapshot.result(
                ch,
                t,
                "impulsions_avant_snapshot",
                "la dernière impulsion de chaque niveau Flow et Build (lastPulseTime) précède le snapshot",
            )
        )
        if self.pulse_ahead_ms:
            out.append(
                self._info(
                    t,
                    "impulsions_apres_snapshot",
                    spread_text(spread(self.pulse_ahead_ms), "ms"),
                    "avance de lastPulseTime sur timestamp, quand il y en a une",
                )
            )
        return out

    def _freshness(self) -> list[Check]:
        t = "fraicheur"
        max_age = f"{self.monitor.max_age_ns / NS_PER_S:g} s"
        total = sum(self.verdicts.values())
        usable = self.verdicts.get("FRAIS", 0) + self.verdicts.get("INCHANGE", 0)
        verdicts = ", ".join(f"{name} {n}" for name, n in sorted(self.verdicts.items()))
        out = [
            Check(
                self.channel,
                t,
                "verdicts_seance",
                CheckStatus.INFO if total else CheckStatus.NON_MESURABLE,
                f"{verdicts} ({_number_text(100 * usable / total, 1)} % utilisables)"
                if total
                else "aucune réponse en séance",
                f"verdicts du moniteur pendant la séance régulière ; hors séance : {self.outside} "
                f"réponse(s) ; illisibles : {sum(self.invalid.values())}",
            )
        ]
        if self.stale_reasons:
            top = " ; ".join(f"{reason} ({n})" for reason, n in self.stale_reasons.most_common(4))
            out.append(
                self._info(t, "raisons_non_utilisables", top, "causes des réponses non utilisables en séance")
            )
        longest = max(self.holes, key=lambda h: h.seconds, default=None)
        where = (
            f", le plus long {longest.seconds:.0f} s de {self.clock(longest.start_ns)} "
            f"à {self.clock(longest.end_ns)}"
            if longest is not None
            else ""
        )
        out.append(
            self._info(
                t,
                "trous",
                f"{len(self.holes)} trou(s) de plus de {max_age}{where}",
                "séance régulière sans réponse utilisable plus longtemps que l'âge maximal d'un snapshot, "
                "début et fin de séance compris (détail : fichier des trous)",
            )
        )
        for day in sorted(self.days.values(), key=lambda d: d.day):
            first = "aucune" if day.first_usable_ns is None else self.clock(day.first_usable_ns)
            last = "aucune" if day.last_usable_ns is None else self.clock(day.last_usable_ns)
            out.append(
                self._info(
                    t,
                    f"couverture_{day.day.isoformat()}",
                    f"première réponse utilisable {first}, dernière {last}",
                    f"séance du {day.day.isoformat()}",
                )
            )
        others = " ; ".join(f"{reason} ({n})" for reason, n in self.minute_reasons.most_common(3))
        out.append(
            Check(
                self.channel,
                t,
                "minutes_fraiches",
                CheckStatus.INFO if self.minutes else CheckStatus.NON_MESURABLE,
                f"{self.fresh_minutes} sur {self.minutes} minute(s) fermée(s)"
                + (
                    f" ({_number_text(100 * self.fresh_minutes / self.minutes, 1)} %)" if self.minutes else ""
                ),
                f"minutes de séance dont la valeur vient d'une réponse utilisable de moins de {max_age}"
                + (f" ; sinon : {others}" if others else ""),
            )
        )
        out.append(
            self._info(
                t,
                "contenu_nouveau",
                spread_text(spread(self.content_step_s), "s", 1),
                "écart entre deux réponses au contenu nouveau (verdict FRAIS) en séance",
            )
        )
        out.append(
            self._info(
                t,
                "mouvement_spot",
                spread_text(spread(self.spot_move), "pt", 2),
                "variation absolue du spot d'une réponse utilisable à la suivante (échelle du canal)",
            )
        )
        return out

    def _regimes(self) -> list[Check]:
        out: list[Check] = []
        for name in sorted(set(self.raw_seen) | {c.series for c in self.changes}):
            confirmed = [c for c in self.changes if c.series == name]
            held = [h / 60 for c in confirmed if (h := c.held_seconds) is not None]
            days = {ns_to_zone(c.at_ns, self.monitor.session_timezone).date() for c in confirmed}
            value = (
                f"{self.raw_flips.get(name, 0)} changement(s) brut(s) sur {self.raw_seen.get(name, 0)} "
                f"réponse(s) utilisable(s), {len(confirmed)} confirmé(s)"
                + (f" sur {len(days)} séance(s)" if confirmed else "")
            )
            detail = "durée d'un état confirmé entre deux changements : " + spread_text(
                spread(held), "min", 1
            )
            out.append(self._info("regimes", name, value, detail))
        return out


# ================================================================================ whole run
class OptionsValidation:
    """Feed it every observation of every channel in receipt order (``on_observation``) and what the options
    engines made of it (``on_step``); ``finish`` closes the sessions, then ``checks``, ``holes`` and
    ``changes`` give the results."""

    def __init__(self, monitor: MonitorSettings, clock: Callable[[int], str]) -> None:
        self.monitor = monitor
        self.clock = clock
        self.channels: dict[str, _Channel] = {}
        self.last_ns: int | None = None

    def _channel(self, name: str) -> _Channel:
        found = self.channels.get(name)
        if found is None:
            found = self.channels[name] = _Channel(name, self.monitor, self.clock)
        return found

    def on_observation(self, obs: SnapshotObservation) -> None:
        self._channel(obs.channel).add(obs)
        self.last_ns = obs.ts_recv_ns if self.last_ns is None else max(self.last_ns, obs.ts_recv_ns)

    def on_step(self, step: OptionsStep) -> None:
        for state in step.states:
            self._channel(state.channel).on_state(state)
        for event in step.events:
            self._channel(event.channel).on_event(event)

    def finish(self) -> None:
        for channel in self.channels.values():
            channel.finish(self.last_ns)

    def checks(self, determinism: Check | None = None) -> list[Check]:
        out = [check for name in sorted(self.channels) for check in self.channels[name].checks()]
        for name in sorted(self.channels):
            events = self.channels[name].events
            if events:
                text = ", ".join(f"{kind} {n}" for (_, kind), n in sorted(events.items()))
                out.append(
                    Check(
                        name,
                        "evenements",
                        "evenements",
                        CheckStatus.INFO,
                        text,
                        "événements des moteurs options v1 sur ces réponses (NON VALIDÉS STATISTIQUEMENT)",
                    )
                )
        if determinism is not None:
            out.append(determinism)
        return out

    def holes(self) -> list[Hole]:
        return sorted(
            (h for c in self.channels.values() for h in c.holes), key=lambda h: (h.start_ns, h.channel)
        )

    def changes(self) -> list[RegimeChange]:
        return sorted(
            (c for ch in self.channels.values() for c in ch.changes),
            key=lambda c: (c.at_ns, c.channel, c.series),
        )


# ================================================================================ determinism
class RunDigest:
    """Fingerprint of everything a pass produced: the verdict of each response, then each event and each
    minute state of the engines, in the order they came. Two passes over the same responses must agree."""

    def __init__(self) -> None:
        self._hash = hashlib.sha256()
        self.items = 0

    def _add(self, *parts: object) -> None:
        self.items += 1
        self._hash.update(repr(parts).encode("utf-8"))
        self._hash.update(b"\n")

    def observation(self, obs: SnapshotObservation) -> None:
        source = obs.snapshot.header.ts_source_ns if obs.snapshot is not None else None
        content = obs.snapshot.content_sha256 if obs.snapshot is not None else None
        self._add(
            "obs", obs.channel, obs.ts_recv_ns, obs.freshness.value, source, content, obs.assessment.reasons
        )

    def step(self, step: OptionsStep) -> None:
        for event in step.events:
            self._add("event", event.event_id, event.kind, event.at_ns, event.text, event.quality.value)
        for state in step.states:
            readings = tuple(sorted((name, r.value, r.reason) for name, r in state.readings.items()))
            ranks = tuple((r.series, r.horizon, r.label, r.rank) for r in state.ranks)
            self._add("state", state.channel, state.trading_day, state.minute, state.stale, readings, ranks)
        for profile in step.closed_days:
            self._add("day", profile.channel, profile.trading_day, profile.values)

    def hexdigest(self) -> str:
        return self._hash.hexdigest()


def determinism_check(first: RunDigest, second: RunDigest) -> Check:
    same = first.hexdigest() == second.hexdigest() and first.items == second.items
    return Check(
        "tous",
        "determinisme",
        "deux_passes_identiques",
        CheckStatus.OK if same else CheckStatus.A_EXAMINER,
        f"{first.items} élément(s), empreinte {first.hexdigest()[:16]}"
        + ("" if same else f" contre {second.items} élément(s), empreinte {second.hexdigest()[:16]}"),
        "deux lectures des mêmes réponses donnent les mêmes verdicts, événements et états par minute",
    )


# ================================================================================ rendering
_STATUS_ORDER: Final[Mapping[CheckStatus, int]] = {
    CheckStatus.A_EXAMINER: 0,
    CheckStatus.OK: 1,
    CheckStatus.INFO: 2,
    CheckStatus.NON_MESURABLE: 3,
}


def report_lines(checks: Sequence[Check], *, details: bool = True) -> list[str]:
    """The checks grouped by channel and topic, in the order they were produced; ``details``: with the
    sentence that says what each one measures (the file), else compact (the console, easy to copy)."""
    lines: list[str] = []
    current: tuple[str, str] | None = None
    for check in checks:
        if (check.channel, check.topic) != current:
            current = (check.channel, check.topic)
            lines.append(f"{check.channel} - {check.topic}")
        lines.append(f"  [{check.status.value}] {check.code} : {check.value}")
        if details:
            lines.append(f"      {check.detail}")
        lines.extend(f"      exemple : {example}" for example in check.examples)
    counts = Counter(check.status for check in checks)
    lines.append(
        "Bilan : "
        + ", ".join(
            f"{counts.get(status, 0)} {status.value}"
            for status in sorted(CheckStatus, key=lambda s: _STATUS_ORDER[s])
        )
        + " (A_EXAMINER : une règle attendue a échoué au moins une fois ; rien n'est invalidé par lui seul)."
    )
    return lines


def _csv_cell(value: object) -> str:
    text = "" if value is None else str(value)
    if any(c in text for c in ';"\n'):
        text = '"' + text.replace('"', '""') + '"'
    return text


def csv_text(header: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    """Semicolon-separated text (French spreadsheets), one line per row."""
    lines = [";".join(header)]
    lines.extend(";".join(_csv_cell(v) for v in row) for row in rows)
    return "\n".join(lines) + "\n"


def checks_csv(checks: Sequence[Check]) -> str:
    return csv_text(
        ("canal", "theme", "controle", "statut", "valeur", "detail", "exemples"),
        (
            (c.channel, c.topic, c.code, c.status.value, c.value, c.detail, " | ".join(c.examples))
            for c in checks
        ),
    )


def holes_csv(holes: Sequence[Hole], clock: Callable[[int], str]) -> str:
    return csv_text(
        ("canal", "seance", "debut", "fin", "duree_s", "recu_entre_temps"),
        (
            (h.channel, h.day.isoformat(), clock(h.start_ns), clock(h.end_ns), f"{h.seconds:.1f}", h.seen)
            for h in holes
        ),
    )


def changes_csv(changes: Sequence[RegimeChange], clock: Callable[[int], str]) -> str:
    return csv_text(
        ("canal", "serie", "nouvel_etat", "heure", "duree_etat_precedent_s", "evenement"),
        (
            (
                c.channel,
                c.series,
                c.state,
                clock(c.at_ns),
                "" if c.held_seconds is None else f"{c.held_seconds:.0f}",
                c.event_id,
            )
            for c in changes
        ),
    )
