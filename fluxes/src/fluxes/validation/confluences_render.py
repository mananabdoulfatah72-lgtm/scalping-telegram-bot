"""French report of the comparison of the frozen confluences (docs/formulas/confluences_v1.md and
confluences_v2.md): lines for the console and the report file, one spreadsheet row per confluence and
comparison. Pure."""

from __future__ import annotations

import csv
import io
from collections.abc import Sequence
from typing import Final

from fluxes.config.models import ConfluenceSettings
from fluxes.validation.confluences import FORMULA_V1, FORMULA_V2, Comparison, Evaluation, Frozen, Verdict

VERDICT_FR: Final = {
    Verdict.EN_ATTENTE: "EN ATTENTE",
    Verdict.ECHANTILLON_INSUFFISANT: "ÉCHANTILLON INSUFFISANT",
    Verdict.NON_SUPERIEURE: "NON SUPÉRIEURE",
    Verdict.SUPERIEURE_HORS_ECHANTILLON: "SUPÉRIEURE HORS ÉCHANTILLON",
}
_VERDICT_TEXT: Final = {
    Verdict.EN_ATTENTE: "pas encore assez de séances après le gel ; rien n'est jugé avant",
    Verdict.ECHANTILLON_INSUFFISANT: (
        "ses séances fixées sont passées, mais elle ou un groupe de comparaison y est trop rare : rien n'est "
        "conclu (une nouvelle version, gelée, repart sur les séances suivantes)"
    ),
    Verdict.NON_SUPERIEURE: (
        "pas meilleure, hors échantillon, que son absence et que chacune de ses conditions retirée, après "
        "correction des tests multiples"
    ),
    Verdict.SUPERIEURE_HORS_ECHANTILLON: (
        "meilleure, hors échantillon, que son absence et que chacune de ses conditions retirée, après "
        "correction des tests multiples : ce n'est pas une rentabilité ; étape suivante, le mode shadow"
    ),
}
WARNING: Final = (
    "Aucun verdict ne dit « rentable ». Une confluence SUPÉRIEURE HORS ÉCHANTILLON passe ensuite en mode "
    "shadow, puis 1 MES avec un risque d'au plus 250 $. Une confluence gelée ne se modifie jamais : une "
    "nouvelle version est une nouvelle confluence, gelée à son tour et jugée sur les séances qui suivent."
)
PRIVATE: Final = "Ces résultats décrivent vos données : usage personnel, ne pas les publier."


def fr(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def usd(value: float | None) -> str:
    return "-" if value is None else f"{value:+.2f} $".replace(".", ",")


def p_text(value: float | None) -> str:
    return "-" if value is None else fr(value, 4)


def rules_line(settings: ConfluenceSettings) -> str:
    return (
        f"Règles ({FORMULA_V1} et {FORMULA_V2}, docs/formulas/confluences_v1.md et confluences_v2.md) : "
        "chaque confluence est jugée seulement sur les séances après le jour de son gel, au nombre fixé au "
        "gel, selon le protocole de son gel ; comparée à son absence et, si elle a plusieurs conditions, à "
        "chacune de ses conditions retirée ; écart du résultat net moyen par barre après coûts (v2 : la "
        "position figée au gel ; v1 : le contrat des barres) ; bootstrap par journées "
        f"({settings.replicates} tirages, graine {settings.seed}) ; test unilatéral, toutes les comparaisons "
        f"doivent conclure ; correction de Holm sur toutes les confluences gelées ; α = {fr(settings.alpha)}."
    )


def position_text(frozen: Frozen) -> str:
    if frozen.pricing is None:
        return f"protocole {frozen.formula} : résultat des barres elles-mêmes (coûts de leur contrat)"
    return f"protocole {frozen.formula} ; position jugée : {frozen.pricing.describe()}"


def frozen_line(frozen: Frozen, zone_label: str) -> str:
    c = frozen.confluence
    return (
        f"{c.confluence_id} : {c.instrument}, {c.sens} à {c.horizon}, "
        f"gelée le {frozen.frozen_day.isoformat()} ({zone_label}) ; "
        f"jugée sur les {c.evaluation_days} séances suivantes ; "
        f"empreinte des paramètres {frozen.fingerprint} ; sceau {frozen.seal[:16]}"
    )


def _comparison_line(comparison: Comparison) -> str:
    g = comparison.group
    text = f"    Comparée à « {comparison.name} » : {g.n} barre(s) sur {g.days} séance(s)"
    if g.mean is None:
        return text + " ; aucune barre"
    text += f", moyenne {usd(g.mean)} ; écart {usd(comparison.difference)}"
    if comparison.p_value is not None:
        text += f" ; p = {p_text(comparison.p_value)}"
    if comparison.days_compared:
        text += (
            f" ; meilleure {comparison.days_better} séance(s) sur les {comparison.days_compared} où les deux "
            "groupes existent"
        )
    return text


def evaluation_lines(evaluation: Evaluation) -> list[str]:
    frozen = evaluation.frozen
    c = frozen.confluence
    lines = [
        f"{c.confluence_id} — {c.instrument}, {c.sens} à {c.horizon} — "
        f"verdict : {VERDICT_FR[evaluation.verdict]} ({_VERDICT_TEXT[evaluation.verdict]})",
        f"    Hypothèse écrite au gel : {c.hypothesis}",
        f"    Conditions : {c.describe()}",
        f"    Gelée le {frozen.frozen_day.isoformat()} "
        f"(sceau {frozen.seal[:16]}, empreinte {frozen.fingerprint})",
        f"    {position_text(frozen)[:1].upper()}{position_text(frozen)[1:]}",
    ]
    if evaluation.days:
        window = f"du {evaluation.days[0].isoformat()} au {evaluation.days[-1].isoformat()}"
        lines.append(
            f"    Séances jugées : {len(evaluation.days)} sur les {c.evaluation_days} fixées ({window})"
            + (
                f" ; {evaluation.later_days} séance(s) plus récente(s) jamais utilisée(s) pour ce verdict"
                if evaluation.later_days
                else ""
            )
        )
    else:
        lines.append(f"    Séances jugées : aucune encore sur les {c.evaluation_days} fixées")
    present = evaluation.present
    text = f"    Présente : {present.n} barre(s) sur {present.days} séance(s)"
    if present.mean is not None:
        text += f", résultat net moyen {usd(present.mean)} par barre et par position"
        if evaluation.interval is not None:
            low, high = evaluation.interval
            text += f" (intervalle par journées : {usd(low)} à {usd(high)})"
    lines.append(text)
    lines.extend(_comparison_line(comparison) for comparison in evaluation.comparisons)
    if evaluation.p_value is not None:
        lines.append(
            f"    p de l'ensemble des comparaisons {p_text(evaluation.p_value)} ; corrigée (Holm, "
            f"{evaluation.family} confluence(s) gelée(s)) {p_text(evaluation.adjusted_p)}"
        )
    lines.extend(f"    Raison : {reason}" for reason in evaluation.reasons)
    if evaluation.excluded:
        detail = " ; ".join(f"{why} {n}" for why, n in sorted(evaluation.excluded.items()))
        lines.append(f"    Barres de {c.instrument} non retenues : {detail}")
    return lines


def report_lines(evaluations: Sequence[Evaluation], settings: ConfluenceSettings, tables: str) -> list[str]:
    counts = {v: sum(1 for e in evaluations if e.verdict is v) for v in Verdict}
    summary = " ; ".join(f"{VERDICT_FR[v]} {n}" for v, n in counts.items() if n)
    lines = [
        f"Comparaison des confluences gelées : {len(evaluations)} confluence(s) au registre ({summary}).",
        f"Tables de fusion lues : {tables}",
        rules_line(settings),
    ]
    for evaluation in evaluations:
        lines.append("")
        lines.extend(evaluation_lines(evaluation))
    lines += ["", WARNING, PRIVATE]
    return lines


CSV_COLUMNS: Final = (
    "confluence",
    "verdict",
    "instrument",
    "sens",
    "horizon",
    "protocole",
    "position",
    "conditions",
    "gelee_le",
    "seances_fixees",
    "seances_jugees",
    "premiere_seance",
    "derniere_seance",
    "presente_barres",
    "presente_seances",
    "presente_net_moyen_usd",
    "intervalle_bas_usd",
    "intervalle_haut_usd",
    "comparaison",
    "groupe_barres",
    "groupe_seances",
    "groupe_net_moyen_usd",
    "ecart_usd",
    "p",
    "seances_comparees",
    "seances_meilleure",
    "p_ensemble",
    "p_holm",
)


def _num(value: float | None, digits: int = 2) -> str:
    return "" if value is None else fr(value, digits)


def evaluation_csv(evaluations: Sequence[Evaluation]) -> str:
    """One row per confluence and comparison (« ; », decimal comma: a French spreadsheet reads it as is)."""
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    for e in evaluations:
        c = e.frozen.confluence
        low, high = e.interval if e.interval is not None else (None, None)
        head = [
            c.confluence_id,
            e.verdict.value,
            c.instrument,
            c.sens,
            c.horizon,
            e.frozen.formula,
            "" if e.frozen.pricing is None else e.frozen.pricing.describe(),
            c.describe(),
            e.frozen.frozen_day.isoformat(),
            str(c.evaluation_days),
            str(len(e.days)),
            e.days[0].isoformat() if e.days else "",
            e.days[-1].isoformat() if e.days else "",
            str(e.present.n),
            str(e.present.days),
            _num(e.present.mean),
            _num(low),
            _num(high),
        ]
        tail = [_num(e.p_value, 4), _num(e.adjusted_p, 4)]
        for comparison in e.comparisons or ():
            g = comparison.group
            writer.writerow(
                [
                    *head,
                    comparison.name,
                    str(g.n),
                    str(g.days),
                    _num(g.mean),
                    _num(comparison.difference),
                    _num(comparison.p_value, 4),
                    str(comparison.days_compared),
                    str(comparison.days_better),
                    *tail,
                ]
            )
    return out.getvalue()
