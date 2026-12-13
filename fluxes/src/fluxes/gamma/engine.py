"""Gamma Dynamics v1 (spec 4.2) on the FederGEX snapshots of one channel.

Measured on each usable snapshot, from the provider values only (docs/formulas/options_v1.md):

* concentration: share of the absolute gamma (by volume, by open interest) carried by the
  ``concentration_strikes`` largest strikes, and those strikes;
* changes per strike: the largest change of gamma of one strike over one minute (volume, open interest);
* Flow and Build pulses: a level whose last pulse time advanced since the previous usable snapshot. Its
  amount is ranked among the pulses of the same minutes of the previous sessions: a pulse among the
  largest is an event, classified Add or Remove as the provider classifies it (not a transaction);
* Build accumulation: sum of the Build net values of the strikes (cumulated GEX volume since the open);
* Add/Remove: increments of the provider's Add and Remove counts between two snapshots, and the share of
  Add over the last ``add_share_minutes`` minutes;
* changes around the important strikes: gamma (volume) of the ``near_level_strikes`` strikes nearest to
  the zero gamma and to each major level;
* GEX volume against GEX open interest: total variation distance between their normalised absolute
  profiles over the strikes (0 = same distribution, 1 = disjoint). The two exposures are never compared
  in their raw scales (provider: « ne pas comparer deux expositions sans normalisation »);
* spot against the gamma levels: spot minus zero gamma, minus each major level.

The level at price 0 of the trackers (unexplained, seen in every Flow) is never used.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Final

from fluxes.config.models import OptionsSettings
from fluxes.contracts.options import OptionsExposureSnapshot, PulseState
from fluxes.core.metrics import MetricValue
from fluxes.core.text import magnitude
from fluxes.core.units import Unit
from fluxes.options.events import (
    EventIds,
    OptionsEvent,
    OptionsFamily,
    computed_fact,
    make_event,
    provider_fact,
)
from fluxes.options.inputs import SnapshotInput, level_text, number
from fluxes.options.series import (
    UNDERLYING,
    UNUSUALLY_HIGH,
    RankKind,
    Reading,
    Reference,
    SeriesSpec,
    percentile,
)

ENGINE: Final = "gamma"
TRACKERS: Final = ("flow", "build")
_PROVIDER: Final = Unit.PROVIDER_DEFINED.value
_RATIO: Final = Unit.RATIO.value
_COUNT: Final = Unit.COUNT.value
_HIGH: Final = frozenset({UNUSUALLY_HIGH})

SERIES: Final[tuple[SeriesSpec, ...]] = (
    SeriesSpec(
        "concentration_vol", ENGINE, "part du gamma volume des strikes les plus forts", _RATIO,
        RankKind.VARIATION, "CONCENTRATION_VOL",
    ),
    SeriesSpec(
        "concentration_oi", ENGINE, "part du gamma OI des strikes les plus forts", _RATIO,
        RankKind.VARIATION, "CONCENTRATION_OI",
    ),
    SeriesSpec(
        "strike_move_vol", ENGINE, "plus forte variation du gamma volume d'un strike en 1 min", _PROVIDER,
        RankKind.NIVEAU, "STRIKE_VOL", _HIGH,
    ),
    SeriesSpec(
        "strike_move_oi", ENGINE, "plus forte variation du gamma OI d'un strike en 1 min", _PROVIDER,
        RankKind.NIVEAU, "STRIKE_OI", _HIGH,
    ),
    SeriesSpec("build_net", ENGINE, "Build net des strikes", _PROVIDER, RankKind.VARIATION, "BUILD"),
    SeriesSpec("flow_add_share", ENGINE, "part des ajouts Flow", _RATIO, RankKind.NIVEAU, "AJOUTS_FLOW"),
    SeriesSpec("build_add_share", ENGINE, "part des ajouts Build", _RATIO, RankKind.NIVEAU, "AJOUTS_BUILD"),
    SeriesSpec(
        "gamma_near_zero", ENGINE, "gamma volume autour du zéro gamma", _PROVIDER, RankKind.VARIATION,
        "PRES_ZERO_GAMMA",
    ),
    SeriesSpec(
        "gamma_near_major_pos", ENGINE, "gamma volume autour du niveau positif majeur", _PROVIDER,
        RankKind.VARIATION, "PRES_MAJEUR_POSITIF",
    ),
    SeriesSpec(
        "gamma_near_major_neg", ENGINE, "gamma volume autour du niveau négatif majeur", _PROVIDER,
        RankKind.VARIATION, "PRES_MAJEUR_NEGATIF",
    ),
    SeriesSpec(
        "vol_oi_gap", ENGINE, "écart entre les profils GEX volume et GEX OI", _RATIO, RankKind.NIVEAU,
        "ECART_VOL_OI", _HIGH,
    ),
    SeriesSpec(
        "spot_zero_gap", ENGINE, "écart spot - zéro gamma", UNDERLYING, RankKind.VARIATION, "SPOT_ZERO_GAMMA"
    ),
    SeriesSpec("spot_major_pos_gap", ENGINE, "écart spot - niveau positif majeur", UNDERLYING),
    SeriesSpec("spot_major_neg_gap", ENGINE, "écart spot - niveau négatif majeur", UNDERLYING),
    SeriesSpec("flow_pulses", ENGINE, "impulsions Flow de la minute", _COUNT),
    SeriesSpec("build_pulses", ENGINE, "impulsions Build de la minute", _COUNT),
)  # fmt: skip

_LEVEL_METRICS: Final = (
    ("gamma_near_zero", "gamma.zero_gamma", "zéro gamma"),
    ("gamma_near_major_pos", "gamma.major_positive_vol", "niveau positif majeur"),
    ("gamma_near_major_neg", "gamma.major_negative_vol", "niveau négatif majeur"),
)
_TRACKER_FR: Final = {"flow": "Flow", "build": "Build"}
_PULSE_KINDS: Final = {True: "AJOUT", False: "RETRAIT", None: "NON_CLASSEE"}
"""The classification of a pulse by the provider (Add, Remove, not given), in the code of its event."""


def event_kinds() -> dict[str, frozenset[str]]:
    """Every kind of event of 4.2 snapshot by snapshot, with the sens it can carry (empty: none)."""
    return {
        f"{OptionsFamily.PULSATION.value}_{tracker.upper()}_{kind}": frozenset()
        for tracker in TRACKERS
        for kind in _PULSE_KINDS.values()
    }


# ===================================================================================== measures
def strike_values(snapshot: OptionsExposureSnapshot, metric: str) -> dict[float, float]:
    """Strike -> provider value of ``metric`` (gamma_vol, gamma_oi), for the strikes where it is known."""
    out: dict[float, float] = {}
    for strike in snapshot.strikes:
        value, _ = number(strike.metrics, metric)
        if value is not None:
            out[strike.strike] = value
    return out


def concentration(
    values: Mapping[float, float], count: int
) -> tuple[float | None, list[tuple[float, float, float]], str | None]:
    """Share of sum |value| carried by the ``count`` largest strikes (ties: lower strike first), the
    strikes with their value and share, or why there is none."""
    if not values:
        return None, [], "aucun strike avec une valeur"
    total = sum(abs(v) for v in values.values())
    if total == 0:
        return None, [], "valeur nulle sur tous les strikes"
    top = sorted(values.items(), key=lambda kv: (-abs(kv[1]), kv[0]))[:count]
    return sum(abs(v) for _, v in top) / total, [(k, v, abs(v) / total) for k, v in top], None


def near_level(values: Mapping[float, float], level: float, count: int) -> tuple[float, list[float]]:
    """Sum of the values of the ``count`` strikes nearest to ``level`` (ties: lower strike first)."""
    nearest = sorted(values, key=lambda k: (abs(k - level), k))[:count]
    return sum(values[k] for k in nearest), sorted(nearest)


def profile_distance(
    first: Mapping[float, float], second: Mapping[float, float]
) -> tuple[float | None, str | None]:
    """Total variation distance between the normalised absolute profiles: 0.5 * sum |p - q|."""
    total_a = sum(abs(v) for v in first.values())
    total_b = sum(abs(v) for v in second.values())
    if not first or not second:
        return None, "profil absent"
    if total_a == 0 or total_b == 0:
        return None, "profil nul sur tous les strikes"
    strikes = first.keys() | second.keys()
    gap = sum(abs(abs(first.get(k, 0.0)) / total_a - abs(second.get(k, 0.0)) / total_b) for k in strikes)
    return 0.5 * gap, None


def build_net(state: PulseState | None) -> tuple[float | None, str | None]:
    """Sum of the net values of the priced Build levels."""
    if state is None:
        return None, "Build absent"
    values = [
        v for level in state.levels if level.has_price and (v := number(level.metrics, "net")[0]) is not None
    ]
    if not values:
        return None, "aucun niveau Build avec une valeur nette"
    return sum(values), None


@dataclass(frozen=True, slots=True)
class Pulse:
    tracker: str
    strike: float
    amount: float
    is_add: bool | None
    time_ns: float


def _bool(level_metrics: Mapping[str, MetricValue], name: str) -> bool | None:
    metric = level_metrics.get(name)
    if metric is None or not metric.usable or not isinstance(metric.value, bool):
        return None
    return metric.value


def new_pulses(
    tracker: str, before: OptionsExposureSnapshot, now: OptionsExposureSnapshot
) -> tuple[list[Pulse], int]:
    """Priced levels of ``tracker`` whose last pulse time is later than in ``before`` (or, for a level
    absent from ``before``, later than ``before``'s provider time); and how many had no amount."""
    old_state = before.flow if tracker == "flow" else before.build
    new_state = now.flow if tracker == "flow" else now.build
    if old_state is None or new_state is None:
        return [], 0
    previous = {
        level.price: t
        for level in old_state.levels
        if level.has_price and (t := number(level.metrics, "last_pulse_time")[0]) is not None
    }
    floor = before.header.ts_source_ns
    out: list[Pulse] = []
    unpriced = 0
    for level in new_state.levels:
        if not level.has_price:
            continue
        when, _ = number(level.metrics, "last_pulse_time")
        if when is None:
            continue
        since = previous.get(level.price, floor)
        if since is None or when <= since:
            continue
        amount, _ = number(level.metrics, "last_pulse_amount")
        if amount is None:
            unpriced += 1
            continue
        out.append(Pulse(tracker, level.price, amount, _bool(level.metrics, "last_pulse_is_add"), when))
    return out, unpriced


def count_increments(
    tracker: str, before: OptionsExposureSnapshot, now: OptionsExposureSnapshot
) -> tuple[int, int, int]:
    """Increments of the provider's Add and Remove counts of the priced levels present in both snapshots;
    the third number counts the levels whose counts went down (reset: not used)."""
    old_state = before.flow if tracker == "flow" else before.build
    new_state = now.flow if tracker == "flow" else now.build
    if old_state is None or new_state is None:
        return 0, 0, 0
    counts = {}
    for level in old_state.levels:
        add, remove = number(level.metrics, "add_count")[0], number(level.metrics, "remove_count")[0]
        if level.has_price and add is not None and remove is not None:
            counts[level.price] = (add, remove)
    adds = removes = resets = 0
    for level in new_state.levels:
        known = counts.get(level.price)
        add, remove = number(level.metrics, "add_count")[0], number(level.metrics, "remove_count")[0]
        if known is None or add is None or remove is None:
            continue
        if add < known[0] or remove < known[1]:
            resets += 1
            continue
        adds += int(add - known[0])
        removes += int(remove - known[1])
    return adds, removes, resets


# ======================================================================================= engine
@dataclass(slots=True)
class _Minute:
    pulses: dict[str, list[Pulse]]
    adds: dict[str, int]
    removes: dict[str, int]
    resets: int = 0
    unpriced: int = 0

    @classmethod
    def empty(cls) -> _Minute:
        return cls({t: [] for t in TRACKERS}, dict.fromkeys(TRACKERS, 0), dict.fromkeys(TRACKERS, 0))


class GammaDynamics:
    """Spec 4.2 for one channel. Feed it the usable snapshots in receipt order, close each minute."""

    engine = ENGINE
    series = SERIES

    def __init__(self, settings: OptionsSettings, ids: EventIds, clock: Callable[[int], str]) -> None:
        self.settings = settings
        self.ids = ids
        self.clock = clock
        self.reference: Reference | None = None
        self._minute = _Minute.empty()
        self._window: deque[tuple[bool, dict[str, int], dict[str, int]]] = deque(
            maxlen=settings.add_share_minutes
        )
        self._previous_maps: tuple[dict[float, float], dict[float, float]] | None = None
        self._details: dict[str, Any] = {}
        self._notes: dict[str, str] = {}
        self.pulses_seen: dict[str, list[tuple[int, float]]] = {t: [] for t in TRACKERS}
        """Minute and amount of every new pulse of the day: the reference of the next sessions."""
        self.cadence: list[float] = []
        """Seconds between successive changes of the gamma values (provider time), this day."""
        self._last_values: tuple[float | None, ...] | None = None
        self._last_change_ns: int | None = None

    def open_day(self, reference: Reference) -> None:
        self.reference = reference
        self._minute = _Minute.empty()
        self._window.clear()
        self._previous_maps = None
        self.pulses_seen = {t: [] for t in TRACKERS}
        self.cadence = []
        self._last_values = None
        self._last_change_ns = None

    def gap(self) -> None:
        self._previous_maps = None
        self._last_values = None
        self._last_change_ns = None

    # ------------------------------------------------------------------ snapshots
    def on_snapshot(self, s: SnapshotInput) -> list[OptionsEvent]:
        self._measure_cadence(s)
        previous = s.previous
        if previous is None:
            return []
        events: list[OptionsEvent] = []
        for tracker in TRACKERS:
            pulses, unpriced = new_pulses(tracker, previous.snapshot, s.snapshot)
            self._minute.unpriced += unpriced
            for pulse in pulses:
                self._minute.pulses[tracker].append(pulse)
                self.pulses_seen[tracker].append((s.minute, pulse.amount))
                event = self._pulse_event(s, pulse)
                if event is not None:
                    events.append(event)
            adds, removes, resets = count_increments(tracker, previous.snapshot, s.snapshot)
            self._minute.adds[tracker] += adds
            self._minute.removes[tracker] += removes
            self._minute.resets += resets
        return events

    def _measure_cadence(self, s: SnapshotInput) -> None:
        metrics = s.snapshot.metrics
        values = tuple(
            number(metrics, name)[0]
            for name in (
                "underlying.spot",
                "gamma.zero_gamma",
                "gamma.major_positive_vol",
                "gamma.major_negative_vol",
                "gamma.net_gex_vol",
                "gamma.net_gex_oi",
            )
        )
        when = s.source_ns
        if when is None:
            return
        if self._last_values is not None and values != self._last_values:
            if self._last_change_ns is not None and when > self._last_change_ns:
                self.cadence.append((when - self._last_change_ns) / 1e9)
            self._last_change_ns = when
        elif self._last_values is None:
            self._last_change_ns = None
        self._last_values = values

    def _pulse_event(self, s: SnapshotInput, pulse: Pulse) -> OptionsEvent | None:
        reference = self.reference
        if reference is None:
            return None
        sample, sessions = reference.pulse_amounts(pulse.tracker, s.minute)
        minimum = self.settings.reference.min_values
        if len(sample) < minimum:
            return None
        rank = percentile(sample, pulse.amount)
        if rank < self.settings.quantiles.significant:
            return None
        kind = _PULSE_KINDS[pulse.is_add]
        classification = {True: "ajout", False: "retrait", None: "non classée"}[pulse.is_add]
        spot, _ = number(s.snapshot.metrics, "underlying.spot")
        where = "" if spot is None else f" ; strike {pulse.strike - spot:+.2f} du spot ({level_text(spot)})"
        text = (
            f"impulsion {_TRACKER_FR[pulse.tracker]} au strike {level_text(pulse.strike)} : "
            f"{magnitude(pulse.amount)} ({classification} selon le fournisseur, pas une transaction), rang "
            f"{rank:.2f} parmi {len(sample)} impulsions de {sessions} séance(s) aux mêmes heures{where}"
        )
        facts = [
            provider_fact("strike", pulse.strike, s.underlying, s.at_ns, s.source_ns, s.ref),
            provider_fact(
                "montant_impulsion", pulse.amount, Unit.PROVIDER_DEFINED, s.at_ns, s.source_ns, s.ref
            ),
            provider_fact(
                "heure_impulsion", int(pulse.time_ns), Unit.TIMESTAMP_NS, s.at_ns, s.source_ns, s.ref
            ),
            computed_fact("rang", rank, Unit.RATIO, s.at_ns, (s.ref,)),
            computed_fact("valeurs_de_reference", len(sample), Unit.COUNT, s.at_ns, (s.ref,)),
            computed_fact("seances_de_reference", sessions, Unit.COUNT, s.at_ns, (s.ref,)),
        ]
        if pulse.is_add is not None:
            facts.append(provider_fact("ajout", pulse.is_add, Unit.BOOLEAN, s.at_ns, s.source_ns, s.ref))
        if spot is not None:
            facts.append(
                computed_fact("ecart_strike_spot", pulse.strike - spot, s.underlying, s.at_ns, (s.ref,))
            )
        return make_event(
            self.ids,
            engine=ENGINE,
            family=OptionsFamily.PULSATION,
            code=f"{pulse.tracker.upper()}_{kind}",
            at_ns=s.at_ns,
            text=text,
            facts=tuple(facts),
            parameters={
                "significant": self.settings.quantiles.significant,
                "reference_minutes": self.settings.reference.minutes,
                "min_values": minimum,
            },
            raw_refs=(s.ref, s.previous.ref if s.previous is not None else ""),
        )

    # ------------------------------------------------------------------ minutes
    def minute(self, minute: int, fresh: SnapshotInput | None, stale: str) -> dict[str, Reading]:
        del minute
        closing, self._minute = self._minute, _Minute.empty()
        self._window.append((fresh is not None, dict(closing.adds), dict(closing.removes)))
        details: dict[str, Any] = {
            "impulsions": {
                t: {
                    "nombre": len(closing.pulses[t]),
                    "ajouts": sum(1 for p in closing.pulses[t] if p.is_add is True),
                    "retraits": sum(1 for p in closing.pulses[t] if p.is_add is False),
                    "montant_total": sum(p.amount for p in closing.pulses[t]),
                }
                for t in TRACKERS
            },
            "classifications": {
                t: {"ajouts": closing.adds[t], "retraits": closing.removes[t]} for t in TRACKERS
            },
            "compteurs_remis_a_zero": closing.resets,
            "impulsions_sans_montant": closing.unpriced,
        }
        self._notes = {}
        readings: dict[str, Reading] = {
            "flow_pulses": Reading(float(len(closing.pulses["flow"])), None, None),
            "build_pulses": Reading(float(len(closing.pulses["build"])), None, None),
        }
        if fresh is None:
            self._previous_maps = None
            self._details = details
            for spec in SERIES:
                readings.setdefault(spec.name, Reading(None, stale))
            readings["flow_pulses"] = Reading(None, stale)
            readings["build_pulses"] = Reading(None, stale)
            return readings
        snap, ref = fresh.snapshot, fresh.ref
        vol, oi = strike_values(snap, "gamma_vol"), strike_values(snap, "gamma_oi")
        for name, values, key in (("concentration_vol", vol, "vol"), ("concentration_oi", oi, "oi")):
            share, top, why = concentration(values, self.settings.concentration_strikes)
            readings[name] = Reading(share, None, ref) if share is not None else Reading(None, why)
            details[f"strikes_concentration_{key}"] = [[k, v, round(p, 6)] for k, v, p in top]
        previous = self._previous_maps
        for name, now_map, index, key in (
            ("strike_move_vol", vol, 0, "vol"),
            ("strike_move_oi", oi, 1, "oi"),
        ):
            if previous is None:
                readings[name] = Reading(None, "minute précédente sans donnée utilisable")
                continue
            common = now_map.keys() & previous[index].keys()
            if not common:
                readings[name] = Reading(None, "aucun strike commun avec la minute précédente")
                continue
            strike = max(sorted(common), key=lambda k: abs(now_map[k] - previous[index][k]))
            change = now_map[strike] - previous[index][strike]
            readings[name] = Reading(abs(change), None, ref)
            details[f"plus_forte_variation_{key}"] = [strike, change]
            self._notes[name] = (
                f"au strike {level_text(strike)} ({'+' if change > 0 else ''}{magnitude(change)})"
            )
        self._previous_maps = (vol, oi)
        value, why = build_net(snap.build)
        readings["build_net"] = Reading(value, None, ref) if value is not None else Reading(None, why)
        if snap.build is not None:
            ranked = sorted(
                (
                    (level.price, v)
                    for level in snap.build.levels
                    if level.has_price and (v := number(level.metrics, "net")[0]) is not None
                ),
                key=lambda kv: (-abs(kv[1]), kv[0]),
            )
            details["strikes_build"] = [[k, v] for k, v in ranked[: self.settings.concentration_strikes]]
        for tracker, name in (("flow", "flow_add_share"), ("build", "build_add_share")):
            readings[name] = self._add_share(tracker)
        spot, spot_why = number(snap.metrics, "underlying.spot")
        for name, metric, label in _LEVEL_METRICS:
            level, level_why = number(snap.metrics, metric)
            if level is None:
                readings[name] = Reading(None, level_why)
                continue
            if not vol:
                readings[name] = Reading(None, "aucun strike avec un gamma volume")
                continue
            total, strikes = near_level(vol, level, self.settings.near_level_strikes)
            readings[name] = Reading(total, None, ref)
            details[f"strikes_autour_{name.removeprefix('gamma_near_')}"] = strikes
            self._notes[name] = f"strikes {', '.join(level_text(k) for k in strikes)} autour du {label}"
        gap, gap_why = profile_distance(vol, oi)
        readings["vol_oi_gap"] = Reading(gap, None, ref) if gap is not None else Reading(None, gap_why)
        for name, metric in (
            ("spot_zero_gap", "gamma.zero_gamma"),
            ("spot_major_pos_gap", "gamma.major_positive_vol"),
            ("spot_major_neg_gap", "gamma.major_negative_vol"),
        ):
            level, level_why = number(snap.metrics, metric)
            if spot is None or level is None:
                readings[name] = Reading(None, spot_why or level_why)
            else:
                readings[name] = Reading(spot - level, None, ref)
        self._details = details
        return readings

    def _add_share(self, tracker: str) -> Reading:
        needed = self.settings.add_share_minutes
        if len(self._window) < needed or not all(fresh for fresh, _, _ in self._window):
            return Reading(None, f"fenêtre de {needed} min incomplète (minutes sans donnée utilisable)")
        adds = sum(a[tracker] for _, a, _ in self._window)
        removes = sum(r[tracker] for _, _, r in self._window)
        if adds + removes == 0:
            return Reading(None, f"aucune classification Add/Remove {_TRACKER_FR[tracker]} sur {needed} min")
        return Reading(adds / (adds + removes), None, None)

    def details(self) -> dict[str, Any]:
        return self._details

    def note(self, name: str) -> str | None:
        """Where a measure of the minute was taken (strike, nearest strikes), for its event text."""
        return self._notes.get(name)
