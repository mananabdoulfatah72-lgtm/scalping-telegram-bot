"""Reports 5 (interactions, levels) and 6 (ES alone against the combinations of sources) of phase 4, their
tables and the console lines (docs/formulas/interactions_v1.md)."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence
from typing import Final

import numpy as np

from fluxes.discovery.event_render import side_text
from fluxes.discovery.event_stats import IMPOSSIBLE, LEVEL, Hypothesis, NullFamily
from fluxes.discovery.flow_render import _csv, _fr, _p, _pct
from fluxes.discovery.interactions import (
    CONF,
    EXPLORATORY,
    FAMILY_SETS,
    FAMILY_TEXT,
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

STAMP: Final = "**EXPLORATOIRE - NON VALIDÉ.**"
TOP_EXPLORATORY: Final = 40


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
    cells = [
        name(result, h),
        _family(result, h),
        side_text(h.side),
        result.obs.horizons[h.horizon],
        f"{t.count} ({t.sessions})",
        _usd(t.mean),
        _usd(t.total),
        _usd(t.total_es),
        _pct(t.win_rate),
        _pf(t.profit_factor),
        _usd(-t.max_drawdown),
        f"{_fr(t.mfe, 1)} / {_fr(t.mae, 1)}",
        f"{_p(h.p_value)} / {_p(h.q_value)} / {_p(h.family_p)}",
        _p(h.hour_p),
        increment,
    ]
    if missing:
        cells.append(" ; ".join(lead.missing))
    return "| " + " | ".join(cells) + " |"


LEAD_HEADER: Final = (
    "| Configuration | Famille | Sens | Horizon | Trades (séances) | Net moyen MES | Total MES | Total ES "
    "(équiv.) "
    "| Gagnants | Facteur de profit | Pire creux | MFE / MAE (ticks) | p décalage / q / ensemble | p même "
    "heure "
    "| Apport sur sa meilleure partie |"
)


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


def interactions_report(result: InteractionResult, header: Sequence[str], command: str) -> list[str]:
    """Report 5."""
    obs = result.obs
    sources = Counter(source(obs.literals[j]) for j in range(result.base_literals))
    promising = [x for x in result.leads if x.level == PROMISING]
    exploratory = [x for x in result.leads if x.level == EXPLORATORY]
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
    lines += [LEAD_HEADER, "|---" * 15 + "|"] if promising else ["Aucune.", ""]
    lines += [_lead_row(result, x, missing=False) for x in promising]
    lines += [
        "",
        f"## 5. Niveau 1 - pistes exploratoires ({len(exploratory)} ; les "
        f"{min(TOP_EXPLORATORY, len(exploratory))} "
        "premières, classées sur la borne basse du net moyen)",
        "",
        f"Règles : net positif sur au moins {L1_TRADES} trades et {L1_SESSIONS} séances, un des deux "
        "placebos "
        "à p <= 5 % AVANT correction, et (conjonction) mieux que sa meilleure partie. Ce sont des pistes à "
        "suivre, pas des stratégies : la colonne « ce qui manque » dit ce qui les sépare du niveau 2.",
        "",
        chance_note(result),
        "",
    ]
    if exploratory:
        lines += [LEAD_HEADER[:-1] + " Ce qui manque |", "|---" * 16 + "|"]
        lines += [_lead_row(result, x, missing=True) for x in exploratory[:TOP_EXPLORATORY]]
    else:
        lines.append("Aucune.")
    lines += ["", "## 6. Par séance et par période (les 10 premières pistes)", ""]
    for x in (promising + exploratory)[:10]:
        t = x.trades
        sessions = " ; ".join(f"{d.isoformat()} {n} trade(s) {_usd(v)}" for d, n, v in t.by_session)
        periods = " ; ".join(f"{p} {n} trade(s) {_usd(v)}/trade" for p, n, v in t.by_period)
        lines.append(
            f"* {name(result, x.hypothesis)} {side_text(x.hypothesis.side)} "
            f"{obs.horizons[x.hypothesis.horizon]} : {sessions}" + (f" | {periods}" if periods else "")
        )
    negative = sum(1 for h in tested if h.net_mean < 0 and h.p_value <= LEVEL)
    lines += [
        "",
        "## 7. Le reste",
        "",
        f"* {len(tested) - len(result.leads)} hypothèses testées sans être une piste (hasard, perte après "
        "coûts, "
        f"trop peu de trades) ; dont {negative} perdent après coûts avec p <= 5 % au décalage : résultats "
        "négatifs, gardés dans `5_hypotheses.csv`.",
        f"* {sum(1 for h in result.hypotheses if not h.tested)} inévaluables (motif dans la colonne raison).",
        "",
        "## 8. Limites",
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
        "## 9. Reproduire",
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
        "configuration",
        "famille",
        "taille",
        "sens",
        "horizon",
        "trades",
        "seances",
        "net_moyen_mes",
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
                name(result, h),
                _family(result, h),
                _size(result, h),
                side_text(h.side),
                result.obs.horizons[h.horizon],
                t.count,
                t.sessions,
                t.mean,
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
    out.append(
        f"  Niveau 3 (validées) : 0 ; niveau 2 : {promising} ; niveau 1 : {len(result.leads) - promising}"
    )
    out.append(f"  {chance_note(result)}")
    for x in result.leads[:10]:
        h, t = x.hypothesis, x.trades
        out.append(
            f"  {x.level.split(' - ')[0]} | {name(result, h)} {side_text(h.side)} "
            f"{result.obs.horizons[h.horizon]} : "
            f"{t.count} trades ({t.sessions} séances), net {_usd(t.mean)}/trade, facteur de profit "
            f"{_pf(t.profit_factor)}, p {_p(h.p_value)}, ensemble {_p(h.family_p)}, même heure {_p(h.hour_p)}"
            + (f" ; manque : {', '.join(x.missing)}" if x.missing else "")
        )
    return out
