"""Reports 3 (event studies) and 4 (statistics and placebos) of phase 3 of the research directive
(docs/formulas/etudes_evenements_v1.md), their tables and the console summary. Pure: text only."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np

from fluxes.discovery.dataset import SIDES
from fluxes.discovery.event_stats import (
    BEYOND_FAMILY,
    BEYOND_FDR,
    CHANCE,
    FLAT,
    IMPOSSIBLE,
    LEVEL,
    MIN_SESSIONS,
    NO_BAR,
    NO_CONTROL,
    ONE_SESSION,
    RESERVOIR,
    SHIFT,
    SWAP,
    VERDICTS,
    EventResult,
    Hypothesis,
    NullFamily,
    kind,
)
from fluxes.discovery.flow_render import _csv, _fr, _needed, _p, _pct

STAMP: Final = "**EXPLORATOIRE - NON VALIDÉ.**"
TOP: Final = 15
REASONS: Final = (NO_BAR, NO_CONTROL, ONE_SESSION, FLAT)

HYPOTHESES_HEADER: Final = (
    "numero",
    "condition",
    "nature",
    "sens",
    "horizon",
    "barres",
    "independantes",
    "seances",
    "temoin_barres",
    "net_moyen_usd",
    "net_ic_bas_usd",
    "net_ic_haut_usd",
    "net_median_usd",
    "net_q25_usd",
    "net_q75_usd",
    "gagnants",
    "net_moyen_independantes_usd",
    "gagnants_independantes",
    "brut_ticks",
    "mfe_median_ticks",
    "mae_median_ticks",
    "stops_atteints",
    "net_temoin_usd",
    "ecart_usd",
    "ecart_ic_bas_usd",
    "ecart_ic_haut_usd",
    "ecart_meme_periode_usd",
    "seances_meilleures",
    "seances_comparees",
    "ecart_sans_une_seance_min_usd",
    "ecart_sans_une_seance_max_usd",
    "signe_stable",
    "ecart_type_usd",
    "ecart_detectable_usd",
    "seances_necessaires",
    "p_decalage",
    "q_decalage",
    "p_ensemble_decalage",
    "z_decalage",
    "p_meme_heure",
    "q_meme_heure",
    "p_ensemble_meme_heure",
    "verdict",
    "motif",
)


@dataclass(frozen=True, slots=True)
class FrozenRef:
    """A frozen confluence of the register, read only: what it is, never its seal."""

    identifier: str
    label: str
    """Its condition, as a literal of the tables writes it (one condition: the event studies read no pair)."""
    sens: str
    horizon: str


def side_text(side: int) -> str:
    return SIDES[side]


def _interval(mean: float, low: float, high: float) -> str:
    if not math.isfinite(low) or not math.isfinite(high):
        return _fr(mean)
    return f"{_fr(mean)} [{_fr(low)} ; {_fr(high)}]"


def _stable(value: bool | None) -> str:
    return "-" if value is None else ("oui" if value else "non")


def _name(result: EventResult, h: Hypothesis) -> str:
    return result.literal(h).label


def _horizon(result: EventResult, h: Hypothesis) -> str:
    return result.obs.horizons[h.horizon]


def _order(h: Hypothesis) -> tuple[float, float, float]:
    family = h.family_p if math.isfinite(h.family_p) else 2.0
    p = h.p_value if math.isfinite(h.p_value) else 2.0
    return (family, p, -h.z if math.isfinite(h.z) else 0.0)


def retained(result: EventResult) -> list[Hypothesis]:
    """The hypotheses beyond chance (control over the family, then FDR), best first."""
    return sorted((h for h in result.hypotheses if h.verdict in (BEYOND_FAMILY, BEYOND_FDR)), key=_order)


def smallest(result: EventResult, count: int = TOP) -> list[Hypothesis]:
    """The tested hypotheses with the smallest p-values before correction (retained or not)."""
    return sorted(result.tested, key=lambda h: (h.p_value, *_order(h)))[:count]


def _hypothesis_table(result: EventResult, items: Sequence[Hypothesis]) -> list[str]:
    lines = [
        "| Condition | Sens | Horizon | Barres (indép.) | Séances | Net moyen $ [IC 95 %] | Médiane $ | "
        "Gagnants "
        "| Brut (ticks) | MFE / MAE (ticks) | Écart $ [IC 95 %] | Même période $ | p | q | p ensemble "
        "| p même heure | Séances meilleures | Signe stable |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for h in items:
        lines.append(
            f"| {_name(result, h)} | {side_text(h.side)} | {_horizon(result, h)} | {h.bars} "
            f"({h.independent}) | {h.sessions} | {_interval(h.net_mean, h.net_low, h.net_high)} | "
            f"{_fr(h.net_median)} | {_pct(h.win_rate)} | {_fr(h.gross_ticks, 1)} | {_fr(h.favourable, 1)} / "
            f"{_fr(h.adverse, 1)} | {_interval(h.difference, h.difference_low, h.difference_high)} | "
            f"{_fr(h.same_period)} | {_p(h.p_value)} | {_p(h.q_value)} | {_p(h.family_p)} | {_p(h.hour_p)} | "
            f"{h.better_sessions}/{h.compared_sessions} | {_stable(h.sign_stable)} |"
        )
    return lines


def frozen_status(
    result: EventResult, frozen: Sequence[FrozenRef]
) -> list[tuple[FrozenRef, Hypothesis | None]]:
    """Each frozen confluence with its hypothesis in these tables (None: not among them)."""
    index = {(_name(result, h), side_text(h.side), _horizon(result, h)): h for h in result.hypotheses}
    return [(f, index.get((f.label, f.sens, f.horizon))) for f in frozen]


def _frozen_section(result: EventResult, frozen: Sequence[FrozenRef]) -> list[str]:
    lines = ["## 3. Hypothèses gelées (lecture seule)", ""]
    if not frozen:
        lines += ["Aucune confluence gelée d'une seule condition dans le registre lu.", ""]
        return lines
    lines += [
        "Elles ne sont ni modifiées ni rejugées ici : seules les séances APRÈS leur gel les jugent "
        "(`uv run fluxes confluences evaluer`). Ce tableau dit seulement où elles se placent, sur les "
        "séances "
        "qui ont servi à les trouver, une fois la famille entière corrigée. Ces séances ne peuvent pas les "
        "confirmer : elles les ont choisies.",
        "",
        "| Gelée | Condition | Sens | Horizon | Barres (indép.) | Séances | Net moyen $ [IC 95 %] | Écart $ "
        "| p "
        "| q | p ensemble | p même heure | Verdict ici |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for ref, h in frozen_status(result, frozen):
        if h is None:
            lines.append(
                f"| {ref.identifier} | {ref.label} | {ref.sens} | {ref.horizon} | absente de ces tables "
                "(horizon "
                "ou condition non lus) | | | | | | | | |"
            )
            continue
        lines.append(
            f"| {ref.identifier} | {ref.label} | {ref.sens} | {ref.horizon} | {h.bars} ({h.independent}) | "
            f"{h.sessions} | {_interval(h.net_mean, h.net_low, h.net_high)} | {_fr(h.difference)} | "
            f"{_p(h.p_value)} | {_p(h.q_value)} | {_p(h.family_p)} | {_p(h.hour_p)} | "
            f"{h.verdict if h.tested else IMPOSSIBLE + ' : ' + h.reason} |"
        )
    lines.append("")
    return lines


def _kinds_table(result: EventResult) -> list[str]:
    groups: dict[str, list[Hypothesis]] = {}
    literals: dict[str, set[int]] = {}
    for h in result.hypotheses:
        name = kind(result.literal(h))
        groups.setdefault(name, []).append(h)
        literals.setdefault(name, set()).add(h.literal)
    lines = [
        "| Nature | Conditions | Hypothèses | Testées | " + " | ".join(VERDICTS) + " |",
        "|---|---|---|---|" + "---|" * len(VERDICTS),
    ]
    for name in sorted(groups):
        items = groups[name]
        counts = Counter(h.verdict for h in items)
        lines.append(
            f"| {name} | {len(literals[name])} | {len(items)} | {sum(h.tested for h in items)} | "
            + " | ".join(str(counts.get(v, 0)) for v in VERDICTS)
            + " |"
        )
    return lines


def _negatives(result: EventResult) -> list[str]:
    tested = result.tested
    positive = sorted(
        (h for h in tested if h.verdict == CHANCE and math.isfinite(h.net_mean) and h.net_mean > 0),
        key=lambda h: -h.net_mean,
    )
    hour = [
        h
        for h in tested
        if h.verdict in (BEYOND_FAMILY, BEYOND_FDR) and not (math.isfinite(h.hour_p) and h.hour_p <= LEVEL)
    ]
    unstable = [h for h in tested if h.verdict in (BEYOND_FAMILY, BEYOND_FDR) and h.sign_stable is False]
    losing = [
        h
        for h in tested
        if h.verdict in (BEYOND_FAMILY, BEYOND_FDR) and not (math.isfinite(h.net_mean) and h.net_mean > 0)
    ]
    lines = [
        "## 6. Résultats négatifs",
        "",
        f"* **{len(tested) - len(retained(result))} hypothèse(s) testée(s) sur {len(tested)}** ne se "
        "distinguent pas du hasard une fois la famille corrigée.",
        f"* **{len(positive)}** d'entre elles ont pourtant un net moyen positif après coûts : un net positif "
        "sur ces séances n'est pas un avantage. Les plus élevés :",
        "",
    ]
    if positive:
        lines += _hypothesis_table(result, positive[:10])
    else:
        lines.append("(aucune)")
    lines += [
        "",
        f"* **{len(hour)}** hypothèse(s) retenue(s) au décalage ne battent pas le placebo de la même heure "
        "(p > 5 %) : l'heure de la journée ou la séance peut suffire à les expliquer.",
        f"* **{len(unstable)}** hypothèse(s) retenue(s) changent de signe quand une séance est retirée.",
        f"* **{len(losing)}** hypothèse(s) retenue(s) ont un net moyen nul ou négatif après coûts : elles "
        "font "
        "mieux que les barres sans elles, et perdent quand même.",
        "",
    ]
    return lines


def _impossible(result: EventResult) -> list[str]:
    counts = Counter(h.reason for h in result.hypotheses if not h.tested)
    lines = [
        "## 7. Inévaluables",
        "",
        "Ni testées ni corrigées : la famille ne les compte pas. Chacune est dans le CSV avec son motif.",
        "",
        "| Motif | Hypothèses |",
        "|---|---|",
    ]
    lines += [f"| {reason} | {counts.get(reason, 0)} |" for reason in REASONS]
    lines.append("")
    return lines


def _power(result: EventResult) -> list[str]:
    tested = result.tested
    detectable = np.array([h.min_detectable for h in tested if math.isfinite(h.min_detectable)])
    days = len(result.obs.days)
    lines = [
        "## 8. Puissance : ce qu'il faudrait de plus",
        "",
        "Écart détectable : le plus petit écart qu'un test à 5 % (bilatéral) détecterait 4 fois sur 5, "
        "d'après "
        "l'écart-type du net de ses barres et ses signaux sans chevauchement. L'incertitude du témoin, plus "
        "nombreux, est négligée.",
        "",
    ]
    if detectable.size:
        q25, median, q75 = np.quantile(detectable, (0.25, 0.5, 0.75))
        lines.append(
            f"Sur les {detectable.size} hypothèses testées : écart détectable médian {_fr(float(median))} $ "
            f"(quartiles {_fr(float(q25))} et {_fr(float(q75))} $)."
        )
        lines.append("")
    lines += [
        "Séances nécessaires pour détecter l'écart observé s'il était réel. Il est sans doute gonflé : ces "
        "hypothèses sont choisies parce que leur écart est grand (malédiction du gagnant). Le vrai besoin "
        "est donc plus grand.",
        "",
        "| Condition | Sens | Horizon | Écart $ | Écart détectable $ | Séances nécessaires (en plus) |",
        "|---|---|---|---|---|---|",
    ]
    for h in smallest(result, 10):
        lines.append(
            f"| {_name(result, h)} | {side_text(h.side)} | {_horizon(result, h)} | {_fr(h.difference)} | "
            f"{_fr(h.min_detectable)} | {_needed(h.sessions_needed, days)} |"
        )
    lines.append("")
    return lines


def _days_text(result: EventResult) -> str:
    return ", ".join(d.isoformat() for d in result.obs.days)


def events_report(
    result: EventResult, header: Sequence[str], frozen: Sequence[FrozenRef], command: str
) -> list[str]:
    """Report 3: the event studies."""
    obs = result.obs
    tested = result.tested
    counts = Counter(h.verdict for h in result.hypotheses)
    lines = [
        "# Rapport 3 : études d'événements (phase 3 de la directive)",
        "",
        f"{STAMP} Ces tests décrivent vos séances enregistrées. Aucun ne valide une hypothèse : seules les "
        "séances APRÈS un gel la jugent (protocole confluences_v2). Un net moyen positif ne dit rien à lui "
        "seul : une hypothèse ne compte que si son écart avec ses barres sans elle dépasse ce que le hasard "
        "donne, une fois la famille entière corrigée.",
        "",
        *header,
        "",
        f"Séances : {len(obs.days)} ({_days_text(result)}) ; barres : {len(obs.rows)} ; position jugée : "
        f"{obs.costs}.",
        "",
        "## 1. Ce qui est testé",
        "",
        f"* **{len(result.hypotheses)} hypothèses** : {len(obs.literals)} conditions (états des moteurs, "
        f"événements du flux ES, événements options SPX et SPY, configurations A à F) × 2 sens × "
        f"{len(obs.horizons)} horizons ({', '.join(obs.horizons)}).",
        f"* **Famille testée : {len(tested)}** ; inévaluables : {len(result.hypotheses) - len(tested)} "
        "(section 7).",
        "* **Statistique : l'écart.** Net moyen de ses barres moins net moyen des barres où elle est connue "
        "absente : le témoin du laboratoire, le même nombre que son écart.",
        "* **Deux placebos**, chacun appliqué en une fois à toutes les hypothèses (rapport 4) : décalage des "
        "résultats dans la séance, et séances permutées à la même heure.",
        "",
        *_kinds_table(result),
        "",
        "## 2. Verdicts",
        "",
        "| Verdict | Hypothèses | Règle |",
        "|---|---|---|",
        f"| {BEYOND_FAMILY} | {counts.get(BEYOND_FAMILY, 0)} | p ensemble ≤ 5 % (max-T de Westfall et Young "
        ": "
        "erreur sur la famille entière) |",
        f"| {BEYOND_FDR} | {counts.get(BEYOND_FDR, 0)} | q ≤ 5 % (Benjamini-Hochberg : part de fausses "
        "découvertes) |",
        f"| {CHANCE} | {counts.get(CHANCE, 0)} | ni l'un ni l'autre |",
        f"| {IMPOSSIBLE} | {counts.get(IMPOSSIBLE, 0)} | non testée (section 7) |",
        "",
        "Au-delà du hasard ne veut pas dire rentable : le net après coûts et son intervalle sont à côté, et "
        "le "
        "placebo de la même heure dit si l'heure seule suffit. Même une hypothèse retenue ici reste "
        "exploratoire : elle doit être gelée puis jugée sur les séances suivantes.",
        "",
        *_frozen_section(result, frozen),
    ]
    kept = retained(result)
    lines += ["## 4. Hypothèses au-delà du hasard", ""]
    if kept:
        lines += _hypothesis_table(result, kept[:TOP])
        if len(kept) > TOP:
            lines.append(f"({len(kept) - TOP} autre(s) dans `3_etudes_evenements.csv`)")
    else:
        lines.append(
            "**Aucune.** Aucune hypothèse ne se distingue du hasard une fois la famille corrigée, ni au "
            "contrôle "
            "d'ensemble ni à la part de fausses découvertes."
        )
    lines += [
        "",
        "## 5. Les plus petits p avant correction",
        "",
        "Retenues ou non. Un p de 1 % sur des milliers d'hypothèses arrive par hasard des dizaines de fois : "
        "lire le q et le p d'ensemble.",
        "",
        *_hypothesis_table(result, smallest(result)),
        "",
        *_negatives(result),
        *_impossible(result),
        *_power(result),
        "## 9. Limites",
        "",
        f"* {len(obs.days)} séance(s) seulement : les intervalles par séances rééchantillonnées sont "
        "grossiers, "
        "et le placebo de la même heure ne peut pas descendre sous 1 / (nombre de permutations).",
        "* Les séances qui ont servi à proposer les hypothèses gelées sont ici : elles ne peuvent pas les "
        "confirmer.",
        "* Une hypothèse se juge sur ses barres : les barres de qualité autre que OK sont retirées, un "
        "événement options n'est absent que si le contexte SPX de la barre est frais (rapport du "
        "laboratoire).",
        "* Sortie à l'horizon, ou au stop de risque dès que l'excursion défavorable de l'horizon "
        "l'atteint, même si le cours revient ensuite : l'ordre des extrêmes n'est pas dans la table "
        "de fusion (règle du laboratoire, prudente).",
        "* Le temps jusqu'au mouvement favorable et le temps jusqu'à l'invalidation ne sont pas mesurables "
        "avec la table de fusion (trajectoire après l'entrée absente).",
        "* Les paires et triplets de conditions ne sont pas testés ici (phase 4, interactions).",
        "",
        "## 10. Reproduire",
        "",
        f"`{command}` : mêmes tables, même graine, mêmes tirages, même rapport au chiffre près.",
        "",
    ]
    return lines


def _family_row(family: NullFamily) -> str:
    hits = family.hits
    median, high = np.quantile(hits, (0.5, 1 - LEVEL)) if hits.size else (math.nan, math.nan)
    return (
        f"| {family.name} | {family.draws}{' (toutes)' if family.exact else ''} | {family.tested} | "
        f"{family.below_level} | {_fr(LEVEL * family.tested, 1)} | {family.observed_hits} | "
        f"{_fr(float(median), 0)} | {_fr(float(high), 0)} | {int(hits.max()) if hits.size else '-'} | "
        f"{_p(family.global_p)} | {family.fdr_retained} | {family.family_retained} |"
    )


def _resolution(family: NullFamily, sessions: int) -> str:
    """Are there draws enough for Benjamini-Hochberg to retain one hypothesis alone?"""
    if not family.exact:
        return f"{family.draws_for_isolated_fdr} (tirés : {family.draws})"
    needed = family.sessions_for_isolated_fdr
    if needed <= sessions:
        return f"atteint : toutes les permutations des {sessions} séances ({family.draws})"
    return (
        f"impossible d'en tirer plus : les {family.draws} permutations des {sessions} séances sont déjà "
        f"toutes là ; il faudrait {needed} séances"
    )


def _flat_notes(result: EventResult, families: Sequence[NullFamily]) -> list[str]:
    """The tested hypotheses a placebo cannot move: out of its family, said."""
    tested = len(result.tested)
    return [
        f"* {family.name} : {tested - family.tested} des {tested} hypothèses testées ont le même écart dans "
        "tous ses tirages (l'heure de la journée les définit, comme la période) : leur p à ce placebo vaut "
        "1, et elles sortent de sa correction."
        for family in families
        if family.tested < tested
    ]


def statistics_report(result: EventResult, header: Sequence[str], command: str) -> list[str]:
    """Report 4: the statistics and the placebos."""
    settings = result.settings
    sessions = len(result.obs.days)
    families = [f for f in (result.shift, result.swap) if f is not None]
    flat = _flat_notes(result, families)
    swap_text = (
        f"toutes les permutations des {len(result.obs.days)} séances ({result.swap.draws}), la permutation "
        "observée comprise : test exact si les séances sont interchangeables ; p = tirages au moins aussi "
        "grands / permutations"
        if result.swap is not None and result.swap.exact
        else f"{settings.draws} permutations au hasard des séances, graine ({settings.seed}, 2) ; "
        "p = (1 + tirages au moins aussi grands) / (1 + tirages)"
    )
    lines = [
        "# Rapport 4 : statistiques et placebos (phase 3 de la directive)",
        "",
        f"{STAMP} Ce rapport dit comment les p-values du rapport 3 sont obtenues, et ce que le hasard seul "
        "produit sur la même famille d'hypothèses.",
        "",
        *header,
        "",
        "## 1. Méthodes",
        "",
        "| Méthode | Ce qu'elle fait | Paramètres |",
        "|---|---|---|",
        f"| Placebo 1 : {SHIFT} | Les résultats de chaque séance glissent circulairement d'un tirage entre "
        "un "
        "quart et trois quarts de ses barres. Barres, conditions, grappes d'événements et autocorrélation "
        "des "
        "résultats restent ; seul leur alignement est rompu. Un même tirage pour toutes les hypothèses. | "
        f"{settings.draws} tirages, graine ({settings.seed}, 1) ; p unilatéral = (1 + tirages au moins aussi "
        "grands) / (1 + tirages) |",
        f"| Placebo 2 : {SWAP} | Chaque séance prend les résultats d'une autre séance à la même minute. Ce "
        "que "
        "l'heure de la journée explique seule survit à ce placebo. | "
        + (swap_text if result.swap is not None else result.swap_note)
        + " |",
        "| Benjamini-Hochberg | Part de fausses découvertes parmi les hypothèses retenues, sur la famille "
        "testée. | 5 % |",
        "| Max-T de Westfall et Young | Erreur sur la famille entière : chaque statistique est standardisée "
        f"par la moyenne et l'écart-type de son placebo ({RESERVOIR} premiers tirages), puis le maximum de "
        "la "
        "famille est pris dans chaque tirage. | p ensemble = (1 + tirages dont le maximum dépasse) / (1 + "
        "tirages) |",
        "| Bootstrap par séances | Séances tirées avec remise, leurs barres ensemble : intervalle du net "
        "moyen "
        "et de l'écart. | "
        f"{settings.bootstrap} tirages, graine ({settings.seed}, 3), centiles 2,5 et 97,5 ; aucun intervalle "
        f"sous {MIN_SESSIONS} séances |",
        "| Séance retirée | L'écart recalculé sans chaque séance : plus petit, plus grand, signe stable. | - "
        "|",
        "| Témoins | Barres où la condition est connue absente ; même période de la journée ; placebo 2. | - "
        "|",
        "| Puissance | Écart détectable à 5 % avec une puissance de 80 % ; séances nécessaires. | "
        "z(0,975) + z(0,8) = 2,80 |",
        "",
        "## 2. Ce que le hasard seul produit",
        "",
        "Pour chaque tirage, combien d'hypothèses dépassent le 95e centile de leur propre placebo : c'est le "
        "nombre de « découvertes » que le hasard fabrique sur cette famille, dépendances comprises. Les "
        "données ne montrent quelque chose qu'au-delà.",
        "",
        "| Placebo | Tirages | Hypothèses | p ≤ 5 % (données) | Attendues par hasard (5 %) | Au-dessus du "
        "95e "
        "centile (données) | Hasard : médiane | Hasard : 95e centile | Hasard : maximum | p global | "
        "Retenues "
        "FDR | Retenues ensemble |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
        *[_family_row(f) for f in families],
        "",
        *([*flat, ""] if flat else []),
        "Le p global est la part des tirages où le hasard fait au moins autant de « découvertes » que les "
        "données. Il répond à une seule question : la famille contient-elle plus de signaux que le hasard "
        "n'en fabrique ? Il peut rester au-dessus de 5 % alors qu'une ou deux hypothèses fortes passent le "
        "contrôle d'ensemble, et passer sous 5 % sans qu'aucune hypothèse ne soit retenue seule : les deux "
        "lectures se complètent.",
        "",
        "## 3. La barre du contrôle d'ensemble",
        "",
    ]
    for family in families:
        lines.append(
            f"* {family.name} : dans 95 % des tirages, la plus forte des {family.tested} statistiques "
            f"standardisées reste sous **z = {_fr(family.high_z())}**. Une hypothèse doit dépasser cette "
            "valeur pour être retenue au contrôle d'ensemble."
        )
    lines += [
        "",
        "## 4. Résolution des tirages",
        "",
        "| Placebo | Plus petit p possible | Tirages pour que Benjamini-Hochberg puisse retenir une "
        "hypothèse "
        "seule |",
        "|---|---|---|",
    ]
    for family in families:
        lines.append(f"| {family.name} | {_p(family.resolution)} | {_resolution(family, sessions)} |")
    lines += [
        "",
        "Avec 20 tirages (l'ancien placebo du laboratoire), le plus petit p possible est 1/21 = 0,048 : "
        "aucune correction pour des milliers d'hypothèses ne peut alors rien retenir, et le 95e centile du "
        "hasard est estimé sur un ou deux tirages. Il disait seulement si la recherche entière faisait mieux "
        "que le hasard, sans trancher entre les hypothèses.",
        "",
        "## 5. Graines et reproduction",
        "",
        f"* Graine {settings.seed} : (graine, 1) décalages, (graine, 2) permutations au hasard s'il en faut, "
        "(graine, 3) bootstrap. Chaque tirage applique un seul réarrangement à toutes les hypothèses.",
        "* Les tirages par placebo sont dans `4_placebo_tirages.csv` : pour chacun, le nombre d'hypothèses "
        "au-dessus de leur 95e centile et le plus fort z.",
        f"* `{command}` refait les mêmes tirages et les mêmes nombres.",
        "",
    ]
    return lines


def hypotheses_csv(result: EventResult) -> str:
    def rows() -> Iterable[Sequence[object]]:
        for h in result.hypotheses:
            yield (
                h.number,
                _name(result, h),
                kind(result.literal(h)),
                side_text(h.side),
                _horizon(result, h),
                h.bars,
                h.independent,
                h.sessions,
                h.absent,
                h.net_mean,
                h.net_low,
                h.net_high,
                h.net_median,
                h.net_q25,
                h.net_q75,
                h.win_rate,
                h.spaced_mean,
                h.spaced_win_rate,
                h.gross_ticks,
                h.favourable,
                h.adverse,
                h.stopped,
                h.absent_mean,
                h.difference,
                h.difference_low,
                h.difference_high,
                h.same_period,
                h.better_sessions,
                h.compared_sessions,
                h.loso_low,
                h.loso_high,
                _stable(h.sign_stable),
                h.sd,
                h.min_detectable,
                h.sessions_needed,
                h.p_value,
                h.q_value,
                h.family_p,
                h.z,
                h.hour_p,
                h.hour_q,
                h.hour_family_p,
                h.verdict,
                h.reason,
            )

    return _csv(HYPOTHESES_HEADER, rows())


def draws_csv(result: EventResult) -> str:
    def rows() -> Iterable[Sequence[object]]:
        for family in (result.shift, result.swap):
            if family is None:
                continue
            for i, (hits, top) in enumerate(zip(family.hits.tolist(), family.max_z.tolist(), strict=True)):
                yield (family.name, i + 1, hits, top)

    return _csv(("placebo", "tirage", "hypotheses_au_dessus_du_95e_centile", "z_max"), rows())


def console_lines(result: EventResult, frozen: Sequence[FrozenRef]) -> list[str]:
    counts = Counter(h.verdict for h in result.hypotheses)
    lines = [
        f"{len(result.hypotheses)} hypothèses ({len(result.obs.literals)} conditions × 2 sens × "
        f"{len(result.obs.horizons)} horizons), {len(result.tested)} testées, sur {len(result.obs.days)} "
        f"séance(s) et {len(result.obs.rows)} barres. EXPLORATOIRE - NON VALIDÉ.",
        "  " + " ; ".join(f"{v} : {counts.get(v, 0)}" for v in VERDICTS),
    ]
    for family in (result.shift, result.swap):
        if family is None:
            continue
        hits = family.hits
        high = float(np.quantile(hits, 1 - LEVEL)) if hits.size else math.nan
        lines.append(
            f"  Placebo « {family.name} » ({family.draws} "
            f"tirages{', toutes les permutations' if family.exact else ''}) "
            f": {family.observed_hits} hypothèse(s) au-dessus de leur 95e centile ; le hasard en fait "
            f"{_fr(float(np.median(hits)) if hits.size else math.nan, 0)} en médiane et jusqu'à "
            f"{_fr(high, 0)} une fois sur vingt (p global {_p(family.global_p)}) ; FDR : "
            f"{family.fdr_retained} ; contrôle d'ensemble : {family.family_retained}."
        )
    if result.swap is None and result.swap_note:
        lines.append(f"  Placebo « {SWAP} » : {result.swap_note}.")
    kept = retained(result)
    if kept:
        lines.append("  Au-delà du hasard (le meilleur d'abord) :")
        for h in kept[:10]:
            lines.append("    " + _short(result, h))
    else:
        lines.append("  Aucune hypothèse au-delà du hasard une fois la famille corrigée. Plus petits p :")
        for h in smallest(result, 5):
            lines.append("    " + _short(result, h))
    for ref, found in frozen_status(result, frozen):
        if found is None:
            lines.append(f"  Gelée {ref.identifier} : absente de ces tables.")
        else:
            lines.append(f"  Gelée {ref.identifier} : " + _short(result, found))
    return lines


def _short(result: EventResult, h: Hypothesis) -> str:
    if not h.tested:
        return f"{_name(result, h)} {side_text(h.side)} {_horizon(result, h)} : {IMPOSSIBLE} ({h.reason})"
    return (
        f"{_name(result, h)} {side_text(h.side)} {_horizon(result, h)} : {h.bars} barres "
        f"({h.independent} indép.), {h.sessions} séance(s), net {_fr(h.net_mean)} $, écart "
        f"{_fr(h.difference)} $, p {_p(h.p_value)}, q {_p(h.q_value)}, ensemble {_p(h.family_p)}, même "
        f"heure {_p(h.hour_p)} -> {h.verdict}" + "".join(f" ; {w}" for w in _warnings(h))
    )


def _warnings(h: Hypothesis) -> list[str]:
    """What a retained hypothesis still lacks, on the console line."""
    if h.verdict not in (BEYOND_FAMILY, BEYOND_FDR):
        return []
    out = []
    if not h.net_mean > 0:
        out.append("perd quand même après coûts")
    if not h.hour_p <= LEVEL:
        out.append("l'heure seule peut l'expliquer")
    if h.sign_stable is False:
        out.append("change de signe sans une séance")
    return out


def provenance_parameters(result: EventResult) -> Mapping[str, object]:
    settings = result.settings
    return {
        "tirages_decalage": settings.draws,
        "permutations_meme_heure": result.swap.draws if result.swap is not None else 0,
        "permutations_exactes": bool(result.swap is not None and result.swap.exact),
        "tirages_bootstrap": settings.bootstrap,
        "graine": settings.seed,
        "reservoir_standardisation": RESERVOIR,
        "seuil": LEVEL,
        "fuseau_heure": settings.timezone,
    }
