"""Reports of the quantitative laboratory, in French (docs/formulas/laboratoire_v1.md): coverage, event
studies, confluences, validation, models, each with what was read and how to run it again; the CSV files
hold every line. Every figure is EXPLORATOIRE - NON VALIDÉ unless a report says otherwise."""

from __future__ import annotations

import csv
import io
import math
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Final

import numpy as np
import yaml

from fluxes.config.models import DiscoverySettings
from fluxes.core.canonical import canonical_hash
from fluxes.discovery.dataset import SIDES, Observations, split_days
from fluxes.discovery.descriptive import (
    BLOCKS,
    MIN_PRESENT,
    MIN_PRESENT_DAYS,
    NEAR_DUPLICATE,
    NEVER_KNOWN,
    NEVER_TRUE,
    NON_VALIDATED,
    OUTSIDE_V1,
)
from fluxes.discovery.laboratory import (
    ANY,
    CONFIGURATIONS,
    FREE,
    IMPOSSIBLE,
    MET,
    MODELS,
    NEGATIVE,
    NEUTRAL,
    PROMISING,
    TRIGGER,
    EventStudy,
    Fold,
    Forward,
    Hypothesis,
    Laboratory,
    RegimeCell,
)
from fluxes.discovery.transitions import CHANGE as TRANSITION_CHANGE
from fluxes.discovery.transitions import GROUP_FR, WITHIN_MINUTES, SignFamily, within
from fluxes.discovery.transitions import GROUPS as TRANSITION_GROUPS
from fluxes.discovery.transitions import NEGATIVE as TRANSITION_NEGATIVE
from fluxes.discovery.transitions import POSITIVE as TRANSITION_POSITIVE
from fluxes.discovery.transitions import STATE_NEGATIVE as TRANSITION_STATE_NEGATIVE
from fluxes.discovery.transitions import STATE_POSITIVE as TRANSITION_STATE_POSITIVE
from fluxes.intelligence.fusion import STREAM_SOURCES
from fluxes.validation.confluences import (
    OPTIONS_FRESH,
    EventCondition,
    StateCondition,
    is_options_source,
)

_NUMBER: Final = re.compile(r"[0-9]+")
_CONSOLE_HYPOTHESES: Final = 20
_CONSOLE_STUDIES: Final = 6
"""Event studies printed per horizon (the best side of each event): every one is in 2_event_studies.md."""
PRIVATE: Final = "Ces résultats décrivent vos données de marché : usage personnel, ne pas les publier."
NOT_PROOF: Final = (
    "Rien ici n'est un signal ni une preuve de rentabilité : des centaines d'hypothèses sont décrites sur "
    "les "
    "mêmes séances (biais de sélection). Seules des séances jamais utilisées pour trouver une hypothèse, "
    "puis "
    "son gel (fluxes confluences geler) et le mode ombre, peuvent la confirmer. FLUXES ne passe aucun ordre."
)
_BLOCK_FR: Final = {
    MIN_PRESENT_DAYS: "séances d'exploration trop peu nombreuses (min_present_days)",
    MIN_PRESENT: "barres d'exploration trop peu nombreuses (min_present)",
    NEVER_TRUE: "jamais vrai (vu seulement sur des données dégradées)",
    NEVER_KNOWN: "jamais connu",
    OUTSIDE_V1: "hors de la recherche validée v1 (événement options ou configuration A à F)",
}


@dataclass(frozen=True, slots=True)
class Provenance:
    """What was read and how to run it again (given by the command: it reads the files and the clock)."""

    command: str
    tables: str
    rows_read: int
    """Every row of the tables, every instrument."""
    rows_instrument: int
    created_utc: str
    code_version: str | None
    configuration_notes: tuple[str, ...] = ()
    """Why a research configuration (A to F) was not read."""


# ------------------------------------------------------------------------------------------- formats
def fr(value: float | None, digits: int = 2) -> str:
    return "-" if value is None or math.isnan(value) else f"{value:.{digits}f}".replace(".", ",")


def usd(value: float | None) -> str:
    return "-" if value is None or math.isnan(value) else f"{value:+.2f} $".replace(".", ",")


def pct(value: float | None) -> str:
    return "-" if value is None else f"{100 * value:.0f} %"


def _csv(header: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow(["" if v is None else fr(v, 4) if isinstance(v, float) else v for v in row])
    return out.getvalue()


def _sessions(obs: Observations) -> str:
    if not obs.days:
        return "0 séance"
    return f"{len(obs.days)} séance(s), du {obs.days[0].isoformat()} au {obs.days[-1].isoformat()}"


def _header(title: str, lab: Laboratory, prov: Provenance) -> list[str]:
    obs = lab.description.obs
    return [
        f"# FLUXES - laboratoire : {title} - {NON_VALIDATED}",
        "",
        NOT_PROOF,
        "",
        f"- Données : {obs.instrument}, {len(obs.rows)} barre(s), {_sessions(obs)} ; empreinte des moteurs "
        f"{obs.fingerprint} ; empreinte des données {obs.digest}",
        f"- Position jugée (coûts déduits de chaque résultat) : {obs.costs}",
        f"- Tables lues : {prov.tables}",
        f"- Reproduire : `{prov.command}` (code {prov.code_version or 'version inconnue'}, le "
        f"{prov.created_utc} "
        "UTC) ; mêmes tables, mêmes réglages : mêmes résultats (tirages à graine fixe)",
        f"- {PRIVATE}",
        "",
    ]


def _label(obs: Observations, j: int) -> str:
    return obs.literals[j].label


def sessions_needed(settings: DiscoverySettings) -> tuple[int, int]:
    """Sessions recorded before the validated search explores, then before it validates (its own split)."""
    explore = validate = 0
    for n in range(1, 1000):
        split = split_days(
            [date.fromordinal(1 + i) for i in range(n)],
            settings.exploration_share,
            settings.embargo_days,
            settings.min_exploration_days,
            settings.min_validation_days,
        )
        explore = explore or (n if split.exploration_ready else 0)
        validate = validate or (n if split.validation_ready else 0)
        if explore and validate:
            break
    return explore, validate


# ------------------------------------------------------------------------------------------- 1 coverage
def coverage_lines(lab: Laboratory, settings: DiscoverySettings, prov: Provenance) -> list[str]:
    d = lab.description
    obs = d.obs
    split = d.split
    lines = _header("couverture et qualité des données", lab, prov)
    lines += [
        "## Ce qui a été lu",
        "",
        f"- Lignes des tables : {prov.rows_read} (tous instruments) ; {obs.instrument} : "
        f"{prov.rows_instrument} ;"
        f" retenues : {len(obs.rows)}",
    ]
    lines += [f"- Écartées : {why} : {n}" for why, n in sorted(obs.excluded.items())] or [
        "- Écartées : aucune"
    ]
    lines += [
        "- Aucune barre n'est écartée parce qu'un moteur est INDETERMINE : une valeur inconnue rend "
        "inconnues "
        "les seules hypothèses qui la contiennent, sur cette barre.",
        "",
        "## Pourquoi la recherche validée n'a aucun littéral utilisable",
        "",
        f"- Découpage chronologique : exploration {len(split.exploration)} séance(s), embargo "
        f"{len(split.embargo)}, validation {len(split.validation)}.",
    ]
    if len(split.exploration) < settings.min_present_days:
        lines.append(
            f"- min_present_days = {settings.min_present_days} > {len(split.exploration)} séance(s) "
            "d'exploration : aucun littéral ne peut l'atteindre, quelle que soit sa couverture. C'est la "
            "cause principale (le nombre de séances), pas les jointures ni les horodatages."
        )
    lines += [f"- {reason}" for reason in split.reasons]
    explore, validate = sessions_needed(settings)
    lines.append(
        f"- Avec les règles actuelles (jamais abaissées pour produire un résultat) : exploration validée à "
        f"partir de {explore} séances enregistrées, validation à partir de {validate}."
    )
    blocked = Counter(code for a in d.availability for code in a.blocked)
    only = Counter(a.blocked[0] for a in d.availability if len(a.blocked) == 1)
    usable = sum(1 for a in d.availability if not a.blocked)
    lines.append(
        f"- Littéraux : {len(d.availability)} ; utilisables par la recherche validée : {usable} ; décrits "
        f"(seuils descriptifs) : {sum(1 for a in d.availability if a.described)}."
    )
    lines += [
        f"  - bloqués par « {_BLOCK_FR[code]} » : {blocked[code]} (par ce seul motif : {only[code]})"
        for code in BLOCKS
        if blocked[code]
    ]
    lines += [
        "",
        "## Familles de données",
        "",
        "| Famille | Littéraux | Disponibilité moyenne (min - max) | Utilisables (validée) | Décrits |",
        "|---|---|---|---|---|",
    ]
    lines += [
        f"| {f.family} | {f.literals} | {pct(f.known_mean)} ({pct(f.known_min)} - {pct(f.known_max)}) | "
        f"{f.usable} | {f.described} |"
        for f in d.families
    ]
    lines += [
        "",
        (
            f"Événements options ({len(lab.outside - lab.configurations)} littéraux) : connus présents quand "
            "ils sont reçus pendant la barre sur des données de qualité OK ; connus absents seulement si le "
            f"contexte SPX est frais ({OPTIONS_FRESH[0]} = {OPTIONS_FRESH[1]}) et les moteurs options en "
            "marche. SPY est collecté par le même processus, aux mêmes sondages : supposé couvert dans ce "
            "cas (hypothèse écrite, à remplacer par un contexte SPY par barre). Hors de la recherche validée "
            f"de la découverte v1 ; gelables depuis le protocole confluences_v2 ({FREEZE_FILE}), qui les lit "
            "exactement ainsi."
            if lab.outside - lab.configurations
            else "Aucun événement options dans les tables lues."
        ),
        "",
        (
            f"Configurations A à F ({len(lab.configurations)} littéraux) : lues par leur propre moteur "
            "(mêmes "
            "déclencheurs, contexte, confirmations et invalidations que fluxes configurations evaluer), "
            "connues seulement sur les barres que leur fiche lit, jamais là où un déclencheur ne pouvait pas "
            "être vu ni là où l'on ignore si elles sont déclenchées. Hors de la recherche validée v1 : "
            "rapport 6_configurations.md."
            if lab.configurations
            else "Aucune configuration A à F lue (voir 6_configurations.md)."
        ),
    ]
    lines += [
        "",
        "## Valeurs inconnues par dimension d'état",
        "",
        "| Dimension | Famille | Valeurs | Connue | INDETERMINE | INDISPONIBLE | Absente | Connue par "
        "séance |",
        "|---|---|---|---|---|---|---|---|",
    ]
    total = max(1, len(obs.rows))
    for a in d.dimensions:
        per_day = " ".join(
            f"{day.strftime('%m-%d')} {pct(share)}" for day, share in zip(obs.days, a.by_day, strict=True)
        )
        lines.append(
            f"| {a.dimension} | {a.family} | {a.values} | {pct(a.known / total)} | "
            f"{pct(a.undetermined / total)} | {pct(a.unavailable / total)} | {pct(a.missing / total)} | "
            f"{per_day} |"
        )
    lines += [
        "",
        "Une valeur INDETERMINE n'est jamais remplacée : les régimes de volatilité demandent des séances "
        "antérieures aux mêmes heures ; les remplir après coup avec des séances postérieures serait une "
        "fuite.",
        "",
        "## Les autres familles quand une famille est inconnue",
        "",
    ]
    for cross in d.cross:
        if not cross.bars:
            continue
        parts = " ; ".join(f"{f} {pct(on)} (toutes barres {pct(all_)})" for f, on, all_ in cross.others)
        lines.append(f"- {cross.family} inconnue sur {cross.bars} barre(s) : {parts}")
    always = [cross.family for cross in d.cross if not cross.bars]
    if always:
        lines.append(f"- Toujours connues (au moins un littéral sur chaque barre) : {', '.join(always)}.")
    al = d.alignment
    lines += [
        "",
        "## Alignement temporel (point-in-time)",
        "",
        f"- Pas des barres : {fr(al.spacing_s, 0)} s ; barre connue {fr(al.lag_min_s, 1)} s (min), "
        f"{fr(al.lag_median_s, 1)} s (médiane), {fr(al.lag_max_s, 1)} s (max) après son début.",
        f"- Barres connues avant leur fin : {al.early} ; hors d'ordre ou en double : {al.disorder} ; "
        f"conventions de coûts et d'entrée : {al.conventions} (attendu : 0, 0, 1).",
        "- Familles réunies sur une même barre : "
        + " ; ".join(f"{f} {pct(share)}" for f, share in al.coverage)
        + f" ; toutes à la fois : {pct(al.together)}.",
        "- Garanties de construction (code et tests) : une barre ne lit que les réponses FederGEX reçues "
        "par le "
        "PC avant sa fin (heure de réception, jamais timestamp ni fetchedAt du fournisseur) ; elle n'est "
        "connue "
        "que 2 s après sa fin ; l'entrée est la première transaction au moins 5 s plus tard ; les références "
        "historiques (structure, volatilité, options) ne lisent que des séances antérieures ; aucun littéral "
        "ne lit une colonne de résultat.",
        "- Limites connues : écart d'horloge du PC (mesuré par fluxes seance ; seuil de qualité 250 ms "
        "dans config/quality.yaml, à comparer à la marge de 2 s) ; retards du flux ES au-delà de 2 s (listés "
        "dans le bilan de séance) : sur ces barres le rejeu sait un peu plus tôt que le direct ; elles ne "
        "sont pas encore marquées dans les tables.",
    ]
    return lines


# ------------------------------------------------------------------------------------------- 2 event studies
STUDY_COLUMNS: Final = (
    "evenement",
    "famille",
    "sens",
    "horizon",
    "barres",
    "signaux_sans_chevauchement",
    "seances",
    "net_moyen_usd",
    "erreur_groupee_usd",
    "ic95_bas_usd",
    "ic95_haut_usd",
    "net_median_usd",
    "net_q25_usd",
    "net_q75_usd",
    "part_gagnante",
    "net_moyen_sans_chevauchement_usd",
    "part_gagnante_sans_chevauchement",
    "brut_moyen_ticks",
    "mfe_median_ticks",
    "mae_median_ticks",
    "temoin_barres",
    "temoin_net_moyen_usd",
    "ecart_usd",
    "ecart_meme_periode_usd",
    "score_groupe_seance",
    "seances_meilleures",
    "seances_comparees",
    "decrit",
    "statut",
)


def _study_row(obs: Observations, s: EventStudy) -> list[object]:
    e = s.effect
    return [
        _label(obs, s.literal),
        obs.literals[s.literal].family,
        SIDES[s.side],
        obs.horizons[s.horizon],
        s.n,
        s.independent,
        s.days,
        s.mean,
        s.error,
        s.low,
        s.high,
        s.median,
        s.q25,
        s.q75,
        s.win_rate,
        s.spaced_mean,
        s.spaced_win_rate,
        s.gross_ticks,
        s.favourable,
        s.adverse,
        e.absent_n,
        e.absent_mean,
        e.difference,
        s.same_period,
        e.score,
        e.better_days,
        e.compared_days,
        "oui" if e.described else "non",
        NON_VALIDATED,
    ]


def studies_csv(lab: Laboratory) -> str:
    return _csv(STUDY_COLUMNS, (_study_row(lab.studied, s) for s in lab.studies))


def _study_line(obs: Observations, s: EventStudy) -> str:
    e = s.effect
    return (
        f"| {_label(obs, s.literal)} | {SIDES[s.side]} | {s.n} ({s.independent} ; {s.days} s.) | "
        f"{usd(s.mean)} [{usd(s.low)} ; {usd(s.high)}] | {usd(s.spaced_mean)} ({pct(s.spaced_win_rate)}) | "
        f"{usd(s.median)} [{usd(s.q25)} ; {usd(s.q75)}] | {pct(s.win_rate)} | {fr(s.gross_ticks, 1)} | "
        f"{fr(s.favourable, 0)} / {fr(s.adverse, 0)} | {usd(e.absent_mean)} | {usd(e.difference)} | "
        f"{usd(s.same_period)} | {fr(e.score)} | {e.better_days}/{e.compared_days} |"
    )


_STUDY_HEAD: Final = (
    "| Événement | Sens | Barres (sans chevauchement ; séances) | Net moyen [IC 95 %] | Sans chevauchement "
    "(gagnants) | Médiane [q25 ; q75] | Gagnants | Brut (ticks) | MFE / MAE (ticks) | Sans l'événement | "
    "Écart | Écart même période | Score | Séances meilleures |",
    "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
)


REFERENCE_NOTE: Final = (
    "Ce que donnait n'importe quelle barre de ces séances : la tendance des séances. Un événement n'apporte "
    "quelque chose que s'il fait mieux que ses propres barres sans lui (colonnes « sans l'événement » et "
    "écart), jamais parce que son net est positif : une vente gagne d'elle-même pendant des séances de "
    "baisse."
)


def reference_table(lab: Laboratory) -> list[str]:
    """Every bar, no condition, per horizon of the event studies (report 2)."""
    lines = [
        "## Référence : toutes les barres, sans condition",
        "",
        REFERENCE_NOTE,
        "",
        "| Horizon | Barres | Net ACHAT | Net VENTE | Mouvement moyen avant coûts (ticks) "
        "| Séances en baisse |",
        "|---|---|---|---|---|---|",
    ]
    horizons = lab.studied.horizons
    lines += [
        f"| {horizons[r.horizon]} | {r.n} | {usd(r.buy)} | {usd(r.sell)} | {fr(r.move_ticks, 1)} | "
        f"{r.falling_days}/{r.days} |"
        for r in lab.references
    ]
    return lines


def reference_console(lab: Laboratory, settings: DiscoverySettings) -> list[str]:
    horizons = lab.studied.horizons
    shown = [r for r in lab.references if horizons[r.horizon] in settings.descriptive.horizons]
    if not shown:
        return []
    cells = " ; ".join(
        f"{horizons[r.horizon]} ACHAT {usd(r.buy)}, VENTE {usd(r.sell)} (mouvement {fr(r.move_ticks, 1)} t, "
        f"en baisse sur {r.falling_days}/{r.days} séances)"
        for r in shown
    )
    return [
        f"   Référence, toutes les barres sans condition : {cells}.",
        "   Un événement n'apporte quelque chose que s'il fait mieux que ses barres sans lui (écart), jamais "
        "parce que son net est positif.",
    ]


def studies_lines(lab: Laboratory, settings: DiscoverySettings, prov: Provenance) -> list[str]:
    obs = lab.studied
    top = settings.descriptive.top
    lines = _header("event studies (chaque événement, chaque horizon)", lab, prov)
    lines += [
        "Signal : l'événement sur la barre, connu 2 s après sa clôture. Issue : une position de 1 contrat "
        "(coûts ci-dessus), entrée à la première transaction au moins 5 s plus tard, tenue jusqu'à "
        "l'horizon, "
        "sortie au stop de risque si l'excursion défavorable l'atteint. Témoin : les barres où l'événement "
        "est "
        "connu absent (toutes, puis la même période de la journée). IC 95 % : erreur groupée par séance (les "
        "barres d'une séance ne sont pas indépendantes), jamais plus petite que l'erreur classique, loi de "
        "Student à (séances - 1) degrés de liberté : avec peu de séances il est large, et c'est normal. "
        "Score : écart / la même erreur, ramené à l'échelle d'une loi normale par Student (x 1,96 / t975 des "
        "séances comparées - 1) : un score de 2 dit la même chose avec 2 ou 30 séances. « "
        "Sans "
        "chevauchement » : un signal à la fois par séance sur la durée de l'horizon, le premier de la séance "
        "pour la fin de séance (aucune position comptée deux fois). MFE / MAE : excursions médianes dans "
        "l'horizon ; l'ordre des extrêmes n'est pas enregistré : le temps jusqu'au mouvement favorable ou "
        "jusqu'à l'invalidation n'est pas mesurable avec ces tables.",
        "",
    ]
    if lab.missing_event_horizons:
        lines.append(f"Horizons absents des tables : {', '.join(lab.missing_event_horizons)}.")
    families: dict[str, set[int]] = defaultdict(set)
    described: dict[str, set[int]] = defaultdict(set)
    for s in lab.studies:
        family = obs.literals[s.literal].family
        families[family].add(s.literal)
        if s.effect.described:
            described[family].add(s.literal)
    lines += [*reference_table(lab), ""]
    lines += ["## Événements par famille", "", "| Famille | Événements | Assez fréquents pour être décrits |"]
    lines += ["|---|---|---|"]
    lines += [f"| {f} | {len(families[f])} | {len(described[f])} |" for f in sorted(families)]
    for h, name in enumerate(obs.horizons):
        ranked = [
            s for s in lab.studies if s.horizon == h and s.effect.described and s.effect.score is not None
        ]
        if not ranked:
            lines += ["", f"## {name}", "", "Aucun événement assez fréquent pour être décrit à cet horizon."]
            continue
        ranked.sort(key=lambda s: -(s.effect.score or 0.0))
        if len(ranked) <= 2 * top:
            lines += ["", f"## {name} : tous, du score le plus haut au plus bas", "", *_STUDY_HEAD]
            lines += [_study_line(obs, s) for s in ranked]
            continue
        lines += ["", f"## {name} : les plus favorables (score le plus haut)", "", *_STUDY_HEAD]
        lines += [_study_line(obs, s) for s in ranked[:top]]
        lines += ["", f"## {name} : les plus défavorables (score le plus bas)", "", *_STUDY_HEAD]
        lines += [_study_line(obs, s) for s in ranked[::-1][:top]]
    lines += ["", *regime_lines(lab, settings)]
    return lines


def _gap(cell: RegimeCell) -> float:
    return (cell.mean or 0.0) - (cell.control_mean or 0.0)


def regime_lines(lab: Laboratory, settings: DiscoverySettings) -> list[str]:
    d = settings.descriptive
    lines = ["## Chaque régime seul (toutes les barres du régime, contre les autres barres connues)", ""]
    obs = lab.description.described
    alone = [
        e
        for e in lab.description.effects
        if obs.literals[e.literal].dimension in d.regimes and e.described and e.score is not None
    ]
    if alone:
        lines += [
            "| Régime | Sens | Horizon | Barres (séances) | Net moyen | Autres barres | Écart | Score | "
            "Séances meilleures |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        lines += [
            f"| {_label(obs, e.literal)} | {SIDES[e.side]} | {obs.horizons[e.horizon]} | {e.present_n} "
            f"({e.present_days}) | {usd(e.present_mean)} | {usd(e.absent_mean)} | {usd(e.difference)} | "
            f"{fr(e.score)} | {e.better_days}/{e.compared_days} |"
            for e in sorted(alone, key=lambda e: (e.horizon, e.side, -(e.score or 0.0)))
        ]
    else:
        lines.append("Aucun régime assez fréquent pour être décrit.")
    lines += [
        "",
        "## Par régime : où un événement aide, où il nuit",
        "",
        "Chaque événement dans chaque valeur de régime, contre les barres du même régime sans lui (mêmes "
        "seuils de description). Les contextes où un signal perd son intérêt ou devient négatif sont en bas.",
        "",
    ]
    cells = [
        c
        for c in lab.regimes
        if c.n >= d.min_present
        and c.days >= d.min_present_days
        and c.control_n >= d.min_compared
        and c.control_mean is not None
        and c.mean is not None
    ]
    if not cells:
        return [*lines, "Aucune cellule assez grande pour être décrite."]
    ranked = sorted(cells, key=_gap, reverse=True)
    head = (
        "| Événement | Régime | Sens | Horizon | Barres (séances) | Net moyen | Même régime sans | Écart |",
        "|---|---|---|---|---|---|---|---|",
    )

    def row(c: RegimeCell) -> str:
        return (
            f"| {_label(obs, c.literal)} | {_label(obs, c.regime)} | {SIDES[c.side]} | "
            f"{obs.horizons[c.horizon]} "
            f"| {c.n} ({c.days}) | {usd(c.mean)} | {usd(c.control_mean)} | {usd(_gap(c))} |"
        )

    lines += ["Les écarts les plus favorables :", "", *head, *(row(c) for c in ranked[: d.top])]
    lines += ["", "Les écarts les plus défavorables :", "", *head, *(row(c) for c in ranked[::-1][: d.top])]
    return lines


REGIME_COLUMNS: Final = (
    "evenement",
    "regime",
    "sens",
    "horizon",
    "barres",
    "seances",
    "net_moyen_usd",
    "meme_regime_sans_barres",
    "meme_regime_sans_net_moyen_usd",
    "statut",
)


def regimes_csv(lab: Laboratory) -> str:
    obs = lab.description.described
    return _csv(
        REGIME_COLUMNS,
        (
            [
                _label(obs, c.literal),
                _label(obs, c.regime),
                SIDES[c.side],
                obs.horizons[c.horizon],
                c.n,
                c.days,
                c.mean,
                c.control_n,
                c.control_mean,
                NON_VALIDATED,
            ]
            for c in lab.regimes
        ),
    )


# ------------------------------------------------------------------------------------------- 3 confluences
def confluence_lines(lab: Laboratory, settings: DiscoverySettings, prov: Provenance) -> list[str]:
    d = lab.description
    obs = d.described
    top = settings.descriptive.top
    lines = _header("variables, interactions et confluences", lab, prov)
    lines += [
        "## Classement des variables par information (exploratoire)",
        "",
        "Information mutuelle entre chaque littéral et l'issue (achat gagnant, vente gagnante, ni l'un ni "
        "l'autre, après coûts), corrigée du biais des petits échantillons (Miller-Madow), en millièmes de "
        "bit. "
        "Elle mesure une dépendance, sans dire dans quel sens ni si elle survit hors échantillon.",
        "",
    ]
    effects = {(e.literal, e.side, e.horizon): e for e in d.effects}
    for h, name in enumerate(obs.horizons):
        ranked = sorted((i for i in lab.information if i.horizon == h), key=lambda i: -i.bits)
        ranked = [i for i in ranked if i.present >= settings.descriptive.min_present][:top]
        if not ranked:
            continue
        lines += [
            f"### {name}",
            "",
            "| Littéral | Famille | Info (mbit) | Barres (dont vrai) | Achat : écart (score) | "
            "Vente : écart (score) |",
            "|---|---|---|---|---|---|",
        ]
        for i in ranked:
            buy, sell = effects.get((i.literal, 0, h)), effects.get((i.literal, 1, h))
            lines.append(
                f"| {_label(obs, i.literal)} | {obs.literals[i.literal].family} | {fr(1000 * i.bits, 1)} | "
                f"{i.bars} ({i.present}) | {usd(buy.difference if buy else None)} "
                f"({fr(buy.score if buy else None)}) | {usd(sell.difference if sell else None)} "
                f"({fr(sell.score if sell else None)}) |"
            )
        lines.append("")
    found = d.search
    lines += ["## Recherche exhaustive des combinaisons (une ou deux conditions)", ""]
    if found is None:
        return [*lines, "Aucun horizon de la recherche dans les tables."]
    lines += [
        f"- Toutes les séances, seuils descriptifs ({settings.descriptive.min_present} barres, "
        f"{settings.descriptive.min_present_days} séances, {settings.descriptive.min_compared} barres par "
        f"groupe de comparaison) ; littéraux réunis assez souvent : {found.literals_usable}.",
        f"- Hypothèses comparées (règles x sens x horizons) : {found.examined} ; jugeables : "
        f"{found.judgeable} ; "
        f"positives après coûts et meilleures que leurs groupes : {found.beating}.",
    ]
    lines += [f"- {line}" for line in placebo_lines(lab)]
    lines += [
        "",
        "| # | Conditions | Sens | Horizon | Avec (barres, séances) | Sans | Sans chaque condition | Score | "
        "Au-dessus du hasard | Séances meilleures |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for n, combo in enumerate(d.combinations, start=1):
        st = combo.stats
        rule = st.rule
        conditions = " ET ".join(_label(obs, j) for j in rule.literals)
        without = " ; ".join(f"sans {_label(obs, j)} {usd(mean)} ({k})" for j, k, mean in st.without) or "-"
        lines.append(
            f"| {n} | {conditions} | {SIDES[rule.side]} | {obs.horizons[rule.horizon]} | "
            f"{usd(st.present_mean)} ({st.present_n}, {st.present_days}) | {usd(st.absent_mean)} "
            f"({st.absent_n}) | {without} | {fr(st.score)} | {beyond(lab, st.score)} | "
            f"{combo.better_days}/{combo.compared_days} |"
        )
    near = [x for x in d.dependencies if abs(x.phi) >= NEAR_DUPLICATE]
    lines += [
        "",
        "## Dépendances entre littéraux (corrélation phi, barres où les deux sont connus)",
        "",
        f"Quasi-doublons (|phi| >= {fr(NEAR_DUPLICATE, 1)}) : {len(near)} paire(s) : les combiner n'ajoute "
        "rien.",
        "",
        "| Littéral | Littéral | Barres | Les deux vrais | phi |",
        "|---|---|---|---|---|",
    ]
    lines += [
        f"| {_label(obs, x.first)} | {_label(obs, x.second)} | {x.bars} | {x.both} | {fr(x.phi)} |"
        for x in d.dependencies[:top]
    ]
    return lines


def beyond(lab: Laboratory, score: float | None) -> str:
    """Above the best score of chance (95th percentile of the placebo draws)? The correction for the many
    hypotheses tried: only those can be more than the best of chance."""
    placebo = lab.description.placebo
    high = placebo.best_high if placebo is not None else None
    if high is None or score is None:
        return "-"
    return "oui" if score > high else "non"


def placebo_lines(lab: Laboratory) -> list[str]:
    """What chance alone gives (the placebo) against what was found: the count of combinations « beating
    their groups » (a weak statistic: many do by chance), the best score, and the combinations above the
    best score of chance."""
    d = lab.description
    found, placebo = d.search, d.placebo
    if found is None or placebo is None or not placebo.draws:
        return []
    high = placebo.beating_high
    count = (
        "plus que le hasard"
        if high is not None and found.beating > high
        else "pas plus que le hasard : la plupart peuvent être du bruit"
    )
    above = sum(1 for c in d.combinations if beyond(lab, c.stats.score) == "oui")
    return [
        f"Placebo ({placebo.draws} tirages : résultats décalés dans le temps au sein de chaque séance, "
        "conditions gardées) : ce que donne le hasard seul.",
        f"Combinaisons « meilleures que leurs groupes » : observé {found.beating} ; hasard médiane "
        f"{fr(placebo.beating_median, 0)}, 95e centile {fr(high, 0)} : {count}.",
        f"Meilleur score : observé {fr(placebo.observed_best)} ; hasard médiane {fr(placebo.best_median)}, "
        f"95e centile {fr(placebo.best_high)}.",
        f"Combinaisons gardées au-dessus du meilleur score du hasard (correction des tests multiples) : "
        f"{above} sur {len(d.combinations)}.",
    ]


def information_csv(lab: Laboratory) -> str:
    obs = lab.description.described
    return _csv(
        ("litteral", "famille", "horizon", "barres_connues", "barres_vraies", "information_bits", "statut"),
        (
            [
                _label(obs, i.literal),
                obs.literals[i.literal].family,
                obs.horizons[i.horizon],
                i.bars,
                i.present,
                i.bits,
                NON_VALIDATED,
            ]
            for i in lab.information
        ),
    )


def combinations_csv(lab: Laboratory) -> str:
    d = lab.description
    obs = d.described

    def rows() -> Iterable[list[object]]:
        for n, combo in enumerate(d.combinations, start=1):
            st = combo.stats
            rule = st.rule
            yield [
                n,
                " ET ".join(_label(obs, j) for j in rule.literals),
                SIDES[rule.side],
                obs.horizons[rule.horizon],
                st.present_n,
                st.present_days,
                st.present_mean,
                st.absent_n,
                st.absent_mean,
                " ; ".join(f"sans {_label(obs, j)} : {fr(mean)} ({k})" for j, k, mean in st.without),
                st.score,
                beyond(lab, st.score),
                combo.better_days,
                combo.compared_days,
                " ; ".join(f"{c.day.isoformat()} {fr(c.present_mean)} ({c.present_n})" for c in combo.by_day),
                NON_VALIDATED,
            ]

    return _csv(
        (
            "rang",
            "conditions",
            "sens",
            "horizon",
            "barres",
            "seances",
            "net_moyen_usd",
            "sans_barres",
            "sans_net_moyen_usd",
            "sans_chaque_condition",
            "score",
            "au_dessus_du_hasard",
            "seances_meilleures",
            "seances_comparees",
            "par_seance",
            "statut",
        ),
        rows(),
    )


def dependencies_csv(lab: Laboratory) -> str:
    obs = lab.description.obs
    return _csv(
        ("litteral_1", "litteral_2", "barres_connues", "les_deux_vrais", "phi"),
        (
            [_label(obs, x.first), _label(obs, x.second), x.bars, x.both, x.phi]
            for x in lab.description.dependencies
        ),
    )


# ------------------------------------------------------------------------------------------- 4 validation
@dataclass(frozen=True, slots=True)
class ForwardSummary:
    seen: int
    """Combinations present on the session tested."""
    positive: int
    better: int
    """Better on the session tested than the bars without them."""
    searched_mean: float | None
    """Mean net per bar on the sessions searched (weighted by bars)."""
    tested_mean: float | None
    """Mean net per bar on the session tested, never seen by the search."""


def forward_summary(items: Sequence[Forward]) -> ForwardSummary:
    seen = [f for f in items if f.n > 0 and f.mean is not None]
    n_is = sum(f.stats.present_n for f in seen)
    n_oos = sum(f.n for f in seen)
    return ForwardSummary(
        len(seen),
        sum(1 for f in seen if (f.mean or 0.0) > 0),
        sum(1 for f in seen if f.absent_mean is not None and (f.mean or 0.0) > f.absent_mean),
        sum(f.stats.present_mean * f.stats.present_n for f in seen) / n_is if n_is else None,
        sum((f.mean or 0.0) * f.n for f in seen) / n_oos if n_oos else None,
    )


def impossible_motives(lab: Laboratory) -> Counter[str]:
    """Why the INEVALUABLE hypotheses cannot be judged, the numbers taken out (one count per motive)."""
    return Counter(
        _NUMBER.sub("N", reason) for h in lab.hypotheses if h.status == IMPOSSIBLE for reason in h.reasons
    )


def validation_lines(lab: Laboratory, settings: DiscoverySettings, prov: Provenance) -> list[str]:
    d = lab.description
    obs = d.described
    explore, validate = sessions_needed(settings)
    lines = _header("validation (exploratoire contre hors échantillon)", lab, prov)
    lines += [
        "## Protocole validé (inchangé)",
        "",
        f"- Recherche validée : exploration à partir de {explore} séances, validation à partir de "
        f"{validate} ; "
        f"aujourd'hui {len(d.obs.days)} : aucune hypothèse ne peut être déclarée validée.",
        "- Une hypothèse ne devient « robuste » qu'après : validation sur des séances jamais vues, gel, puis "
        "jugement sur les séances APRÈS son gel, puis mode ombre.",
        "",
        "## Walk-forward : trouvées sur les premières séances, mesurées sur la suivante (jamais vue)",
        "",
    ]
    steps: dict[str, list[Forward]] = defaultdict(list)
    for f in lab.forward:
        steps[f.tested.isoformat()].append(f)
    if not lab.forward:
        lines.append("Pas assez de séances pour un pas de walk-forward.")
    else:
        lines += [
            "| Séance testée | Cherchées sur | Combinaisons | Vues ce jour | Positives ce jour | "
            "Meilleures que "
            "sans ce jour | Net moyen (recherche) | Net moyen (ce jour) |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for tested, rules in sorted(steps.items()):
            w = forward_summary(rules)
            lines.append(
                f"| {tested} | {len(rules[0].searched)} séance(s) | {len(rules)} | {w.seen} | {w.positive} | "
                f"{w.better} | {usd(w.searched_mean)} | {usd(w.tested_mean)} |"
            )
        w = forward_summary(lab.forward)
        lines += [
            "",
            f"Ensemble : {len(lab.forward)} combinaison(s) testée(s) hors échantillon, {w.seen} présente(s) "
            "le "
            f"jour testé ; positives {w.positive}, meilleures que sans elles {w.better} ; net moyen par "
            "barre "
            f"{usd(w.searched_mean)} sur les séances de recherche contre {usd(w.tested_mean)} le jour "
            "suivant. "
            "Un net moyen qui s'effondre hors échantillon dit que les combinaisons trouvées ne persistent "
            "pas "
            "(encore).",
        ]
    lines += ["", "## Hypothèses (un littéral seul, un sens, un horizon)", ""]
    counts = Counter(h.status for h in lab.hypotheses)
    lines.append(
        f"- {PROMISING} : {counts[PROMISING]} ; {NEGATIVE} : {counts[NEGATIVE]} ; {NEUTRAL} : "
        f"{counts[NEUTRAL]} ; {IMPOSSIBLE} : {counts[IMPOSSIBLE]}."
    )
    lines.append(
        f"- Prometteuse = net moyen positif après coûts, meilleure que sans elle, score >= "
        f"{fr(settings.descriptive.promising_score, 1)}, meilleure aussi dans la même période de la "
        "journée, et "
        f"sur au moins {pct(settings.descriptive.stable_share)} des séances comparées. Négative = le miroir. "
        "Aucune n'est validée : ce sont les candidates à surveiller, pas des signaux."
    )
    promising = [h for h in lab.hypotheses if h.status == PROMISING]
    if promising:
        beyond = sum(1 for h in promising if h.beyond_chance)
        lines.append(
            f"- Correction des tests multiples : {beyond} prometteuse(s) sur {len(promising)} ont un score "
            "au-dessus du meilleur score obtenu par le hasard (95e centile du placebo, toutes les règles "
            "d'une ou "
            "deux conditions). Les autres peuvent être du bruit sélectionné."
        )
    for status in (PROMISING, NEGATIVE):
        chosen = [h for h in lab.hypotheses if h.status == status]
        if not chosen:
            continue
        lines += ["", f"### {status}", ""]
        lines += [
            f"- {_label(obs, h.literal)} ; {SIDES[h.side]} à {obs.horizons[h.horizon]} : "
            f"{' ; '.join(h.reasons)}"
            for h in chosen
        ]
    impossible = impossible_motives(lab)
    if impossible:
        lines += ["", f"### {IMPOSSIBLE} : motifs (N : un nombre)", ""]
        lines += [f"- {why} : {n}" for why, n in impossible.most_common(8)]
    return lines


def forward_csv(lab: Laboratory) -> str:
    obs = lab.description.described
    return _csv(
        (
            "seance_testee",
            "cherchees_jusqu_au",
            "conditions",
            "sens",
            "horizon",
            "recherche_barres",
            "recherche_net_moyen_usd",
            "jour_barres",
            "jour_net_moyen_usd",
            "jour_sans_barres",
            "jour_sans_net_moyen_usd",
            "statut",
        ),
        (
            [
                f.tested.isoformat(),
                f.searched[-1].isoformat(),
                " ET ".join(_label(obs, j) for j in f.stats.rule.literals),
                SIDES[f.stats.rule.side],
                obs.horizons[f.stats.rule.horizon],
                f.stats.present_n,
                f.stats.present_mean,
                f.n,
                f.mean,
                f.absent_n,
                f.absent_mean,
                NON_VALIDATED,
            ]
            for f in lab.forward
        ),
    )


def hypotheses_csv(lab: Laboratory) -> str:
    obs = lab.description.described
    return _csv(
        ("litteral", "famille", "sens", "horizon", "statut", "au_dessus_du_hasard", "raisons"),
        (
            [
                _label(obs, h.literal),
                obs.literals[h.literal].family,
                SIDES[h.side],
                obs.horizons[h.horizon],
                h.status,
                "" if h.beyond_chance is None else "oui" if h.beyond_chance else "non",
                " ; ".join(h.reasons),
            ]
            for h in lab.hypotheses
        ),
    )


# ------------------------------------------------------------------------------------------- 5 models
@dataclass(frozen=True, slots=True)
class ModelSummary:
    model: str
    horizon: int
    folds: int
    correlation: float | None
    error: float | None
    """Standard error of the mean correlation over the sessions left out."""
    beats: int
    """Sessions left out where its correlation beats the ES model's."""
    compared: int
    taken: int
    taken_mean: float | None


def model_summaries(folds: Sequence[Fold]) -> list[ModelSummary]:
    base = {(f.horizon, f.tested): f.correlation for f in folds if f.model == MODELS[0][0]}
    out: list[ModelSummary] = []
    for name, _ in MODELS:
        horizons = sorted({f.horizon for f in folds if f.model == name})
        for h in horizons:
            mine = [f for f in folds if f.model == name and f.horizon == h]
            values = [f.correlation for f in mine if f.correlation is not None]
            mean = sum(values) / len(values) if values else None
            error = (
                math.sqrt(sum((v - (mean or 0.0)) ** 2 for v in values) / (len(values) - 1) / len(values))
                if len(values) > 1
                else None
            )
            pairs = [
                (f.correlation, base.get((h, f.tested)))
                for f in mine
                if f.correlation is not None and base.get((h, f.tested)) is not None
            ]
            taken = sum(f.taken for f in mine)
            total = sum((f.taken_mean or 0.0) * f.taken for f in mine)
            out.append(
                ModelSummary(
                    name,
                    h,
                    len(mine),
                    mean,
                    error,
                    sum(1 for a, b in pairs if b is not None and a > b),
                    len(pairs),
                    taken,
                    total / taken if taken else None,
                )
            )
    return out


def model_lines(lab: Laboratory, settings: DiscoverySettings, prov: Provenance) -> list[str]:
    obs = lab.description.described
    lines = _header("comparaison des modèles : ES seul, ES + SPX, ES + SPX + SPY", lab, prov)
    lines += [
        "Méthode : régression ridge du résultat net (achat, puis vente) sur les littéraux vrais de la barre "
        "(0 ou 1, colonnes standardisées), pénalité fixée à l'avance au nombre de barres d'apprentissage "
        "(jamais ajustée sur les résultats) ; une séance laissée de côté à la fois, prévue par un modèle "
        "appris sur toutes les autres (les horizons ne dépassent jamais la séance : aucun chevauchement "
        "entre "
        "apprentissage et test). Mesure : corrélation entre la prévision et le résultat net d'un achat sur "
        "la "
        "séance laissée de côté ; et le net moyen des barres où un sens est prévu positif après coûts "
        "(barres "
        "qui se chevauchent : une mesure, pas une courbe de trading).",
        "",
        "Familles : ES seul = temps, order flow, structure, volatilité ; ES + SPX = + contexte options, "
        "inter-marchés (niveaux SPX ramenés sur ES) et événements options SPX ; ES + SPX + SPY = + "
        "événements "
        "options SPY (seule donnée SPY des tables).",
        "",
        "| Horizon | Modèle | Séances | Corrélation moyenne (erreur) | Séances où il bat ES seul | Barres "
        "prises | Net moyen par barre prise |",
        "|---|---|---|---|---|---|---|",
    ]
    summaries = model_summaries(lab.folds)
    for s in summaries:
        beats = "-" if s.model == MODELS[0][0] else f"{s.beats}/{s.compared}"
        lines.append(
            f"| {obs.horizons[s.horizon]} | {s.model} | {s.folds} | {fr(s.correlation, 3)} "
            f"({fr(s.error, 3)}) | "
            f"{beats} | {s.taken} | {usd(s.taken_mean)} |"
        )
    lines += ["", "## Verdict (exploratoire)", ""]
    for h, name in enumerate(obs.horizons):
        base = next((s for s in summaries if s.horizon == h and s.model == MODELS[0][0]), None)
        for s in summaries:
            if s.horizon != h or s.model == MODELS[0][0] or base is None:
                continue
            needed = math.ceil(settings.descriptive.stable_share * s.compared) if s.compared else 0
            better = (
                s.correlation is not None
                and base.correlation is not None
                and s.correlation > base.correlation
                and s.compared >= 2
                and s.beats >= needed
            )
            lines.append(
                f"- {name}, {s.model} : "
                + (
                    f"meilleur que ES seul sur {s.beats}/{s.compared} séances laissées de côté (exploratoire)"
                    if better
                    else f"aucune amélioration démontrée sur ES seul ({s.beats}/{s.compared} séances)"
                )
            )
    lines += ["", "## Poids des variables (ajustement sur toutes les séances, achat, modèle complet)", ""]
    full = MODELS[-1][0]
    for h, name in enumerate(obs.horizons):
        mine = sorted(
            (w for w in lab.weights if w.model == full and w.horizon == h), key=lambda w: -abs(w.weight)
        )
        if not mine:
            continue
        lines.append(
            f"- {name} : "
            + " ; ".join(
                f"{_label(obs, w.literal)} {usd(w.weight)}" for w in mine[: settings.descriptive.top]
            )
        )
    lines += [
        "",
        "## Détail par séance laissée de côté",
        "",
        "| Horizon | Modèle | Séance | Barres (appr. / test) | Variables | Corrélation | Barres prises | Net "
        "moyen pris | Tout acheté | Tout vendu |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    lines += [
        f"| {obs.horizons[f.horizon]} | {f.model} | {f.tested.isoformat()} | {f.train_bars} / {f.test_bars} "
        "| "
        f"{f.features} | {fr(f.correlation, 3)} | {f.taken} | {usd(f.taken_mean)} | {usd(f.buy_mean)} | "
        f"{usd(f.sell_mean)} |"
        for f in lab.folds
    ]
    return lines


def folds_csv(lab: Laboratory) -> str:
    obs = lab.description.described
    return _csv(
        (
            "horizon",
            "modele",
            "seance_laissee_de_cote",
            "barres_apprentissage",
            "barres_test",
            "variables",
            "correlation_achat",
            "barres_prises",
            "net_moyen_pris_usd",
            "tout_achete_usd",
            "tout_vendu_usd",
            "statut",
        ),
        (
            [
                obs.horizons[f.horizon],
                f.model,
                f.tested.isoformat(),
                f.train_bars,
                f.test_bars,
                f.features,
                f.correlation,
                f.taken,
                f.taken_mean,
                f.buy_mean,
                f.sell_mean,
                NON_VALIDATED,
            ]
            for f in lab.folds
        ),
    )


def weights_csv(lab: Laboratory) -> str:
    obs = lab.description.described
    return _csv(
        ("modele", "horizon", "litteral", "famille", "poids_standardise_usd"),
        (
            [
                w.model,
                obs.horizons[w.horizon],
                _label(obs, w.literal),
                obs.literals[w.literal].family,
                w.weight,
            ]
            for w in lab.weights
        ),
    )


# ------------------------------------------------------------------------------------------- coverage CSV
def literals_csv(lab: Laboratory) -> str:
    d = lab.description
    obs = d.obs
    rows = max(1, len(obs.rows))
    return _csv(
        (
            "litteral",
            "famille",
            "groupe",
            "barres_connues",
            "part_connue",
            "barres_vraies",
            "seances_vraies",
            "exploration_barres_vraies",
            "exploration_seances_vraies",
            "bloque_par",
            "decrit",
        ),
        (
            [
                _label(obs, a.literal),
                obs.literals[a.literal].family,
                obs.literals[a.literal].group,
                a.known,
                a.known / rows,
                a.true,
                a.days,
                a.explored_true,
                a.explored_days,
                " ; ".join(_BLOCK_FR[c] for c in a.blocked),
                "oui" if a.described else "non",
            ]
            for a in d.availability
        ),
    )


def dimensions_csv(lab: Laboratory) -> str:
    d = lab.description
    obs = d.obs
    return _csv(
        (
            "dimension",
            "famille",
            "valeurs",
            "connue",
            "indetermine",
            "indisponible",
            "absente",
            *(f"connue_{day.isoformat()}" for day in obs.days),
        ),
        (
            [a.dimension, a.family, a.values, a.known, a.undetermined, a.unavailable, a.missing, *a.by_day]
            for a in d.dimensions
        ),
    )


# ------------------------------------------------------------------------------------------- console
def twin_literals(obs: Observations) -> dict[int, int]:
    """Each literal whose TRUE and known columns repeat those of an earlier literal, to that literal: the
    same bars, the same unknowns, so the same numbers (a configuration triggered by one event alone, say)."""
    first: dict[bytes, int] = {}
    out: dict[int, int] = {}
    for j in range(len(obs.literals)):
        key = np.packbits(obs.true[:, j]).tobytes() + b"|" + np.packbits(obs.known[:, j]).tobytes()
        if key in first:
            out[j] = first[key]
        else:
            first[key] = j
    return out


def _copies(twins: dict[int, int]) -> dict[int, tuple[int, ...]]:
    grouped: dict[int, list[int]] = {}
    for j, k in sorted(twins.items()):
        grouped.setdefault(k, []).append(j)
    return {k: tuple(v) for k, v in grouped.items()}


def console_hypotheses(lab: Laboratory) -> tuple[list[Hypothesis], int, int]:
    """The PROMETTEUSE from the highest score down, then the NEGATIVE from the lowest up; left out (and
    counted): a NEGATIVE that is the other side of a PROMETTEUSE at the same horizon (the costs make the
    two sides mirrors), and the exact duplicates of a literal shown."""
    twins = twin_literals(lab.description.described)
    kept = [hyp for hyp in lab.hypotheses if hyp.literal not in twins]
    doubles = sum(1 for hyp in lab.hypotheses if hyp.literal in twins and hyp.status in (PROMISING, NEGATIVE))
    promising = sorted((h for h in kept if h.status == PROMISING), key=lambda h: -(h.score or 0.0))
    other_side = {(h.literal, 1 - h.side, h.horizon) for h in promising}
    negative = sorted((h for h in kept if h.status == NEGATIVE), key=lambda h: h.score or 0.0)
    alone = [h for h in negative if (h.literal, h.side, h.horizon) not in other_side]
    return [*promising, *alone], len(negative) - len(alone), doubles


def console_lines(lab: Laboratory, settings: DiscoverySettings, prov: Provenance) -> list[str]:
    """The summary printed by the command (what to paste): every number of it is in the reports."""
    d = lab.description
    obs = d.obs
    described = d.described
    explore, validate = sessions_needed(settings)
    blocked = Counter(code for a in d.availability for code in a.blocked)
    usable = sum(1 for a in d.availability if not a.blocked)
    excluded = " ; ".join(f"{why} {n}" for why, n in sorted(obs.excluded.items())) or "aucune"
    lines = [
        f"--- FLUXES laboratoire : {NON_VALIDATED} ---",
        NOT_PROOF,
        f"Lu : {prov.tables} ; lignes {prov.rows_read}, {obs.instrument} {prov.rows_instrument}, "
        f"retenues {len(obs.rows)} ; écartées : {excluded}",
        f"{_sessions(obs)} ; empreinte des données {obs.digest} ; code {prov.code_version or '?'}",
        f"Position : {obs.costs}",
        f"1. Couverture : {len(d.availability)} littéraux ({len(lab.outside - lab.configurations)} "
        f"événements options, {len(lab.configurations)} de configurations A à F) ; "
        f"recherche validée : {usable} utilisable(s) ; bloqués par min_present_days "
        f"{blocked[MIN_PRESENT_DAYS]}, par min_present {blocked[MIN_PRESENT]}, jamais vrais "
        f"{blocked[NEVER_TRUE]} ; exploration validée dès {explore} séances, validation dès {validate}.",
    ]
    lines += [
        f"   {f.family} : {f.literals} littéraux, connus {pct(f.known_mean)} des barres en moyenne, "
        f"{f.described} décrits"
        for f in d.families
    ]
    al = d.alignment
    lines.append(
        f"   Alignement : connues avant la fin de leur barre {al.early}, hors d'ordre {al.disorder}, "
        f"conventions {al.conventions} ; toutes familles réunies sur {pct(al.together)} des barres."
    )
    total = max(1, len(obs.rows))
    unknown = sorted(
        (a for a in d.dimensions if a.undetermined + a.unavailable + a.missing),
        key=lambda a: -(a.undetermined + a.unavailable + a.missing),
    )
    shares = " ; ".join(
        f"{a.dimension} {pct((a.undetermined + a.unavailable + a.missing) / total)}" for a in unknown[:10]
    )
    lines.append(f"   Inconnues (part des barres) : {shares or 'aucune'}")
    studied = lab.studied
    twins = twin_literals(studied)
    copies = _copies(twins)
    lines.append(
        "2. Event studies (net MES, témoin = barres sans l'événement ; score groupé par séance, échelle "
        f"de Student) : par horizon, les {_CONSOLE_STUDIES} meilleurs, un seul sens par événement (le "
        "meilleur), doublons exacts fusionnés ; tous les sens et les plus défavorables : 2_event_studies.md"
    )
    lines += reference_console(lab, settings)
    for h, name in enumerate(studied.horizons):
        if name not in settings.descriptive.horizons:
            continue
        best: dict[int, EventStudy] = {}
        for s in lab.studies:
            if s.horizon != h or not s.effect.described or s.effect.score is None or s.literal in twins:
                continue
            kept = best.get(s.literal)
            if kept is None or s.effect.score > (kept.effect.score or 0.0):
                best[s.literal] = s
        ranked = sorted(best.values(), key=lambda s: -(s.effect.score or 0.0))
        for s in ranked[:_CONSOLE_STUDIES]:
            e = s.effect
            same = copies.get(s.literal, ())
            label = _label(studied, s.literal) + (
                f" (= {', '.join(_label(studied, k) for k in same)})" if same else ""
            )
            lines.append(
                f"   {name} {SIDES[s.side]} {label} : {s.n} b. ({s.independent} sans "
                f"chevauchement, {s.days} s.) net {usd(s.mean)} [IC95 {usd(s.low)} ; {usd(s.high)}] ; "
                f"sans chevauchement {usd(s.spaced_mean)} ; gagn. {pct(s.win_rate)} ; MFE/MAE "
                f"{fr(s.favourable, 0)}/{fr(s.adverse, 0)} t. ; sans l'événement {usd(e.absent_mean)} ; "
                f"écart {usd(e.difference)} (même période {usd(s.same_period)}) ; score {fr(e.score)} ; "
                f"meilleure {e.better_days}/{e.compared_days}"
            )
    found = d.search
    if found is not None:
        lines.append(f"3. Confluences : {found.examined} hypothèses comparées (une ou deux conditions).")
        lines += [f"   {line}" for line in placebo_lines(lab)]
        for n, combo in enumerate(d.combinations[:5], start=1):
            st = combo.stats
            rule = st.rule
            lines.append(
                f"   {n}. {' ET '.join(_label(described, j) for j in rule.literals)} ; {SIDES[rule.side]} "
                f"{described.horizons[rule.horizon]} : {usd(st.present_mean)} ({st.present_n} b., "
                f"{st.present_days} s.) contre {usd(st.absent_mean)} ; score {fr(st.score)} (au-dessus du "
                f"hasard : {beyond(lab, st.score)}) ; meilleure {combo.better_days}/{combo.compared_days}"
            )
    w = forward_summary(lab.forward)
    lines.append(
        f"4. Walk-forward : {len(lab.forward)} combinaisons testées sur la séance suivante, {w.seen} vues ; "
        f"positives {w.positive}, meilleures que sans elles {w.better} ; net moyen {usd(w.searched_mean)} "
        f"en recherche contre {usd(w.tested_mean)} le jour suivant."
    )
    counts = Counter(h.status for h in lab.hypotheses)
    lines.append(
        f"   Hypothèses : {PROMISING} {counts[PROMISING]} ; {NEGATIVE} {counts[NEGATIVE]} ; {NEUTRAL} "
        f"{counts[NEUTRAL]} ; {IMPOSSIBLE} {counts[IMPOSSIBLE]}"
    )
    shown, mirrors, doubles = console_hypotheses(lab)
    beyond_n = sum(1 for hyp in lab.hypotheses if hyp.status == PROMISING and hyp.beyond_chance)
    lines.append(
        f"   Dont {PROMISING} au-dessus du meilleur score du hasard : {beyond_n}. Ci-dessous : les "
        f"prometteuses du score le plus haut au plus bas, puis les négatives du plus bas au plus haut ; non "
        f"répétées : {mirrors} négative(s) miroir(s) d'une prometteuse (l'autre sens, même horizon), "
        f"{doubles} doublon(s) exact(s)."
    )
    copies_d = _copies(twin_literals(described))
    for hyp in shown[:_CONSOLE_HYPOTHESES]:
        same = copies_d.get(hyp.literal, ())
        label = _label(described, hyp.literal) + (
            f" (= {', '.join(_label(described, k) for k in same)})" if same else ""
        )
        lines.append(
            f"   [{hyp.status}] {label} ; {SIDES[hyp.side]} "
            f"{described.horizons[hyp.horizon]} : {' ; '.join(hyp.reasons)}"
        )
    if len(shown) > _CONSOLE_HYPOTHESES:
        lines.append(
            f"   ... et {len(shown) - _CONSOLE_HYPOTHESES} autre(s) : 4_validation.md, hypotheses.csv"
        )
    motives = impossible_motives(lab)
    if motives:
        lines.append(
            f"   {IMPOSSIBLE} (motifs) : " + " ; ".join(f"{why} : {n}" for why, n in motives.most_common(4))
        )
    lines.append("5. Modèles (corrélation hors échantillon, une séance laissée de côté à la fois) :")
    for summary in model_summaries(lab.folds):
        versus = (
            "référence"
            if summary.model == MODELS[0][0]
            else f"bat ES seul sur {summary.beats}/{summary.compared} séances"
        )
        lines.append(
            f"   {described.horizons[summary.horizon]} {summary.model} : corrélation "
            f"{fr(summary.correlation, 3)} (erreur {fr(summary.error, 3)}) ; {versus} ; barres prises "
            f"{summary.taken}, net moyen {usd(summary.taken_mean)}"
        )
    lines += configuration_console(lab, settings, prov)
    lines += transition_console(lab, settings)
    lines.append("Limites : " + " ".join(LIMITS[1:]))
    return lines


# ------------------------------------------------------------------------------------------- 6 configurations
ALL_CONFIGURATIONS: Final = "toutes (A à F)"
STAGE_FR: Final = {
    MET: "déclenchée",
    FREE: "déclenchée, non bloquée",
    TRIGGER: "déclencheur seul",
    ANY: "au moins une déclenchée",
}
_STAGES: Final = (MET, FREE, TRIGGER, ANY)


def configuration_name(condition: EventCondition) -> str:
    if condition.source == CONFIGURATIONS:
        return ALL_CONFIGURATIONS
    return condition.source.removeprefix("configuration ")


def configuration_literals(lab: Laboratory) -> dict[tuple[str, str], dict[str, int]]:
    """Per configuration (A-v1, B-v1, ..., then all of them) and side: its literals by stage."""
    out: dict[tuple[str, str], dict[str, int]] = {}
    for j in sorted(lab.configurations):
        condition = lab.studied.literals[j].condition
        if isinstance(condition, EventCondition):
            out.setdefault((configuration_name(condition), condition.sens or ""), {})[condition.kind] = j
    return dict(sorted(out.items(), key=lambda kv: (kv[0][0] == ALL_CONFIGURATIONS, kv[0])))


@dataclass(frozen=True, slots=True)
class ConfigurationCount:
    name: str
    side: str
    known: int
    """Bars where whether its trigger is seen is known."""
    triggered: int
    met: int
    met_days: int
    undetermined: int
    """A trigger seen, whether it is met unknown."""
    blocked: int
    """Met, and blocked by the contradictions engine."""


def configuration_counts(lab: Laboratory) -> list[ConfigurationCount]:
    obs = lab.studied
    out: list[ConfigurationCount] = []
    for (name, side), stages in configuration_literals(lab).items():
        met = stages.get(MET, stages.get(ANY))
        if met is None:
            continue
        trigger = stages.get(TRIGGER)
        true_met = obs.true[:, met]
        triggered = obs.true[:, trigger] if trigger is not None else true_met
        free = stages.get(FREE)
        out.append(
            ConfigurationCount(
                name,
                side,
                int(obs.known[:, trigger if trigger is not None else met].sum()),
                int(triggered.sum()),
                int(true_met.sum()),
                int(np.unique(obs.day_of_row[true_met]).size),
                int((triggered & ~obs.known[:, met]).sum()),
                0 if free is None else int((true_met & ~obs.true[:, free]).sum()),
            )
        )
    return out


def _side_index(side: str) -> int | None:
    return SIDES.index(side) if side in SIDES else None


NET_SEULE: Final = (
    "- Unité : dollars US par contrat de la position jugée (ci-dessus), après les coûts de cette position "
    "(commission et glissement, aller-retour).",
    "- Entrée : la première transaction au moins 5 s après que la barre du déclencheur est connue (2 s après "
    "sa clôture), au marché.",
    "- Sortie : à l'horizon ; ou au stop de risque de la position jugée (ci-dessus) si l'excursion "
    "défavorable de l'horizon l'atteint : supposé touché en premier (l'ordre des extrêmes n'est pas "
    "enregistré), la perte est alors plafonnée.",
    "- « net_seule_<horizon> » du journal des occurrences (fluxes configurations evaluer) compte chaque "
    "occurrence seule : deux occurrences proches comptent deux fois le même mouvement. L'évaluation des "
    "positions de cette commande n'en prend qu'une à la fois. Ici : « Barres » compte chaque occurrence, "
    "« Sans chevauchement » une position à la fois par séance et par horizon (la première de la séance pour "
    "la fin de séance).",
    "- Témoin : les barres lues par la configuration où elle est connue non déclenchée (toutes, puis la même "
    "période de la journée). Étapes : « déclencheur seul » = un déclencheur vu, quel que soit le reste ; "
    "« déclenchée » = contexte, confirmations et absence d'invalidation connus et satisfaits ; « déclenchée, "
    "non bloquée » = sans blocage du moteur de contradictions ; « au moins une déclenchée » = chaque barre "
    "une seule fois, quel que soit le nombre de configurations du même sens déclenchées.",
)

_CONF_HEAD: Final = (
    "| Étape | Sens | Horizon | Barres (sans chevauchement ; séances) | Net moyen [IC 95 %] | Sans "
    "chevauchement (gagnants) | Médiane [q25 ; q75] | Gagnants | Stops atteints | Brut (ticks) | MFE / MAE "
    "(ticks) | Sans elle | Écart | Écart même période | Score | Séances meilleures |",
    "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
)


def _conf_line(lab: Laboratory, kind: str, s: EventStudy) -> str:
    e = s.effect
    stopped = "-" if s.stopped is None else str(s.stopped)
    return (
        f"| {STAGE_FR.get(kind, kind)} | {SIDES[s.side]} | {lab.studied.horizons[s.horizon]} | {s.n} "
        f"({s.independent} ; {s.days} s.) | {usd(s.mean)} [{usd(s.low)} ; {usd(s.high)}] | "
        f"{usd(s.spaced_mean)} ({pct(s.spaced_win_rate)}) | {usd(s.median)} [{usd(s.q25)} ; {usd(s.q75)}] | "
        f"{pct(s.win_rate)} | {stopped} | {fr(s.gross_ticks, 1)} | {fr(s.favourable, 0)} / "
        f"{fr(s.adverse, 0)} | {usd(e.absent_mean)} | {usd(e.difference)} | {usd(s.same_period)} | "
        f"{fr(e.score)} | {e.better_days}/{e.compared_days} |"
    )


def _studies_by_key(lab: Laboratory) -> dict[tuple[int, int, str], EventStudy]:
    return {(s.literal, s.side, lab.studied.horizons[s.horizon]): s for s in lab.studies}


def _hypotheses_by_key(lab: Laboratory) -> dict[tuple[int, int, str], Hypothesis]:
    horizons = lab.description.described.horizons
    return {(h.literal, h.side, horizons[h.horizon]): h for h in lab.hypotheses}


def _met_sides(lab: Laboratory) -> dict[int, tuple[str, int]]:
    """The literals « déclenchée » (and « au moins une déclenchée ») of each configuration: its name and its
    own side."""
    out: dict[int, tuple[str, int]] = {}
    for (name, side), stages in configuration_literals(lab).items():
        j, s = stages.get(MET, stages.get(ANY)), _side_index(side)
        if j is not None and s is not None:
            out[j] = (name, s)
    return out


def _described_cells(lab: Laboratory, settings: DiscoverySettings) -> list[RegimeCell]:
    """The regime cells of each configuration met, in its own side, large enough to be described."""
    d = settings.descriptive
    met = _met_sides(lab)
    return [
        c
        for c in lab.regimes
        if c.literal in met
        and c.side == met[c.literal][1]
        and c.n >= d.min_present
        and c.days >= d.min_present_days
        and c.control_n >= d.min_compared
        and c.control_mean is not None
        and c.mean is not None
    ]


@dataclass(frozen=True, slots=True)
class Reading:
    """What the numbers say of one configuration, one side, one horizon of the search: facts only (signs and
    the descriptive thresholds of config/decouverte.yaml), never a verdict of profit."""

    name: str
    side: str
    horizon: str
    status: str
    met: EventStudy | None
    trigger: EventStudy | None
    opposite: EventStudy | None
    better_regimes: int
    worse_regimes: int
    facts: tuple[str, ...]


def readings(lab: Laboratory, settings: DiscoverySettings) -> list[Reading]:
    studies = _studies_by_key(lab)
    hypotheses = _hypotheses_by_key(lab)
    cells = _described_cells(lab, settings)
    described = lab.description.described.horizons
    out: list[Reading] = []
    for (name, side), stages in configuration_literals(lab).items():
        s = _side_index(side)
        met = stages.get(MET, stages.get(ANY))
        if s is None or met is None:
            continue
        trigger = stages.get(TRIGGER)
        for horizon in described:
            study = studies.get((met, s, horizon))
            alone = None if trigger is None else studies.get((trigger, s, horizon))
            opposite = studies.get((met, 1 - s, horizon))
            hyp = hypotheses.get((met, s, horizon))
            mine = [c for c in cells if c.literal == met and c.side == s and described[c.horizon] == horizon]
            better = sum(1 for c in mine if _gap(c) > 0)
            worse = sum(1 for c in mine if _gap(c) < 0)
            facts: list[str] = []
            if hyp is None or hyp.status == IMPOSSIBLE:
                facts.append(
                    "trop rare pour juger"
                    + (f" ({' ; '.join(hyp.reasons)})" if hyp is not None and hyp.reasons else "")
                )
            elif study is not None and study.mean is not None:
                gross = study.gross_ticks
                if gross is not None and gross <= 0:
                    facts.append("le marché va contre elle en moyenne, avant coûts")
                elif study.mean < 0:
                    facts.append("dans son sens avant coûts, pas assez pour payer les coûts")
                else:
                    facts.append("positive après coûts (exploratoire)")
                if (
                    opposite is not None
                    and opposite.mean is not None
                    and opposite.mean > max(0.0, study.mean)
                ):
                    facts.append("l'autre sens fait mieux sur les mêmes barres")
                if alone is not None and alone.mean is not None and trigger != met:
                    if alone.n == study.n:
                        facts.append("le filtre ne retire aucune occurrence du déclencheur seul")
                    elif study.mean != alone.mean:
                        facts.append(
                            "le filtre (contexte, confirmations, invalidations) "
                            + ("améliore" if study.mean > alone.mean else "dégrade")
                            + " le déclencheur seul"
                        )
                spaced = study.spaced_mean
                if spaced is not None and (spaced > 0) != (study.mean > 0):
                    facts.append("le signe change sans chevauchement : le compte par occurrence trompe")
                if study.stopped:
                    facts.append(f"{study.stopped} résultat(s) plafonné(s) au stop de risque")
                if better:
                    facts.append(f"{better} régime(s) décrit(s) où elle fait mieux que sans elle")
            out.append(
                Reading(
                    name,
                    side,
                    horizon,
                    hyp.status if hyp is not None else IMPOSSIBLE,
                    study,
                    alone,
                    opposite,
                    better,
                    worse,
                    tuple(facts),
                )
            )
    return out


def configuration_lines(lab: Laboratory, settings: DiscoverySettings, prov: Provenance) -> list[str]:
    """Report 6: the research configurations A to F read like events, with the same checks."""
    lines = _header("configurations A à F (lues comme des événements)", lab, prov)
    lines += [
        "## Ce que mesurent « net_seule » et ce rapport",
        "",
        *NET_SEULE,
        "",
        "## Configurations lues",
        "",
    ]
    for note in prov.configuration_notes:
        lines.append(f"- Non lue : {note}")
    counts = configuration_counts(lab)
    if not counts:
        return [*lines, "", "Aucune configuration lue : rien à décrire."]
    lines += [
        "",
        "| Configuration | Sens | Barres où le déclencheur est connu | Déclencheur vu | Déclenchée "
        "(séances) | "
        "Indéterminée | Déclenchée et bloquée |",
        "|---|---|---|---|---|---|---|",
    ]
    lines += [
        f"| {c.name} | {c.side} | {c.known} | {c.triggered} | {c.met} ({c.met_days}) | {c.undetermined} | "
        f"{c.blocked} |"
        for c in counts
    ]
    lines += [
        "",
        "Indéterminée : un déclencheur vu, mais un contexte, une confirmation ou une invalidation inconnu ; "
        "jamais comptée comme déclenchée ni comme témoin.",
        "",
        "## Signaux donnés ensemble (doublons)",
        "",
    ]
    if lab.together:
        lines += [
            "| Sens | Barres avec au moins une configuration déclenchée | Dont deux ou plus à la fois | Dont "
            "aussi une configuration de l'autre sens |",
            "|---|---|---|---|",
        ]
        lines += [f"| {t.side} | {t.bars} | {t.shared} | {t.opposite} |" for t in lab.together]
        pairs = [f"{t.side} {a} et {b} : {n}" for t in lab.together for a, b, n in t.pairs]
        lines += [
            "",
            "Paires déclenchées sur la même barre : " + (" ; ".join(pairs) if pairs else "aucune") + ".",
            "Une position par barre : « au moins une déclenchée » compte chaque barre une fois (aucun "
            "doublon). Deux configurations déclenchées ensemble ne sont pas deux preuves indépendantes.",
        ]
    else:
        lines.append("Aucune configuration déclenchée.")
    studies = _studies_by_key(lab)
    seen = {(c.name, c.side) for c in counts if c.triggered}
    lines += ["", "## Résultats à chaque horizon (sens de la configuration)", ""]
    for (name, side), stages in configuration_literals(lab).items():
        s = _side_index(side)
        if s is None or (name, side) not in seen:
            continue
        rows: list[str] = []
        free, met = stages.get(FREE), stages.get(MET)
        same_as_met = (
            free is not None
            and met is not None
            and bool(lab.studied.true[:, met].any())
            and bool((lab.studied.true[:, free] == lab.studied.true[:, met]).all())
        )
        for kind in _STAGES:
            j = stages.get(kind)
            if j is None or (kind == FREE and same_as_met):
                continue
            for horizon in lab.studied.horizons:
                study = studies.get((j, s, horizon))
                if study is not None and study.n:
                    rows.append(_conf_line(lab, kind, study))
        lines += ["", f"### {name} {side}", ""]
        if same_as_met:
            lines.append("Aucune occurrence bloquée : « déclenchée, non bloquée » = « déclenchée ».")
            lines.append("")
        lines += [*_CONF_HEAD, *rows] if rows else ["Aucun résultat complet sur les barres retenues."]
    unseen = [f"{c.name} {c.side}" for c in counts if not c.triggered]
    if unseen:
        lines += ["", f"Déclencheur jamais vu sur les barres retenues : {', '.join(unseen)}."]
    lines += [
        "",
        "## Par régime : où une configuration aide, où elle nuit",
        "",
        "Chaque configuration déclenchée, dans son sens, dans chaque valeur de régime, contre les barres du "
        "même régime où elle est connue non déclenchée (seuils de description de config/decouverte.yaml ; "
        "horizons de la recherche ; toutes les étapes et les deux sens : regimes.csv).",
        "",
    ]
    cells = _described_cells(lab, settings)
    names = _met_sides(lab)
    obs = lab.description.described
    if cells:
        lines += [
            "| Configuration | Régime | Sens | Horizon | Barres (séances) | Net moyen | Même régime sans | "
            "Écart |",
            "|---|---|---|---|---|---|---|---|",
        ]
        lines += [
            f"| {names[c.literal][0]} | {_label(obs, c.regime)} | {SIDES[c.side]} | "
            f"{obs.horizons[c.horizon]} | {c.n} ({c.days}) | {usd(c.mean)} | {usd(c.control_mean)} | "
            f"{usd(_gap(c))} |"
            for c in sorted(cells, key=_gap, reverse=True)
        ]
    else:
        lines.append("Aucune cellule assez grande pour être décrite.")
    lines += [
        "",
        "## Lecture : mauvaise en général, dans certains contextes, ou mal évaluée ?",
        "",
        "Faits seulement (signes et seuils de description), sur l'étape « déclenchée », dans son sens, aux "
        "horizons de la recherche. Statut : celui du rapport 4 (mêmes règles pour toute hypothèse).",
        "",
        "| Configuration | Sens | Horizon | Statut | Net moyen | Sans chevauchement | Brut (ticks) | "
        "Déclencheur seul | Autre sens | Régimes décrits meilleurs / pires | Ce que disent les chiffres |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    met_any = {(c.name, c.side) for c in counts if c.met}
    for r in readings(lab, settings):
        if (r.name, r.side) not in met_any:
            continue
        m, alone, other = r.met, r.trigger, r.opposite
        lines.append(
            f"| {r.name} | {r.side} | {r.horizon} | {r.status} | {usd(m.mean if m else None)} | "
            f"{usd(m.spaced_mean if m else None)} | {fr(m.gross_ticks if m else None, 1)} | "
            f"{usd(alone.mean if alone else None)} | {usd(other.mean if other else None)} | "
            f"{r.better_regimes} / {r.worse_regimes} | {' ; '.join(r.facts) or '-'} |"
        )
    never = [
        f"{c.name} {c.side} ({c.triggered} déclencheur(s) vu(s), dont {c.undetermined} indéterminé(s))"
        for c in counts
        if c.triggered and not c.met
    ]
    if never:
        lines += [
            "",
            "Jamais déclenchées malgré un déclencheur vu (rien à juger ; si elles sont toutes indéterminées, "
            "c'est la donnée qui manque, pas la configuration qui échoue) : " + " ; ".join(never) + ".",
        ]
    lines += [
        "",
        "Comment lire :",
        "",
        "- Mauvaise en général : le marché va contre elle avant coûts (brut négatif) à la plupart des "
        "horizons, "
        "sans chevauchement aussi, et aucun régime décrit ne la rend meilleure que sans elle.",
        "- Mauvaise sauf dans certains contextes : négative en général, mais des régimes décrits où elle "
        "fait "
        "mieux que sans elle. Plus on découpe, plus on trouve par hasard : un contexte n'est une piste que "
        "s'il est écrit avant de nouvelles séances, puis confirmé sur elles (gel, puis mode ombre).",
        "- Mal évaluée : trop rare pour juger ; ou le compte par occurrence et le compte sans chevauchement "
        "diffèrent de signe ; ou le mouvement va dans son sens mais ne paie pas les coûts (horizon trop "
        "court "
        "pour MES) ; ou l'autre sens fait mieux (sens de la fiche à revoir) ; ou le stop de risque plafonne "
        "beaucoup de résultats.",
        "- Rien ici ne change une fiche : une nouvelle version (v2) s'écrit avant de nouvelles séances, "
        "jamais "
        "après avoir vu leur résultat.",
    ]
    return lines


def configuration_console(lab: Laboratory, settings: DiscoverySettings, prov: Provenance) -> list[str]:
    """Section 6 of the summary: each configuration and side, its counts and its results once met."""
    lines = [
        "6. Configurations A à F (lues comme des événements ; net MES dans leur sens ; 6_configurations.md) :"
    ]
    lines += [f"   Non lue : {note}" for note in prov.configuration_notes]
    counts = configuration_counts(lab)
    if not counts:
        return [*lines, "   Aucune configuration lue."]
    by_key = {(r.name, r.side, r.horizon): r for r in readings(lab, settings)}
    stages = configuration_literals(lab)
    studies = _studies_by_key(lab)
    for c in counts:
        if not c.triggered:
            continue
        free = stages.get((c.name, c.side), {}).get(FREE)
        side = _side_index(c.side)
        parts: list[str] = []
        for horizon in lab.description.described.horizons:
            r = by_key.get((c.name, c.side, horizon))
            if r is None or r.met is None or not r.met.n:
                continue
            m = r.met
            f = None if free is None or side is None or not c.blocked else studies.get((free, side, horizon))
            unblocked = f", non bloquée {usd(f.mean)} sur {f.n} b." if f is not None and f.n else ""
            parts.append(
                f"{horizon} {usd(m.mean)} (sans chev. {usd(m.spaced_mean)}, brut {fr(m.gross_ticks, 1)} t, "
                f"score {fr(m.effect.score)}, {r.status}{unblocked})"
            )
        blocked = c.blocked if FREE in stages.get((c.name, c.side), {}) else "-"
        lines.append(
            f"   {c.name} {c.side} : vu {c.triggered}, déclenchée {c.met} ({c.met_days} s.), indéterminée "
            f"{c.undetermined}, bloquée {blocked}" + (" ; " + " ; ".join(parts) if parts else "")
        )
    unseen = [f"{c.name} {c.side}" for c in counts if not c.triggered]
    if unseen:
        lines.append(f"   Déclencheur jamais vu : {', '.join(unseen)}")
    for t in lab.together:
        pairs = ", ".join(f"{a} + {b} {n}" for a, b, n in t.pairs[:5])
        lines.append(
            f"   Ensemble {t.side} : {t.bars} barre(s) avec au moins une, {t.shared} avec deux ou plus, "
            f"{t.opposite} avec l'autre sens aussi" + (f" ; paires : {pairs}" if pairs else "")
        )
    return lines


def configurations_csv(lab: Laboratory) -> str:
    """Every study of the configurations' literals, both sides (configurations.csv)."""
    names = {
        j: (name, side, kind)
        for (name, side), stages in configuration_literals(lab).items()
        for kind, j in stages.items()
    }
    header = ("configuration", "sens_configuration", "etape", *STUDY_COLUMNS[2:], "stops_atteints")
    return _csv(
        header,
        (
            [*names[s.literal], *_study_row(lab.studied, s)[2:], s.stopped]
            for s in lab.studies
            if s.literal in names
        ),
    )


# ------------------------------------------------------------------------------------------- 7 transitions
TRANSITIONS_NOTE: Final = (
    "Question : les deux événements d'une même exposition nette (SIGNE_<X>_NEGATIF et SIGNE_<X>_POSITIF) "
    "sont-ils deux états distincts, ou les deux sens d'une même transition de signe ? Ce que dit le code "
    "(confluences_v2.md, section 2.1) : le moteur n'annonce un signe qu'une fois confirmé sur plusieurs "
    "réponses utilisables de suite ; le premier signe d'une séance, ou le premier après un trou dans les "
    "réponses, est une base, jamais un changement. Chaque événement marque donc un moment, le passage au "
    "signe, pas l'état qui suit ; en suivi continu, un changement vers négatif ne peut être suivi que d'un "
    "changement vers positif, et inversement. Ce rapport le vérifie sur vos tables, puis compare, avec la "
    "même position, les mêmes coûts et le même témoin : le changement dans chaque sens, le changement quel "
    "qu'en soit le sens, et l'état confirmé qui suit."
)
TRANSITIONS_RULES: Final = (
    "Les groupes de ce rapport sont décrits ici seulement : ni cherchés, ni comptés dans le hasard "
    "(placebo), ni proposés au gel (a_geler.yaml). Les hypothèses gelées restent séparées, un sens par "
    "hypothèse ; ce rapport ne les fusionne pas, il dit seulement ce qu'elles ont en commun."
)
TRANSITIONS_GROUPS_NOTE: Final = (
    "Groupes, tous connus au même moment qu'un événement gelé (la barre close + 2 s) : vers négatif, vers "
    "positif (lus exactement comme le gel les lit) ; changement, un sens ou l'autre ; changement net : "
    "aucun changement, d'aucun sens, dans les 15 minutes avant, chaque barre de ces 15 minutes présente "
    "et connue ; aller-retour : un changement de l'autre sens dans ces 15 minutes. Ces deux-là sont "
    "comparés aux barres connues sans changement. État négatif, état positif : les barres après un "
    "changement vers ce signe, jusqu'au changement suivant de la séance, la barre du changement exclue ; "
    "inconnu avant le premier changement d'une séance, et dès qu'une barre manque, n'est pas connue ou "
    "finit sur un signe inconnu (les deux sens, ou l'autre sens vu sur données dégradées) : un changement a "
    "pu y être manqué. Signe de la minute : le signe de l'exposition du canal de contexte à la clôture de la "
    "dernière minute de la barre, sans confirmation (table de fusion). La fenêtre de 15 minutes est fixée "
    "avant tout résultat."
)
TRANSITIONS_HELD_NOTE: Final = (
    "Durée du nouveau signe : minutes du changement au changement suivant de sa séance. Connue seulement "
    "après coup : c'est une description, jamais une condition (aucune barre n'est choisie sur sa durée)."
)
_SAME: Final = "même signe d'écart dans les deux sens"
_OPPOSITE: Final = "signes d'écart opposés selon le sens"
_SHORT_FR: Final = {
    TRANSITION_NEGATIVE: "vers négatif",
    TRANSITION_POSITIVE: "vers positif",
    TRANSITION_CHANGE: "un sens ou l'autre",
    TRANSITION_STATE_NEGATIVE: "état négatif",
    TRANSITION_STATE_POSITIVE: "état positif",
}
"""The groups of the short reading (console): the two senses, the change whatever its sense, the states."""


def _family_index(lab: Laboratory) -> dict[int, tuple[SignFamily, str]]:
    """Literal of the transition studies -> its family and group."""
    return {j: (f, group) for f in lab.sign_families for group, j in f.literals.items()}


def _transition_studies(lab: Laboratory) -> dict[tuple[int, int, int], EventStudy]:
    return {(t.literal, t.side, t.horizon): t for t in lab.transitions}


def _held(values: Sequence[float]) -> tuple[float | None, float | None, float | None]:
    if not values:
        return None, None, None
    q25, median, q75 = np.quantile(np.asarray(values, dtype=np.float64), (0.25, 0.5, 0.75))
    return float(median), float(q25), float(q75)


def _gap_text(t: EventStudy | None) -> str:
    if t is None or not t.n:
        return "aucune barre"
    e = t.effect
    if not e.described:
        return f"trop rare pour être décrit ({t.n} b., {t.days} s.)"
    return (
        f"écart {usd(e.difference)} (même période {usd(t.same_period)}, score {fr(e.score)}, {t.n} b., "
        f"{t.days} s., meilleure {e.better_days}/{e.compared_days})"
    )


def _sign(value: float | None) -> int:
    return 0 if value is None or math.isnan(value) or value == 0 else (1 if value > 0 else -1)


def _compared_gap(t: EventStudy) -> float | None:
    """The gap a reading compares: within the same period of the day when known, else over every bar."""
    return t.same_period if t.same_period is not None else t.effect.difference


def _short_gap(t: EventStudy | None) -> str:
    if t is None or not t.n:
        return "aucune barre"
    if not t.effect.described:
        return f"trop rare ({t.n} b.)"
    return f"{usd(t.effect.difference)} / {usd(t.same_period)} ({fr(t.effect.score)})"


def _verdict(down: EventStudy | None, up: EventStudy | None, threshold: float) -> str:
    """How the two senses of one change compare: the sign of their gap (within the same period of the day
    when known), and whether their scores reach ``threshold`` (the score of a PROMETTEUSE)."""
    pair = [t for t in (down, up) if t is not None and t.n and t.effect.described]
    if len(pair) < 2:
        return "un des deux sens trop rare pour être comparé"
    limit = f"{threshold:g}".replace(".", ",")
    strong = [abs(t.effect.score or 0.0) >= threshold for t in pair]
    a, b = (_sign(_compared_gap(t)) for t in pair)
    if not any(strong):
        return f"écarts faibles dans les deux sens (scores sous {limit} en valeur absolue)"
    if a == b != 0:
        return f"{_SAME}, score d'au moins {limit} " + ("dans les deux" if all(strong) else "dans un seul")
    return _OPPOSITE if a and b else "un écart nul"


def transition_reading(
    lab: Laboratory,
    family: SignFamily,
    side: int,
    horizon: int,
    threshold: float,
    short: bool = False,
) -> str | None:
    """What the groups of ``family`` show at one side and horizon of the transition studies (None: neither
    change studied there); ``threshold``: the score of a PROMETTEUSE; ``short``: the two senses, the change
    whatever its sense and the states only, gaps and scores only (the console)."""
    obs = lab.transition_obs
    if obs is None:
        return None
    studies = _transition_studies(lab)
    found = {g: studies.get((j, side, horizon)) for g, j in family.literals.items()}
    down, up = found.get(TRANSITION_NEGATIVE), found.get(TRANSITION_POSITIVE)
    if down is None and up is None:
        return None
    head = f"{family.label}, {SIDES[side]} {obs.horizons[horizon]} : {_verdict(down, up, threshold)}. "
    if short:
        parts = [f"{label} {_short_gap(found.get(g))}" for g, label in _SHORT_FR.items() if g in found]
        return head + "Écart toutes barres / même période (score) : " + " ; ".join(parts) + "."
    parts = [f"{GROUP_FR[g]} : {_gap_text(found[g])}" for g in TRANSITION_GROUPS if g in found]
    return head + " ; ".join(parts) + "."


def _described_horizons(lab: Laboratory, settings: DiscoverySettings) -> list[int]:
    obs = lab.transition_obs
    if obs is None:
        return []
    return [h for h, name in enumerate(obs.horizons) if name in settings.descriptive.horizons]


def transitions_lines(lab: Laboratory, settings: DiscoverySettings, prov: Provenance) -> list[str]:
    """Report 7: the sign changes of the net exposures, two states or one transition."""
    lines = _header("changements de signe (deux états ou une transition)", lab, prov)
    lines += [TRANSITIONS_NOTE, "", TRANSITIONS_RULES, ""]
    obs = lab.transition_obs
    if not lab.sign_families or obs is None:
        return [*lines, "Aucun changement de signe dans ces tables : aucun événement SIGNE_ reçu."]
    lines += [
        "## 1. Changements par famille",
        "",
        "Une famille : une source options et une exposition. Changements comptés sur des données de qualité "
        "OK. Successifs : deux changements qui se suivent dans une séance ; de même sens, ils supposent une "
        "remise à zéro entre eux (trou dans les réponses), jamais visible dans la table.",
        "",
        "| Famille | Vers négatif | Vers positif | Les deux dans une barre | Vus seulement sur données "
        "dégradées | Séances avec changement | Successifs de sens opposés | Successifs de même sens |",
        "|---|---|---|---|---|---|---|---|",
    ]
    lines += [
        f"| {f.label} | {f.negative} | {f.positive} | {f.both} | {f.degraded} | {f.sessions}/"
        f"{len(f.per_session)} | {f.alternating} | {f.repeated} |"
        for f in lab.sign_families
    ]
    lines += [
        "",
        "## 2. Durée du nouveau signe",
        "",
        TRANSITIONS_HELD_NOTE,
        "",
        "| Famille | Nouveau signe | Suivis d'un autre changement | Médiane (min) [q25 ; q75] | "
        + " | ".join(f"Au plus {m} min" for m in WITHIN_MINUTES)
        + " |",
        "|---|---|---|---|" + "---|" * len(WITHIN_MINUTES),
    ]
    for f in lab.sign_families:
        for name, values in (("négatif", f.after_negative), ("positif", f.after_positive)):
            median, q25, q75 = _held(values)
            cells = " | ".join(
                f"{within(values, m)} ({pct(within(values, m) / len(values)) if values else '-'})"
                for m in WITHIN_MINUTES
            )
            lines.append(
                f"| {f.label} | {name} | {len(values)} | {fr(median, 1)} [{fr(q25, 1)} ; {fr(q75, 1)}] | "
                f"{cells} |"
            )
    lines += [
        "",
        "## 3. Par séance (vers négatif / vers positif)",
        "",
        "| Séance | " + " | ".join(f.label for f in lab.sign_families) + " |",
        "|---|" + "---|" * len(lab.sign_families),
    ]
    per_day = [{day: (n, p) for day, n, p in f.per_session} for f in lab.sign_families]
    for day in obs.days:
        counts = [found.get(day) for found in per_day]
        lines.append(
            f"| {day.isoformat()} | "
            + " | ".join("-" if c is None else f"{c[0]} / {c[1]}" for c in counts)
            + " |"
        )
    lines += ["", "## 4. Résultats par groupe", "", TRANSITIONS_GROUPS_NOTE, ""]
    studies = _transition_studies(lab)
    horizons = _described_horizons(lab, settings)
    for f in lab.sign_families:
        for h in horizons:
            lines += [
                f"### {f.label}, {obs.horizons[h]}",
                "",
                "| Groupe | Barres (sans chevauchement ; séances) | Témoin (barres) | Net ACHAT | "
                "Net VENTE | Écart ACHAT (même période) | Écart VENTE (même période) | Score ACHAT / VENTE | "
                "Séances meilleures ACHAT / VENTE |",
                "|---|---|---|---|---|---|---|---|---|",
            ]
            for group in TRANSITION_GROUPS:
                j = f.literals.get(group)
                if j is None:
                    continue
                buy, sell = studies.get((j, 0, h)), studies.get((j, 1, h))
                if buy is None or sell is None:
                    continue
                lines.append(
                    f"| {GROUP_FR[group]} | {buy.n} ({buy.independent} ; {buy.days} s.) | "
                    f"{buy.effect.absent_n} | {usd(buy.mean)} | {usd(sell.mean)} | "
                    f"{usd(buy.effect.difference)} ({usd(buy.same_period)}) | {usd(sell.effect.difference)} "
                    f"({usd(sell.same_period)}) | {fr(buy.effect.score)} / {fr(sell.effect.score)} | "
                    f"{buy.effect.better_days}/{buy.effect.compared_days} / "
                    f"{sell.effect.better_days}/{sell.effect.compared_days} |"
                )
            lines.append("")
    lines += [
        "## 5. Lecture, groupe par groupe",
        "",
        "Écart : net du groupe moins net des barres où il est connu absent ; « même période » : la même "
        "comparaison, période de la journée par période ; le signe de l'écart est lu sur elle quand elle "
        "existe. Score : celui de l'écart sur toutes les barres ; « net » quand il atteint le score d'une "
        f"PROMETTEUSE ({fr(settings.descriptive.promising_score)}) en valeur absolue. Même signe d'écart "
        "dans les deux sens, net dans les deux : ce qui distingue ces barres est le changement lui-même, "
        "quel qu'en soit le sens, pas deux états opposés. Signes opposés : le sens du changement compte. "
        "Écarts faibles : rien à lire. Rien de ceci n'est validé : le jugement viendra des séances après le "
        "gel.",
        "",
    ]
    for f in lab.sign_families:
        for h in horizons:
            for side in range(len(SIDES)):
                text = transition_reading(lab, f, side, h, settings.descriptive.promising_score)
                if text is not None:
                    lines.append(f"- {text}")
    lines += ["", "## 6. Limites", ""]
    lines += [f"- {limit}" for limit in TRANSITIONS_LIMITS]
    return lines


TRANSITIONS_LIMITS: Final = (
    "Une remise à zéro (trou dans les réponses, ouverture) n'est pas visible dans la table : un état peut "
    "avoir changé de signe à la base suivante sans événement. L'état est le sens du dernier changement vu.",
    "Signe de la minute : pour le canal de contexte seulement (SPX dans la configuration livrée) ; SPY n'a "
    "pas de contexte par barre.",
    "Deux changements de sens opposés dans une même barre : leur ordre n'est pas connu ; la barre compte "
    "pour les deux sens et l'état qui suit est inconnu.",
    "Les groupes d'une même famille se recouvrent (le changement contient les deux sens ; net et "
    "aller-retour sont des parties du changement) : leurs écarts ne sont pas des preuves indépendantes.",
    "Peu de séances : un écart de même signe dans les deux sens peut venir de l'heure des changements ou de "
    "la tendance des séances ; la colonne « même période » retire l'heure de la journée, pas la tendance.",
)


def transition_console(lab: Laboratory, settings: DiscoverySettings) -> list[str]:
    """Section 7 of the summary: per family, the counts; then the reading of every hypothesis PROMETTEUSE
    or NEGATIVE of the search on a sign change, at its side and horizon."""
    lines = ["7. Changements de signe (deux états ou une transition ? 7_transitions.md) :"]
    obs = lab.transition_obs
    if not lab.sign_families or obs is None:
        return [*lines, "   Aucun événement SIGNE_ reçu."]
    for f in lab.sign_families:
        held = [*f.after_negative, *f.after_positive]
        short = f"{pct(within(tuple(held), WITHIN_MINUTES[0]) / len(held))}" if held else "-"
        lines.append(
            f"   {f.label} : vers négatif {f.negative}, vers positif {f.positive}, les deux {f.both} "
            f"({f.sessions} s.) ; successifs opposés {f.alternating}, même sens {f.repeated} ; nouveau signe "
            f"tenu au plus {WITHIN_MINUTES[0]} min : {short}"
        )
    described = lab.description.described
    by_label = {
        (f.source, f"SIGNE_{f.code}_{g}"): f
        for f in lab.sign_families
        for g in (TRANSITION_NEGATIVE, TRANSITION_POSITIVE)
    }
    seen: set[tuple[str, int]] = set()
    ranked = [h for h in lab.hypotheses if h.status == PROMISING] + [
        h for h in lab.hypotheses if h.status == NEGATIVE
    ]
    for hyp in ranked:
        condition = described.literals[hyp.literal].condition
        if not isinstance(condition, EventCondition):
            continue
        family = by_label.get((condition.source, condition.kind))
        name = described.horizons[hyp.horizon]
        if family is None or name not in obs.horizons or (family.label, hyp.horizon) in seen:
            continue
        seen.add((family.label, hyp.horizon))  # one reading per family and horizon: no mirror repeated
        text = transition_reading(
            lab, family, hyp.side, obs.horizons.index(name), settings.descriptive.promising_score, short=True
        )
        if text is not None:
            lines.append(f"   [{hyp.status}] {text}")
    return lines


TRANSITION_COLUMNS: Final = (
    "source",
    "exposition",
    "groupe",
    "groupe_libelle",
    *STUDY_COLUMNS[2:],
    "stops_atteints",
)


def transitions_csv(lab: Laboratory) -> str:
    """Every study of the groups of the sign changes, every horizon and side (transitions.csv)."""
    obs = lab.transition_obs
    if obs is None:
        return _csv(TRANSITION_COLUMNS, ())
    index = _family_index(lab)
    return _csv(
        TRANSITION_COLUMNS,
        (
            [
                index[t.literal][0].source,
                index[t.literal][0].code,
                index[t.literal][1],
                GROUP_FR[index[t.literal][1]],
                *_study_row(obs, t)[2:],
                t.stopped,
            ]
            for t in lab.transitions
            if t.literal in index
        ),
    )


def transition_families_csv(lab: Laboratory) -> str:
    """Per family: the counts, the alternation, how long a new sign held (transitions_familles.csv)."""
    header = (
        "source",
        "exposition",
        "vers_negatif",
        "vers_positif",
        "les_deux_dans_une_barre",
        "vus_seulement_degrades",
        "seances_avec_changement",
        "seances",
        "successifs_opposes",
        "successifs_meme_sens",
        "nouveau_signe",
        "suivis_d_un_autre_changement",
        "duree_mediane_min",
        "duree_q25_min",
        "duree_q75_min",
        *(f"au_plus_{m}_min" for m in WITHIN_MINUTES),
    )
    rows: list[list[object]] = []
    for f in lab.sign_families:
        for name, values in (("negatif", f.after_negative), ("positif", f.after_positive)):
            median, q25, q75 = _held(values)
            rows.append(
                [
                    f.source,
                    f.code,
                    f.negative,
                    f.positive,
                    f.both,
                    f.degraded,
                    f.sessions,
                    len(f.per_session),
                    f.alternating,
                    f.repeated,
                    name,
                    len(values),
                    median,
                    q25,
                    q75,
                    *(within(values, m) for m in WITHIN_MINUTES),
                ]
            )
    return _csv(header, rows)


def transition_sessions_csv(lab: Laboratory) -> str:
    """Per session and family: the changes to each sign (transitions_seances.csv)."""
    return _csv(
        ("seance", "source", "exposition", "vers_negatif", "vers_positif"),
        (
            [day.isoformat(), f.source, f.code, negative, positive]
            for f in lab.sign_families
            for day, negative, positive in f.per_session
        ),
    )


LIMITS: Final = (
    "Exploratoire : toutes les séances sont décrites ensemble ; rien n'est validé ni gelé.",
    "Événements SPY supposés couverts quand le contexte SPX est frais (même processus, mêmes sondages).",
    "Combinaisons de trois conditions non testées : trop peu de barres par cellule.",
    "Temps jusqu'au mouvement favorable ou à l'invalidation non mesurable : l'ordre des extrêmes n'est pas "
    "enregistré dans les tables.",
    "Barres du flux ES arrivées avec plus de 2 s de retard non marquées : le rejeu les connaît un peu plus "
    "tôt que le direct sur ces quelques barres.",
)


def provenance_record(
    lab: Laboratory, settings: DiscoverySettings, prov: Provenance, outputs: Sequence[str]
) -> dict[str, object]:
    """Everything needed to trace and run again a run of the laboratory (provenance.json)."""
    obs = lab.description.obs
    split = lab.description.split
    bars = Counter(obs.days[int(i)].isoformat() for i in obs.day_of_row)
    return {
        "type": "laboratoire",
        "statut": NON_VALIDATED,
        "commande": prov.command,
        "cree_utc": prov.created_utc,
        "code": prov.code_version,
        "tables": prov.tables,
        "lignes_lues_tous_instruments": prov.rows_read,
        "lignes_instrument": prov.rows_instrument,
        "lignes_retenues": len(obs.rows),
        "lignes_ecartees": dict(sorted(obs.excluded.items())),
        "instrument": obs.instrument,
        "seances": {day.isoformat(): bars[day.isoformat()] for day in obs.days},
        "empreinte_moteurs": obs.fingerprint,
        "empreinte_donnees": obs.digest,
        "position_jugee": obs.costs,
        "recherche_validee": {
            "exploration": [d.isoformat() for d in split.exploration],
            "embargo": [d.isoformat() for d in split.embargo],
            "validation": [d.isoformat() for d in split.validation],
            "raisons": list(split.reasons),
        },
        "litteraux": len(obs.literals),
        "evenements_options": len(lab.outside - lab.configurations),
        "litteraux_configurations": len(lab.configurations),
        "configurations_non_lues": list(prov.configuration_notes),
        "horizons_decrits": list(lab.description.described.horizons),
        "horizons_event_studies": list(lab.studied.horizons),
        "horizons_absents": sorted({*lab.description.missing_horizons, *lab.missing_event_horizons}),
        "reglages": settings.model_dump(mode="json"),
        "sorties": list(outputs),
        "limites": list(LIMITS),
    }


FREEZE_FILE: Final = "a_geler.yaml"


def _freezable(condition: object) -> bool:
    """A condition a confluence can name (confluences_v2): a state, an event of the ES stream or of the
    options engines; never a research configuration A to F (judged by its own command)."""
    if isinstance(condition, StateCondition):
        return True
    return isinstance(condition, EventCondition) and (
        condition.source in STREAM_SOURCES or is_options_source(condition.source)
    )


def _candidate_id(condition: StateCondition | EventCondition, side: str, horizon: str) -> str:
    """Readable and stable: the condition (channel, kind and sens of an event; dimension and value of a
    state), the side, the horizon, then six characters of their digest; the condition part is cut to keep
    the 40 characters an identifier allows. It depends on the condition, the side and the horizon only."""

    def ascii_upper(text: str) -> str:
        return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii").upper()

    digest = canonical_hash({"condition": condition.key, "sens": side, "horizon": horizon})[:6]
    tail = f"-{side}-{re.sub(r'[^A-Z0-9]', '', ascii_upper(horizon))}-{digest}"
    if isinstance(condition, EventCondition):
        _, _, channel = condition.source.partition(" ")
        words = f"{channel} {condition.kind} {condition.sens or ''}"
    else:
        words = f"{condition.dimension} {condition.value}"
    head = re.sub(r"[^A-Z0-9]+", "-", ascii_upper(words)).strip("-")[: 40 - len(tail)].rstrip("-")
    return (head or "L") + tail


def freeze_candidates(
    lab: Laboratory, settings: DiscoverySettings, prov: Provenance, days: int
) -> str | None:
    """The PROMETTEUSE hypotheses whose literal a confluence can name, one confluence each, in the format of
    ``fluxes confluences geler --fichier`` (protocol confluences_v2: the position of the laboratory, judged on
    the ``days`` sessions after the freeze); None when there is none. One hypothesis per literal, side and
    horizon: two events, the two sides of one event, are never merged into one. The identifier and the text
    depend on the literal, the side and the horizon only: the same hypothesis seen by a later run has the
    same content, and a second freeze finds it already frozen."""
    described = lab.description.described
    twins = twin_literals(described)
    chosen = sorted(
        (h for h in lab.hypotheses if h.status == PROMISING and h.literal not in twins),
        key=lambda h: -(h.score or 0.0),
    )
    items: list[str] = []
    for hyp in chosen:
        literal = described.literals[hyp.literal]
        condition = literal.condition
        if not _freezable(condition):
            continue
        side, horizon = SIDES[hyp.side], described.horizons[hyp.horizon]
        block = {
            "id": _candidate_id(condition, side, horizon),
            "hypothese": (
                f"Exploratoire, issue du laboratoire (séances déjà vues, jamais validée) : {literal.label} "
                f"serait suivi, à {horizon}, d'un résultat net de {side} (1 {settings.position}, coûts "
                "compris) meilleur qu'aux barres sans lui."
            ),
            "instrument": described.instrument,
            "position": settings.position,
            "sens": side,
            "horizon": horizon,
            "jours_evaluation": days,
            "conditions": [condition.to_dict()],
        }
        observed = " ; ".join(hyp.reasons).replace("\n", " ")
        beyond = {True: "oui", False: "non", None: "non mesuré"}[hyp.beyond_chance]
        items.append(
            f"  # Observé (EXPLORATOIRE) : {observed}\n  # Au-dessus du meilleur score du hasard : {beyond}\n"
            + "\n".join(
                ("  - " if i == 0 else "    ") + line
                for i, line in enumerate(
                    yaml.safe_dump(block, allow_unicode=True, sort_keys=False, width=100).splitlines()
                )
            )
        )
    if not items:
        return None
    header = (
        "# Hypothèses PROMETTEUSES (exploratoires) du laboratoire, au format du gel\n"
        "# (protocole confluences_v2). Ce sont des hypothèses, jamais des signaux : des centaines ont été\n"
        "# décrites sur les mêmes séances.\n"
        f"# Laboratoire : {prov.command} ; {prov.created_utc} ; données {described.digest[:16]} ; "
        f"code {prov.code_version}.\n"
        "# Pour les juger sur les séances APRÈS leur gel (seules comptent les séances des jours suivant le\n"
        "# jour du gel, date de New York) :\n"
        "#   uv run fluxes confluences geler --fichier <ce fichier>\n"
        "# Retirez avant le gel celles que vous ne voulez pas juger ; une hypothèse gelée ne se modifie\n"
        "# plus.\n"
    )
    return header + "confluences:\n" + "\n".join(items) + "\n"


REPORTS: Final[tuple[tuple[str, Callable[[Laboratory, DiscoverySettings, Provenance], list[str]]], ...]] = (
    ("1_couverture.md", coverage_lines),
    ("2_event_studies.md", studies_lines),
    ("3_confluences.md", confluence_lines),
    ("4_validation.md", validation_lines),
    ("5_modeles.md", model_lines),
    ("6_configurations.md", configuration_lines),
    ("7_transitions.md", transitions_lines),
)
TABLES: Final[tuple[tuple[str, Callable[[Laboratory], str]], ...]] = (
    ("couverture_litteraux.csv", literals_csv),
    ("couverture_dimensions.csv", dimensions_csv),
    ("event_studies.csv", studies_csv),
    ("regimes.csv", regimes_csv),
    ("variables.csv", information_csv),
    ("confluences.csv", combinations_csv),
    ("dependances.csv", dependencies_csv),
    ("walk_forward.csv", forward_csv),
    ("hypotheses.csv", hypotheses_csv),
    ("modeles.csv", folds_csv),
    ("modeles_poids.csv", weights_csv),
    ("configurations.csv", configurations_csv),
    ("transitions.csv", transitions_csv),
    ("transitions_familles.csv", transition_families_csv),
    ("transitions_seances.csv", transition_sessions_csv),
)
