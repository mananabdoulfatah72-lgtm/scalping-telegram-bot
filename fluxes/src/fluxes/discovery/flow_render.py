"""Report 2 of the research directive: the 14 order-flow dimensions (markdown and CSV tables)."""

from __future__ import annotations

import csv
import io
import math
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime
from datetime import time as clock
from typing import Final
from zoneinfo import ZoneInfo

from fluxes.core.time import datetime_to_ns, ns_to_zone
from fluxes.discovery.flow_dimensions import (
    AMPLITUDE,
    DIMENSIONS,
    NEEDS_TEXT,
    SIGNED,
    VARIABLES,
    DimensionRow,
    Variable,
)
from fluxes.discovery.flow_stats import (
    CONTROL_TEXT,
    FDR_LEVEL,
    Contemporaneous,
    Controlled,
    Distribution,
    EventTest,
    LinkTest,
    StatsResult,
    StatsSettings,
)

NATURE_TEXT: Final[Mapping[str, str]] = {
    "BRUTE": "champ reçu tel quel",
    "CALCULEE": "calcul exact sur les événements reçus",
    "APPROXIMATION": "estimation de ce que le flux ne transmet pas",
}

LIMITS: Final[Mapping[int, str]] = {
    1: "Le côté agresseur est celui que fournit la plateforme ; l'API ne dit pas s'il vient de la bourse ou "
    "d'un calcul. Une barre où il manque pour une partie du volume n'a pas de delta (jamais estimé).",
    2: "Le CVD de séance n'est exact que si aucune barre de la séance ne manque : il s'arrête à la première "
    "lacune et n'est jamais recollé.",
    3: "Calculé sur les mises à jour de cotation reçues : si la plateforme regroupe plusieurs changements en "
    "un message, les changements intermédiaires manquent.",
    4: "Calculé sur les instantanés périodiques du carnet de la plateforme, pas sur chaque événement : "
    "APPROXIMATION du MLOFI de Xu, Gould et Howison. Un niveau absent d'un instantané n'est jamais complété.",
    5: "Liquidité affichée seulement : ni ordres cachés, ni partie cachée des icebergs, ni liquidité "
    "implicite non affichée.",
    6: "Carnet agrégé par prix : une baisse de quantité ne dit pas si c'est une annulation ou une exécution. "
    "L'annulation est ESTIMÉE en retirant le volume exécuté au même prix dans la barre ; les écarts "
    "d'horodatage, les icebergs et la liquidité implicite faussent l'estimation.",
    7: "L'absorption n'est pas une donnée du flux : c'est une inférence (volume exécuté à un prix qui tient, "
    "rechargé par des ajouts). Un ajout ne dit pas qui l'a fait (iceberg ou nouvel ordre).",
    8: "Indice de Herfindahl et déséquilibre sur les niveaux reçus et la liquidité affichée seulement.",
    9: "Variation d'une barre à la suivante : il faut deux barres contiguës mesurées.",
    10: "Nombre de messages reçus : un regroupement des messages par la plateforme réduit ce nombre sans que "
    "le marché change.",
    11: "Défini seulement sur les barres qui font un nouvel extrême des barres de référence : peu "
    "d'observations, et aucune pendant les premières barres de la séance.",
    12: "Les suites s'arrêtent à la fin de la barre ; ordre de réception des transactions.",
    13: "Seuil repris du moteur (multiple de la médiane des barres précédentes de la même séance) : aucune "
    "barre postérieure n'est lue pour le fixer.",
    14: "Divergence de signe sans seuil : une divergence minime compte autant qu'une grande.",
}


def _fr(value: float | None, digits: int = 2) -> str:
    if value is None or not math.isfinite(value):
        return "-"
    return f"{value:.{digits}f}".replace(".", ",")


def _p(value: float) -> str:
    if not math.isfinite(value):
        return "-"
    return _fr(value, 4) if value >= 0.0001 else "< 0,0001"


def _pct(value: float) -> str:
    return "-" if not math.isfinite(value) else f"{100 * value:.1f} %".replace(".", ",")


def _csv(header: Sequence[str], rows: Iterable[Sequence[object]], digits: int = 6) -> str:
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow(
            [
                ""
                if v is None or (isinstance(v, float) and not math.isfinite(v))
                else (f"{v:.{digits}g}".replace(".", ",") if isinstance(v, float) else v)
                for v in row
            ]
        )
    return out.getvalue()


def _needed(value: int | None, current: int) -> str:
    if value is None:
        return "aucun effet observé"
    extra = max(0, value - current)
    return f"{value} ({'+' + str(extra) if extra else 'déjà atteint'})"


def verdict(links: Sequence[LinkTest], events: Sequence[EventTest], measured: int) -> str:
    if measured == 0:
        return "INÉVALUABLE (aucune barre mesurée)"
    qs = [t.q_value for t in links if math.isfinite(t.q_value)] + [
        e.q_value for e in events if math.isfinite(e.q_value)
    ]
    if not qs:
        return "NON TESTÉE (descriptive ou trop peu de données)"
    if min(qs) > FDR_LEVEL:
        return "AUCUN LIEN après correction"
    if any(t.target == SIGNED and t.q_value <= FDR_LEVEL for t in links) or any(
        e.q_value <= FDR_LEVEL for e in events
    ):
        return "LIEN DE SENS À CONFIRMER (q ≤ 0,05 ; exploratoire, à geler puis tester hors échantillon)"
    return (
        "LIEN D'AMPLITUDE À CONFIRMER (q ≤ 0,05 ; taille du mouvement, pas sa direction ; exploratoire, "
        "à geler puis tester hors échantillon)"
    )


def _kept(q: float) -> bool:
    return math.isfinite(q) and q <= FDR_LEVEL


def _held(control: Controlled | None) -> bool:
    return control is not None and _kept(control.q_value)


def control_verdict(links: Sequence[LinkTest]) -> str:
    """How many of the links kept without control (q <= 0.05) are still kept once the time of day, then
    also the bar's own price activity, are removed."""
    kept = [t for t in links if _kept(t.q_value)]
    if not kept:
        return "-"
    hour = [t for t in kept if t.hour is not None]
    both = [t for t in kept if t.partial is not None]
    text = f"heure : {sum(_held(t.hour) for t in hour)}/{len(hour)}"
    return text + (f" ; heure + barre : {sum(_held(t.partial) for t in both)}/{len(both)}" if both else "")


def reading(t: LinkTest) -> str:
    """What the two controls say of one link (the control heure + barre removes the time of day too)."""
    text = _reading(t)
    if _held(t.partial) and t.partial is not None and t.partial.rho * t.rho < 0:
        text += " ; sens inversé par rapport au lien sans contrôle"
    return text


def _reading(t: LinkTest) -> str:
    if _kept(t.q_value):
        if not _held(t.hour):
            if _held(t.partial):
                return (
                    "l'heure seule ne tranche pas ; tient une fois l'heure et la barre retirées : à confirmer"
                )
            return "disparaît une fois l'heure retirée : forme commune de la journée probable"
        if t.partial is None:
            return "tient à l'heure (contrôle de la barre sans objet : la variable est ce contrôle)"
        if _held(t.partial):
            return "tient aux deux contrôles"
        return "tient à l'heure ; rien de plus que l'activité de prix de sa barre"
    if _held(t.hour):
        return "n'apparaît qu'une fois l'heure retirée : à confirmer"
    if _held(t.partial):
        return "n'apparaît qu'avec le contrôle de la barre : à confirmer"
    return "non retenu"


def _cell(control: Controlled | None) -> str:
    if control is None:
        return "sans objet"
    return f"{_fr(control.rho, 3)} [{_fr(control.low, 3)} ; {_fr(control.high, 3)}], q {_p(control.q_value)}"


def _dimension_tests(
    result: StatsResult, dimension: int, symbol: str
) -> tuple[list[LinkTest], list[EventTest]]:
    links = [t for t in result.links if t.dimension == dimension and t.symbol == symbol]
    family = {13: "REACTION", 14: "DIVERGENCE"}.get(dimension)
    events = [e for e in result.events if e.family == family and e.symbol == symbol]
    return links, events


def _distribution_table(variables: Sequence[Variable], stats: Mapping[str, Distribution]) -> list[str]:
    lines = [
        "| Variable | Nature | Mesurées / barres | Séances | Moyenne | Écart-type | p5 | Médiane | p95 | "
        "Part nulle | Autocorr. 1 barre | Raison principale d'absence |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for v in variables:
        d = stats[v.name]
        reason = f"{d.missing[0][0]} ({d.missing[0][1]})" if d.missing else "-"
        lines.append(
            f"| `{v.name}` | {v.nature} | {d.measured} / {d.bars} | {d.sessions} | {_fr(d.mean, 3)} | "
            f"{_fr(d.sd, 3)} | {_fr(d.quantiles[0], 3)} | {_fr(d.quantiles[2], 3)} | "
            f"{_fr(d.quantiles[4], 3)} | {_pct(d.zero_share)} | {_fr(d.lag1, 2)} | {reason} |"
        )
    return lines


def _link_table(links: Sequence[LinkTest], settings: StatsSettings) -> list[str]:
    lines = [
        "| Variable | Cible | Horizon | Paires | Fenêtres indép. | rho [IC 95 %] | p placebo | q (BH) | "
        "rho min. détectable | Séances nécessaires (total) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for t in links:
        target = "mouvement signé" if t.target == SIGNED else "taille du mouvement"
        lines.append(
            f"| `{t.variable}` | {target} | {settings.horizon_label(t.horizon)} | {t.pairs} | "
            f"{_fr(t.independent, 0)} | {_fr(t.rho, 3)} [{_fr(t.low, 3)} ; {_fr(t.high, 3)}] | "
            f"{_p(t.p_value)} | {_p(t.q_value)} | {_fr(t.min_detectable, 3)} | "
            f"{_needed(t.sessions_needed, t.sessions)} |"
        )
    return lines


def _event_table(events: Sequence[EventTest], settings: StatsSettings) -> list[str]:
    lines = [
        "| Source | Horizon | Événements | Indépendants | Séances | Moyenne en ticks [IC 95 %] | Médiane | "
        "Part > 0 | p placebo | q (BH) | Effet min. détectable | Séances nécessaires (total) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for e in events:
        lines.append(
            f"| `{e.source}` | {settings.horizon_label(e.horizon)} | {e.events} | {e.independent} | "
            f"{e.sessions} | {_fr(e.mean, 2)} [{_fr(e.low, 2)} ; {_fr(e.high, 2)}] | {_fr(e.median, 2)} | "
            f"{_pct(e.hit_rate)} | {_p(e.p_value)} | {_p(e.q_value)} | {_fr(e.min_detectable, 2)} | "
            f"{_needed(e.sessions_needed, e.sessions)} |"
        )
    return lines


def _contemporaneous(checks: Sequence[Contemporaneous], names: set[str]) -> list[str]:
    kept = [c for c in checks if c.variable in names]
    if not kept:
        return []
    return [
        "",
        "Contrôle de mesure (pas une hypothèse) : corrélation de rang avec le mouvement de la MÊME barre "
        "(clôture - ouverture). Une mesure de pression bien construite doit l'accompagner ; ce lien n'est "
        "pas prédictif.",
        "",
        "| Variable | rho contemporain [IC 95 %] | Paires |",
        "|---|---|---|",
        *(
            f"| `{c.variable}` | {_fr(c.rho, 3)} [{_fr(c.low, 3)} ; {_fr(c.high, 3)}] | {c.pairs} |"
            for c in kept
        ),
    ]


def report_lines(
    rows: Sequence[DimensionRow],
    result: StatsResult,
    settings: StatsSettings,
    parameters: Mapping[str, str],
    header: Sequence[str],
) -> list[str]:
    lines = ["# 2. Les 14 dimensions order flow", "", *header, ""]
    lines += [
        "> Ce rapport mesure des variables et teste leur lien avec le mouvement futur du prix, de clôture à "
        "clôture, en ticks, SANS coûts : ce ne sont pas des résultats de trade (les études d'événements avec "
        "coûts sont la phase 3). Aucun résultat de ce rapport n'est une validation : un lien q ≤ 0,05 reste "
        "exploratoire tant qu'il n'a pas été gelé puis confirmé hors échantillon.",
        "",
        "Paramètres (repris du moteur order flow v1 et de la commande, aucun réglé sur ces données) :",
        "",
        *(f"- {name} : {value}" for name, value in parameters.items()),
        "",
    ]
    for grid in result.grids:
        stats = {d.name: d for d in result.distributions[grid.symbol]}
        lines += [
            f"## {grid.symbol} : {len(grid.days)} séance(s) ({', '.join(d.isoformat() for d in grid.days)})",
            "",
            "### Synthèse",
            "",
            "| Dimension | Variables testées | Natures | Barres mesurées (la variable la plus mesurée) | "
            "Verdict | Liens retenus qui tiennent aux contrôles |",
            "|---|---|---|---|---|---|",
        ]
        for number, title in DIMENSIONS.items():
            variables = [v for v in VARIABLES if v.dimension == number]
            links, events = _dimension_tests(result, number, grid.symbol)
            tested = sorted({t.variable for t in links} | {e.source for e in events})
            natures = sorted({v.nature for v in variables}) or ["CALCULEE"]
            if number in (13, 14):
                measured = max((e.events for e in events), default=0)
                bars = f"{measured} événement(s)"
            else:
                measured = max((stats[v.name].measured for v in variables), default=0)
                bars = f"{measured} / {stats[variables[0].name].bars}" if variables else "-"
            lines.append(
                f"| {number}. {title} | {', '.join(f'`{t}`' for t in tested) or '-'} | "
                f"{', '.join(natures)} | {bars} | {verdict(links, events, measured)} | "
                f"{control_verdict(links)} |"
            )
        for number, title in DIMENSIONS.items():
            variables = [v for v in VARIABLES if v.dimension == number]
            links, events = _dimension_tests(result, number, grid.symbol)
            lines += ["", f"### {number}. {title}", ""]
            for v in variables:
                lines.append(
                    f"- `{v.name}` ({v.nature} : {NATURE_TEXT[v.nature]} ; {v.unit}) : {v.formula}. "
                    f"Sources : {v.sources}."
                )
            needs = sorted({v.needs for v in variables})
            if needs:
                lines += ["", "Données nécessaires : " + " ; ".join(NEEDS_TEXT[n] for n in needs) + "."]
            if variables:
                lines += ["", *_distribution_table(variables, stats)]
            if links:
                lines += ["", "Lien avec le mouvement futur :", "", *_link_table(links, settings)]
                lines += _contemporaneous(
                    [c for c in result.contemporaneous if c.symbol == grid.symbol],
                    {t.variable for t in links},
                )
            if number == 13:
                lines += [
                    "Événement : |X| >= multiple x médiane de |X| sur les barres précédentes de la séance ; "
                    "réaction = signe(X) x mouvement futur (positive : le prix suit le déséquilibre).",
                    "",
                ]
            if number == 14:
                lines += [
                    "Événement : variable de divergence non nulle ; réaction = son signe x mouvement futur "
                    "(positive : le prix rattrape le delta ou la profondeur).",
                    "",
                ]
            if events:
                lines += ["", *_event_table(events, settings)]
            lines += ["", f"Limites : {LIMITS[number]}"]
    lines += _controls(result, settings)
    lines += _multiple_testing(result, settings)
    lines += [
        "",
        "## Limites générales",
        "",
        "- Mouvements de clôture à clôture sans coûts ni glissement ; une corrélation n'est pas un gain.",
        "- Les horizons se recouvrent d'une barre à la suivante : les fenêtres indépendantes "
        "(paires / horizon) mesurent l'information réelle, bien plus faible que le nombre de paires.",
        "- Intervalle par rééchantillonnage de séances entières : avec peu de séances, il est grossier et "
        "plutôt trop étroit (il ne voit que les séances lues) ; avec une seule séance portant le test, il "
        "n'existe pas (« - »).",
        "- Toutes les séances lues peuvent appartenir au même régime de marché : un lien vu ici peut n'être "
        "qu'un effet de la période (phase 5 : régimes).",
        "- « Séances nécessaires » suppose que l'effet observé est réel ; il est le plus souvent surestimé.",
        "- Un lien d'amplitude prévoit la taille du mouvement (la volatilité), jamais sa direction. Le "
        "placebo garde les valeurs mais pas leur heure : une saisonnalité commune (activité et volatilité "
        "plus fortes à l'ouverture et à la clôture) ou le regroupement de la volatilité suffisent à le "
        "produire. Ce n'est pas un avantage directionnel. Le contrôle de l'heure retire la première ; celui "
        "de la barre, la part du regroupement qui passe par l'activité de la barre elle-même.",
        "- Un lien de sens d'une variable très liée au mouvement de sa propre barre (contrôle de mesure) "
        "peut venir de la seule autocorrélation du prix. Ce que le flux apporte au-delà du prix seul est la "
        "question de la phase 4 (sources : ES seul contre ES + order flow).",
        "- Contrôle de l'heure : le profil de chaque minute vient des autres séances, passées ET futures. "
        "C'est un contrôle descriptif, pas une règle utilisable telle quelle (une règle ne pourrait lire que "
        "les séances passées) ; avec peu de séances il est bruité, et il peut retirer un effet réel qui "
        "serait lui-même lié à l'heure.",
        "- Contrôle de la barre : une droite sur les rangs, estimée une fois sur toutes les séances (son "
        "incertitude n'entre pas dans l'intervalle) ; une dépendance au prix d'une autre forme peut "
        "subsister.",
    ]
    return lines


def _controls(result: StatsResult, settings: StatsSettings) -> list[str]:
    links = result.links
    raw = [t for t in links if _kept(t.q_value)]
    shown = [t for t in links if _kept(t.q_value) or _held(t.hour) or _held(t.partial)]
    lines = [
        "",
        "## Contrôle de l'heure de la journée et de la barre (phase 3)",
        "",
        "Chaque lien avec le futur est testé deux fois de plus, avec la même statistique, le même "
        "rééchantillonnage des séances et le même placebo ; chaque contrôle est corrigé à part "
        "(Benjamini-Hochberg sur ses propres tests : les mêmes hypothèses, testées à nouveau).",
        "",
        f"- **Heure** : la variable et la cible, en rangs, perdent leur moyenne aux mêmes minutes "
        f"(± {settings.hour_window} barre(s)) des AUTRES séances. Une forme commune de la journée (plus "
        "d'activité, moins de profondeur et de plus grands mouvements à l'ouverture et à la clôture) ne "
        "peut plus faire le lien à elle seule.",
        "- **Heure + barre** : elles perdent en plus leur droite des moindres carrés sur l'activité de prix "
        f"de la barre elle-même ({CONTROL_TEXT['signe']} pour une cible signée, "
        f"{CONTROL_TEXT['amplitude']} pour une amplitude) : ce que la variable apporte au-delà du prix de "
        "sa propre barre.",
        "",
        f"Liens retenus sans contrôle (q ≤ 0,05) : {len(raw)}. {_control_counts(raw)} "
        "N'apparaissent qu'avec un contrôle : "
        f"{sum(not _kept(t.q_value) and (_held(t.hour) or _held(t.partial)) for t in links)}.",
        "",
    ]
    if not shown:
        return [*lines, "Aucun lien n'est retenu, avec ou sans contrôle."]
    lines += [
        "| Variable | Cible | Horizon | Sans contrôle : rho [IC 95 %], q | Heure : rho [IC 95 %], q | "
        "Heure + barre : rho [IC 95 %], q | Lecture |",
        "|---|---|---|---|---|---|---|",
    ]
    for t in shown:
        target = "mouvement signé" if t.target == SIGNED else "taille du mouvement"
        lines.append(
            f"| `{t.variable}` | {target} | {settings.horizon_label(t.horizon)} | "
            f"{_fr(t.rho, 3)} [{_fr(t.low, 3)} ; {_fr(t.high, 3)}], q {_p(t.q_value)} | {_cell(t.hour)} | "
            f"{_cell(t.partial)} | {reading(t)} |"
        )
    lines += [
        "",
        "Toutes les lignes, retenues ou non : `2_liens_futurs.csv` (colonnes `_heure` et `_heure_barre`).",
    ]
    return lines


def _control_counts(kept: Sequence[LinkTest]) -> str:
    """Among the links kept without control: how many hold each control, and both."""
    hour = sum(_held(t.hour) for t in kept)
    partial = sum(_held(t.partial) for t in kept)
    both = sum(_held(t.hour) and _held(t.partial) for t in kept)
    meaningful = sum(t.partial is not None for t in kept)
    return (
        f"Tiennent une fois l'heure retirée : {hour} ; une fois l'heure et la barre retirées : {partial} "
        f"(sur {meaningful} où ce contrôle a un sens) ; aux deux : {both}."
    )


def _multiple_testing(result: StatsResult, settings: StatsSettings) -> list[str]:
    ps = [t.p_value for t in result.links if math.isfinite(t.p_value)] + [
        e.p_value for e in result.events if math.isfinite(e.p_value)
    ]
    qs = [t.q_value for t in result.links if math.isfinite(t.q_value)] + [
        e.q_value for e in result.events if math.isfinite(e.q_value)
    ]
    below = sum(p < 0.05 for p in ps)
    return [
        "",
        "## Tests multiples et placebo",
        "",
        f"- Tests : {len(ps)} (liens avec le futur et études d'événements, tous symboles). Sous l'hypothèse "
        f"d'absence de tout lien, environ {_fr(0.05 * len(ps), 1)} auraient p < 0,05 par hasard ; observés : "
        f"{below}.",
        f"- Après correction de Benjamini-Hochberg (taux de fausses découvertes 5 %) : "
        f"{sum(q <= FDR_LEVEL for q in qs)} test(s) avec q ≤ 0,05.",
        f"- Contrôles (liens avec le futur seulement, chacun corrigé à part) : heure, "
        f"{sum(t.hour is not None and math.isfinite(t.hour.p_value) for t in result.links)} test(s), "
        f"{sum(_held(t.hour) for t in result.links)} avec q ≤ 0,05 ; heure + barre, "
        f"{sum(t.partial is not None and math.isfinite(t.partial.p_value) for t in result.links)} test(s), "
        f"{sum(_held(t.partial) for t in result.links)} avec q ≤ 0,05.",
        f"- Placebo : pour chaque test, {settings.draws} tirages qui décalent la variable circulairement à "
        "l'intérieur de chaque séance d'un nombre de barres pris au hasard entre horizon + 1 et "
        "longueur - horizon - 1 (mêmes valeurs, même regroupement, lien avec le futur rompu). p = (1 + "
        "tirages au moins aussi extrêmes) / (1 + tirages) ; plus petite p possible : "
        f"{_p(1 / (settings.draws + 1))}.",
        f"- Intervalle à 95 % : {settings.draws} rééchantillonnages des séances avec remise (bootstrap par "
        "blocs de séances) ; aucun (« - ») quand une seule séance porte le test : rééchantillonnée, elle "
        "redonne toujours la même valeur.",
        f"- Graine : {settings.seed} ; chaque test a son générateur (graine, numéro du test), et chaque "
        "contrôle le sien (graine, numéro du test, 1 pour l'heure, 2 pour heure + barre) : le rapport est "
        "reproductible ; les tests sans contrôle sont tirés comme avant les contrôles.",
    ]


# ---------------------------------------------------------------------------------------------- CSV
def rows_csv(rows: Sequence[DimensionRow], timezone: str) -> str:
    names = [v.name for v in VARIABLES]
    return _csv(
        [
            "symbole",
            "jour",
            "barre_debut",
            "numero",
            "minute",
            "prix_complets",
            "cloture_ticks",
            "ouverture_ticks",
            *names,
        ],
        (
            [
                r.symbol,
                r.day.isoformat(),
                ns_to_zone(r.start_ns, timezone).strftime("%H:%M:%S"),
                r.index,
                r.minute,
                "OUI" if r.prices_ok else "NON",
                r.close_ticks,
                r.open_ticks,
                *(r.values[n] for n in names),
            ]
            for r in rows
        ),
        digits=12,
    )


BAR_COLUMNS: Final = (
    "symbole",
    "jour",
    "barre_debut",
    "numero",
    "minute",
    "prix_complets",
    "cloture_ticks",
    "ouverture_ticks",
)


def _number(cell: str) -> float:
    return math.nan if cell == "" else float(cell.replace(",", "."))


def _whole(cell: str) -> int | None:
    return None if cell == "" else int(cell)


def read_rows_csv(text: str, timezone: str) -> list[DimensionRow]:
    """The rows of a ``2_dimensions_par_barre.csv`` written by :func:`rows_csv`. The file keeps the values
    only: the reasons of absence are not in it. ValueError when a column is missing or a cell unreadable."""
    reader = csv.reader(io.StringIO(text.removeprefix("\ufeff")), delimiter=";")
    header = next(reader, None)
    names = [v.name for v in VARIABLES]
    if header is None:
        raise ValueError("fichier vide")
    absent = [c for c in (*BAR_COLUMNS, *names) if c not in header]
    if absent:
        raise ValueError(f"colonne(s) absente(s) : {', '.join(absent)}")
    col = {name: header.index(name) for name in (*BAR_COLUMNS, *names)}
    zone = ZoneInfo(timezone)
    rows = []
    for line, cells in enumerate(reader, start=2):
        if not cells:
            continue
        try:
            day = date.fromisoformat(cells[col["jour"]])
            complete = cells[col["prix_complets"]]
            if complete not in ("OUI", "NON"):
                raise ValueError(f"prix_complets {complete!r} (OUI ou NON attendu)")
            start = datetime.combine(day, clock.fromisoformat(cells[col["barre_debut"]]), tzinfo=zone)
            rows.append(
                DimensionRow(
                    cells[col["symbole"]],
                    day,
                    datetime_to_ns(start),
                    int(cells[col["numero"]]),
                    int(cells[col["minute"]]),
                    _whole(cells[col["cloture_ticks"]]),
                    _whole(cells[col["ouverture_ticks"]]),
                    complete == "OUI",
                    {name: _number(cells[col[name]]) for name in names},
                )
            )
        except (ValueError, IndexError) as exc:
            raise ValueError(f"ligne {line} illisible : {exc}") from exc
    return rows


def variables_csv(result: StatsResult) -> str:
    rows = []
    for symbol, distributions in result.distributions.items():
        by_name = {d.name: d for d in distributions}
        for v in VARIABLES:
            d = by_name[v.name]
            rows.append(
                [
                    symbol,
                    v.name,
                    v.dimension,
                    v.nature,
                    v.unit,
                    v.needs,
                    {SIGNED: "mouvement signé", AMPLITUDE: "taille du mouvement"}.get(v.test, "description"),
                    v.sources,
                    v.formula,
                    d.bars,
                    d.measured,
                    d.sessions,
                    d.mean,
                    d.sd,
                    *d.quantiles,
                    d.zero_share,
                    d.lag1,
                    d.lag1_pairs,
                    d.missing[0][0] if d.missing else "",
                    d.missing[0][1] if d.missing else 0,
                ]
            )
    return _csv(
        [
            "symbole",
            "variable",
            "dimension",
            "nature",
            "unite",
            "donnees_necessaires",
            "test",
            "sources",
            "formule",
            "barres",
            "mesurees",
            "seances",
            "moyenne",
            "ecart_type",
            "p05",
            "p25",
            "mediane",
            "p75",
            "p95",
            "part_nulle",
            "autocorr_1_barre",
            "paires_autocorr",
            "raison_absence_principale",
            "barres_avec_cette_raison",
        ],
        rows,
    )


def links_csv(result: StatsResult, settings: StatsSettings) -> str:
    return _csv(
        [
            "numero",
            "symbole",
            "variable",
            "dimension",
            "cible",
            "horizon",
            "paires",
            "seances",
            "fenetres_independantes",
            "rho",
            "ic_bas",
            "ic_haut",
            "p_placebo",
            "q_bh",
            "rho_min_detectable",
            "seances_necessaires",
            "rho_heure",
            "ic_bas_heure",
            "ic_haut_heure",
            "p_heure",
            "q_heure",
            "controle_barre",
            "rho_heure_barre",
            "ic_bas_heure_barre",
            "ic_haut_heure_barre",
            "p_heure_barre",
            "q_heure_barre",
            "lecture",
        ],
        (
            [
                t.number,
                t.symbol,
                t.variable,
                t.dimension,
                t.target,
                settings.horizon_label(t.horizon),
                t.pairs,
                t.sessions,
                t.independent,
                t.rho,
                t.low,
                t.high,
                t.p_value,
                t.q_value,
                t.min_detectable,
                t.sessions_needed,
                *_control_cells(t.hour),
                CONTROL_TEXT[t.target]
                if t.partial is not None
                else "sans objet (la variable est ce contrôle)",
                *_control_cells(t.partial),
                reading(t),
            ]
            for t in result.links
        ),
    )


def _control_cells(control: Controlled | None) -> list[object]:
    if control is None:
        return [None] * 5
    return [control.rho, control.low, control.high, control.p_value, control.q_value]


def events_csv(result: StatsResult, settings: StatsSettings) -> str:
    return _csv(
        [
            "numero",
            "symbole",
            "famille",
            "source",
            "horizon",
            "evenements",
            "independants",
            "seances",
            "moyenne_ticks",
            "mediane_ticks",
            "part_positive",
            "ecart_type",
            "ic_bas",
            "ic_haut",
            "p_placebo",
            "q_bh",
            "effet_min_detectable",
            "seances_necessaires",
        ],
        (
            [
                e.number,
                e.symbol,
                e.family,
                e.source,
                settings.horizon_label(e.horizon),
                e.events,
                e.independent,
                e.sessions,
                e.mean,
                e.median,
                e.hit_rate,
                e.sd,
                e.low,
                e.high,
                e.p_value,
                e.q_value,
                e.min_detectable,
                e.sessions_needed,
            ]
            for e in result.events
        ),
    )


def checks_csv(result: StatsResult) -> str:
    return _csv(
        ["symbole", "variable", "rho_contemporain", "ic_bas", "ic_haut", "paires"],
        ([c.symbol, c.variable, c.rho, c.low, c.high, c.pairs] for c in result.contemporaneous),
    )


def _best_control_q(t: LinkTest) -> float:
    qs = [c.q_value for c in (t.hour, t.partial) if c is not None and math.isfinite(c.q_value)]
    return min(qs, default=1.0)


def _short(control: Controlled | None) -> str:
    return "sans objet" if control is None else f"rho {_fr(control.rho, 3)}, q {_p(control.q_value)}"


def console_lines(rows: Sequence[DimensionRow], result: StatsResult, settings: StatsSettings) -> list[str]:
    lines = []
    for grid in result.grids:
        n = sum(1 for r in rows if r.symbol == grid.symbol)
        lines.append(f"{grid.symbol} : {len(grid.days)} séance(s), {n} barres de la séance régulière.")
    ps = [t.p_value for t in result.links if math.isfinite(t.p_value)] + [
        e.p_value for e in result.events if math.isfinite(e.p_value)
    ]
    kept = [t for t in result.links if math.isfinite(t.q_value) and t.q_value <= FDR_LEVEL]
    kept_events = [e for e in result.events if math.isfinite(e.q_value) and e.q_value <= FDR_LEVEL]
    lines.append(
        f"Tests : {len(ps)} ; p < 0,05 : {sum(p < 0.05 for p in ps)} (hasard seul : environ "
        f"{_fr(0.05 * len(ps), 1)}) ; q ≤ 0,05 après Benjamini-Hochberg : {len(kept) + len(kept_events)}."
    )
    if kept:
        lines.append(f"  Contrôles, sur les {len(kept)} lien(s) retenu(s) : {_control_counts(kept)}")
    only = [t for t in result.links if not _kept(t.q_value) and (_held(t.hour) or _held(t.partial))]
    for t in [*sorted(kept, key=lambda t: t.q_value), *sorted(only, key=_best_control_q)]:
        rho = f"rho {_fr(t.rho, 3)} [{_fr(t.low, 3)} ; {_fr(t.high, 3)}], q {_p(t.q_value)}"
        lines.append(
            f"  {t.symbol} `{t.variable}` -> {'sens' if t.target == SIGNED else 'amplitude'} à "
            f"{settings.horizon_label(t.horizon)} : {rho} | heure : {_short(t.hour)} | heure + barre : "
            f"{_short(t.partial)} => {reading(t)}"
        )
    for e in sorted(kept_events, key=lambda e: e.q_value)[:10]:
        lines.append(
            f"  à confirmer : {e.symbol} {e.family} `{e.source}` -> {settings.horizon_label(e.horizon)} : "
            f"{_fr(e.mean, 2)} ticks [{_fr(e.low, 2)} ; {_fr(e.high, 2)}], q {_p(e.q_value)}"
        )
    if not kept and not kept_events:
        lines.append("  Aucun lien ne résiste à la correction des tests multiples.")
    return lines
