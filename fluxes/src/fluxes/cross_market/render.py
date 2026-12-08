"""Records (JSON lines) and French lines of the cross-market engine v1 (docs/formulas/cross_market_v1.md).
Pure: the display clock is given."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from itertools import pairwise
from statistics import median

from fluxes.cross_market.engine import (
    FORMULA_ID,
    NOT_MEASURED,
    OK,
    REJECTED,
    STATUSES,
    VALIDATION,
    CrossDay,
    CrossMinute,
    Estimate,
    Mapped,
    SpySpxDay,
)

Clock = Callable[[int], str]


def fr(value: float, digits: int = 2) -> str:
    """French number: space between thousands, comma before decimals."""
    text = f"{value:,.{digits}f}".replace(",", " ")
    return text.replace(".", ",") if digits else text


def _round(value: float | None, digits: int) -> float | None:
    return None if value is None else round(value, digits)


def stats(values: Iterable[float], digits: int) -> dict[str, float] | None:
    """Count, minimum, median, 90th percentile (nearest rank) and maximum; None without values."""
    ordered = sorted(values)
    if not ordered:
        return None
    rank = max(1, math.ceil(0.9 * len(ordered)))
    return {
        "n": len(ordered),
        "min": round(ordered[0], digits),
        "mediane": round(float(median(ordered)), digits),
        "p90": round(ordered[rank - 1], digits),
        "max": round(ordered[-1], digits),
    }


def basis_path(day: CrossDay) -> list[tuple[int, float]]:
    """Median basis of each minute that had pairs: (start of the minute, ES points)."""
    return [(m.start_ns, m.basis) for m in day.minutes if m.basis is not None]


def status_counts(day: CrossDay) -> dict[str, int]:
    counts = day.statuses()
    return {status: counts.get(status, 0) for status in STATUSES}


# ======================================================================================= records
def mapped_to_dict(mapped: Mapped) -> dict[str, object]:
    return {
        "niveau": mapped.name,
        "valeur": mapped.value,
        "es_bas": mapped.price(mapped.low_ticks),
        "es_centre": mapped.price(mapped.centre_ticks),
        "es_haut": mapped.price(mapped.high_ticks),
        "incertitude_points_es": _round(mapped.uncertainty, 4),
        "limite_points_es": _round(mapped.limit, 4),
        "statut": mapped.status,
        "raison": mapped.reason,
    }


def estimate_to_dict(est: Estimate | None) -> dict[str, object] | None:
    if est is None:
        return None
    return {
        "paires": est.pairs,
        "ecartees_a_chaque_bout": est.set_aside,
        "rapport_bas": round(est.low, 8),
        "rapport_median": round(est.median, 8),
        "rapport_haut": round(est.high, 8),
        "basis_median_points": round(est.basis, 4),
        "couverture_nominale": round(est.nominal, 4),
    }


def minute_to_dict(minute: CrossMinute, clock: Clock) -> dict[str, object]:
    return {
        "type": "minute",
        "canal": minute.channel,
        "symbole": minute.symbol,
        "jour": minute.day.isoformat(),
        "debut": clock(minute.start_ns),
        "debut_ns": minute.start_ns,
        "paires_minute": minute.pairs,
        "basis_minute_points": _round(minute.basis, 4),
        "paires_fenetre": minute.window_pairs,
        "fenetre": estimate_to_dict(minute.estimate),
        "statut": minute.status,
        "raison": minute.spot.reason,
        "spot": mapped_to_dict(minute.spot),
        "niveaux": [mapped_to_dict(level) for level in minute.levels],
        "reponse_brute": minute.response_ref,
        "formule": FORMULA_ID,
        "validation": VALIDATION,
    }


def day_to_dict(day: CrossDay, clock: Clock) -> dict[str, object]:
    path = basis_path(day)
    inside, evaluated, nominal = day.coverage()
    best = day.best_lag
    return {
        "type": "journee",
        "canal": day.channel,
        "symbole": day.symbol,
        "jour": day.day.isoformat(),
        "reponses_nouvelles": day.fresh,
        "paires": len(day.pairs),
        "ecartees": dict(day.skipped),
        "age_es_ms": stats((p.es_age_ms for p in day.pairs), 1),
        "basis_points": None
        if not path
        else {
            "premiere_minute": clock(path[0][0]),
            "premier": round(path[0][1], 4),
            "derniere_minute": clock(path[-1][0]),
            "dernier": round(path[-1][1], 4),
            "plus_bas": round(min(b for _, b in path), 4),
            "plus_haut": round(max(b for _, b in path), 4),
        },
        "rapport": stats((p.ratio for p in day.pairs), 8),
        "minutes": status_counts(day),
        "incertitude_points_es": stats(
            (m.spot.uncertainty for m in day.minutes if m.spot.uncertainty is not None), 4
        ),
        "limite_points_es": stats((m.spot.limit for m in day.minutes if m.spot.limit is not None), 4),
        "couverture_un_pas": {
            "dans_l_intervalle": inside,
            "evaluees": evaluated,
            "attendue": _round(nominal, 4),
        },
        "erreur_centre_ticks": stats(
            (float(p.centre_error_ticks) for p in day.pairs if p.centre_error_ticks is not None), 1
        ),
        "decalages": [
            {"decalage_s": d.lag_s, "pas": d.steps, "dispersion_points": _round(d.dispersion, 4)}
            for d in day.lags
        ],
        "decalage_configure_s": day.lag_s,
        "decalage_dispersion_minimale_s": None if best is None else best.lag_s,
        "formule": FORMULA_ID,
        "validation": VALIDATION,
    }


def _successive_ratio_dispersion(ratios: Sequence[float]) -> float | None:
    diffs = [abs(b - a) for a, b in pairwise(ratios)]
    return float(median(diffs)) if diffs else None


def spy_spx_to_dict(day: SpySpxDay) -> dict[str, object]:
    dispersion = _successive_ratio_dispersion(day.ratios)
    return {
        "type": "spy_spx",
        "jour": day.day.isoformat(),
        "reponses_spx": day.spx_points,
        "reponses_spy": day.spy_points,
        "ecart_maximal_ms": day.max_gap_ms,
        "paires": len(day.ratios),
        "rapport": stats(day.ratios, 8),
        "dispersion_successive": _round(dispersion, 8),
        "ecart_ms": stats(day.gaps_ms, 1),
        "formule": FORMULA_ID,
    }


# ======================================================================================= lines
def day_lines(day: CrossDay, clock: Clock) -> list[str]:
    """What a session of one channel and one ES symbol gave, in a few lines."""
    counts = status_counts(day)
    lines = [
        f"Inter-marchés {day.channel} / {day.symbol}, {day.day.isoformat()} : "
        f"{fr(len(day.pairs), 0)} paire(s) sur {fr(day.fresh, 0)} réponse(s) nouvelle(s) de la séance ; "
        f"minutes {OK} {counts[OK]}, "
        f"{REJECTED} {counts[REJECTED]}, {NOT_MEASURED} {counts[NOT_MEASURED]}"
    ]
    path = basis_path(day)
    if path:
        low, high = min(b for _, b in path), max(b for _, b in path)
        lines.append(
            f"  basis {day.symbol} - {day.channel} (médiane par minute) : {fr(path[0][1])} à "
            f"{clock(path[0][0])}, {fr(path[-1][1])} à {clock(path[-1][0])}, entre {fr(low)} et {fr(high)} "
            "point(s)"
        )
    inside, evaluated, nominal = day.coverage()
    uncertainty = [m.spot.uncertainty for m in day.minutes if m.spot.uncertainty is not None]
    limit = [m.spot.limit for m in day.minutes if m.spot.limit is not None]
    parts: list[str] = []
    if uncertainty and limit:
        parts.append(
            f"incertitude médiane {fr(float(median(uncertainty)))} point(s) ES pour une limite médiane de "
            f"{fr(float(median(limit)))}"
        )
    if evaluated and nominal is not None:
        parts.append(
            f"couverture un pas en avant {fr(100 * inside / evaluated, 1)} % (attendue environ "
            f"{fr(100 * nominal, 1)} %)"
        )
    best = day.best_lag
    if best is not None:
        parts.append(
            f"basis le moins dispersé au décalage {fr(best.lag_s, 1)} s (configuré : {fr(day.lag_s, 1)} s)"
        )
    if parts:
        lines.append("  " + " ; ".join(parts))
    if day.skipped:
        lines.append("  sans paire : " + ", ".join(f"{why} {n}" for why, n in day.skipped))
    return lines


def spy_spx_lines(day: SpySpxDay) -> list[str]:
    ratio = stats(day.ratios, 6)
    gap = stats(day.gaps_ms, 0)
    if ratio is None or gap is None:
        return [
            f"SPY / SPX, {day.day.isoformat()} : aucune paire de snapshots à moins de "
            f"{fr(day.max_gap_ms / 1000, 1)} s ({day.spy_points} SPY, {day.spx_points} SPX nouveaux)"
        ]
    return [
        f"SPY / SPX, {day.day.isoformat()} : {fr(ratio['n'], 0)} paire(s) de snapshots à moins de "
        f"{fr(day.max_gap_ms / 1000, 1)} s ; rapport médian {fr(ratio['mediane'], 6)} "
        f"(de {fr(ratio['min'], 6)} à {fr(ratio['max'], 6)}) ; écart médian {fr(gap['mediane'], 0)} ms"
    ]


def skipped_lines(skipped: Mapping[tuple[str, str], int], fresh: Mapping[str, int]) -> list[str]:
    """Responses of each channel that made no pair at all, by reason."""
    lines: list[str] = []
    for channel in sorted({c for c, _ in skipped} | set(fresh)):
        reasons = sorted((why, n) for (c, why), n in skipped.items() if c == channel)
        text = ", ".join(f"{why} {n}" for why, n in reasons) or "aucune"
        lines.append(
            f"Inter-marchés {channel} : {fresh.get(channel, 0)} réponse(s) nouvelle(s) de la séance avec un "
            f"spot ; sans paire : {text}"
        )
    return lines
