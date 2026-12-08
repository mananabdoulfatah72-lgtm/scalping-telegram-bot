"""French rendering of the volatility and market-regime v1 events, states and day profiles, and their JSON
form.

Volatility and moves in ticks, volume in contracts, ranks in [0, 1]. These outputs describe the user's
market data: personal use only, never to be published.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from fluxes.contracts.events import NATURE_FR, QUALITY_FR
from fluxes.core.enums import QualityStatus
from fluxes.core.metrics import MetricValue
from fluxes.core.time import format_ns_iso
from fluxes.volatility.engine import (
    DIMENSION_FR,
    FORMULA_ID,
    LABEL_FR,
    LABELS,
    UNDETERMINED,
    DayProfile,
    Dimension,
    PeriodSummary,
    Rank,
    SymbolVolatility,
    VolatilityEvent,
    VolatilityKind,
    VolatilityState,
)

Label = Callable[[int], str]
"""Source time (ns) -> local clock text, e.g. ``OrderFlowSettings.label``."""


def _round(value: float | None, digits: int = 4) -> float | None:
    return None if value is None else round(value, digits)


def event_line(event: VolatilityEvent, label: Label) -> str:
    quality = "" if event.quality is QualityStatus.OK else f" (données {QUALITY_FR[event.quality]})"
    return (
        f"  -> {label(event.at_ns)} {event.symbol} VOLATILITÉ [{NATURE_FR[event.nature]} ; "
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


def event_to_dict(event: VolatilityEvent, label: Label, source: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "type": "evenement",
        "moteur": "volatilite",
        "id": event.event_id,
        "genre": event.kind.value,
        "sens": None if event.sens is None else event.sens.value,
        "nature": event.nature.value,
        "validation": event.validation,
        "symbole": event.symbol,
        "heure_utc": format_ns_iso(event.at_ns),
        "heure_locale": label(event.at_ns),
        "fenetre_source_utc": [format_ns_iso(event.window[0]), format_ns_iso(event.window[1])],
        "texte": event.text,
        "faits": [_fact_json(fact) for fact in event.facts],
        "parametres": dict(event.parameters),
        "qualite": event.quality.value,
        "raisons": list(event.reasons),
        "source": dict(source),
    }


def _rank_json(rank: Rank) -> dict[str, Any]:
    return {
        "etiquette": rank.label,
        "valeur": _round(rank.value),
        "rang": _round(rank.rank),
        "valeurs_de_reference": rank.reference_values,
        "seances_de_reference": rank.reference_sessions,
        "raison": rank.reason,
    }


def state_to_dict(state: VolatilityState, label: Label) -> dict[str, Any]:
    """Everything known at the end of the bar: one record per bar, the features a study can use."""
    return {
        "type": "etat",
        "moteur": "volatilite",
        "formule": FORMULA_ID,
        "symbole": state.symbol,
        "debut_utc": format_ns_iso(state.start_ns),
        "fin_utc": format_ns_iso(state.end_ns),
        "debut_local": label(state.start_ns),
        "journee": state.trading_day.isoformat(),
        "periode": state.period,
        "transactions_completes": state.complete,
        "barres_contigues": state.chain,
        "volatilite_courte_ticks": _round(state.rv_short),
        "volatilite_longue_ticks": _round(state.rv_long),
        "rapport_courte_longue": _round(state.ratio),
        "efficacite": _round(state.efficiency),
        "mouvement_net_ticks": state.net_ticks,
        "volume": state.volume,
        "regimes": {rank.dimension.value: _rank_json(rank) for rank in state.ranks},
    }


def _period_json(period: PeriodSummary) -> dict[str, Any]:
    return {
        "nom": period.name,
        "debut_utc": format_ns_iso(period.start_ns),
        "fin_utc": format_ns_iso(period.end_ns),
        "complete": period.complete,
        "barres_attendues": period.expected_bars,
        "barres_completes": period.complete_bars,
        "volatilite_ticks": _round(period.rv),
        "volume": period.volume,
        "etendue_ticks": period.range_ticks,
        "mouvement_net_ticks": period.net_ticks,
        "efficacite": _round(period.efficiency),
    }


def profile_to_dict(profile: DayProfile) -> dict[str, Any]:
    """The day as the next sessions will see it (the per-bar features stay in the profile file)."""
    return {
        "type": "journee",
        "moteur": "volatilite",
        "formule": FORMULA_ID,
        "symbole": profile.symbol,
        "instrument": profile.instrument,
        "journee": profile.trading_day.isoformat(),
        "barres": len(profile.bars),
        "valeurs_connues": profile.values,
        "periodes": [_period_json(period) for period in profile.periods],
    }


def profile_line(profile: DayProfile) -> str:
    complete = [p.name for p in profile.periods if p.complete]
    partial = [p.name for p in profile.periods if not p.complete]
    parts = [f"{len(profile.bars)} barres", f"{profile.values} valeurs de référence"]
    parts.append(f"périodes complètes : {', '.join(complete) or 'aucune'}")
    if partial:
        parts.append(f"incomplètes : {', '.join(partial)}")
    return (
        f"Journée {profile.trading_day.isoformat()} {profile.symbol} (volatilité, référence "
        f"{profile.instrument}) : " + " ; ".join(parts)
    )


def _labels_line(engine: SymbolVolatility, dimension: Dimension) -> str:
    counts = engine.totals.labels
    names = (*LABELS[dimension], UNDETERMINED)
    shares = ", ".join(f"{LABEL_FR[name]} {counts[(dimension, name)]}" for name in names)
    return f"{DIMENSION_FR[dimension]} : {shares}"


def volatility_summary_lines(engine: SymbolVolatility) -> list[str]:
    t = engine.totals
    e = t.events
    p = engine.params
    ref = p.reference
    determined = ", ".join(f"{DIMENSION_FR[d]} {t.determined[d]}" for d in Dimension)
    lines = [
        f"--- Volatilité et régimes v1 {engine.symbol} : NON VALIDÉS STATISTIQUEMENT, paramètres de départ "
        "(config/volatility.yaml) ---",
        f"Barres : {t.bars} ; transactions complètes : {t.complete} ; ruptures de continuité (trou ou barre "
        f"incomplète) : {t.breaks}",
        f"Référence : {t.history_sessions} séance(s) précédente(s) de {engine.spec.root} disponible(s) au "
        f"départ (jusqu'à {ref.sessions} retenues ; mêmes heures ± {ref.minutes} min ; au moins "
        f"{ref.min_values} valeurs pour classer une barre)",
        f"Barres classées (régime déterminé) : {determined}",
        "Régimes par barre : " + " ; ".join(_labels_line(engine, d) for d in Dimension),
        f"Changements de régime annoncés (après {p.confirm_bars} barres) : volatilité faible "
        f"{e[VolatilityKind.VOLATILITE_FAIBLE]}, normale {e[VolatilityKind.VOLATILITE_NORMALE]}, forte "
        f"{e[VolatilityKind.VOLATILITE_FORTE]} ; contraction {e[VolatilityKind.CONTRACTION_VOLATILITE]}, "
        f"stable {e[VolatilityKind.VOLATILITE_STABLE]}, expansion {e[VolatilityKind.EXPANSION_VOLATILITE]} ; "
        f"range {e[VolatilityKind.MARCHE_EN_RANGE]}, intermédiaire {e[VolatilityKind.MARCHE_INTERMEDIAIRE]}, "
        f"directionnel {e[VolatilityKind.MARCHE_DIRECTIONNEL]}",
        f"Expansions directionnelles : {e[VolatilityKind.EXPANSION_DIRECTIONNELLE]} ; volumes inhabituels : "
        f"faibles {e[VolatilityKind.VOLUME_FAIBLE]}, élevés {e[VolatilityKind.VOLUME_ELEVE]} ; périodes "
        f"résumées : {e[VolatilityKind.PERIODE]}",
    ]
    if t.bars and not any(t.determined.values()):
        lines.append(
            "Aucun régime déterminé : la référence aux mêmes heures des séances précédentes est encore "
            "insuffisante (elle se construit séance après séance, à chaque suivi et à chaque rejeu)."
        )
    return lines
