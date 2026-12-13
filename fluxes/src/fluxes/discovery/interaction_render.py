"""Reports 5 (interactions, levels) and 6 (ES alone against the combinations of sources) of phase 4, their
tables and the console lines (docs/formulas/interactions_v1.md)."""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any, Final

import numpy as np
import yaml

from fluxes.core.canonical import canonical_hash
from fluxes.discovery.event_render import side_text
from fluxes.discovery.event_stats import IMPOSSIBLE, LEVEL, Hypothesis, NullFamily
from fluxes.discovery.flow_render import _csv, _fr, _p, _pct
from fluxes.discovery.interactions import (
    CONF,
    EXPLORATORY,
    FAMILY_SETS,
    FAMILY_TEXT,
    FREEZE_MAX,
    L1_SESSIONS,
    L1_TRADES,
    L2_INCREMENT_Z,
    L2_PROFIT_FACTOR,
    L2_SESSIONS,
    L2_TRADES,
    PROMISING,
    InteractionResult,
    Lead,
    source,
)
from fluxes.discovery.lab_render import _candidate_id
from fluxes.validation.confluences import EventCondition, StateCondition

STAMP: Final = "**EXPLORATOIRE - NON VALIDÉ.**"
TOP_EXPLORATORY: Final = 40


def usd(value: float) -> str:
    return _usd(value)


def pvalue(value: float) -> str:
    return _p(value)


def _usd(value: float) -> str:
    return "-" if not math.isfinite(value) else f"{value:+.2f} $".replace(".", ",")


def _pf(value: float) -> str:
    return "∞" if value == math.inf else _fr(value)


def name(result: InteractionResult, h: Hypothesis) -> str:
    lit = result.obs.literals[h.literal]
    text = lit.condition.label
    return text.split(" = ", 1)[1] if text.startswith("conjonction = ") else text


def _size(result: InteractionResult, h: Hypothesis) -> int:
    return len(result.parts[h.literal])


def _family(result: InteractionResult, h: Hypothesis) -> str:
    lit = result.obs.literals[h.literal]
    if len(result.parts[h.literal]) > 1:
        return lit.family
    src = source(lit)
    return CONF if src == CONF else next(n for n, members in FAMILY_SETS if src in members)


def _lead_row(result: InteractionResult, lead: Lead, *, missing: bool) -> str:
    h, t = lead.hypothesis, lead.trades
    increment = (
        "-" if not math.isfinite(lead.increment) else f"{_usd(lead.increment)} (z {_fr(lead.increment_z)})"
    )
    ablation = (
        "-" if not math.isfinite(lead.ablation) else f"{_usd(lead.ablation)} (z {_fr(lead.ablation_z)})"
    )
    cells = [
        name(result, h),
        f"{lead.group} ({lead.variants})",
        _family(result, h),
        side_text(h.side),
        result.obs.horizons[h.horizon],
        f"{t.count} ({t.sessions})",
        _usd(t.mean),
        _usd(t.without_best),
        _usd(lead.same_hour),
        _usd(lead.excess),
        _usd(t.total),
        _usd(t.total_es),
        _pct(t.win_rate),
        _pf(t.profit_factor),
        _usd(-t.max_drawdown),
        f"{_fr(t.mfe, 1)} / {_fr(t.mae, 1)}",
        f"{_p(h.p_value)} / {_p(h.q_value)} / {_p(h.family_p)}",
        _p(h.hour_p),
        increment,
        ablation,
    ]
    if missing:
        cells.append(" ; ".join(lead.missing))
    return "| " + " | ".join(cells) + " |"


LEAD_HEADER: Final = (
    "| Configuration | Groupe (variantes) | Famille | Sens | Horizon | Trades (séances) | Net moyen MES | "
    "Sans sa meilleure séance | Autres jours, même heure | Écart | Total MES | Total ES (équiv.) | Gagnants "
    "| "
    "Facteur de profit | Pire creux | MFE / MAE (ticks) | p décalage / q / ensemble | p même heure | Apport "
    "sur sa meilleure partie | Chaque condition retirée (la plus faible) |"
)
LEAD_COLUMNS: Final = LEAD_HEADER.count("|") - 1


def distinct(leads: Sequence[Lead]) -> list[Lead]:
    """The first lead of each group of identical trades, in the order of the leads."""
    seen: set[int] = set()
    out = []
    for lead in leads:
        if lead.group not in seen:
            seen.add(lead.group)
            out.append(lead)
    return out


def _family_table(families: Sequence[NullFamily | None]) -> list[str]:
    lines = [
        "| Placebo | Tirages | Hypothèses | Dépassements : données / hasard médiane / 95e centile | p global "
        "| FDR "
        "5 % | Contrôle d'ensemble |",
        "|---|---|---|---|---|---|---|",
    ]
    for f in families:
        if f is None:
            continue
        median = float(np.median(f.hits)) if f.hits.size else math.nan
        high = float(np.quantile(f.hits, 1 - LEVEL)) if f.hits.size else math.nan
        lines.append(
            f"| {f.name} | {f.draws}{' (toutes)' if f.exact else ''} | {f.tested} | {f.observed_hits} / "
            f"{_fr(median, 0)} / {_fr(high, 0)} | {_p(f.global_p)} | {f.fdr_retained} | {f.family_retained} |"
        )
    return lines


def _resolution_note(result: InteractionResult) -> str:
    """What the number of draws allows over this family: max-T yes, FDR hardly."""
    draws = result.settings.draws
    m = sum(1 for h in result.hypotheses if h.tested)
    need = math.ceil(m / (LEVEL * (draws + 1))) if m else 0
    return (
        f"* {draws} tirages : p minimal 1/{draws + 1}. Le contrôle d'ensemble (max-T) reste fiable au seuil "
        f"de 5 % ; le FDR, lui, ne retient rien tant que moins de {need} hypothèses atteignent ce p minimal "
        f"({m} hypothèses testées) : il est rapporté, il ne compte pas dans les niveaux."
    )


def chance_note(result: InteractionResult) -> str:
    """How many hypotheses pass p <= 5 % in the data and under chance (median of the shift placebo)."""
    f = result.shift
    if f is None or not f.hits.size:
        return "Repère du hasard : indisponible (placebo du décalage non calculé)."
    median = float(np.median(f.hits))
    return (
        f"Repère du hasard : {f.observed_hits} hypothèses passent p <= 5 % au décalage dans les données, "
        f"{_fr(median, 0)} en médiane sous le hasard seul. Tant que l'écart reste faible, la plupart des "
        "pistes de niveau 1 sont attendues du hasard : elles se trient, elles ne se croient pas."
    )


def interactions_report(
    result: InteractionResult,
    header: Sequence[str],
    command: str,
    freeze_text: Sequence[str] = ("Non calculées.",),
) -> list[str]:
    """Report 5 (``freeze_text``: section 7, the candidates of a_geler.yaml as the command chose them)."""
    obs = result.obs
    sources = Counter(source(obs.literals[j]) for j in range(result.base_literals))
    promising = [x for x in result.leads if x.level == PROMISING]
    exploratory = [x for x in result.leads if x.level == EXPLORATORY]
    groups = distinct(exploratory)
    tested = [h for h in result.hypotheses if h.tested]
    lines = [
        "# Rapport 5 : interactions de deux et trois conditions (phase 4)",
        "",
        f"{STAMP} Ces tests décrivent vos séances enregistrées : aucun ne valide une configuration. Seules "
        "les "
        "séances APRÈS un gel la jugent (protocole confluences_v2). Exécution manuelle uniquement : FLUXES "
        "n'envoie aucun ordre.",
        "",
        *header,
        "",
        "## 1. Ce qui est testé",
        "",
        f"Séances : {len(obs.days)} ({', '.join(d.isoformat() for d in obs.days)}) ; barres : "
        f"{len(obs.rows)} ; "
        f"horizons : {', '.join(obs.horizons)} ; position jugée : {obs.costs}.",
        "",
        "Conditions seules par source : "
        + " ; ".join(f"{src} {count}" for src, count in sorted(sources.items()))
        + f" ({result.base_literals} au total).",
        "",
        "Conjonctions choisies sur leur seul support (barres où elles tiennent et où elles ne tiennent pas, "
        f"au moins {result.interaction_settings.min_bars} de chaque ; au moins "
        f"{result.interaction_settings.min_sessions} séances), jamais sur leurs résultats. Au-delà de "
        f"{result.interaction_settings.max_conjunctions} conjonctions, chaque famille de sources reçoit une "
        "part égale, deux paires pour un triplet, les plus fréquentes d'abord.",
        "",
        "| Famille | Taille | Soutenues | Testées | Non testées (à faire) |",
        "|---|---|---|---|---|",
    ]
    for s in result.support:
        lines.append(
            f"| {s.family} ({FAMILY_TEXT[s.family]}) | {s.size} | {s.supported} | {s.tested} | "
            f"{s.supported - s.tested} |"
        )
    lines += [
        "",
        f"Hypothèses : {len(result.hypotheses)} (conditions × {len(obs.horizons)} horizons × 2 sens), "
        f"{len(tested)} testées, {sum(1 for h in result.hypotheses if h.verdict == IMPOSSIBLE)} "
        "inévaluables.",
        "",
        "## 2. Ce que le hasard donne sur toute la famille",
        "",
        *_family_table([result.shift, result.swap]),
        "",
        "Corrections sur la famille ENTIÈRE (conditions seules, paires et triplets ensemble) : "
        "Benjamini-Hochberg (FDR) et Westfall-Young max-T (contrôle d'ensemble). Le placebo de la même heure "
        "garde l'heure de chaque barre : ce qu'il ne distingue pas du hasard peut venir de l'heure seule.",
        "",
        "## 3. Niveau 3 - configurations validées",
        "",
        "Aucune, et aucune ne peut l'être ici : une configuration n'est validée que par le protocole gelé "
        "(confluences_v2) sur les séances APRÈS son gel, coûts compris (`uv run fluxes confluences "
        "evaluer`).",
        "",
        f"## 4. Niveau 2 - configurations prometteuses, à valider ({len(promising)})",
        "",
        f"Règles fixées avant les données : net positif sur au moins {L2_TRADES} trades sans chevauchement "
        "et "
        f"{L2_SESSIONS} séances, positif dans deux séances sur trois et sans changer de signe sans une "
        "séance, "
        f"facteur de profit d'au moins {_fr(L2_PROFIT_FACTOR, 1)}, positif à l'horizon voisin, placebo de la "
        "même "
        "heure (p <= 5 %), contrôle d'ensemble sur toute la famille (p <= 5 %) ; une conjonction doit en "
        "plus "
        f"battre sa meilleure partie (z >= {_fr(L2_INCREMENT_Z)}).",
        "",
    ]
    lines += [LEAD_HEADER, "|---" * LEAD_COLUMNS + "|"] if promising else ["Aucune.", ""]
    lines += [_lead_row(result, x, missing=False) for x in distinct(promising)]
    lines += [
        "",
        f"## 5. Niveau 1 - pistes exploratoires ({len(exploratory)}, en {len(groups)} groupes de trades "
        f"distincts ; les {min(TOP_EXPLORATORY, len(groups))} premiers groupes, classés sur la borne basse "
        "du net moyen)",
        "",
        f"Règles : net positif sur au moins {L1_TRADES} trades et {L1_SESSIONS} séances, un des deux "
        "placebos "
        "à p <= 5 % AVANT correction, et (conjonction) mieux que sa meilleure partie. Ce sont des pistes à "
        "suivre, pas des stratégies : la colonne « ce qui manque » dit ce qui les sépare du niveau 2.",
        "",
        chance_note(result),
        "",
    ]
    lines += [
        "Groupe (variantes) : les pistes qui prennent exactement les mêmes trades (même sens, même horizon, "
        "mêmes barres) forment un groupe ; seule la première est listée, le nombre de variantes suit. Sans "
        "sa "
        "meilleure séance : net par trade une fois la séance la plus favorable retirée. Autres jours, même "
        "heure : net par trade du même sens et du même horizon sur les AUTRES séances, à "
        f"{result.interaction_settings.same_hour_window // 60} minutes près de l'heure de chaque trade ; "
        "l'écart est ce que la piste ajoute à l'heure seule. Chaque condition "
        "retirée : le plus faible apport de la conjonction sur ce qui reste quand on retire une de ses "
        "conditions (le test du protocole gelé).",
        "",
    ]
    if exploratory:
        lines += [LEAD_HEADER[:-1] + " Ce qui manque |", "|---" * (LEAD_COLUMNS + 1) + "|"]
        lines += [_lead_row(result, x, missing=True) for x in groups[:TOP_EXPLORATORY]]
    else:
        lines.append("Aucune.")
    lines += ["", "## 6. Par séance et par période (les 10 premiers groupes)", ""]
    for x in distinct(promising + exploratory)[:10]:
        t = x.trades
        sessions = " ; ".join(f"{d.isoformat()} {n} trade(s) {_usd(v)}" for d, n, v in t.by_session)
        periods = " ; ".join(f"{p} {n} trade(s) {_usd(v)}/trade" for p, n, v in t.by_period)
        lines.append(
            f"* {name(result, x.hypothesis)} {side_text(x.hypothesis.side)} "
            f"{obs.horizons[x.hypothesis.horizon]} : {sessions}" + (f" | {periods}" if periods else "")
        )
    negative = sum(1 for h in tested if h.net_mean < 0 and h.p_value <= LEVEL)
    lines += ["", "## 7. Candidates au gel (a_geler.yaml)", "", *freeze_text]
    lines += [
        "",
        "## 8. Le reste",
        "",
        f"* {len(tested) - len(result.leads)} hypothèses testées sans être une piste (hasard, perte après "
        "coûts, "
        f"trop peu de trades) ; dont {negative} perdent après coûts avec p <= 5 % au décalage : résultats "
        "négatifs, gardés dans `5_hypotheses.csv`.",
        f"* {sum(1 for h in result.hypotheses if not h.tested)} inévaluables (motif dans la colonne raison).",
        "",
        "## 9. Limites",
        "",
        f"* {len(obs.days)} séances : le placebo de la même heure ne descend pas sous 1/{len(obs.days)}! ; "
        "une "
        "piste de niveau 1 ou 2 reste un résultat d'exploration, souvent gonflé (malédiction du gagnant).",
        "* Trades sans chevauchement : un signal pendant un trade ouvert est ignoré (une position à la "
        "fois). "
        "Total ES : mêmes ticks avec les coûts ES, pour illustration ; au stop de risque MES, un ES risque "
        "dix "
        "fois les 250 $ de la politique.",
        _resolution_note(result),
        "* Les conditions options viennent du canal de contexte des moteurs options (SPX par défaut).",
        "* Les mesures order flow (HAUT, BAS) sont placées dans les tiers de TOUTES les barres antérieures, "
        "jamais futures ; une barre sans mesure ou sans assez d'historique reste inconnue.",
        "",
        "## 10. Reproduire",
        "",
        f"`{command}` (mêmes tables, même graine : mêmes nombres).",
        "",
    ]
    return lines


def sources_report(result: InteractionResult, header: Sequence[str]) -> list[str]:
    """Report 6."""
    obs = result.obs
    lines = [
        "# Rapport 6 : ES seul face aux combinaisons de sources (phase 4)",
        "",
        f"{STAMP} Une famille de sources n'apporte quelque chose que si elle fait mieux que ES seul (A), "
        "au-delà "
        "du hasard ; un net historique positif ne suffit pas.",
        "",
        *header,
        "",
        "## 1. Par famille de sources",
        "",
        "Une hypothèse compte dans la plus petite famille qui contient toutes ses sources. Le hasard seul "
        "met "
        "environ 5 % des hypothèses à p <= 5 % (moins quand les tirages sont à égalité).",
        "",
        "| Famille | Conditions | Hypothèses testées | p <= 5 % au décalage | p <= 5 % à la même heure | "
        "Niveau 2 "
        "| Niveau 1 |",
        "|---|---|---|---|---|---|---|",
    ]
    for f in result.families:
        rate = f.shift_low / f.tested if f.tested else math.nan
        hour = f.hour_low / f.tested if f.tested else math.nan
        lines.append(
            f"| {f.family} ({FAMILY_TEXT[f.family]}) | {f.literals} | {f.tested} | {f.shift_low} "
            f"({_pct(rate)}) | "
            f"{f.hour_low} ({_pct(hour)}) | {f.promising} | {f.exploratory} |"
        )
    lines += [
        "",
        "## 2. Valeur ajoutée hors séance : ridge, chaque séance exclue à son tour",
        "",
        "Modèle linéaire régularisé (pénalité fixée d'avance, rien d'ajusté) sur les conditions SEULES de la "
        "famille ; il prend le côté qu'il attend positif, sur la séance qu'il n'a jamais vue. Références : "
        "toujours acheter, toujours vendre, mêmes barres. Ce n'est pas un modèle à déployer : il mesure "
        "seulement si une famille apporte de l'information hors échantillon.",
        "",
        "| Horizon | Famille | Conditions | Barres prises | Net hors séance MES | Apport sur A | Corrélation "
        "prévision / réalisé | Toujours acheter | Toujours vendre |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    base = {m.horizon: m.net for m in result.models if m.family == "A"}
    for m in result.models:
        h = obs.horizons.index(m.horizon)
        eligible = obs.eligible[:, h]
        buy = float(obs.net[eligible, h, 0].sum())
        sell = float(obs.net[eligible, h, 1].sum())
        lines.append(
            f"| {m.horizon} | {m.family} | {m.features} | {m.trades} | {_usd(m.net)} | "
            f"{_usd(m.net - base.get(m.horizon, math.nan))} | {_fr(m.correlation)} | {_usd(buy)} | "
            f"{_usd(sell)} |"
        )
    lines += [
        "",
        "## 3. Limites",
        "",
        f"* {len(obs.days)} plis seulement (une séance chacun) : un apport positif sur six séances reste "
        "fragile ; "
        "les barres qui se chevauchent comptent chacune (totaux gonflés, comparables entre familles).",
        "* Le modèle est linéaire, sur les conditions seules ; les interactions sont mesurées au rapport 5.",
        "",
    ]
    return lines


def hypotheses_csv(result: InteractionResult) -> str:
    header = [
        "numero",
        "configuration",
        "famille",
        "taille",
        "sens",
        "horizon",
        "barres",
        "independantes",
        "seances",
        "net_moyen",
        "ecart",
        "p_decalage",
        "q_decalage",
        "p_ensemble",
        "p_meme_heure",
        "q_meme_heure",
        "verdict",
        "raison",
    ]
    rows = [
        [
            h.number,
            name(result, h),
            _family(result, h),
            _size(result, h),
            side_text(h.side),
            result.obs.horizons[h.horizon],
            h.bars,
            h.independent,
            h.sessions,
            h.net_mean,
            h.difference,
            h.p_value,
            h.q_value,
            h.family_p,
            h.hour_p,
            h.hour_q,
            h.verdict,
            h.reason,
        ]
        for h in result.hypotheses
    ]
    return _csv(header, rows)


def leads_csv(result: InteractionResult) -> str:
    header = [
        "niveau",
        "groupe",
        "variantes",
        "configuration",
        "famille",
        "taille",
        "sens",
        "horizon",
        "trades",
        "seances",
        "net_moyen_mes",
        "sans_meilleure_seance",
        "autres_jours_meme_heure",
        "ecart_meme_heure",
        "total_mes",
        "total_es_equivalent",
        "gagnants",
        "facteur_profit",
        "pire_creux",
        "mfe_ticks",
        "mae_ticks",
        "q25",
        "mediane",
        "q75",
        "p_decalage",
        "q_decalage",
        "p_ensemble",
        "p_meme_heure",
        "meilleure_partie",
        "apport",
        "apport_z",
        "horizon_voisin",
        "retrait_le_plus_faible",
        "retrait_z",
        "par_seance",
        "par_periode",
        "manque",
    ]
    rows = []
    for x in result.leads:
        h, t = x.hypothesis, x.trades
        rows.append(
            [
                x.level,
                x.group,
                x.variants,
                name(result, h),
                _family(result, h),
                _size(result, h),
                side_text(h.side),
                result.obs.horizons[h.horizon],
                t.count,
                t.sessions,
                t.mean,
                t.without_best,
                x.same_hour,
                x.excess,
                t.total,
                t.total_es,
                t.win_rate,
                t.profit_factor,
                t.max_drawdown,
                t.mfe,
                t.mae,
                *t.quartiles,
                h.p_value,
                h.q_value,
                h.family_p,
                h.hour_p,
                x.best_part,
                x.increment,
                x.increment_z,
                x.neighbour,
                x.ablation,
                x.ablation_z,
                " ; ".join(f"{d.isoformat()}:{n}:{v:.2f}" for d, n, v in t.by_session),
                " ; ".join(f"{p}:{n}:{v:.2f}" for p, n, v in t.by_period),
                " ; ".join(x.missing),
            ]
        )
    return _csv(header, rows)


def sources_csv(result: InteractionResult) -> str:
    rows: list[list[object]] = [
        [
            "famille",
            f.family,
            "",
            f.literals,
            f.tested,
            f.shift_low,
            f.hour_low,
            f.promising,
            f.exploratory,
            "",
            "",
        ]
        for f in result.families
    ]
    rows += [
        ["modele", m.family, m.horizon, m.features, m.trades, "", "", "", "", m.net, m.correlation]
        for m in result.models
    ]
    header = [
        "ligne",
        "famille",
        "horizon",
        "conditions",
        "testees_ou_barres_prises",
        "p_decalage_inf_5pct",
        "p_meme_heure_inf_5pct",
        "niveau_2",
        "niveau_1",
        "net_hors_seance",
        "correlation",
    ]
    return _csv(header, rows)


def console_lines(result: InteractionResult) -> list[str]:
    out = []
    for f in (result.shift, result.swap):
        if f is None:
            continue
        median = float(np.median(f.hits)) if f.hits.size else math.nan
        out.append(
            f"  {f.name} : {f.tested} hypothèses, dépassements {f.observed_hits} contre {_fr(median, 0)} au "
            f"hasard, p global {_p(f.global_p)}, FDR {f.fdr_retained}, ensemble {f.family_retained}"
        )
    for fam in result.families:
        if fam.tested:
            out.append(
                f"  {fam.family} ({FAMILY_TEXT[fam.family]}) : {fam.tested} testées, niveau 2 : "
                f"{fam.promising}, "
                f"niveau 1 : {fam.exploratory}"
            )
    promising = sum(1 for x in result.leads if x.level == PROMISING)
    groups = distinct(result.leads)
    out.append(
        f"  Niveau 3 (validées) : 0 ; niveau 2 : {promising} ; niveau 1 : {len(result.leads) - promising} ; "
        f"{len(groups)} groupes de trades distincts"
    )
    out.append(f"  {chance_note(result)}")
    for x in groups[:10]:
        h, t = x.hypothesis, x.trades
        out.append(
            f"  {x.level.split(' - ')[0]} | groupe {x.group} ({x.variants} variante(s)) | {name(result, h)} "
            f"{side_text(h.side)} {result.obs.horizons[h.horizon]} : "
            f"{t.count} trades ({t.sessions} séances), net {_usd(t.mean)}/trade, sans sa meilleure séance "
            f"{_usd(t.without_best)}, autres jours même heure {_usd(x.same_hour)} (écart {_usd(x.excess)}), "
            f"facteur de profit {_pf(t.profit_factor)}, p {_p(h.p_value)}, ensemble {_p(h.family_p)}, même "
            f"heure {_p(h.hour_p)}" + (f" ; manque : {', '.join(x.missing)}" if x.missing else "")
        )
    return out


# ------------------------------------------------------------------------------------------- freeze file
FREEZE_FILE: Final = "a_geler.yaml"


def freeze_conditions(result: InteractionResult, lead: Lead) -> list[StateCondition | EventCondition]:
    """The conditions of a lead, as a confluence names them (the caller kept only nameable leads)."""
    out: list[StateCondition | EventCondition] = []
    for p in result.parts[lead.hypothesis.literal]:
        condition = result.obs.literals[p].condition
        if isinstance(condition, StateCondition | EventCondition):
            out.append(condition)
    return out


def freeze_id(conditions: Sequence[StateCondition | EventCondition], side: str, horizon: str) -> str:
    """A condition alone: the identifier of the laboratory (the same hypothesis keeps one name). Two or
    three: P4-, their words, the side, the horizon and six characters of the digest of all of them."""
    if len(conditions) == 1:
        return _candidate_id(conditions[0], side, horizon)

    def ascii_upper(text: str) -> str:
        return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii").upper()

    content = sorted(json.dumps(c.to_dict(), sort_keys=True, ensure_ascii=False) for c in conditions)
    digest = canonical_hash({"conditions": content, "sens": side, "horizon": horizon})[:6]
    tail = f"-{side}-{re.sub(r'[^A-Z0-9]', '', ascii_upper(horizon))}-{digest}"
    words = " ".join(
        f"{c.source.partition(' ')[2]} {c.kind}" if isinstance(c, EventCondition) else c.value
        for c in conditions
    )
    head = re.sub(r"[^A-Z0-9]+", "-", ascii_upper("P4 " + words)).strip("-")[: 40 - len(tail)].rstrip("-")
    return head + tail


def freeze_item(
    result: InteractionResult, lead: Lead, instrument: str, position: str, days: int
) -> dict[str, Any]:
    """One confluence in the format of ``fluxes confluences geler --fichier`` (protocol confluences_v2)."""
    h = lead.hypothesis
    conditions = freeze_conditions(result, lead)
    side, horizon = side_text(h.side), result.obs.horizons[h.horizon]
    label = " ET ".join(c.label for c in conditions)
    return {
        "id": freeze_id(conditions, side, horizon),
        "hypothese": (
            f"Exploratoire, issue de la phase 4 (séances déjà vues, jamais validée) : {label} serait suivi, "
            f"à {horizon}, d'un résultat net de {side} (1 {position}, coûts compris) meilleur qu'aux barres "
            "sans lui, chacune de ses conditions apportant quelque chose."
        ),
        "instrument": instrument,
        "position": position,
        "sens": side,
        "horizon": horizon,
        "jours_evaluation": days,
        "conditions": [c.to_dict() for c in conditions],
    }


def freeze_file(
    result: InteractionResult, chosen: Sequence[tuple[Lead, Mapping[str, Any]]], origin: str
) -> str:
    """The YAML of the candidates, each with what was observed, for ``fluxes confluences geler``."""
    items = []
    for lead, block in chosen:
        t, h = lead.trades, lead.hypothesis
        observed = (
            f"{t.count} trades sur {t.sessions} séances, net {_usd(t.mean)}/trade, sans sa meilleure séance "
            f"{_usd(t.without_best)}, autres jours à la même heure {_usd(lead.same_hour)}, p décalage "
            f"{_p(h.p_value)}, p même heure {_p(h.hour_p)}, p ensemble {_p(h.family_p)}"
        )
        items.append(
            f"  # Observé (EXPLORATOIRE, {lead.level}) : {observed}\n"
            + "\n".join(
                ("  - " if i == 0 else "    ") + line
                for i, line in enumerate(
                    yaml.safe_dump(dict(block), allow_unicode=True, sort_keys=False, width=100).splitlines()
                )
            )
        )
    header = (
        "# Candidates au gel de la phase 4 (EXPLORATOIRES), au format du gel (protocole confluences_v2).\n"
        f"# Choisies par la règle fixée d'avance (docs/formulas/interactions_v1.md, section 12), au plus "
        f"{FREEZE_MAX}, parmi des milliers d'hypothèses décrites sur les mêmes séances : ce sont des\n"
        "# hypothèses à juger, jamais des signaux.\n"
        f"# {origin}\n"
        "# Chaque confluence gelée compte dans la correction de Holm de TOUTES les confluences gelées :\n"
        "# retirez avant le gel celles que vous ne voulez pas juger. Une confluence gelée ne se modifie "
        "plus.\n"
        "# Pour les juger sur les séances APRÈS le jour du gel (date de New York) :\n"
        "#   uv run fluxes confluences geler --fichier <ce fichier>\n"
    )
    return header + "confluences:\n" + "\n".join(items) + "\n"
