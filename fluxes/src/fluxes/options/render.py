"""French rendering of the options engines v1 (spec 4.1 to 4.3): events, minute states, day profiles and
the end-of-run summary, and their JSON form.

Provider values in their own scale (never in dollars), price levels in the channel's scale (SPX index
points, SPY dollars), shares and ranks in [0, 1]. These outputs describe your FederGEX data: personal use
only, never to be published nor redistributed.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Final

from fluxes.contracts.events import NATURE_FR, QUALITY_FR
from fluxes.core.enums import QualityStatus
from fluxes.core.metrics import MetricValue
from fluxes.core.text import percent
from fluxes.core.time import format_ns_iso, ns_to_zone
from fluxes.options.engine import ChannelOptions, OptionsState, cadence_stats
from fluxes.options.events import ENGINE_FR, ENGINE_SPEC, ENGINES, OptionsEvent
from fluxes.options.series import (
    FORMULA_ID,
    LABEL_FR,
    NOT_SIGNIFICANT,
    SIGNIFICANT,
    UNDETERMINED,
    UNUSUALLY_HIGH,
    UNUSUALLY_LOW,
    USUAL,
    OptionsDayProfile,
    SeriesRank,
    SeriesSpec,
)

Label = Callable[[int], str]
"""Receipt time (ns) -> local clock text."""

_FAMILIES: Final = ("gamma", "delta", "vanna", "charm")
_FAMILY_FR: Final[Mapping[str, str]] = {"gamma": "gamma", "delta": "DEX", "vanna": "Vanna", "charm": "Charm"}


def clock_label(timezone: str) -> Label:
    def label(ns: int) -> str:
        local = ns_to_zone(ns, timezone)
        return f"{local:%H:%M:%S} {local.tzname()}"

    return label


def _round(value: float | None, digits: int = 4) -> float | None:
    return None if value is None else round(value, digits)


# ======================================================================================= events
def event_line(event: OptionsEvent, label: Label) -> str:
    quality = "" if event.quality is QualityStatus.OK else f" (données {QUALITY_FR[event.quality]})"
    return (
        f"  -> {label(event.at_ns)} {event.channel} {ENGINE_FR[event.engine]} [{NATURE_FR[event.nature]} ; "
        f"{event.validation}] : {event.text}{quality}"
    )


def event_lines(events: Sequence[OptionsEvent], label: Label) -> list[str]:
    """One line per snapshot event; the events of one closed minute of one channel on a single line."""
    lines: list[str] = []
    minute: list[OptionsEvent] = []

    def flush() -> None:
        if not minute:
            return
        first = minute[0]
        validation = first.validation
        items = " ; ".join(f"{ENGINE_FR[e.engine]} {e.extra.get('court') or e.text}" for e in minute)
        lines.append(f"  -> {label(first.at_ns)} {first.channel} FIN DE MINUTE [{validation}] : {items}")
        minute.clear()

    for event in events:
        if event.from_minute:
            if minute and (minute[0].channel, minute[0].at_ns) != (event.channel, event.at_ns):
                flush()
            minute.append(event)
            continue
        flush()
        lines.append(event_line(event, label))
    flush()
    return lines


def _fact_json(fact: MetricValue) -> dict[str, Any]:
    return {
        "nom": fact.name,
        "valeur": fact.value,
        "unite": fact.unit.value,
        "provenance": fact.provenance.value,
        "formule": fact.formula_id,
        "heure_source_utc": None if fact.ts_event_ns is None else format_ns_iso(fact.ts_event_ns),
        "references_brutes": list(fact.input_refs),
        "qualite": fact.quality.value,
        "note": fact.note,
    }


def event_to_dict(event: OptionsEvent, label: Label, source: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "type": "evenement",
        "moteur": event.engine,
        "chapitre": ENGINE_SPEC[event.engine],
        "formule": FORMULA_ID,
        "id": event.event_id,
        "genre": event.kind,
        "famille": event.family.value,
        "code": event.code,
        "sens": None if event.sens is None else event.sens.value,
        "nature": event.nature.value,
        "validation": event.validation,
        "canal": event.channel,
        "heure_utc": format_ns_iso(event.at_ns),
        "heure_locale": label(event.at_ns),
        "fin_de_minute": event.from_minute,
        "texte": event.text,
        "faits": [_fact_json(fact) for fact in event.facts],
        "parametres": dict(event.parameters),
        "references_brutes": list(event.raw_refs),
        "qualite": event.quality.value,
        "raisons": list(event.reasons),
        "details": dict(event.extra),
        "source": dict(source),
    }


# ======================================================================================= states
def _rank_json(rank: SeriesRank) -> dict[str, Any]:
    return {
        "mesure": rank.series,
        "horizon": rank.horizon,
        "valeur": rank.value,
        "rang": _round(rank.rank),
        "etiquette": rank.label,
        "valeurs_de_reference": rank.reference_values,
        "seances_de_reference": rank.reference_sessions,
        "minute_debut": rank.base_minute,
        "raison": rank.reason,
    }


def state_to_dict(state: OptionsState, specs: Sequence[SeriesSpec], label: Label) -> dict[str, Any]:
    """Everything known at the end of the minute: one record per minute and channel, for the studies."""
    measures: dict[str, dict[str, Any]] = {}
    for spec in specs:
        reading = state.readings.get(spec.name)
        if reading is None:
            continue
        measures[spec.name] = {
            "moteur": spec.engine,
            "valeur": reading.value,
            "unite": spec.unit,
            "fournie": spec.provided,
            "raison": reading.reason,
        }
    return {
        "type": "etat",
        "moteur": "options",
        "formule": FORMULA_ID,
        "canal": state.channel,
        "journee": state.trading_day.isoformat(),
        "minute": state.minute,
        "debut_utc": format_ns_iso(state.start_ns),
        "fin_utc": format_ns_iso(state.end_ns),
        "debut_local": label(state.start_ns),
        "reponse_utilisee": None
        if state.snapshot_at_ns is None
        else {"reference": state.snapshot_ref, "heure_reception_utc": format_ns_iso(state.snapshot_at_ns)},
        "perimee": state.stale,
        "mesures": measures,
        "rangs": [_rank_json(rank) for rank in state.ranks],
        "details": {name: dict(details) for name, details in state.details.items()},
        "contexte": dict(state.context),
    }


# ======================================================================================= days
def _cadence_text(stats: Mapping[str, float], counted: str = "intervalle(s)") -> str:
    n = int(stats.get("n", 0))
    if not n:
        return "non mesurée"
    return f"médiane {stats['mediane_s']:g} s, 90 % sous {stats['p90_s']:g} s ({n} {counted})"


def profile_to_dict(profile: OptionsDayProfile) -> dict[str, Any]:
    """The day as the next sessions will see it (its minute values stay in the profile file)."""
    return {
        "type": "journee",
        "moteur": "options",
        "formule": FORMULA_ID,
        "canal": profile.channel,
        "journee": profile.trading_day.isoformat(),
        "minutes_seance": profile.minutes,
        "valeurs_connues": profile.values,
        "minutes_avec_valeur": len({m for pairs in profile.series.values() for m, _ in pairs}),
        "impulsions": {tracker: len(pairs) for tracker, pairs in sorted(profile.pulses.items())},
        "cadence": {family: dict(stats) for family, stats in sorted(profile.cadence.items())},
    }


def profile_line(profile: OptionsDayProfile) -> str:
    minutes = len({m for pairs in profile.series.values() for m, _ in pairs})
    pulses = ", ".join(f"{t.capitalize()} {len(p)}" for t, p in sorted(profile.pulses.items())) or "aucune"
    cadence = " ; ".join(
        f"{_FAMILY_FR[f]} {_cadence_text(profile.cadence[f])}" for f in _FAMILIES if f in profile.cadence
    )
    return (
        f"Journée {profile.trading_day.isoformat()} {profile.channel} (options) : {minutes} minute(s) sur "
        f"{profile.minutes} avec une valeur, {profile.values} valeurs de référence ; impulsions {pulses} ; "
        f"mises à jour : {cadence}"
    )


# ======================================================================================= summary
def _labels(totals: Counter[tuple[str, str]], kind: str, labels: Sequence[str]) -> str:
    whole = sum(n for (k, _), n in totals.items() if k == kind)
    determined = sum(n for (k, label), n in totals.items() if k == kind and label != UNDETERMINED)
    parts = ", ".join(f"{LABEL_FR[label]} {totals[(kind, label)]}" for label in labels)
    return f"{determined} classée(s) sur {whole} ({parts})"


def summary_lines(channel: ChannelOptions) -> list[str]:
    t = channel.totals
    s = channel.settings
    ref = s.reference
    ignored = ", ".join(f"{why} {n}" for why, n in t.ignored.most_common()) or "aucune"
    lines = [
        f"--- Moteurs options v1 {channel.channel} (4.1 Options Intelligence, 4.2 Gamma Dynamics, 4.3 Greeks "
        "Intelligence) : NON VALIDÉS STATISTIQUEMENT, paramètres de départ (config/options.yaml) ---",
        f"Réponses lues : {t.observations} ; données aux moteurs (FRAIS ou INCHANGE, séance régulière) : "
        f"{t.usable} ; écartées : {ignored} ; trous de plus de {channel.monitor.max_age_ns / 1e9:g} s entre "
        f"deux réponses utilisables : {t.gaps}",
        f"Minutes de séance closes : {t.minutes}, dont {t.fresh_minutes} avec une réponse utilisable "
        f"({percent(t.fresh_minutes, t.minutes)})",
        f"Référence : {t.history_sessions or 0} séance(s) précédente(s) de {channel.channel} disponible(s) "
        f"au départ (jusqu'à {ref.sessions} retenues ; mêmes heures ± {ref.minutes} min ; au moins "
        f"{ref.min_values} valeurs pour classer)",
        "Variations : " + _labels(t.ranks, "VARIATION", (SIGNIFICANT, NOT_SIGNIFICANT, UNDETERMINED)),
        "Niveaux : " + _labels(t.ranks, "NIVEAU", (UNUSUALLY_LOW, USUAL, UNUSUALLY_HIGH, UNDETERMINED)),
    ]
    for engine in ENGINES:
        counts = sorted((kind, n) for (e, kind), n in t.events.items() if e == engine)
        listed = ", ".join(f"{kind} {n}" for kind, n in counts) or "aucun"
        lines.append(f"Événements {ENGINE_FR[engine]} ({ENGINE_SPEC[engine]}) : {listed}")
    cadence = " ; ".join(
        f"{_FAMILY_FR[f]} {_cadence_text(cadence_stats(t.cadence.get(f, [])))}" for f in _FAMILIES
    )
    lines.append(
        f"Mises à jour du fournisseur (intervalles entre deux changements, heure FederGEX) : {cadence}"
    )
    if t.ages:
        ages = " ; ".join(
            f"{_FAMILY_FR[b]} {_cadence_text(cadence_stats(t.ages[b]), 'mesure(s)')}"
            for b in _FAMILIES[1:]
            if b in t.ages
        )
        lines.append(f"Âge des blocs Greeks à la réception (heure du PC moins heure FederGEX) : {ages}")
    determined = sum(n for (_, label), n in t.ranks.items() if label != UNDETERMINED)
    if t.minutes and not determined:
        lines.append(
            "Aucune variation ni aucun niveau classé : la référence aux mêmes heures des séances "
            "précédentes est encore insuffisante (elle se construit séance après séance, à chaque suivi "
            "et à chaque rejeu)."
        )
    return lines
