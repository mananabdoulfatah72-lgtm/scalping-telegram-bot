"""French rendering of the market-structure v1 events, states and day summaries, and their JSON form.

Prices are in points of the instrument (exact on its tick grid; the VWAP and its bands are not on the
grid), distances in ticks. These outputs describe the user's market data: personal use only, never
to be published.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Final

from fluxes.contracts.events import NATURE_FR, QUALITY_FR
from fluxes.core.enums import QualityStatus
from fluxes.core.instruments import InstrumentSpec
from fluxes.core.metrics import MetricValue
from fluxes.core.time import format_ns_iso
from fluxes.market_structure.engine import (
    Coverage,
    DaySummary,
    Level,
    StructureEvent,
    StructureKind,
    StructureState,
    Swing,
    SymbolStructure,
    Zone,
)

Label = Callable[[int], str]
"""Source time (ns) -> local clock text, e.g. ``OrderFlowSettings.label``."""

_COVERAGE_FR: Final[Mapping[Coverage, str]] = {
    Coverage.COMPLETE: "complet",
    Coverage.PARTIAL: "partiel",
    Coverage.UNAVAILABLE: "indisponible",
}


def points(spec: InstrumentSpec, ticks: float | None) -> float | None:
    """Ticks -> points of the instrument (6 decimals: exact for prices on the grid)."""
    if ticks is None:
        return None
    assert spec.tick_size is not None  # noqa: S101 - futures only (checked by the engine)
    return round(ticks * float(spec.tick_size), 6)


def _round(value: float | None, digits: int = 4) -> float | None:
    return None if value is None else round(value, digits)


def event_line(event: StructureEvent, label: Label) -> str:
    quality = "" if event.quality is QualityStatus.OK else f" (données {QUALITY_FR[event.quality]})"
    return (
        f"  -> {label(event.at_ns)} {event.symbol} STRUCTURE [{NATURE_FR[event.nature]} ; "
        f"{event.validation}] : {event.text}{quality}"
    )


def _fact_json(fact: MetricValue) -> dict[str, Any]:
    return {
        "nom": fact.name,
        "valeur": fact.value,
        "unite": fact.unit.value,
        "provenance": fact.provenance.value,
        "formule": fact.formula_id,
        "qualite": fact.quality.value,
        "note": fact.note,
    }


def level_json(spec: InstrumentSpec, level: Level) -> dict[str, Any]:
    return {
        "cle": level.key,
        "libelle": level.label,
        "prix": points(spec, level.price_ticks),
        "couverture": level.coverage.value,
        "barre_utc": None if level.at_ns is None else format_ns_iso(level.at_ns),
        "note": level.note,
    }


def _swing_json(spec: InstrumentSpec, swing: Swing | None) -> dict[str, Any] | None:
    if swing is None:
        return None
    return {
        "prix": points(spec, swing.price_ticks),
        "barre_utc": format_ns_iso(swing.bar_start_ns),
        "confirme_utc": format_ns_iso(swing.confirmed_ns),
        "etiquette": swing.label,
    }


def _zone_json(spec: InstrumentSpec, zone: Zone | None) -> dict[str, Any] | None:
    if zone is None:
        return None
    return {
        "haut": points(spec, zone.high_ticks),
        "bas": points(spec, zone.low_ticks),
        "debut_utc": format_ns_iso(zone.start_ns),
        "detectee_utc": format_ns_iso(zone.detected_ns),
        "etendue_reference_ticks": zone.reference_ticks,
    }


def event_to_dict(
    event: StructureEvent, spec: InstrumentSpec, label: Label, source: Mapping[str, Any]
) -> dict[str, Any]:
    return {
        "type": "evenement",
        "moteur": "structure",
        "id": event.event_id,
        "genre": event.kind.value,
        "sens": None if event.sens is None else event.sens.value,
        "nature": event.nature.value,
        "validation": event.validation,
        "symbole": event.symbol,
        "heure_utc": format_ns_iso(event.at_ns),
        "heure_locale": label(event.at_ns),
        "fenetre_source_utc": [format_ns_iso(event.window[0]), format_ns_iso(event.window[1])],
        "niveau": points(spec, event.level_ticks),
        "suite_de": event.refers_to,
        "texte": event.text,
        "faits": [_fact_json(fact) for fact in event.facts],
        "parametres": dict(event.parameters),
        "qualite": event.quality.value,
        "raisons": list(event.reasons),
        "source": dict(source),
    }


def state_to_dict(state: StructureState, spec: InstrumentSpec, label: Label) -> dict[str, Any]:
    """Everything known at the end of the bar: one record per bar, the features a study can use."""
    return {
        "type": "etat",
        "moteur": "structure",
        "symbole": state.symbol,
        "debut_utc": format_ns_iso(state.start_ns),
        "fin_utc": format_ns_iso(state.end_ns),
        "debut_local": label(state.start_ns),
        "journee": state.trading_day.isoformat(),
        "segment": state.segment.value,
        "transactions_completes": state.complete,
        "cloture": points(spec, state.close_ticks),
        "niveaux": [level_json(spec, level) for level in state.levels],
        "vwap": {
            "prix": points(spec, state.vwap_ticks),
            "ecart_type": points(spec, state.vwap_sigma_ticks),
            "bandes": [
                {"k": k, "bas": points(spec, lo), "haut": points(spec, hi)} for k, lo, hi in state.vwap_bands
            ],
            "couverture": state.vwap_coverage.value,
            "note": state.vwap_note,
        },
        "ecart_cloture_vwap_ticks": _round(state.close_vwap_gap_ticks),
        "ecart_cloture_vwap_sigma": _round(state.close_vwap_gap_sigma),
        "structure": state.trend.value,
        "dernier_sommet": _swing_json(spec, state.last_high),
        "dernier_creux": _swing_json(spec, state.last_low),
        "consolidation": _zone_json(spec, state.consolidation),
        "etendue_reference_ticks": state.reference_range_ticks,
        "rendement_efficacite": _round(state.efficiency_ratio),
        "regime": state.regime.value,
        "etendue_seance_sur_mediane": _round(state.session_range_ratio),
    }


def summary_to_dict(summary: DaySummary, spec: InstrumentSpec) -> dict[str, Any]:
    return {
        "type": "journee",
        "moteur": "structure",
        "symbole": summary.symbol,
        "journee": summary.trading_day.isoformat(),
        "niveaux": [level_json(spec, level) for level in summary.levels],
        "etendue_seance_ticks": summary.rth_range_ticks,
    }


def summary_line(summary: DaySummary, spec: InstrumentSpec) -> str:
    parts = []
    for level in summary.levels:
        if level.price_ticks is None:
            parts.append(f"{level.label} indisponible")
        else:
            price = f"{spec.ticks_to_price(level.price_ticks):.2f}"
            parts.append(f"{level.label} {price} ({_COVERAGE_FR[level.coverage]})")
    return f"Journée {summary.trading_day.isoformat()} {summary.symbol} : " + " ; ".join(parts)


def structure_summary_lines(engine: SymbolStructure) -> list[str]:
    t = engine.totals
    e = t.events
    p = engine.params
    breakouts = e[StructureKind.CASSURE] + e[StructureKind.SORTIE_CONSOLIDATION]
    return [
        f"--- Structure de marché v1 {engine.symbol} : NON VALIDÉE STATISTIQUEMENT, paramètres de départ "
        "(config/market_structure.yaml) ---",
        f"Barres : {t.bars} ; transactions complètes : {t.complete} ; dont avec transactions : {t.traded} ; "
        f"ruptures de continuité (trou ou barre incomplète) : {t.breaks}, dont {t.resets} en cours de "
        "lecture (structure, suivi ou consolidation repris à zéro)",
        f"Sommets : {e[StructureKind.SOMMET]} ; creux : {e[StructureKind.CREUX]} (pivots de "
        f"{p.swings.pivot_bars} barres) ; Break of Structure : {e[StructureKind.BOS]} ; Market Structure "
        f"Shift : {e[StructureKind.MSS]}",
        f"Cassures de niveaux : {breakouts} (dont {e[StructureKind.SORTIE_CONSOLIDATION]} sortie(s) de "
        f"consolidation) ; tenues : {e[StructureKind.CASSURE_TENUE]} ; fausses : "
        f"{e[StructureKind.FAUSSE_CASSURE]} ; indéterminées : {e[StructureKind.CASSURE_INDETERMINEE]} "
        f"(suivi sur {p.breakout.confirm_bars} clôtures)",
        f"Consolidations : {e[StructureKind.CONSOLIDATION]} ; expansions de range : "
        f"{e[StructureKind.EXPANSION_BARRE]} ; expansions de séance : {e[StructureKind.EXPANSION_SEANCE]} ; "
        f"changements de régime : {e[StructureKind.REGIME]}",
    ]
