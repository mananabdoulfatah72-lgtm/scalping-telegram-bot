"""Reports of the quantitative laboratory, in French (docs/formulas/laboratoire_v1.md): coverage, event
studies, confluences, validation, models, each with what was read and how to run it again; the CSV files
hold every line. Every figure is EXPLORATOIRE - NON VALIDÉ unless a report says otherwise."""

from __future__ import annotations

import csv
import io
import math
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Final

from fluxes.config.models import DiscoverySettings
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
    IMPOSSIBLE,
    MODELS,
    NEGATIVE,
    NEUTRAL,
    OPTIONS_FRESH,
    PROMISING,
    EventStudy,
    Fold,
    Forward,
    Laboratory,
    RegimeCell,
)

_NUMBER: Final = re.compile(r"[0-9]+")
_CONSOLE_HYPOTHESES: Final = 20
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
    OUTSIDE_V1: "événement options : hors de la recherche validée v1",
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
            f"Événements options ({len(lab.outside)} littéraux) : connus présents quand ils sont reçus "
            "pendant la "
            f"barre ; connus absents seulement si le contexte SPX est frais ({OPTIONS_FRESH[0]} = "
            f"{OPTIONS_FRESH[1]}). SPY est collecté par le même processus, aux mêmes sondages : supposé "
            "couvert "
            "dans ce cas (hypothèse écrite, à remplacer par un contexte SPY par barre). Ils sont hors de la "
            "recherche validée v1 : décrits ici seulement."
            if lab.outside
            else "Aucun événement options dans les tables lues."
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
        "connu absent (toutes, puis la même période de la journée). IC 95 % : erreur groupée par séance, loi "
        "de Student à (séances - 1) degrés de liberté : avec peu de séances il est large, et c'est normal. "
        "Score : écart / erreur groupée par séance (les barres d'une séance ne sont pas indépendantes). « "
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
        f"1. Couverture : {len(d.availability)} littéraux ({len(lab.outside)} événements options) ; "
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
    lines.append("2. Event studies (net MES, témoin = barres sans l'événement ; score groupé par séance) :")
    for h, name in enumerate(studied.horizons):
        if name not in settings.descriptive.horizons:
            continue
        ranked = [s for s in lab.studies if s.horizon == h and s.effect.described]
        ranked = sorted(
            (s for s in ranked if s.effect.score is not None), key=lambda s: -(s.effect.score or 0.0)
        )
        for s in [*ranked[:3], *ranked[-3:]] if len(ranked) > 6 else ranked:
            e = s.effect
            lines.append(
                f"   {name} {SIDES[s.side]} {_label(studied, s.literal)} : {s.n} b. ({s.independent} sans "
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
    shown = [hyp for hyp in lab.hypotheses if hyp.status in (PROMISING, NEGATIVE)]
    for hyp in shown[:_CONSOLE_HYPOTHESES]:
        lines.append(
            f"   [{hyp.status}] {_label(described, hyp.literal)} ; {SIDES[hyp.side]} "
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
    lines.append("Limites : " + " ".join(LIMITS[1:]))
    return lines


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
        "evenements_options": len(lab.outside),
        "horizons_decrits": list(lab.description.described.horizons),
        "horizons_event_studies": list(lab.studied.horizons),
        "horizons_absents": sorted({*lab.description.missing_horizons, *lab.missing_event_horizons}),
        "reglages": settings.model_dump(mode="json"),
        "sorties": list(outputs),
        "limites": list(LIMITS),
    }


REPORTS: Final[tuple[tuple[str, Callable[[Laboratory, DiscoverySettings, Provenance], list[str]]], ...]] = (
    ("1_couverture.md", coverage_lines),
    ("2_event_studies.md", studies_lines),
    ("3_confluences.md", confluence_lines),
    ("4_validation.md", validation_lines),
    ("5_modeles.md", model_lines),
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
)
