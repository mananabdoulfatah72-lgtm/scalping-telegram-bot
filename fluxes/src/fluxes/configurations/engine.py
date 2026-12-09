"""Occurrences of the configurations v1 on the fusion table (docs/formulas/configurations_v1.md, section 4).

For one spec, at each bar of the regular session where a trigger of one of its directions is seen (event of
quality OK), everything is read point in time, from that bar and the bars before it, never after:

* the context: the states of ``contexte`` at the trigger's bar (all of them), and one state of
  ``contexte_recent`` at the close of one bar of the window at least;
* the confirmations: events of ``confirmations`` on one of the ``fenetre_barres`` last bars;
* the invalidations: states or events of ``invalidations`` on the trigger's bar.

Each reading is True, False or None (unknown: stale options, mapping not accepted, engine stopped, data
incomplete for that kind of event, bar of the window missing from the table, event on degraded data). An
unknown is never taken for a False. The stage says what the occurrence is; DECLENCHEE is the configuration as
written (context, confirmations and the absence of invalidation known and met).

The contradictions engine then assesses the spec's hypothesis on the trigger's bar (every piece of evidence
classified with its reason, every contradiction with its severity), and a scenario of chapter 7 is given:
RESEARCH_ONLY at best, since no spec is VALIDATED; never a LONG or SHORT candidate. Pure: no clock is read.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Final

from fluxes.configurations.spec import Block, Spec
from fluxes.contracts.evidence import Evidence
from fluxes.contracts.scenario import Scenario
from fluxes.contradictions.engine import (
    ENGINE_FORMULAS,
    Assessment,
    Hypothesis,
    Rules,
    assess,
    engine_of,
    event_state,
    layer_of_event,
    layer_of_state,
    market_checks,
    row_ref,
    state_problem,
)
from fluxes.core.enums import (
    AnalysisLayer,
    Direction,
    EvidenceClass,
    Horizon,
    Provenance,
    QualityStatus,
    ScenarioStatus,
    Source,
    ValidationStatus,
)
from fluxes.core.metrics import MetricValue
from fluxes.core.units import Unit
from fluxes.intelligence.fusion import BarFacts, FusionRow
from fluxes.validation.confluences import StateCondition

FORMULA_ID: Final = "configurations_v1"
HOLDING_FAMILIES: Final[Mapping[str, Horizon]] = {"A": Horizon.SCALP, "B": Horizon.INTRADAY, "C": Horizon.DAY}
"""Families of config/horizons.yaml (spec 5.1 to 5.3) and the holding period of a scenario (chapter 7)."""


class Stage(StrEnum):
    DECLENCHEE = "DECLENCHEE"
    """Context, confirmations and absence of invalidation known and met: the configuration as written."""
    HORS_CONTEXTE = "HORS_CONTEXTE"
    """A state of the context is known and does not hold: the configuration does not apply here."""
    CONTEXTE_INCONNU = "CONTEXTE_INCONNU"
    INVALIDEE = "INVALIDEE"
    """A declared invalidation is observed on the trigger's bar."""
    INVALIDATION_INCONNUE = "INVALIDATION_INCONNUE"
    NON_CONFIRMEE = "NON_CONFIRMEE"
    """Fewer confirmations than required, every absence known: wait."""
    CONFIRMATION_INCONNUE = "CONFIRMATION_INCONNUE"
    DEUX_SENS = "DEUX_SENS"
    """Triggers of both directions on the same bar: neither is followed."""


STAGE_FR: Final[Mapping[Stage, str]] = {
    Stage.DECLENCHEE: "déclenchée (configuration réunie)",
    Stage.HORS_CONTEXTE: "hors contexte",
    Stage.CONTEXTE_INCONNU: "contexte inconnu",
    Stage.INVALIDEE: "invalidée",
    Stage.INVALIDATION_INCONNUE: "invalidation inconnue",
    Stage.NON_CONFIRMEE: "non confirmée (attendre)",
    Stage.CONFIRMATION_INCONNUE: "confirmation inconnue",
    Stage.DEUX_SENS: "déclencheurs des deux sens sur la barre",
}
_UNKNOWN_STAGES: Final = frozenset(
    {Stage.CONTEXTE_INCONNU, Stage.INVALIDATION_INCONNUE, Stage.CONFIRMATION_INCONNUE}
)


@dataclass(frozen=True, slots=True)
class Reading:
    state: bool | None
    """True or False when known, None when not."""
    text: str


@dataclass(frozen=True, slots=True)
class Occurrence:
    spec: Spec
    block: Block
    row: FusionRow
    triggers: tuple[str, ...]
    """Trigger events observed on the bar."""
    context: Reading
    confirmations: Reading
    invalidations: Reading
    found: tuple[str, ...]
    """Confirmations seen in the window, each with the bar it was seen on."""
    stage: Stage
    assessment: Assessment
    scenario: Scenario

    @property
    def facts(self) -> BarFacts:
        return self.row.facts

    @property
    def direction(self) -> Direction:
        return self.block.direction

    @property
    def blocked(self) -> bool:
        """The contradictions engine blocks its hypothesis on this bar (shown, measured apart)."""
        return self.assessment.blocked

    @property
    def without_context(self) -> bool:
        """Comparison group « sans contexte »: the configuration met, except its context, known false."""
        return (
            self.stage is Stage.HORS_CONTEXTE
            and self.confirmations.state is True
            and self.invalidations.state is False
        )


# ------------------------------------------------------------------------------------------------ readings
def _state(condition: StateCondition, facts: BarFacts) -> tuple[bool | None, str]:
    problem = state_problem(condition.dimension, facts)
    if problem is not None:
        return None, problem[1]
    value = dict(facts.conditions)[condition.dimension]
    return value == condition.value, f"{condition.dimension} = {value}"


def _context(block: Block, window: Sequence[BarFacts | None]) -> Reading:
    facts = window[0]
    if facts is None:  # the trigger's bar is always there
        raise ValueError("fenêtre sans la barre du déclencheur")
    failed: list[str] = []
    unknown: list[str] = []
    held: list[str] = []
    for c in block.context:
        state, why = _state(c, facts)
        if state is False:
            failed.append(why)
        elif state is None:
            unknown.append(f"{c.label} : {why}")
        else:
            held.append(c.label)
    recent = _recent(block, window)
    if failed or recent.state is False:
        parts = ([f"contexte non rempli : {', '.join(failed)}"] if failed else []) + (
            [recent.text] if recent.state is False else []
        )
        return Reading(False, " ; ".join(parts))
    if unknown or recent.state is None:
        parts = [f"contexte inconnu : {'; '.join(unknown)}"] if unknown else []
        return Reading(None, " ; ".join(parts + ([recent.text] if recent.state is None else [])))
    texts = ([f"contexte rempli : {', '.join(held)}"] if held else []) + (
        [recent.text] if recent.text else []
    )
    return Reading(True, " ; ".join(texts) or "aucun contexte requis")


def _recent(block: Block, window: Sequence[BarFacts | None]) -> Reading:
    """One state of ``contexte_recent`` at the close of one bar of the window at least."""
    if not block.recent:
        return Reading(True, "")
    unknown: list[str] = []
    missing = 0
    for facts in window:
        if facts is None:
            missing += 1
            continue
        for c in block.recent:
            state, why = _state(c, facts)
            if state:
                return Reading(True, f"contexte récent : {c.label} à la barre connue à {facts.known_label}")
            if state is None:
                unknown.append(f"{c.label} à {facts.known_label} : {why}")
    names = " ou ".join(c.label for c in block.recent)
    if missing or unknown:
        gaps = [f"{missing} barre(s) de la fenêtre absente(s) de la table"] if missing else []
        return Reading(None, f"contexte récent inconnu ({names}) : {'; '.join(gaps + unknown[:3])}")
    return Reading(False, f"contexte récent absent sur les {len(window)} barre(s) de la fenêtre ({names})")


def _confirmations(
    block: Block, window: Sequence[BarFacts | None]
) -> tuple[Reading, tuple[str, ...], list[str]]:
    """(reading, confirmations found with their bar, confirmations whose absence is unknown)."""
    missing = sum(1 for facts in window if facts is None)
    found: list[str] = []
    unknown: list[str] = []
    for pattern in block.confirmations:
        unsure = missing > 0
        hit = ""
        for facts in window:
            if facts is None:
                continue
            state, _ = event_state(pattern, facts)
            if state:
                hit = f"{pattern.pattern} (barre connue à {facts.known_label})"
                break
            if state is None:
                unsure = True
        if hit:
            found.append(hit)
        elif unsure:
            unknown.append(pattern.pattern)
    need = block.required
    text = f"{len(found)} confirmation(s) sur {need} requise(s) dans les {block.window} dernière(s) barre(s)"
    if found:
        text += " : " + ", ".join(found)
    if len(found) >= need:
        return Reading(True, text), tuple(found), unknown
    if len(found) + len(unknown) >= need:
        return Reading(None, f"{text} ; absence inconnue : {', '.join(unknown)}"), tuple(found), unknown
    return Reading(False, text), tuple(found), unknown


def _invalidations(block: Block, facts: BarFacts) -> Reading:
    unknown: list[str] = []
    for item in block.invalidations:
        if isinstance(item, StateCondition):
            state, why = _state(item, facts)
        else:
            state, why = event_state(item, facts)
        if state:
            return Reading(True, f"invalidation observée : {item.label} ({why})")
        if state is None:
            unknown.append(f"{item.label} : {why}")
    if unknown:
        return Reading(None, "invalidation inconnue : " + "; ".join(unknown))
    return Reading(
        False, "aucune invalidation observée" if block.invalidations else "aucune invalidation déclarée"
    )


def _stage(context: Reading, invalidations: Reading, confirmations: Reading) -> Stage:
    if context.state is False:
        return Stage.HORS_CONTEXTE
    if context.state is None:
        return Stage.CONTEXTE_INCONNU
    if invalidations.state is True:
        return Stage.INVALIDEE
    if invalidations.state is None:
        return Stage.INVALIDATION_INCONNUE
    if confirmations.state is False:
        return Stage.NON_CONFIRMEE
    if confirmations.state is None:
        return Stage.CONFIRMATION_INCONNUE
    return Stage.DECLENCHEE


# ------------------------------------------------------------------------------------------------ scenario
def hypothesis_of(spec: Spec, block: Block) -> Hypothesis:
    """The hypothesis the contradictions engine assesses on the trigger's bar. The confirmations of the
    window are counted by the configuration itself (none is required on the bar)."""
    return Hypothesis(
        f"{spec.name}-{block.side}",
        block.direction,
        block.context,
        block.confirmations,
        0,
        block.invalidations,
        block.triggers,
    )


class _Window:
    """Evidence read by the configuration on the window (the recent context, the earlier confirmations)."""

    def __init__(self, facts: BarFacts) -> None:
        self.facts = facts
        self.ref = row_ref(facts)
        self.items: list[Evidence] = []

    def add(
        self,
        layer: AnalysisLayer,
        claim: str,
        klass: EvidenceClass,
        reason: str,
        metric: tuple[str, str | bool, str] | None = None,
    ) -> None:
        metrics: tuple[MetricValue, ...] = ()
        if metric is not None:
            name, value, formula = metric
            metrics = (
                MetricValue(
                    name=name,
                    value=value,
                    unit=Unit.BOOLEAN if isinstance(value, bool) else Unit.TEXT,
                    provenance=Provenance.INTERNALLY_CALCULATED,
                    source=Source.FLUXES,
                    ts_computed_ns=self.facts.known_ns,
                    ts_event_ns=self.facts.bar_start_ns,
                    formula_id=formula,
                    input_refs=(self.ref,),
                    quality=QualityStatus.OK,
                ),
            )
        self.items.append(
            Evidence(
                evidence_id=f"{self.ref}#fenetre-{len(self.items) + 1:02d}",
                layer=layer,
                claim=claim,
                classification=klass,
                reason=reason,
                ts_ns=self.facts.known_ns,
                metrics=metrics,
                raw_refs=(self.ref,),
            )
        )


def _window_evidence(
    block: Block, window: Sequence[BarFacts | None], context: Reading, unknown: Sequence[str]
) -> tuple[Evidence, ...]:
    facts = window[0]
    if facts is None:
        raise ValueError("fenêtre sans la barre du déclencheur")
    out = _Window(facts)
    if block.recent:
        layer = layer_of_state(block.recent[0].dimension)
        claim = "contexte récent " + " ou ".join(c.label for c in block.recent)
        held = next(
            ((c, f) for f in window if f is not None for c in block.recent if _state(c, f)[0] is True),
            None,
        )
        if held is not None:
            c, f = held
            state_metric: tuple[str, str | bool, str] = (
                c.dimension,
                c.value,
                ENGINE_FORMULAS[engine_of(c.dimension)],
            )
            why = f"observé à la barre connue à {f.known_label}"
            out.add(layer_of_state(c.dimension), claim, EvidenceClass.SUPPORTING, why, state_metric)
        elif context.state is None:
            out.add(layer, claim, EvidenceClass.INSUFFICIENT, context.text)
        else:
            out.add(
                layer,
                claim,
                EvidenceClass.NEUTRAL,
                "absent sur la fenêtre : la configuration ne s'applique pas",
            )
    for pattern in block.confirmations:
        layer = layer_of_event(pattern.source, pattern.kind)
        for earlier in window[1:]:
            if earlier is not None and event_state(pattern, earlier)[0]:
                metric = (pattern.pattern, True, ENGINE_FORMULAS[pattern.source])
                why = f"observé à la barre connue à {earlier.known_label}, dans la fenêtre"
                out.add(
                    layer, f"confirmation {pattern.pattern} (fenêtre)", EvidenceClass.SUPPORTING, why, metric
                )
                break
    for name in unknown:
        source, kind = name.split("/")[:2]
        why = "absence inconnue sur la fenêtre (données incomplètes, dégradées ou barre absente)"
        out.add(
            layer_of_event(source, kind), f"confirmation {name} (fenêtre)", EvidenceClass.INSUFFICIENT, why
        )
    return tuple(out.items)


def _status(stage: Stage, assessment: Assessment) -> ScenarioStatus:
    if stage in (Stage.HORS_CONTEXTE, Stage.DEUX_SENS):
        return ScenarioStatus.NO_TRADE
    if stage in _UNKNOWN_STAGES:
        return ScenarioStatus.INSUFFICIENT_DATA
    if stage is Stage.INVALIDEE:
        return ScenarioStatus.CONTRADICTORY
    if stage is Stage.NON_CONFIRMEE:
        return ScenarioStatus.WAIT
    return assessment.status if assessment.blocked else ScenarioStatus.RESEARCH_ONLY


def _regime(facts: BarFacts) -> str:
    conditions = dict(facts.conditions)
    return " / ".join(
        f"{name} {conditions.get(name, 'absent')}"
        for name in ("volatilite", "directionnalite", "regime_structure")
    )


# ------------------------------------------------------------------------------------------------ detection
def _days(rows: Iterable[FusionRow]) -> dict[tuple[str, date], list[FusionRow]]:
    grouped: dict[tuple[str, date], list[FusionRow]] = defaultdict(list)
    for row in rows:
        grouped[(row.facts.symbol, row.facts.day)].append(row)
    for day_rows in grouped.values():
        day_rows.sort(key=lambda r: r.facts.bar_start_ns)
    return grouped


def occurrences(
    spec: Spec, rows: Iterable[FusionRow], rules: Rules, horizon_of: Mapping[str, Horizon]
) -> list[Occurrence]:
    """Every bar of ``rows`` where a trigger of ``spec`` is seen, for each direction triggered, in time order.
    ``rows`` are the spec's rows (its signal instrument, its fingerprint, one contract a day)."""
    bar_ns = spec.bar_seconds * 1_000_000_000
    family = horizon_of.get(spec.horizons[0]) if spec.horizons else None
    hypotheses = {block.side: hypothesis_of(spec, block) for block in spec.blocks}
    out: list[Occurrence] = []
    for (_symbol, _day), day_rows in sorted(_days(rows).items()):
        by_start = {r.facts.bar_start_ns: r.facts for r in day_rows}
        for row in day_rows:
            facts = row.facts
            fired = {
                block.side: tuple(
                    sorted(t for t in facts.events if any(p.matches(t) for p in block.triggers))
                )
                for block in spec.blocks
            }
            fired = {side: tokens for side, tokens in fired.items() if tokens}
            if not fired:
                continue
            checks = market_checks(facts, rules)
            for block in spec.blocks:
                if block.side not in fired:
                    continue
                window = [by_start.get(facts.bar_start_ns - k * bar_ns) for k in range(block.window)]
                context = _context(block, window)
                confirmations, found, unknown = _confirmations(block, window)
                invalidations = _invalidations(block, facts)
                stage = Stage.DEUX_SENS if len(fired) > 1 else _stage(context, invalidations, confirmations)
                assessment = assess(hypotheses[block.side], facts, rules, checks)
                evidence = assessment.evidence + _window_evidence(block, window, context, unknown)
                reasons = [
                    f"{spec.name} {block.side} : {STAGE_FR[stage]}",
                    f"déclencheur : {', '.join(fired[block.side])}",
                    context.text,
                    confirmations.text,
                    invalidations.text,
                    *assessment.reasons,
                ]
                scenario = Scenario(
                    scenario_id=f"{spec.name}:{block.side}:{row_ref(facts)}",
                    ts_ns=facts.known_ns,
                    instrument=spec.instrument,
                    status=_status(stage, assessment),
                    direction=block.direction,
                    decision_reason=" | ".join(r for r in reasons if r),
                    evidence=evidence,
                    horizon=family,
                    regime=_regime(facts),
                    configuration_id=spec.name,
                    confidence=ValidationStatus.DRAFT,
                )
                out.append(
                    Occurrence(
                        spec,
                        block,
                        row,
                        fired[block.side],
                        context,
                        confirmations,
                        invalidations,
                        found,
                        stage,
                        assessment,
                        scenario,
                    )
                )
    return out
