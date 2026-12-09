"""Contradictions engine v1 (docs/formulas/contradictions_v1.md): what disagrees, what is missing, stale or
too weak on one bar of the regular session, and whether a hypothesis may go on.

It reads the point-in-time row of a bar (``fusion.BarFacts``): the states of every engine at the bar's close
and the events of the ES stream known during it. Two levels:

* the contradictions of the market itself (``market_checks``), whatever the hypothesis: the six examples of
  the specification (chapter 6) and the invalid data, each PRESENTE, ABSENTE or NON_EVALUABLE with its
  reason;
* the assessment of a hypothesis (``assess``): every piece of evidence classified SUPPORTING,
  CONTRADICTING, NEUTRAL, INSUFFICIENT or INVALID with its reason (``contracts.evidence.Evidence``); every
  contradiction, MAJEURE when it contradicts a reading of an engine the hypothesis rests on; a verdict that
  blocks the hypothesis on stale or invalid data, on a major contradiction, on missing data or on too few
  confirmations.

No weight and no score: fixed rules written in advance, the same for every hypothesis. A hypothesis without
a major contradiction is not a validated one: only the statistical validation says so. Pure: no clock is
read.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Final

from fluxes.config.models import ContradictionSettings
from fluxes.contracts.events import Sens
from fluxes.contracts.evidence import Evidence
from fluxes.core.enums import (
    AnalysisLayer,
    Direction,
    EvidenceClass,
    Provenance,
    QualityStatus,
    ScenarioStatus,
    Source,
)
from fluxes.core.errors import ContractViolationError
from fluxes.core.metrics import MetricValue
from fluxes.core.time import format_ns_iso
from fluxes.core.units import Unit
from fluxes.cross_market.engine import FORMULA_ID as CROSS_MARKET_FORMULA
from fluxes.intelligence.fusion import (
    PRICES,
    STREAM_SOURCES,
    UNKNOWN_VALUES,
    BarFacts,
    data_need,
)
from fluxes.market_structure.engine import FORMULA_ID as STRUCTURE_FORMULA
from fluxes.market_structure.engine import StructureKind
from fluxes.options.series import FORMULA_ID as OPTIONS_FORMULA
from fluxes.orderflow.analysis import FORMULA_ID as ORDERFLOW_FORMULA
from fluxes.orderflow.kinds import BOOK_KINDS, EventKind
from fluxes.validation.confluences import Condition, EventCondition, StateCondition
from fluxes.volatility.engine import FORMULA_ID as VOLATILITY_FORMULA
from fluxes.volatility.engine import VolatilityKind

FORMULA_ID: Final = "contradictions_v1"
ENGINE_FORMULAS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "orderflow": ORDERFLOW_FORMULA,
        "structure": STRUCTURE_FORMULA,
        "volatilite": VOLATILITY_FORMULA,
        "options": OPTIONS_FORMULA,
        "intermarche": CROSS_MARKET_FORMULA,
    }
)
"""The engines named in a fusion row (``moteurs_arretes``), with the formula of their states and events."""
ENGINE_FR: Final[Mapping[str, str]] = MappingProxyType(
    {
        "orderflow": "order flow",
        "structure": "structure de marché",
        "volatilite": "volatilité",
        "options": "options",
        "intermarche": "inter-marchés",
    }
)
_STATE_ENGINES: Final[Mapping[str, str]] = MappingProxyType(
    {
        "periode": "volatilite",
        "volatilite": "volatilite",
        "tendance_volatilite": "volatilite",
        "directionnalite": "volatilite",
        "volume": "volatilite",
        "structure": "structure",
        "regime_structure": "structure",
    }
)
FRESHNESS: Final = "options_fraicheur"
STALE: Final = "PERIME"
ABSENT: Final = "ABSENTE"
MAPPING: Final = "intermarche_correspondance"
REJECTED: Final = "REJETE"
_KNOWN_KINDS: Final[Mapping[str, frozenset[str]]] = MappingProxyType(
    {
        "orderflow": frozenset(k.value for k in EventKind),
        "structure": frozenset(k.value for k in StructureKind),
        "volatilite": frozenset(k.value for k in VolatilityKind),
    }
)
_INTERPRETATIONS: Final = frozenset(
    {
        f"orderflow/{EventKind.ABSORPTION_POTENTIELLE.value}",
        f"orderflow/{EventKind.SWEEP_POTENTIEL.value}",
        f"orderflow/{EventKind.RETRAIT_LIQUIDITE.value}",
    }
)
"""Clues and estimates, never shown as observed facts (spec 4.4 C)."""
_MOVES: Final[Mapping[str, Direction]] = MappingProxyType(
    {"HAUSSE": Direction.LONG, "BAISSE": Direction.SHORT}
)
_UP_SENS: Final = frozenset({Sens.ACHAT.value, Sens.BID.value, Sens.HAUSSE.value})
DIRECTION_FR: Final[Mapping[Direction, str]] = MappingProxyType(
    {Direction.LONG: "haussière", Direction.SHORT: "baissière", Direction.NONE: "sans sens"}
)


def engine_of(dimension: str) -> str:
    """The engine that gives a condition of the fusion table; unknown dimensions are refused."""
    if dimension.startswith("options_"):
        return "options"
    if dimension.startswith("intermarche_"):
        return "intermarche"
    engine = _STATE_ENGINES.get(dimension)
    if engine is None:
        raise ContractViolationError(f"dimension inconnue de la table de fusion : {dimension!r}")
    return engine


def layer_of_state(dimension: str) -> AnalysisLayer:
    engine = engine_of(dimension)
    if engine == "options":
        if dimension == FRESHNESS:
            return AnalysisLayer.DATA_QUALITY
        if dimension in ("options_vanna", "options_charm"):
            return AnalysisLayer.GREEKS
        if dimension.startswith("options_variation_"):
            return AnalysisLayer.GAMMA_DYNAMICS
        return AnalysisLayer.OPTIONS
    if engine == "intermarche":
        return AnalysisLayer.CROSS_MARKET
    return AnalysisLayer.MARKET_STRUCTURE if engine == "structure" else AnalysisLayer.VOLATILITY_REGIME


def layer_of_event(source: str, kind: str) -> AnalysisLayer:
    if source == "orderflow":
        return AnalysisLayer.DOM if kind in {k.value for k in BOOK_KINDS} else AnalysisLayer.ORDER_FLOW
    return AnalysisLayer.MARKET_STRUCTURE if source == "structure" else AnalysisLayer.VOLATILITY_REGIME


def row_ref(facts: BarFacts) -> str:
    """How an assessment names the row it read: the bar of a symbol."""
    return f"{facts.symbol}@{format_ns_iso(facts.bar_start_ns)}"


def _token_parts(token: str) -> tuple[str, str, str]:
    source, _, rest = token.partition("/")
    kind, _, sens = rest.partition("/")
    return source, kind, sens


# --------------------------------------------------------------------------------------------- rules
class Rule(StrEnum):
    GAMMA_POSITIF_EXPANSION = "GAMMA_POSITIF_EXPANSION"
    """Example 1: positive gamma context (a damping reading) but a strong directional expansion."""
    DELTA_SANS_PROGRESSION = "DELTA_SANS_PROGRESSION"
    """Example 2: an unusual delta without any price progress (orderflow_v1 section 29)."""
    ABSORPTION_PUIS_POURSUITE = "ABSORPTION_PUIS_POURSUITE"
    """Example 3: a potential absorption, then the aggressive move went on (follow-up CONTINUATION)."""
    OPTIONS_CONTRE_FLUX = "OPTIONS_CONTRE_FLUX"
    """Example 4: options conditions in favour of the hypothesis, order flow against it."""
    PRESSION_SANS_REACTION = "PRESSION_SANS_REACTION"
    """Example 5: unusual book pressure without price reaction (orderflow_v1 section 30)."""
    OPTIONS_PERIMEES = "OPTIONS_PERIMEES"
    """Example 6: stale options context while the futures stream is live."""
    CORRESPONDANCE_REJETEE = "CORRESPONDANCE_REJETEE"
    """SPX to ES mapping rejected: the options levels converted to ES are not usable."""
    DESACCORD = "DESACCORD"
    """An observation of the bar points against the hypothesis while others support it."""
    INVALIDATION = "INVALIDATION"
    """An invalidation declared by the hypothesis is observed."""
    CONDITION_NON_REMPLIE = "CONDITION_NON_REMPLIE"
    """A condition the hypothesis requires does not hold."""


RULE_FR: Final[Mapping[Rule, str]] = MappingProxyType(
    {
        Rule.GAMMA_POSITIF_EXPANSION: "contexte gamma positif mais forte expansion directionnelle",
        Rule.DELTA_SANS_PROGRESSION: "delta important sans progression du prix",
        Rule.ABSORPTION_PUIS_POURSUITE: "absorption apparente puis poursuite du mouvement agressif",
        Rule.OPTIONS_CONTRE_FLUX: "contexte options favorable mais order flow contraire",
        Rule.PRESSION_SANS_REACTION: "déséquilibre du carnet important sans réaction du prix",
        Rule.OPTIONS_PERIMEES: "contexte options périmé alors que le futures est en direct",
        Rule.CORRESPONDANCE_REJETEE: "correspondance SPX vers ES rejetée",
        Rule.DESACCORD: "observation contraire à l'hypothèse",
        Rule.INVALIDATION: "invalidation déclarée observée",
        Rule.CONDITION_NON_REMPLIE: "condition requise non remplie",
    }
)

MARKET_RULES: Final = (
    Rule.OPTIONS_PERIMEES,
    Rule.CORRESPONDANCE_REJETEE,
    Rule.GAMMA_POSITIF_EXPANSION,
    Rule.DELTA_SANS_PROGRESSION,
    Rule.ABSORPTION_PUIS_POURSUITE,
    Rule.PRESSION_SANS_REACTION,
)
CONTRADICTED: Final[Mapping[Rule, frozenset[str]]] = MappingProxyType(
    {
        Rule.OPTIONS_PERIMEES: frozenset({"options"}),
        Rule.CORRESPONDANCE_REJETEE: frozenset({"intermarche"}),
        Rule.GAMMA_POSITIF_EXPANSION: frozenset({"options"}),
        Rule.DELTA_SANS_PROGRESSION: frozenset({"orderflow"}),
        Rule.ABSORPTION_PUIS_POURSUITE: frozenset({"orderflow"}),
        Rule.PRESSION_SANS_REACTION: frozenset({"orderflow"}),
    }
)
"""Engines whose reading each market rule contradicts: the rule matters to a hypothesis resting on one."""
_EVENT_RULES: Final[Mapping[Rule, str]] = MappingProxyType(
    {
        Rule.DELTA_SANS_PROGRESSION: EventKind.DELTA_SANS_PROGRESSION.value,
        Rule.ABSORPTION_PUIS_POURSUITE: EventKind.CONTINUATION.value,
        Rule.PRESSION_SANS_REACTION: EventKind.PRESSION_SANS_REACTION.value,
    }
)
RULE_KINDS: Final = frozenset(f"orderflow/{kind}" for kind in _EVENT_RULES.values())
"""Order-flow kinds read by a market rule: never aligned a second time (counted once)."""


class CheckStatus(StrEnum):
    PRESENTE = "PRESENTE"
    ABSENTE = "ABSENTE"
    NON_EVALUABLE = "NON_EVALUABLE"


class Severity(StrEnum):
    MAJEURE = "MAJEURE"
    """Contradicts a reading the hypothesis rests on, in its direction: blocks it."""
    MINEURE = "MINEURE"
    """Shown, never hidden, but does not block."""


@dataclass(frozen=True, slots=True)
class Contradiction:
    rule: Rule
    engines: frozenset[str]
    """Engines whose reading is contradicted."""
    against: Direction
    """Direction of the contradicted reading: LONG for a reading pointing up, NONE if it has none."""
    items: tuple[str, ...]
    """What was observed: ``dimension = VALEUR`` or event tokens."""
    text: str


@dataclass(frozen=True, slots=True)
class Check:
    rule: Rule
    status: CheckStatus
    reason: str
    contradictions: tuple[Contradiction, ...] = ()

    def __post_init__(self) -> None:
        if not self.reason:
            raise ContractViolationError(f"{self.rule} : un contrôle donne toujours sa raison")
        if (self.status is CheckStatus.PRESENTE) != bool(self.contradictions):
            raise ContractViolationError(f"{self.rule} : PRESENTE si et seulement si une contradiction")


class Rules:
    """The rules of ``config/contradictions.yaml``, checked against the engines' vocabularies."""

    def __init__(self, settings: ContradictionSettings) -> None:
        self.settings = settings
        for name, part in (
            ("gamma_positif", settings.gamma_positif),
            ("expansion", settings.expansion_directionnelle),
        ):
            for dimension in part:
                engine_of(dimension)
            if name == "gamma_positif" and any(engine_of(d) != "options" for d in part):
                raise ContractViolationError("gamma_positif : uniquement des conditions options_...")
        if any(engine_of(d) == "options" for d in settings.expansion_directionnelle):
            raise ContractViolationError("expansion_directionnelle : aucune condition options")
        events: dict[str, Mapping[str, Direction]] = {}
        states: dict[str, Mapping[str, Direction]] = {}
        for key, sens_map in settings.alignement.items():
            directions = {value: _MOVES[move] for value, move in sens_map.items()}
            if "/" in key:
                source, kind, extra = _token_parts(key)
                if extra or source not in _KNOWN_KINDS or kind not in _KNOWN_KINDS[source]:
                    raise ContractViolationError(f"alignement : genre inconnu {key!r} (écrire source/GENRE)")
                if key in RULE_KINDS:
                    raise ContractViolationError(f"alignement : {key} est lu par une règle de contradiction")
                unknown = sorted(set(directions) - {s.value for s in Sens})
                if unknown:
                    raise ContractViolationError(f"alignement {key} : sens inconnu(s) {unknown}")
                events[key] = MappingProxyType(directions)
            else:
                if engine_of(key) in ("options", "intermarche"):
                    raise ContractViolationError(
                        f"alignement : {key} refusé, aucun sens n'est tiré du contexte options (cahier 2)"
                    )
                states[key] = MappingProxyType(directions)
        self.events: Mapping[str, Mapping[str, Direction]] = MappingProxyType(events)
        self.states: Mapping[str, Mapping[str, Direction]] = MappingProxyType(states)

    def event_direction(self, token: str) -> Direction | None:
        source, kind, sens = _token_parts(token)
        return self.events.get(f"{source}/{kind}", {}).get(sens)

    def state_direction(self, dimension: str, value: str) -> Direction | None:
        return self.states.get(dimension, {}).get(value)


# ------------------------------------------------------------------------------------- market checks
def _known(conditions: Mapping[str, str], dimension: str) -> str | None:
    value = conditions.get(dimension)
    return None if value is None or value in UNKNOWN_VALUES else value


def _all_hold(conditions: Mapping[str, str], wanted: Mapping[str, str]) -> tuple[bool | None, str]:
    """True, False, or None (unknown) with what decided it."""
    unknown: list[str] = []
    for dimension, value in wanted.items():
        seen = _known(conditions, dimension)
        if seen is None:
            unknown.append(f"{dimension} {conditions.get(dimension, 'absent')}")
        elif seen != value:
            return False, f"{dimension} = {seen}"
    if unknown:
        return None, ", ".join(unknown)
    return True, ", ".join(f"{d} = {v}" for d, v in wanted.items())


def _options_check(facts: BarFacts, conditions: Mapping[str, str]) -> Check:
    rule = Rule.OPTIONS_PERIMEES
    if "options" in facts.stopped:
        return Check(rule, CheckStatus.NON_EVALUABLE, "moteur options arrêté par une erreur interne")
    fresh = _known(conditions, FRESHNESS)
    if fresh is None:
        return Check(rule, CheckStatus.NON_EVALUABLE, f"{FRESHNESS} inconnue")
    if fresh != STALE:
        why = "aucune donnée options sur la barre" if fresh == ABSENT else "contexte options à jour"
        return Check(rule, CheckStatus.ABSENTE, why)
    live = facts.complete.get(PRICES, False)
    text = (
        "contexte options périmé (dernier snapshot trop ancien) "
        + ("alors que le flux ES de la barre est complet" if live else "et flux ES de la barre incomplet")
        + " : aucune lecture options utilisable"
    )
    found = Contradiction(rule, CONTRADICTED[rule], Direction.NONE, (f"{FRESHNESS} = {STALE}",), text)
    return Check(rule, CheckStatus.PRESENTE, text, (found,))


def _mapping_check(facts: BarFacts, conditions: Mapping[str, str]) -> Check:
    rule = Rule.CORRESPONDANCE_REJETEE
    if "intermarche" in facts.stopped:
        return Check(rule, CheckStatus.NON_EVALUABLE, "moteur inter-marchés arrêté par une erreur interne")
    value = _known(conditions, MAPPING)
    if value is None:
        return Check(rule, CheckStatus.NON_EVALUABLE, f"{MAPPING} inconnue")
    if value != REJECTED:
        return Check(rule, CheckStatus.ABSENTE, f"{MAPPING} = {value}")
    text = "correspondance SPX vers ES rejetée : les niveaux options convertis en ES ne sont pas utilisables"
    found = Contradiction(rule, CONTRADICTED[rule], Direction.NONE, (f"{MAPPING} = {REJECTED}",), text)
    return Check(rule, CheckStatus.PRESENTE, text, (found,))


def _gamma_check(facts: BarFacts, conditions: Mapping[str, str], rules: Rules) -> Check:
    rule = Rule.GAMMA_POSITIF_EXPANSION
    gamma: bool | None
    if "options" in facts.stopped:
        gamma, gamma_why = None, "moteur options arrêté"
    elif _known(conditions, FRESHNESS) != "OK":
        gamma, gamma_why = (
            None,
            f"contexte options non utilisable ({FRESHNESS} {conditions.get(FRESHNESS, 'absente')})",
        )
    else:
        gamma, gamma_why = _all_hold(conditions, rules.settings.gamma_positif)
    expansion: bool | None
    if "volatilite" in facts.stopped:
        expansion, expansion_why = None, "moteur volatilité arrêté"
    else:
        expansion, expansion_why = _all_hold(conditions, rules.settings.expansion_directionnelle)
    if gamma is False:
        return Check(rule, CheckStatus.ABSENTE, f"contexte gamma positif : non ({gamma_why})")
    if expansion is False:
        return Check(rule, CheckStatus.ABSENTE, f"forte expansion directionnelle : non ({expansion_why})")
    if gamma is None or expansion is None:
        missing = [why for value, why in ((gamma, gamma_why), (expansion, expansion_why)) if value is None]
        return Check(rule, CheckStatus.NON_EVALUABLE, "inconnu : " + " ; ".join(missing))
    items = tuple(
        f"{d} = {v}"
        for d, v in (*rules.settings.gamma_positif.items(), *rules.settings.expansion_directionnelle.items())
    )
    text = (
        f"contexte gamma positif ({gamma_why}), lu d'habitude comme un amortissement des mouvements (jamais "
        f"une preuve), alors que le marché est en forte expansion directionnelle ({expansion_why})"
    )
    found = Contradiction(rule, CONTRADICTED[rule], Direction.NONE, items, text)
    return Check(rule, CheckStatus.PRESENTE, text, (found,))


def _event_check(facts: BarFacts, rule: Rule) -> Check:
    kind = _EVENT_RULES[rule]
    pattern = EventCondition("orderflow", kind, None)
    found = sorted(t for t in facts.events if pattern.matches(t))
    if found:
        contradictions = tuple(
            Contradiction(
                rule,
                CONTRADICTED[rule],
                Direction.LONG if _token_parts(t)[2] in _UP_SENS else Direction.SHORT,
                (t,),
                _event_text(rule, t),
            )
            for t in found
        )
        return Check(rule, CheckStatus.PRESENTE, " ; ".join(c.text for c in contradictions), contradictions)
    present, why = event_state(pattern, facts)
    status = CheckStatus.ABSENTE if present is False else CheckStatus.NON_EVALUABLE
    return Check(rule, status, why)


def _event_text(rule: Rule, token: str) -> str:
    up = _token_parts(token)[2] in _UP_SENS
    if rule is Rule.DELTA_SANS_PROGRESSION:
        who, way = ("acheteurs", "monté") if up else ("vendeurs", "baissé")
        return f"delta des {who} agressifs important, mais le prix n'a pas {way} ({token})"
    if rule is Rule.ABSORPTION_PUIS_POURSUITE:
        flow = "les ventes agressives" if up else "les achats agressifs"
        return f"absorption potentielle puis {flow} ont continué au-delà de la zone ({token})"
    side, way = ("bid", "monté") if up else ("ask", "baissé")
    return f"pression du carnet côté {side} inhabituelle, mais le prix moyen n'a pas {way} ({token})"


def market_checks(facts: BarFacts, rules: Rules) -> tuple[Check, ...]:
    """The market rules on one bar, in the order of ``MARKET_RULES``: each with its status and reason."""
    conditions = dict(facts.conditions)
    return (
        _options_check(facts, conditions),
        _mapping_check(facts, conditions),
        _gamma_check(facts, conditions, rules),
        *(_event_check(facts, rule) for rule in _EVENT_RULES),
    )


def event_state(pattern: EventCondition, facts: BarFacts) -> tuple[bool | None, str]:
    """Whether an event of quality OK matching ``pattern`` is on the bar: True, False (absence known: engine
    running, data its kind needs complete, nothing on degraded data) or None (unknown), with the reason."""
    found = sorted(t for t in facts.events if pattern.matches(t))
    if found:
        return True, "observé : " + ", ".join(found)
    if any(pattern.matches(t) for t in facts.degraded_events):
        return None, "observé sur des données dégradées : ni présent ni absent"
    if pattern.source in facts.stopped:
        return None, f"moteur {ENGINE_FR.get(pattern.source, pattern.source)} arrêté : absence inconnue"
    need = data_need(pattern.source, pattern.kind)
    if need is None:
        return None, f"événements {pattern.source} non utilisables comme preuve en v1 (couverture inconnue)"
    if not facts.complete.get(need, False):
        return None, f"données « {need} » incomplètes sur la barre : absence inconnue"
    return False, f"absent (données « {need} » complètes)"


def state_problem(dimension: str, facts: BarFacts) -> tuple[EvidenceClass, str] | None:
    """Why the value of ``dimension`` cannot be used on this bar (INVALID: stale or rejected; INSUFFICIENT:
    unknown), or None when it can."""
    engine = engine_of(dimension)
    conditions = dict(facts.conditions)
    if engine in facts.stopped:
        return EvidenceClass.INSUFFICIENT, f"moteur {ENGINE_FR[engine]} arrêté : {dimension} inconnu"
    if engine == "options" and dimension != FRESHNESS:
        fresh = _known(conditions, FRESHNESS)
        if fresh == STALE:
            return EvidenceClass.INVALID, f"contexte options périmé : {dimension} inutilisable"
        if fresh == ABSENT:
            return EvidenceClass.INSUFFICIENT, f"aucune donnée options : {dimension} inconnu"
        if fresh is None:
            return EvidenceClass.INSUFFICIENT, f"fraîcheur des options inconnue : {dimension} inutilisable"
    if engine == "intermarche" and dimension != MAPPING:
        mapping = _known(conditions, MAPPING)
        if mapping == REJECTED:
            return EvidenceClass.INVALID, f"correspondance SPX vers ES rejetée : {dimension} inutilisable"
        if mapping is None or mapping == "NON_MESURE":
            return EvidenceClass.INSUFFICIENT, f"correspondance SPX vers ES non mesurée : {dimension} inconnu"
    if _known(conditions, dimension) is None:
        return EvidenceClass.INSUFFICIENT, f"{dimension} inconnu ({conditions.get(dimension, 'absent')})"
    return None


# ------------------------------------------------------------------------------------------- hypotheses
@dataclass(frozen=True, slots=True)
class Hypothesis:
    """What a configuration states for one direction, declared before any result (chapters 6 and 7)."""

    hypothesis_id: str
    direction: Direction
    conditions: tuple[StateCondition, ...]
    """Required states: a condition that does not hold is a major contradiction."""
    confirmations: tuple[EventCondition, ...]
    min_confirmations: int
    invalidations: tuple[Condition, ...] = ()
    """States or events that, observed, are a major contradiction."""
    triggers: tuple[EventCondition, ...] = ()
    """Events that start it (configurations, chapter 7): one at least must be on the assessed bar."""

    def __post_init__(self) -> None:
        if not self.hypothesis_id:
            raise ContractViolationError("une hypothèse a un identifiant")
        if self.direction is Direction.NONE:
            raise ContractViolationError(f"{self.hypothesis_id} : sens LONG ou SHORT")
        if not 0 <= self.min_confirmations <= len(self.confirmations):
            raise ContractViolationError(
                f"{self.hypothesis_id} : confirmations requises entre 0 et {len(self.confirmations)}"
            )
        if not (self.conditions or self.confirmations or self.triggers):
            raise ContractViolationError(
                f"{self.hypothesis_id} : au moins une condition, une confirmation ou un déclencheur"
            )
        for item in (*self.conditions, *self.confirmations, *self.invalidations, *self.triggers):
            if isinstance(item, StateCondition):
                engine_of(item.dimension)
            elif item.source not in STREAM_SOURCES or item.kind not in _KNOWN_KINDS[item.source]:
                raise ContractViolationError(
                    f"{self.hypothesis_id} : événement {item.pattern} inconnu ou non utilisable en v1 "
                    f"(sources : {', '.join(STREAM_SOURCES)})"
                )

    @property
    def engines(self) -> frozenset[str]:
        """The engines it rests on: those of its conditions, confirmations and triggers."""
        return frozenset(engine_of(c.dimension) for c in self.conditions) | frozenset(
            c.source for c in (*self.confirmations, *self.triggers)
        )


class Verdict(StrEnum):
    INVALIDE = "INVALIDE"
    """A piece of evidence it needs is stale or invalid."""
    CONTRADICTOIRE = "CONTRADICTOIRE"
    """At least one major contradiction."""
    DONNEES_INSUFFISANTES = "DONNEES_INSUFFISANTES"
    """A piece of evidence it needs is unknown, or a contradiction that would matter cannot be checked."""
    CONFIRMATION_INSUFFISANTE = "CONFIRMATION_INSUFFISANTE"
    """Data complete, but fewer confirmations than required."""
    SANS_CONTRADICTION_MAJEURE = "SANS_CONTRADICTION_MAJEURE"
    """Nothing blocks it here. NOT a validation: only the statistical validation says that."""

    @property
    def blocks(self) -> bool:
        return self is not Verdict.SANS_CONTRADICTION_MAJEURE


VERDICT_FR: Final[Mapping[Verdict, str]] = MappingProxyType(
    {
        Verdict.INVALIDE: "INVALIDE (données périmées ou rejetées)",
        Verdict.CONTRADICTOIRE: "CONTRADICTOIRE (contradiction majeure)",
        Verdict.DONNEES_INSUFFISANTES: "DONNÉES INSUFFISANTES",
        Verdict.CONFIRMATION_INSUFFISANTE: "CONFIRMATION INSUFFISANTE (attendre)",
        Verdict.SANS_CONTRADICTION_MAJEURE: "SANS CONTRADICTION MAJEURE (non validé statistiquement)",
    }
)


@dataclass(frozen=True, slots=True)
class Assessment:
    hypothesis: Hypothesis
    facts: BarFacts
    verdict: Verdict
    evidence: tuple[Evidence, ...]
    """Every piece of evidence, classified, with its reason."""
    contradictions: tuple[tuple[Contradiction, Severity], ...]
    checks: tuple[Check, ...]
    reasons: tuple[str, ...]
    """Why this verdict, in French: every block has its reason."""

    @property
    def blocked(self) -> bool:
        return self.verdict.blocks

    @property
    def major(self) -> tuple[Contradiction, ...]:
        return tuple(c for c, s in self.contradictions if s is Severity.MAJEURE)

    @property
    def status(self) -> ScenarioStatus:
        """The output of chapter 7 this verdict leads to; a hypothesis without major contradiction stays
        RESEARCH_ONLY until its configuration is VALIDATED (the scenario engine decides)."""
        if self.verdict in (Verdict.INVALIDE, Verdict.DONNEES_INSUFFISANTES):
            return ScenarioStatus.INSUFFICIENT_DATA
        if self.verdict is Verdict.CONTRADICTOIRE:
            supported = any(e.classification is EvidenceClass.SUPPORTING for e in self.evidence)
            return ScenarioStatus.CONTRADICTORY if supported else ScenarioStatus.NO_TRADE
        if self.verdict is Verdict.CONFIRMATION_INSUFFISANTE:
            return ScenarioStatus.WAIT
        return ScenarioStatus.RESEARCH_ONLY


class _Builder:
    """Evidence of one assessment, numbered in order."""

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
        *,
        metric: tuple[str, str | bool, str] | None = None,
        observed_fact: bool = True,
    ) -> Evidence:
        """``metric``: (name, value, formula) of what supports or contradicts, required for both."""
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
        evidence = Evidence(
            evidence_id=f"{self.ref}#{len(self.items) + 1:02d}",
            layer=layer,
            claim=claim,
            classification=klass,
            reason=reason,
            ts_ns=self.facts.known_ns,
            metrics=metrics,
            raw_refs=(self.ref,),
            observed_fact=observed_fact,
        )
        self.items.append(evidence)
        return evidence


def _sens_fr(direction: Direction) -> str:
    return "une hausse" if direction is Direction.LONG else "une baisse"


_ALIGNED: Final = "(alignement déclaré)"


class _Assessor:
    """One assessment: the evidence in order, the contradictions with their severity, the problems."""

    def __init__(self, hypothesis: Hypothesis, facts: BarFacts, rules: Rules) -> None:
        self.h = hypothesis
        self.d = hypothesis.direction
        self.relied = hypothesis.engines
        self.facts = facts
        self.conditions = dict(facts.conditions)
        self.rules = rules
        self.out = _Builder(facts)
        self.contradictions: list[tuple[Contradiction, Severity]] = []
        self.invalid: list[str] = []
        self.insufficient: list[str] = []
        self.unknown_confirmations: list[str] = []
        self.supports: list[Evidence] = []
        self.confirmed = 0

    def _unusable_state(self, dimension: str, layer: AnalysisLayer, claim: str) -> bool:
        """Record why ``dimension`` cannot be read on the bar; True when it cannot."""
        problem = state_problem(dimension, self.facts)
        if problem is None:
            return False
        klass, why = problem
        self.out.add(layer, claim, klass, why)
        (self.invalid if klass is EvidenceClass.INVALID else self.insufficient).append(f"{claim} : {why}")
        return True

    def _major(self, rule: Rule, engine: str, items: tuple[str, ...], text: str) -> None:
        found = Contradiction(rule, frozenset({engine}), self.d, items, text)
        self.contradictions.append((found, Severity.MAJEURE))

    def bar(self) -> None:
        if not self.facts.complete.get(PRICES, False):
            why = "prix de la barre incomplets : la barre elle-même n'est pas sûre"
            self.out.add(AnalysisLayer.DATA_QUALITY, "barre complète", EvidenceClass.INSUFFICIENT, why)
            self.insufficient.append(why)

    def triggers(self) -> None:
        """The declared triggers: those observed support it, the others are shown as not needed."""
        if not self.h.triggers:
            return
        observed: list[str] = []
        for e in self.h.triggers:
            claim, layer = f"déclencheur {e.pattern}", layer_of_event(e.source, e.kind)
            fact = f"{e.source}/{e.kind}" not in _INTERPRETATIONS
            present, why = event_state(e, self.facts)
            if present:
                observed.append(e.pattern)
                metric = (e.pattern, True, ENGINE_FORMULAS[e.source])
                found = self.out.add(
                    layer, claim, EvidenceClass.SUPPORTING, why, metric=metric, observed_fact=fact
                )
                self.supports.append(found)
            else:
                why = f"non requis, un seul déclencheur suffit ({why})"
                self.out.add(layer, claim, EvidenceClass.NEUTRAL, why, observed_fact=fact)
        if not observed:
            raise ContractViolationError(
                f"{self.h.hypothesis_id} : évaluée sur {self.out.ref} sans déclencheur observé"
            )

    def required_conditions(self) -> None:
        for c in self.h.conditions:
            engine, layer, claim = engine_of(c.dimension), layer_of_state(c.dimension), f"condition {c.label}"
            if self._unusable_state(c.dimension, layer, claim):
                continue
            seen = self.conditions[c.dimension]
            metric = (c.dimension, seen, ENGINE_FORMULAS[engine])
            if seen == c.value:
                why = f"remplie ({c.label})"
                self.supports.append(self.out.add(layer, claim, EvidenceClass.SUPPORTING, why, metric=metric))
                continue
            why = f"non remplie : {c.dimension} = {seen}"
            self.out.add(layer, claim, EvidenceClass.CONTRADICTING, why, metric=metric)
            self._major(Rule.CONDITION_NON_REMPLIE, engine, (f"{c.dimension} = {seen}",), f"{claim} {why}")

    def confirmations(self) -> None:
        for e in self.h.confirmations:
            claim, layer = f"confirmation {e.pattern}", layer_of_event(e.source, e.kind)
            observed = f"{e.source}/{e.kind}" not in _INTERPRETATIONS
            present, why = event_state(e, self.facts)
            if present:
                self.confirmed += 1
                metric = (e.pattern, True, ENGINE_FORMULAS[e.source])
                self.supports.append(
                    self.out.add(
                        layer, claim, EvidenceClass.SUPPORTING, why, metric=metric, observed_fact=observed
                    )
                )
            elif present is None:
                self.out.add(layer, claim, EvidenceClass.INSUFFICIENT, why, observed_fact=observed)
                self.unknown_confirmations.append(f"{claim} : {why}")
            else:
                self.out.add(layer, claim, EvidenceClass.NEUTRAL, why, observed_fact=observed)

    def invalidations(self) -> None:
        for inv in self.h.invalidations:
            if isinstance(inv, StateCondition):
                engine, layer = engine_of(inv.dimension), layer_of_state(inv.dimension)
                claim = f"invalidation {inv.label}"
                if self._unusable_state(inv.dimension, layer, claim):
                    continue
                seen = self.conditions[inv.dimension]
                if seen != inv.value:
                    self.out.add(
                        layer, claim, EvidenceClass.NEUTRAL, f"non observée ({inv.dimension} = {seen})"
                    )
                    continue
                items: tuple[str, ...] = (inv.label,)
                metric: tuple[str, str | bool, str] = (inv.dimension, seen, ENGINE_FORMULAS[engine])
            else:
                engine, layer = inv.source, layer_of_event(inv.source, inv.kind)
                claim = f"invalidation {inv.pattern}"
                present, why = event_state(inv, self.facts)
                if present is None:
                    self.out.add(layer, claim, EvidenceClass.INSUFFICIENT, why)
                    self.insufficient.append(f"{claim} : {why}")
                    continue
                if not present:
                    self.out.add(layer, claim, EvidenceClass.NEUTRAL, why)
                    continue
                items = tuple(sorted(t for t in self.facts.events if inv.matches(t)))
                metric = (inv.pattern, True, ENGINE_FORMULAS[engine])
            why = "observée : invalidation déclarée"
            self.out.add(layer, claim, EvidenceClass.CONTRADICTING, why, metric=metric)
            self._major(Rule.INVALIDATION, engine, items, f"{claim} observée")

    def _observation(
        self,
        layer: AnalysisLayer,
        claim: str,
        direction: Direction,
        metric: tuple[str, str | bool, str],
        *,
        observed: bool = True,
    ) -> bool:
        """An observation with a declared direction; True when it is contrary to the hypothesis."""
        if direction is self.d:
            why = f"supposée accompagner {_sens_fr(self.d)} {_ALIGNED}"
            self.supports.append(
                self.out.add(
                    layer, claim, EvidenceClass.SUPPORTING, why, metric=metric, observed_fact=observed
                )
            )
            return False
        why = f"supposée accompagner {_sens_fr(direction)}, contraire à l'hypothèse {_ALIGNED}"
        self.out.add(layer, claim, EvidenceClass.CONTRADICTING, why, metric=metric, observed_fact=observed)
        return True

    def observations(self) -> None:
        """Every other observation of the bar with a declared direction, then the disagreements."""
        declared = [
            *self.h.triggers,
            *self.h.confirmations,
            *(i for i in self.h.invalidations if isinstance(i, EventCondition)),
        ]
        declared_states = {
            c.dimension for c in (*self.h.conditions, *self.h.invalidations) if isinstance(c, StateCondition)
        }
        contrary: list[tuple[str, str]] = []
        for token in sorted(self.facts.events):
            direction = self.rules.event_direction(token)
            if direction is None or any(p.matches(token) for p in declared):
                continue
            source, kind, _ = _token_parts(token)
            layer = layer_of_event(source, kind)
            metric: tuple[str, str | bool, str] = (token, True, ENGINE_FORMULAS[source])
            observed = f"{source}/{kind}" not in _INTERPRETATIONS
            if self._observation(layer, f"observation {token}", direction, metric, observed=observed):
                contrary.append((source, token))
        for dimension in sorted(self.rules.states):
            if dimension in declared_states or state_problem(dimension, self.facts) is not None:
                continue
            value = self.conditions[dimension]
            direction = self.rules.state_direction(dimension, value)
            if direction is None:
                continue
            engine = engine_of(dimension)
            metric = (dimension, value, ENGINE_FORMULAS[engine])
            item = f"{dimension} = {value}"
            if self._observation(layer_of_state(dimension), f"observation {item}", direction, metric):
                contrary.append((engine, item))
        supporting = [e.claim for e in self.supports]
        options_side = any(e.layer in _OPTIONS_LAYERS for e in self.supports)
        for engine, item in contrary:
            rule = Rule.OPTIONS_CONTRE_FLUX if options_side and engine == "orderflow" else Rule.DESACCORD
            text = f"{item} contraire à l'hypothèse {DIRECTION_FR[self.d]}" + (
                f", alors que : {', '.join(supporting)}" if supporting else ""
            )
            severity = Severity.MAJEURE if engine in self.relied else Severity.MINEURE
            self.contradictions.append(
                (Contradiction(rule, frozenset({engine}), self.d, (item,), text), severity)
            )

    def market(self, checks: Sequence[Check]) -> None:
        """The market's own contradictions: major when they contradict a reading of an engine the hypothesis
        rests on, in its direction; unverifiable ones count as missing data for such a hypothesis."""
        for check in checks:
            concerned = bool(CONTRADICTED[check.rule] & self.relied)
            claim, layer = f"contrôle {check.rule.value}", _layer_of_rule(check.rule)
            if check.status is CheckStatus.NON_EVALUABLE:
                if concerned:
                    why = f"contradiction possible non vérifiable ({RULE_FR[check.rule]}) : {check.reason}"
                    self.out.add(AnalysisLayer.DATA_QUALITY, claim, EvidenceClass.INSUFFICIENT, why)
                    self.insufficient.append(why)
                continue
            for found in check.contradictions:
                relevant = concerned and found.against in (Direction.NONE, self.d)
                self.contradictions.append((found, Severity.MAJEURE if relevant else Severity.MINEURE))
                if relevant:
                    metric = (check.rule.value, " ; ".join(found.items), FORMULA_ID)
                    self.out.add(layer, claim, EvidenceClass.CONTRADICTING, found.text, metric=metric)
                    continue
                why = f"{found.text} ; " + (
                    "ne touche aucun moteur de l'hypothèse"
                    if not concerned
                    else f"contredit une lecture {DIRECTION_FR[found.against]}, pas le sens de l'hypothèse"
                )
                self.out.add(layer, claim, EvidenceClass.NEUTRAL, why)


def assess(
    hypothesis: Hypothesis, facts: BarFacts, rules: Rules, checks: Sequence[Check] | None = None
) -> Assessment:
    """Classify every piece of evidence of ``facts`` for ``hypothesis`` and give the verdict."""
    checks = tuple(market_checks(facts, rules) if checks is None else checks)
    a = _Assessor(hypothesis, facts, rules)
    a.bar()
    a.triggers()
    a.required_conditions()
    a.confirmations()
    a.invalidations()
    a.observations()
    a.market(checks)
    reasons, verdict = _verdict(
        hypothesis, a.contradictions, a.invalid, a.insufficient, a.unknown_confirmations, a.confirmed
    )
    return Assessment(
        hypothesis, facts, verdict, tuple(a.out.items), tuple(a.contradictions), checks, tuple(reasons)
    )


_OPTIONS_LAYERS: Final = frozenset(
    {AnalysisLayer.OPTIONS, AnalysisLayer.GAMMA_DYNAMICS, AnalysisLayer.GREEKS, AnalysisLayer.CROSS_MARKET}
)
_DATA_RULES: Final = frozenset({Rule.OPTIONS_PERIMEES, Rule.CORRESPONDANCE_REJETEE})


def _layer_of_rule(rule: Rule) -> AnalysisLayer:
    if rule in _DATA_RULES:
        return AnalysisLayer.DATA_QUALITY
    if rule is Rule.GAMMA_POSITIF_EXPANSION:
        return AnalysisLayer.GAMMA_DYNAMICS
    return AnalysisLayer.DOM if rule is Rule.PRESSION_SANS_REACTION else AnalysisLayer.ORDER_FLOW


def _verdict(
    hypothesis: Hypothesis,
    contradictions: Iterable[tuple[Contradiction, Severity]],
    invalid: Sequence[str],
    insufficient: Sequence[str],
    unknown_confirmations: Sequence[str],
    confirmed: int,
) -> tuple[list[str], Verdict]:
    major = [c for c, s in contradictions if s is Severity.MAJEURE]
    reasons = [f"données périmées ou rejetées : {why}" for why in invalid]
    reasons += [f"contradiction majeure ({RULE_FR[c.rule]}) : {c.text}" for c in major]
    reasons += [f"données insuffisantes : {why}" for why in insufficient]
    needed = hypothesis.min_confirmations
    short = confirmed < needed
    if short:
        reasons.append(f"confirmations : {confirmed} sur {needed} requise(s)")
        reasons += [f"confirmation inconnue : {why}" for why in unknown_confirmations]
    if invalid:
        return reasons, Verdict.INVALIDE
    if major:
        return reasons, Verdict.CONTRADICTOIRE
    if insufficient or (short and unknown_confirmations):
        return reasons, Verdict.DONNEES_INSUFFISANTES
    if short:
        return reasons, Verdict.CONFIRMATION_INSUFFISANTE
    reasons.append(
        f"aucune contradiction majeure, {confirmed} confirmation(s) sur {needed} requise(s) ; NON VALIDÉ "
        "STATISTIQUEMENT : rien ici ne dit que l'hypothèse est rentable"
    )
    return reasons, Verdict.SANS_CONTRADICTION_MAJEURE
