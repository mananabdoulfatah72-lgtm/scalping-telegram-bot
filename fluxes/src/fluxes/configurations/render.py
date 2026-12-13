"""French report of the configurations v1 (docs/formulas/configurations_v1.md): what each spec states, its
occurrences by stage, its positions per horizon on the development sample and out of sample, its verdicts;
two spreadsheets: the positions per spec, sample and horizon, and the journal of the occurrences. Pure."""

from __future__ import annotations

import csv
import io
from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Final

from fluxes.config.models import ConfigurationSettings
from fluxes.configurations.engine import STAGE_FR, Occurrence, Stage
from fluxes.configurations.evaluation import (
    AFTER,
    DEVELOPMENT,
    JUDGED,
    Description,
    Judgement,
    Market,
    SpecResult,
)
from fluxes.configurations.spec import FORMULA_ID, Block, Spec
from fluxes.multi_horizon.position import outcome
from fluxes.validation.confluences import Verdict
from fluxes.validation.confluences_render import PRIVATE, VERDICT_FR, fr, p_text, usd

_VERDICT_TEXT: Final = {
    Verdict.EN_ATTENTE: "pas encore assez de séances après l'écriture de la fiche ; rien n'est jugé avant",
    Verdict.ECHANTILLON_INSUFFISANT: (
        "ses séances fixées sont passées, mais trop peu de positions, ou un groupe de comparaison trop "
        "rare : rien n'est conclu (une nouvelle version repart sur les séances suivantes)"
    ),
    Verdict.NON_SUPERIEURE: (
        "pas meilleure, hors échantillon, que la référence, que son contexte retiré ou que son contrôle, "
        "après correction des tests multiples"
    ),
    Verdict.SUPERIEURE_HORS_ECHANTILLON: (
        "meilleure, hors échantillon, que la référence, que son contexte retiré et que son contrôle, "
        "après correction des tests multiples : ce n'est pas une rentabilité ; étape suivante, le mode "
        "shadow"
    ),
}
WARNING: Final = (
    "NON VALIDÉ STATISTIQUEMENT. Les séances jusqu'au jour d'écriture d'une fiche sont un échantillon de "
    "développement : décrites, jamais jugées. Aucun verdict ne dit « rentable » : une configuration "
    "SUPÉRIEURE HORS ÉCHANTILLON passe ensuite en mode shadow, puis 1 MES avec un risque d'au plus 250 $. "
    "Une fiche publiée ne se modifie jamais : une nouvelle version est un nouveau fichier, jugé sur les "
    "séances qui suivent son écriture. FLUXES ne passe, ne modifie ni n'annule aucun ordre."
)
LIMITS: Final = (
    "Limites v1 : sortie au temps à chaque horizon ; stop de risque estimé par l'excursion défavorable "
    "maximale de la fenêtre (l'ordre des plus hauts et des plus bas n'est pas connu : le stop est supposé "
    "touché en premier) ; stop structurel et objectif non simulés (pas de chemin de prix dans la table de "
    "fusion : le mode shadow les mesurera) ; résultat MES calculé sur le mouvement ES en ticks (même indice, "
    "même pas de cotation), avec les coûts MES."
)


def _num(value: float | Decimal | None, digits: int = 2) -> str:
    return "" if value is None else fr(float(value), digits)


def _block_lines(block: Block) -> list[str]:
    parts = [f"    {block.side.upper()} : déclencheur(s) {' ou '.join(t.pattern for t in block.triggers)}"]
    if block.context:
        parts.append(f"      contexte à la barre : {' et '.join(c.label for c in block.context)}")
    if block.recent:
        parts.append(
            f"      contexte récent (une des {block.window} dernières barres) : "
            + " ou ".join(c.label for c in block.recent)
        )
    if block.confirmations:
        parts.append(
            f"      confirmations ({block.required} requise(s) sur les {block.window} dernières barres) : "
            + ", ".join(c.pattern for c in block.confirmations)
        )
    if block.invalidations:
        parts.append("      invalidations à la barre : " + ", ".join(i.label for i in block.invalidations))
    return parts


def spec_lines(spec: Spec) -> list[str]:
    """What a spec states, as written (``fluxes configurations lister`` and the head of each section)."""
    lines = [
        f"{spec.name} — {spec.title} (famille {spec.family}) — écrite le {spec.written.isoformat()} — sceau "
        f"{spec.seal[:16]}",
        f"    Hypothèse : {spec.hypothesis}",
        f"    Signal {spec.signal}, position {spec.instrument} ; barres de {spec.bar_seconds} s ; "
        f"empreinte des moteurs {spec.fingerprint} ; horizons jugés : {', '.join(spec.horizons)}"
        + (f" ; contrôle : {spec.control}" if spec.control else "")
        + f" ; {spec.evaluation_days} séances jugées après l'écriture",
    ]
    for block in spec.blocks:
        lines += _block_lines(block)
    lines += [
        f"    Entrée : {spec.exit.entry}",
        f"    Stop : {spec.exit.stop}",
        f"    Objectif : {spec.exit.target}",
    ]
    return lines


def _bars_line(result: SpecResult) -> str:
    spec = result.spec
    if not result.bars:
        return (
            f"    Barres lues : aucune barre {spec.signal} des tables n'a l'empreinte des moteurs de la "
            f"fiche ({spec.fingerprint}) : rejouez avec ses paramètres (barres de {spec.bar_seconds} s), "
            "ou écrivez une nouvelle version pour vos paramètres actuels (jugée sur les séances qui "
            "suivent son écriture)"
        )
    return (
        f"    Barres lues : {result.bars} barre(s) {spec.signal} de la séance régulière sur "
        f"{result.sessions} séance(s), à l'empreinte de la fiche, un contrat par séance"
    )


def _stages(result: SpecResult) -> list[str]:
    lines: list[str] = []
    for sample in (DEVELOPMENT, AFTER):
        counts = result.stages.get(sample)
        if not counts:
            lines.append(f"    Occurrences ({sample}) : aucune")
            continue
        detail = ", ".join(f"{STAGE_FR[stage]} {counts[stage]}" for stage in Stage if counts[stage])
        lines.append(f"    Occurrences ({sample}) : {sum(counts.values())} — {detail}")
    return lines


_HEAD: Final = (
    "      horizon        | séances | positions | net moyen   | gagnantes | PF    | DD max     | série "
    "| stops | MFE / MAE (ticks) | écart réf.  | non bloquées / bloquées"
)


def _description_line(d: Description) -> str:
    s = d.stats
    win = "-" if s.win_rate is None else f"{s.win_rate * 100:.0f} %"
    pf = "-" if s.profit_factor is None else fr(float(s.profit_factor))
    excursions = "-"
    if d.favourable is not None and d.adverse is not None:
        excursions = f"{fr(d.favourable, 1)} / {fr(d.adverse, 1)}"
    nb, b = d.not_blocked, d.blocked
    split = f"{nb.n} ({usd(None if nb.expectancy is None else float(nb.expectancy))}) / {b.n}"
    mean = usd(None if s.expectancy is None else float(s.expectancy))
    drawdown = usd(float(-d.drawdown)) if s.n else "-"
    return (
        f"      {d.horizon:<14} | {d.days:>7} | {s.n:>9} | {mean:>11} | {win:>9} | {pf:>5} | "
        f"{drawdown:>10} | {d.losing_streak:>5} | {d.stopped:>5} | {excursions:>17} | {usd(d.excess):>11} | "
        f"{split}"
    )


def _comparison_line(
    name: str, n: int, days: int, mean: float | None, diff: float | None, p: float | None
) -> str:
    text = f"        comparée à « {name} » : {n} position(s) sur {days} séance(s)"
    if mean is None:
        return text + " ; aucune"
    text += f", moyenne {usd(mean)} ; écart {usd(diff)}"
    return text + (f" ; p = {p_text(p)}" if p is not None else "")


def _judgement_lines(j: Judgement) -> list[str]:
    lines = [f"    Horizon jugé {j.horizon} : {VERDICT_FR[j.verdict]} ({_VERDICT_TEXT[j.verdict]})"]
    if j.days:
        lines.append(
            f"        séances jugées : {len(j.days)} sur {j.spec.evaluation_days} "
            f"(du {j.days[0].isoformat()} au {j.days[-1].isoformat()})"
            + (
                f" ; {j.later_days} plus récente(s) jamais utilisée(s) pour ce verdict"
                if j.later_days
                else ""
            )
        )
    else:
        lines.append(f"        séances jugées : aucune encore sur les {j.spec.evaluation_days} fixées")
    p = j.positions
    text = f"        positions : {p.n} sur {p.days} séance(s)"
    if p.mean is not None:
        text += f", résultat net moyen {usd(p.mean)} par position"
        if j.interval is not None:
            text += f" (intervalle par journées : {usd(j.interval[0])} à {usd(j.interval[1])})"
    lines.append(text)
    for c in j.comparisons:
        lines.append(_comparison_line(c.name, c.group.n, c.group.days, c.group.mean, c.difference, c.p_value))
    if j.p_value is not None:
        lines.append(
            f"        p de l'ensemble {p_text(j.p_value)} ; corrigée (Holm, {j.family} test(s)) "
            f"{p_text(j.adjusted_p)}"
        )
    lines.extend(f"        raison : {reason}" for reason in j.reasons)
    return lines


def _costs_line(root: str, market: Market) -> str:
    costs, stop_ticks = market.costs, market.stop_ticks
    stop = (
        "aucun stop de risque (politique sans risque maximal par position)"
        if stop_ticks is None
        else f"stop de risque à {stop_ticks} ticks de l'entrée, soit "
        f"{usd(float(costs.net_usd(-stop_ticks)))} coûts compris (politique de risque)"
    )
    return (
        f"Positions {root} : 1 contrat, {costs.model_id}, commission {costs.commission_usd} $ aller-retour, "
        f"glissement {costs.slippage_ticks} tick(s) par côté, ordre {costs.order_type} ; {stop} ; une "
        "position à la fois par fiche."
    )


def report_lines(
    results: Sequence[SpecResult],
    settings: ConfigurationSettings,
    tables: str,
    markets: Mapping[str, Market],
    refused: Sequence[str],
) -> list[str]:
    lines = [
        f"Configurations v1 ({FORMULA_ID}, docs/formulas/configurations_v1.md) : {len(results)} fiche(s) "
        "évaluée(s).",
        f"Tables de fusion lues : {tables}",
        *(_costs_line(root, market) for root, market in sorted(markets.items())),
        "Règles : jugée seulement sur les séances après le jour de son écriture, au nombre fixé dans la "
        "fiche ; "
        "comparée à la référence du même jour et du même sens, à son contexte retiré et à son contrôle ; "
        f"bootstrap par journées ({settings.replicates} tirages, graine {settings.seed}) ; test unilatéral, "
        "toutes les comparaisons doivent conclure ; Holm sur tous les horizons jugés ; "
        f"α = {fr(settings.alpha)}.",
        LIMITS,
    ]
    if refused:
        lines += ["", "Fiches refusées (non évaluées) :", *(f"  - {why}" for why in refused)]
    for result in results:
        lines += ["", *spec_lines(result.spec), _bars_line(result), *_stages(result)]
        for sample in (DEVELOPMENT, JUDGED):
            rows = [d for d in result.descriptions if d.sample == sample]
            if not any(d.stats.n for d in rows):
                lines.append(f"    Positions ({sample}) : aucune")
                continue
            lines += [f"    Positions ({sample}), résultat net par position après coûts :", _HEAD]
            lines += [_description_line(d) for d in rows]
        for judgement in result.judgements:
            lines += _judgement_lines(judgement)
    lines += ["", WARNING, PRIVATE]
    return lines


POSITIONS_COLUMNS: Final = (
    "fiche",
    "echantillon",
    "horizon",
    "seances",
    "positions",
    "resultats_incomplets",
    "occurrences_position_ouverte",
    "occurrences_apres_cloture",
    "achats",
    "ventes",
    "net_moyen_usd",
    "total_usd",
    "part_gagnante",
    "gain_moyen_usd",
    "perte_moyenne_usd",
    "profit_factor",
    "drawdown_max_usd",
    "pire_serie_perdante",
    "stops",
    "mfe_moyen_ticks",
    "mae_moyen_ticks",
    "ecart_reference_usd",
    "non_bloquees",
    "non_bloquees_net_moyen_usd",
    "bloquees",
    "bloquees_net_moyen_usd",
)


def positions_csv(results: Sequence[SpecResult]) -> str:
    """One row per spec, sample and horizon (« ; », decimal comma)."""
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\n")
    writer.writerow(POSITIONS_COLUMNS)
    for result in results:
        for d in result.descriptions:
            s = d.stats
            writer.writerow(
                [
                    result.spec.name,
                    d.sample,
                    d.horizon,
                    d.days,
                    s.n,
                    d.incomplete,
                    d.taken.busy,
                    d.taken.after_close,
                    d.long_n,
                    d.short_n,
                    _num(s.expectancy),
                    _num(s.total),
                    _num(s.win_rate, 3),
                    _num(s.avg_win),
                    _num(s.avg_loss),
                    _num(s.profit_factor),
                    _num(d.drawdown),
                    d.losing_streak,
                    d.stopped,
                    _num(d.favourable, 1),
                    _num(d.adverse, 1),
                    _num(d.excess),
                    d.not_blocked.n,
                    _num(d.not_blocked.expectancy),
                    d.blocked.n,
                    _num(d.blocked.expectancy),
                ]
            )
    return out.getvalue()


def occurrences_csv(
    occurrences: Sequence[Occurrence],
    horizons: Sequence[str],
    markets: Mapping[str, Market],
    dimensions: Sequence[str],
) -> str:
    """The journal of the occurrences: one row per triggered bar and direction, with what was read, the
    stage, the output of chapter 7, the value of every dimension of the fusion table at the bar (options
    Greeks included: described, never a condition of v1) and, per horizon, the result of one position taken
    there alone (the evaluation takes one at a time: this column describes the occurrence)."""
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\n")
    writer.writerow(
        [
            "fiche",
            "sens",
            "jour",
            "connue",
            "symbole",
            "qualite_barre",
            "stade",
            "statut",
            "bloquee_par_les_contradictions",
            "declencheurs",
            "contexte",
            "confirmations",
            "invalidations",
            "raisons",
            *dimensions,
            *(f"net_seule_{h}" for h in horizons),
        ]
    )
    for occ in occurrences:
        market = markets[occ.spec.instrument]
        conditions = dict(occ.facts.conditions)
        cells = []
        for horizon in horizons:
            cell = occ.row.futures.get(horizon)
            result = None if cell is None else outcome(cell, occ.direction, market.costs, market.stop_ticks)
            cells.append("" if result is None else _num(result.net))
        writer.writerow(
            [
                occ.spec.name,
                occ.block.side,
                occ.facts.day.isoformat(),
                occ.facts.known_label,
                occ.facts.symbol,
                occ.facts.bar_quality,
                occ.stage.value,
                occ.scenario.status.value,
                "OUI" if occ.blocked else "NON",
                " ".join(occ.triggers),
                occ.context.text,
                occ.confirmations.text,
                occ.invalidations.text,
                " | ".join(occ.assessment.reasons),
                *(conditions.get(name, "") for name in dimensions),
                *cells,
            ]
        )
    return out.getvalue()
