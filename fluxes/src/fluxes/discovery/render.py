"""Report of a run of the discovery engine v1, in French: on what it searched, how many hypotheses it
compared, what came out, and what none of it is (a signal, a strategy, a profit)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Final

from fluxes.config.models import DiscoverySettings
from fluxes.discovery.dataset import SIDES, Observations, Split, family_coverage
from fluxes.discovery.library import FORMULA_ID, VALIDATED, Candidate
from fluxes.discovery.search import Cell, SearchResult

WARNING: Final = (
    "Des hypothèses générées par FLUXES, jamais des signaux : aucune n'est dite « rentable », FLUXES ne "
    "passe aucun ordre. Une candidate VALIDEE n'est qu'admise au test : gelée, puis jugée sur les séances "
    "APRÈS son gel, puis en mode ombre, avant tout essai manuel à 1 MES."
)


def _money(value: float | None) -> str:
    return "—" if value is None else f"{value:+.2f} $"


def _ticks(value: float | None) -> str:
    return "—" if value is None else f"{value:g} tick(s)"


def _days(days: Sequence[date]) -> str:
    if not days:
        return "0 séance"
    return f"{len(days)} séance(s), du {days[0].isoformat()} au {days[-1].isoformat()}"


def _cells(cells: Sequence[Cell]) -> str:
    return " | ".join(f"{c.label} {_money(c.mean)} ({c.n} b., {c.days} s.)" for c in cells if c.n)


def report_lines(
    obs: Observations,
    split: Split,
    result: SearchResult,
    candidates: Sequence[Candidate],
    settings: DiscoverySettings,
    tables: str,
    run: str,
    diagnostic: bool,
) -> list[str]:
    title = "DIAGNOSTIC : rien n'est écrit, rien n'est validé" if diagnostic else f"exécution {run}"
    lines = [
        f"--- Découverte v1 ({FORMULA_ID}) : {title}",
        WARNING,
        f"Tables : {tables}",
        f"{obs.instrument} : {len(obs.rows)} barre(s) retenue(s), {_days(obs.days)} ; empreinte des moteurs "
        f"{obs.fingerprint} ; données {obs.digest}",
        f"Coûts déduits de chaque résultat (hypothèse à calibrer) : {obs.costs}",
    ]
    if obs.excluded:
        lines.append(
            "Barres écartées : " + " ; ".join(f"{why} : {n}" for why, n in sorted(obs.excluded.items()))
        )
    lines.append("Familles de données (littéraux ; part des barres où l'un d'eux au moins est connu) :")
    coverage = family_coverage(obs)
    lines += [f"  {family} : {n} ; {share * 100:.0f} %" for family, (n, share) in coverage.items()]
    lines.append(f"Horizons : {', '.join(obs.horizons)}")
    lines.append(
        f"Découpage chronologique : exploration {_days(split.exploration)} ; embargo {len(split.embargo)} "
        f"séance(s) ; validation {_days(split.validation)}"
    )
    lines += [f"  - insuffisant : {reason}" for reason in split.reasons]
    lines.append(
        f"Exploration : {result.literals_usable} littéral(aux) utilisable(s) sur {len(obs.literals)} ; "
        f"{result.examined} hypothèse(s) comparée(s) (règles x sens x horizons) ; {result.judgeable} "
        f"jugeable(s) ; {result.beating} positive(s) après coûts et meilleure(s) que leurs groupes de "
        "comparaison ; "
        f"{len(result.retained)} retenue(s)."
    )
    if result.literals_usable == 0:
        lines.append(
            f"  Aucun littéral n'est réuni sur {settings.min_present} barres et {settings.min_present_days} "
            f"séances d'exploration au moins : il faut plus de séances (exploration actuelle : "
            f"{len(split.exploration)})."
        )
    lines.append(
        "  Le score ne fait que classer : des milliers d'hypothèses ont été comparées sur les mêmes "
        "séances ; les moyennes d'exploration ne prouvent rien."
    )
    for candidate in candidates:
        lines += _candidate_lines(obs, candidate)
    validated = [c for c in candidates if c.status == VALIDATED]
    if not diagnostic and candidates:
        lines.append(
            f"Validées : {len(validated)} sur {len(candidates)} retenue(s)"
            + (" ; les autres ne passent pas au test." if validated else ".")
        )
    return lines


def _candidate_lines(obs: Observations, candidate: Candidate) -> list[str]:
    stats = candidate.stats
    rule = stats.rule
    conditions = " ET ".join(obs.literals[i].label for i in rule.literals)
    out = [
        f"Candidate {candidate.confluence.confluence_id} : {candidate.status}",
        f"  Règle : {conditions} ; {SIDES[rule.side]} à {obs.horizons[rule.horizon]}",
        f"  Exploration (séances déjà vues) : présente {stats.present_n} barre(s) ({stats.present_days} "
        f"séances), {_money(stats.present_mean)} par barre et contrat après coûts ; absente "
        f"{_money(stats.absent_mean)} ({stats.absent_n}) ; "
        + "".join(f"sans {obs.literals[i].label} {_money(mean)} ({n}) ; " for i, n, mean in stats.without)
        + f"toutes les barres {_money(stats.reference_mean)} ; score {stats.score:.2f}",
        f"  Excursions médianes (présente) : favorable {_ticks(stats.favourable_median)}, défavorable "
        f"{_ticks(stats.adverse_median)} (l'ordre des extrêmes n'est pas connu)",
    ]
    if stats.by_horizon:
        out.append(f"  Par horizon (exploration) : {_cells(stats.by_horizon)}")
    if any(c.n for c in stats.by_regime):
        out.append(f"  Par contexte (exploration, descriptif, aucun test) : {_cells(stats.by_regime)}")
    evaluation = candidate.evaluation
    if evaluation is None:
        out.append(f"  Non jugée : {candidate.note}")
        return out
    if candidate.note:
        out.append(f"  {candidate.status} : {candidate.note}")
    head = (
        f"  Validation ({len(evaluation.days)} séance(s) jamais vues) : {evaluation.verdict.value} ; "
        f"présente {evaluation.present.n} barre(s) ({evaluation.present.days} séances), "
        f"{_money(evaluation.present.mean)}"
    )
    if evaluation.interval is not None:
        low, high = evaluation.interval
        head += f", intervalle [{_money(low)} ; {_money(high)}]"
    out.append(head)
    for comparison in evaluation.comparisons:
        p = "" if comparison.p_value is None else f", p {comparison.p_value:.4f}"
        out.append(
            f"    contre {comparison.name} : {_money(comparison.group.mean)} ({comparison.group.n}), écart "
            f"{_money(comparison.difference)}{p} ; meilleure {comparison.days_better} séance(s) sur "
            f"{comparison.days_compared}"
        )
    if evaluation.adjusted_p is not None:
        out.append(
            f"    p {evaluation.p_value:.4f} ; ajustée (Holm sur {evaluation.family} règle(s) jugée(s)) "
            f"{evaluation.adjusted_p:.4f}"
        )
    out += [f"    - {reason}" for reason in evaluation.reasons]
    return out
