"""Checks of the cross-market engine v1 on REAL recordings (``fluxes valider intermarche``,
docs/formulas/cross_market_v1.md §9).

They measure how the FederGEX and ES clocks pair, how the relation between the prices behaves through the
session, how often a level can be mapped onto ES, and how well the window's interval covers the next pair.
Every check is a measure (INFO): it says whether the mapping is usable on your data, never whether a level
predicts anything. Pure: the display clock is given.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence

from fluxes.cross_market.engine import NOT_MEASURED, OK, REJECTED, CrossDay, CrossMinute, SpySpxDay
from fluxes.cross_market.render import basis_path, fr, status_counts
from fluxes.validation.federgex_checks import Check, CheckStatus, csv_text, reason_key, spread, spread_text

SYNC = "synchronisation"
RELATION = "relation"
MAPPING = "correspondance"
QUALITY = "qualite"
EXAMPLES = 5

Clock = Callable[[int], str]


def _info(label: str, topic: str, code: str, value: str, detail: str, *, measured: bool = True) -> Check:
    status = CheckStatus.INFO if measured else CheckStatus.NON_MESURABLE
    return Check(label, topic, code, status, value if measured else "rien à mesurer", detail)


def response_checks(skipped: Mapping[tuple[str, str], int], fresh: Mapping[str, int]) -> list[Check]:
    """Per channel: the new responses of the session, and why some made no pair at all."""
    out: list[Check] = []
    for channel in sorted({c for c, _ in skipped} | set(fresh)):
        reasons = sorted((why, n) for (c, why), n in skipped.items() if c == channel)
        out.append(
            _info(
                channel,
                SYNC,
                "reponses",
                f"{fr(fresh.get(channel, 0), 0)} réponse(s) nouvelle(s) de la séance avec un spot ; "
                "sans paire : " + (", ".join(f"{why} {fr(n, 0)}" for why, n in reasons) or "aucune"),
                "Seules les réponses nouvelles (FRAIS : contenu changé) de la séance régulière, avec un "
                "spot, font des paires : une réponse INCHANGE répète un spot ancien sous une heure nouvelle.",
            )
        )
    return out


def _lag_value(day: CrossDay) -> str:
    best, configured = day.best_lag, day.configured
    if best is None or best.dispersion is None:
        return "aucune paire successive"
    at = (
        f"{fr(configured.dispersion, 3)} point(s)"
        if configured is not None and configured.dispersion is not None
        else "non mesuré"
    )
    return (
        f"basis le moins dispersé au décalage {fr(best.lag_s, 1)} s ({fr(best.dispersion, 3)} point(s) "
        f"entre paires successives) ; au décalage configuré {fr(day.lag_s, 1)} s : {at}"
    )


def _not_ok_examples(minutes: Sequence[CrossMinute], clock: Clock) -> tuple[str, ...]:
    """The first minute of each reason (numbers aside) for which the spot could not be mapped."""
    seen: dict[str, str] = {}
    counts: Counter[str] = Counter()
    for minute in minutes:
        if minute.status == OK or minute.spot.reason is None:
            continue
        key = f"{minute.status} {reason_key(minute.spot.reason)}"
        counts[key] += 1
        seen.setdefault(key, f"{clock(minute.start_ns)} {minute.status} : {minute.spot.reason}")
    ordered = sorted(counts, key=lambda k: (-counts[k], k))[:EXAMPLES]
    return tuple(f"{seen[k]} ({counts[k]} minute(s) pour cette raison)" for k in ordered)


def day_checks(day: CrossDay, clock: Clock) -> list[Check]:
    """What one session of one channel and one ES symbol shows."""
    label = f"{day.channel} -> {day.symbol} {day.day.isoformat()}"
    pairs = day.pairs
    share = f" ({fr(100 * len(pairs) / day.fresh, 1)} %)" if day.fresh else ""
    skipped = ", ".join(f"{why} {fr(n, 0)}" for why, n in day.skipped) or "aucune"
    ages = spread(p.es_age_ms for p in pairs)
    path = basis_path(day)
    counts = status_counts(day)
    uncertainty = spread(m.spot.uncertainty for m in day.minutes if m.spot.uncertainty is not None)
    limit = spread(m.spot.limit for m in day.minutes if m.spot.limit is not None)
    inside, evaluated, nominal = day.coverage()
    errors = spread(float(p.centre_error_ticks) for p in pairs if p.centre_error_ticks is not None)
    out = [
        _info(
            label,
            SYNC,
            "paires",
            f"{fr(len(pairs), 0)} sur {fr(day.fresh, 0)} réponse(s) nouvelle(s){share} ; "
            f"sans paire : {skipped}",
            "Une paire : le spot d'une réponse nouvelle à l'heure de son snapshot (FederGEX) et la dernière "
            "transaction ES à cette heure (heure de la bourse), assez récente, dans une barre complète.",
            measured=day.fresh > 0,
        ),
        _info(
            label,
            SYNC,
            "age_es",
            spread_text(ages, "ms", 1),
            "Âge de la transaction ES utilisée, à l'heure visée : le prix ES a pu bouger pendant ce temps.",
            measured=ages.n > 0,
        ),
        _info(
            label,
            SYNC,
            "decalage",
            _lag_value(day),
            "Pour chaque décalage essayé, médiane de l'écart absolu entre les basis de deux paires "
            "successives. Le plus faible aligne le mieux l'heure du spot FederGEX sur l'heure de la bourse. "
            "Il n'est JAMAIS appliqué par FLUXES : à reporter dans config/cross_market.yaml seulement s'il "
            "se répète de séance en séance. Tableau complet : fichier _decalages.csv.",
            measured=day.best_lag is not None,
        ),
        _info(
            label,
            RELATION,
            "basis",
            "aucune minute avec des paires"
            if not path
            else (
                f"premier {fr(path[0][1])} ({clock(path[0][0])}), dernier {fr(path[-1][1])} "
                f"({clock(path[-1][0])}), plus bas {fr(min(b for _, b in path))}, plus haut "
                f"{fr(max(b for _, b in path))} point(s)"
            ),
            f"Basis {day.symbol} - {day.channel} : médiane des paires de chaque minute. Sa part de portage "
            "(taux moins dividendes jusqu'à l'échéance) tend lentement vers zéro à l'échéance ; un saut se "
            "regarde minute par minute dans le fichier _minutes.csv.",
            measured=bool(path),
        ),
        _info(
            label,
            RELATION,
            "rapport",
            spread_text(spread(p.ratio for p in pairs), "", 6),
            f"Rapport {day.symbol} / {day.channel} de chaque paire : la correspondance d'un niveau utilise "
            "ses quantiles sur la fenêtre glissante, jamais une valeur fixe.",
            measured=bool(pairs),
        ),
        Check(
            label,
            MAPPING,
            "minutes",
            CheckStatus.INFO if day.minutes else CheckStatus.NON_MESURABLE,
            f"{OK} {counts[OK]}, {REJECTED} {counts[REJECTED]}, {NOT_MEASURED} {counts[NOT_MEASURED]} sur "
            f"{len(day.minutes)} minute(s)",
            "Statut de la correspondance du spot à la fin de chaque minute. REJETE : incertitude au-delà de "
            "la moitié de l'écart entre les strikes autour du spot. NON_MESURE : trop peu de paires dans la "
            "fenêtre, ou spot hors des strikes fournis. Les plus fréquentes raisons en exemples.",
            _not_ok_examples(day.minutes, clock),
        ),
        _info(
            label,
            MAPPING,
            "incertitude",
            f"{spread_text(uncertainty, 'point(s) ES', 2)} ; limite : {spread_text(limit, 'point(s) ES', 2)}",
            "Incertitude : demi-largeur de la zone ES du spot à la fin de chaque minute. Limite : moitié de "
            "l'écart entre les strikes autour du spot, en points ES.",
            measured=uncertainty.n > 0,
        ),
        _info(
            label,
            QUALITY,
            "couverture_un_pas",
            "aucune paire évaluée"
            if not evaluated or nominal is None
            else (
                f"{fr(inside, 0)} sur {fr(evaluated, 0)} nouvelle(s) paire(s) dans la zone de la fenêtre "
                f"précédente ({fr(100 * inside / evaluated, 1)} %) ; attendu environ {fr(100 * nominal, 1)} %"
            ),
            "Chaque nouvelle paire est comparée à la zone du spot donnée par la fenêtre qui la précède, "
            "jamais par elle-même. Attendu : la part théorique si les paires étaient interchangeables. "
            "Nettement en dessous, la zone est trop étroite (le basis bouge plus vite que la fenêtre ne "
            "le suit) ; nettement au-dessus, plus large que nécessaire.",
            measured=evaluated > 0,
        ),
        _info(
            label,
            QUALITY,
            "erreur_centre",
            spread_text(errors, "tick(s)"),
            "Écart entre le prix ES de chaque nouvelle paire et le centre de la zone donnée par la fenêtre "
            "précédente, en ticks.",
            measured=errors.n > 0,
        ),
    ]
    return out


def spy_spx_checks(day: SpySpxDay) -> list[Check]:
    label = f"SPY/SPX {day.day.isoformat()}"
    gap = fr(day.max_gap_ms / 1000, 1)
    measured = bool(day.ratios)
    return [
        _info(
            label,
            RELATION,
            "paires",
            f"{fr(len(day.ratios), 0)} paire(s) de snapshots à moins de {gap} s, sur "
            f"{fr(day.spy_points, 0)} SPY et {fr(day.spx_points, 0)} SPX nouveaux",
            "Chaque snapshot SPY nouveau est apparié au snapshot SPX nouveau le plus proche en heure du "
            "fournisseur, s'il en est assez près.",
            measured=day.spy_points > 0,
        ),
        _info(
            label,
            RELATION,
            "rapport",
            spread_text(spread(day.ratios), "", 6),
            "SPY / SPX de chaque paire. Il varie peu dans une journée : sa dispersion vient surtout de "
            "l'arrondi de SPY au cent et de l'écart entre les deux snapshots.",
            measured=measured,
        ),
        _info(
            label,
            SYNC,
            "ecart",
            spread_text(spread(day.gaps_ms), "ms"),
            "Écart entre les heures des deux snapshots d'une paire.",
            measured=measured,
        ),
    ]


def _cell(value: float | None, digits: int) -> str:
    return "" if value is None else f"{value:.{digits}f}".replace(".", ",")


def minutes_csv(minutes: Sequence[CrossMinute], clock: Clock) -> str:
    """One line per minute: the relation and the mapping of the spot (separator « ; », decimal comma)."""
    rows = []
    for m in minutes:
        est, spot = m.estimate, m.spot
        rows.append(
            (
                m.channel,
                m.symbol,
                m.day.isoformat(),
                clock(m.start_ns),
                m.pairs,
                _cell(m.basis, 4),
                m.window_pairs,
                _cell(None if est is None else est.low, 8),
                _cell(None if est is None else est.median, 8),
                _cell(None if est is None else est.high, 8),
                _cell(spot.value, 2),
                _cell(spot.price(spot.low_ticks), 2),
                _cell(spot.price(spot.centre_ticks), 2),
                _cell(spot.price(spot.high_ticks), 2),
                _cell(spot.uncertainty, 4),
                _cell(spot.limit, 4),
                m.status,
                spot.reason or "",
            )
        )
    return csv_text(
        (
            "canal",
            "symbole",
            "jour",
            "minute",
            "paires_minute",
            "basis_minute",
            "paires_fenetre",
            "rapport_bas",
            "rapport_median",
            "rapport_haut",
            "spot",
            "es_bas",
            "es_centre",
            "es_haut",
            "incertitude_points_es",
            "limite_points_es",
            "statut",
            "raison",
        ),
        rows,
    )


def lags_csv(days: Sequence[CrossDay]) -> str:
    """One line per session and candidate lag: the dispersion of successive bases."""
    rows = [
        (
            d.channel,
            d.symbol,
            d.day.isoformat(),
            _cell(lag.lag_s, 1),
            lag.steps,
            _cell(lag.dispersion, 4),
            "oui" if lag.lag_s == d.lag_s else "",
        )
        for d in days
        for lag in d.lags
    ]
    return csv_text(
        ("canal", "symbole", "jour", "decalage_s", "paires_successives", "dispersion_points", "configure"),
        rows,
    )
