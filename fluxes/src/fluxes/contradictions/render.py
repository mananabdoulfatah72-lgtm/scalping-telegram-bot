"""Outputs of the contradictions engine on the fusion tables of the replays
(docs/formulas/contradictions_v1.md): what each market rule found bar by bar, and why it could not be
evaluated. Counts only: what a contradiction is worth is not measured here (shadow mode, out of sample)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Final

from fluxes.contradictions.engine import (
    ENGINE_FR,
    FORMULA_ID,
    FRESHNESS,
    MAPPING,
    MARKET_RULES,
    RULE_FR,
    Check,
    CheckStatus,
    Rule,
)
from fluxes.core.enums import Direction
from fluxes.core.time import format_ns_iso
from fluxes.intelligence.fusion import DATA_NEEDS, BarFacts, csv_line

TOP_REASONS: Final = 3
AGAINST_FR: Final = {
    Direction.LONG: "lecture haussière contredite",
    Direction.SHORT: "lecture baissière contredite",
    Direction.NONE: "lecture sans sens contredite",
}
NOT_IN_TABLE: Final = "absente de la table"
"""Value counted for a condition the table does not carry (replay without that engine)."""


def _new_tallies() -> dict[Rule, Counter[CheckStatus]]:
    return {rule: Counter() for rule in MARKET_RULES}


@dataclass(slots=True)
class Summary:
    """The market rules of the engine, counted on the bars of the fusion tables."""

    bars: int = 0
    with_any: int = 0
    """Bars carrying at least one contradiction."""
    days: Counter[date] = field(default_factory=Counter)
    statuses: dict[Rule, Counter[CheckStatus]] = field(default_factory=_new_tallies)
    per_day: dict[tuple[Rule, date], Counter[CheckStatus]] = field(default_factory=dict)
    against: dict[Rule, Counter[Direction]] = field(default_factory=dict)
    """Contradictions (a bar may carry several) per direction of the contradicted reading."""
    unknown: dict[Rule, Counter[str]] = field(default_factory=dict)
    """Reasons of the bars where the rule could not be evaluated."""
    incomplete: Counter[str] = field(default_factory=Counter)
    stopped: Counter[str] = field(default_factory=Counter)
    freshness: Counter[str] = field(default_factory=Counter)
    mapping: Counter[str] = field(default_factory=Counter)
    degraded: int = 0
    """Bars with events found on degraded data: neither present nor absent."""

    def add(self, facts: BarFacts, checks: Sequence[Check]) -> None:
        self.bars += 1
        self.days[facts.day] += 1
        if any(c.status is CheckStatus.PRESENTE for c in checks):
            self.with_any += 1
        for check in checks:
            self.statuses[check.rule][check.status] += 1
            self.per_day.setdefault((check.rule, facts.day), Counter())[check.status] += 1
            if check.status is CheckStatus.NON_EVALUABLE:
                self.unknown.setdefault(check.rule, Counter())[check.reason] += 1
            for found in check.contradictions:
                self.against.setdefault(check.rule, Counter())[found.against] += 1
        self.incomplete.update(need for need in DATA_NEEDS if not facts.complete.get(need, False))
        self.stopped.update(facts.stopped)
        conditions = dict(facts.conditions)
        self.freshness[conditions.get(FRESHNESS, NOT_IN_TABLE)] += 1
        self.mapping[conditions.get(MAPPING, NOT_IN_TABLE)] += 1
        if facts.degraded_events:
            self.degraded += 1


def summarize(checked: Iterable[tuple[BarFacts, Sequence[Check]]]) -> Summary:
    summary = Summary()
    for facts, checks in checked:
        summary.add(facts, checks)
    return summary


def _share(n: int, total: int) -> str:
    return f"{100.0 * n / total:.1f}".replace(".", ",") + " %" if total else "-"


def _counts(counter: Counter[str]) -> str:
    return ", ".join(f"{value} {n}" for value, n in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0])))


def summary_lines(summary: Summary, tables: str) -> list[str]:
    """The report, in French: per rule, per trading day, the reasons of what could not be evaluated and the
    state of the data of the bars."""
    lines = [
        f"Moteur de contradictions {FORMULA_ID} : règles PROVISOIRES, NON VALIDÉES STATISTIQUEMENT "
        "(lecture seule, aucun ordre)",
        f"Tables de fusion lues : {tables}",
        "« Non évaluable » : donnée manquante, périmée, dégradée ou moteur arrêté ; jamais compté comme "
        "absent.",
        "",
    ]
    if not summary.bars:
        return [*lines, "Aucune barre : rien à analyser."]
    width = max(len(rule.value) for rule in MARKET_RULES)
    lines.append(f"Contrôles de marché sur {summary.bars} barre(s) :")
    lines.append(f"  {'règle':<{width}}  {'présente':>9}  {'absente':>9}  {'non évaluable':>13}")
    for rule in MARKET_RULES:
        tally = summary.statuses[rule]
        lines.append(
            f"  {rule.value:<{width}}  {tally[CheckStatus.PRESENTE]:>9}  {tally[CheckStatus.ABSENTE]:>9}  "
            f"{tally[CheckStatus.NON_EVALUABLE]:>13}"
        )
    lines.append(
        f"  Barres avec au moins une contradiction : {summary.with_any} "
        f"({_share(summary.with_any, summary.bars)})"
    )
    lines.append("")
    lines.append("Ce que chaque règle contredit :")
    for rule in MARKET_RULES:
        lines.append(f"  {rule.value} : {RULE_FR[rule]}")
        against = summary.against.get(rule)
        if against:
            parts = [f"{AGAINST_FR[d]} {against[d]}" for d in Direction if against[d]]
            lines.append(f"    contradictions trouvées : {' ; '.join(parts)}")
    lines.append("")
    lines.append("Par séance (présente / non évaluable) :")
    header = "".join(f"{'R' + str(n):>14}" for n in range(1, len(MARKET_RULES) + 1))
    lines.append(f"  {'séance':<10}  {'barres':>7}{header}")
    for day in sorted(summary.days):
        cells = ""
        for rule in MARKET_RULES:
            tally = summary.per_day.get((rule, day), Counter())
            cell = f"{tally[CheckStatus.PRESENTE]} / {tally[CheckStatus.NON_EVALUABLE]}"
            cells += f"{cell:>14}"
        lines.append(f"  {day.isoformat():<10}  {summary.days[day]:>7}{cells}")
    legend = [f"R{n} = {rule.value}" for n, rule in enumerate(MARKET_RULES, start=1)]
    lines.extend("  " + " ; ".join(legend[i : i + 3]) for i in range(0, len(legend), 3))
    lines.append("")
    lines.append(f"Raisons des « non évaluable » (les {TOP_REASONS} plus fréquentes par règle) :")
    if not summary.unknown:
        lines.append("  aucune : chaque règle a pu être évaluée sur chaque barre")
    for rule in MARKET_RULES:
        reasons = summary.unknown.get(rule)
        if not reasons:
            continue
        lines.append(f"  {rule.value} :")
        for reason, n in reasons.most_common(TOP_REASONS):
            lines.append(f"    {n:>6} × {reason}")
        rest = sum(reasons.values()) - sum(n for _, n in reasons.most_common(TOP_REASONS))
        if rest:
            lines.append(f"    {rest:>6} × autres raisons (détail par barre dans le tableur)")
    lines.append("")
    lines.append("Données des barres :")
    incomplete = " ; ".join(f"« {need} » {summary.incomplete[need]}" for need in DATA_NEEDS)
    lines.append(f"  barres aux données incomplètes : {incomplete}")
    lines.append(f"  {FRESHNESS} : {_counts(summary.freshness)}")
    lines.append(f"  {MAPPING} : {_counts(summary.mapping)}")
    stopped = (
        ", ".join(f"{ENGINE_FR.get(e, e)} {n} barre(s)" for e, n in sorted(summary.stopped.items()))
        or "aucun"
    )
    lines.append(f"  moteurs arrêtés par une erreur interne : {stopped}")
    lines.append(f"  barres avec des événements sur données dégradées : {summary.degraded}")
    lines.append("")
    lines.append(
        "Ce rapport compte les contradictions ; il ne dit rien de leur effet sur les résultats : la "
        "comparaison avec et sans contradiction se fera en mode shadow, hors échantillon."
    )
    return lines


def csv_header() -> list[str]:
    return [
        "symbole",
        "jour",
        "barre_debut_utc",
        "connue_locale",
        *(f"r:{rule.value}" for rule in MARKET_RULES),
        "contradictions",
        "non_evaluables",
    ]


def csv_row(facts: BarFacts, checks: Sequence[Check]) -> list[str]:
    statuses = {check.rule: check.status.value for check in checks}
    found = [f"{c.rule.value} : {c.text}" for check in checks for c in check.contradictions]
    unknown = [f"{c.rule.value} : {c.reason}" for c in checks if c.status is CheckStatus.NON_EVALUABLE]
    return [
        facts.symbol,
        facts.day.isoformat(),
        format_ns_iso(facts.bar_start_ns),
        facts.known_label,
        *(statuses.get(rule, "") for rule in MARKET_RULES),
        " | ".join(found),
        " | ".join(unknown),
    ]


def checks_csv(checked: Iterable[tuple[BarFacts, Sequence[Check]]]) -> str:
    """One line per bar: the status of each market rule, the contradictions found and why a rule could not be
    evaluated (``;``-separated, as the fusion tables)."""
    return csv_line(csv_header()) + "".join(csv_line(csv_row(facts, checks)) for facts, checks in checked)
