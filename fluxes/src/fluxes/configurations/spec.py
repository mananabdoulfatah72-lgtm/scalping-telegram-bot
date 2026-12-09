"""Research specs of the configurations v1 (docs/formulas/configurations_v1.md, sections 2 and 3).

One YAML file per version, ``research/specs/<ID>/v<N>.yaml``, written before the sessions that judge it. For
each direction (``achat``, ``vente``) a spec states:

* its context: states at the close of the trigger's bar (``contexte``, all of them), and states seen at the
  close of one bar at least of its window (``contexte_recent``, one of them);
* its triggers: events of the ES stream on the bar, one is enough;
* its confirmations: events on one of the ``fenetre_barres`` last bars (the trigger's included), a number of
  them required;
* its invalidations: states or events on the trigger's bar that make the hypothesis false.

It also states (chapter 12) its hypothesis, inputs, data, horizons judged, control, exit methods, quality
criteria, test and validation sets, results and known limits, and the parameters of the engines it was
written for (fingerprint of the fusion table, bar duration). Its seal is the hash of its content: a published
spec never changes, a new version is a new file. Pure: no file is read here.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, Final

from fluxes.config.models import ConfigurationSettings
from fluxes.contradictions.engine import Rules
from fluxes.core.canonical import canonical_hash
from fluxes.core.enums import Direction
from fluxes.validation.confluences import (
    Condition,
    EventCondition,
    StateCondition,
    Vocabulary,
    condition_problems,
    parse_condition,
)

FORMULA_ID: Final = "configurations_v1"
SIDES: Final[Mapping[str, Direction]] = {"achat": Direction.LONG, "vente": Direction.SHORT}
FAMILIES: Final = frozenset("ABCDEF")
_ID: Final = re.compile(r"^[A-F][0-9]?$")
_FINGERPRINT: Final = re.compile(r"^[0-9a-f]{16}$")
_DAY_S: Final = 86_400
_TOP: Final = (
    "formule",
    "id",
    "version",
    "famille",
    "titre",
    "ecrite_le",
    "hypothese",
    "entrees",
    "donnees_requises",
    "signal",
    "instrument",
    "barre_secondes",
    "empreinte_moteurs",
    "horizons_juges",
    "controle",
    "jours_evaluation",
    "achat",
    "vente",
    "sortie",
    "qualite",
    "jeu_de_test",
    "jeu_de_validation",
    "resultats",
    "limites",
)
_OPTIONAL: Final = frozenset({"controle", "achat", "vente"})
_BLOCK: Final = (
    "contexte",
    "contexte_recent",
    "declencheurs",
    "confirmations",
    "fenetre_barres",
    "invalidations",
)
_EXIT: Final = ("entree", "stop", "objectif")


@dataclass(frozen=True, slots=True)
class Block:
    """What a spec states for one direction."""

    side: str
    """``achat`` or ``vente``."""
    direction: Direction
    context: tuple[StateCondition, ...]
    """At the close of the trigger's bar: all of them."""
    recent: tuple[StateCondition, ...]
    """At the close of one bar of the window at least: one of them."""
    triggers: tuple[EventCondition, ...]
    confirmations: tuple[EventCondition, ...]
    required: int
    window: int
    """Bars where a confirmation (or a recent context) may be seen: the trigger's and the ones before it."""
    invalidations: tuple[Condition, ...]

    def content(self) -> dict[str, Any]:
        return {
            "contexte": [c.to_dict() for c in self.context],
            "contexte_recent": [c.to_dict() for c in self.recent],
            "declencheurs": [t.pattern for t in self.triggers],
            "confirmations": {
                "requises": self.required,
                "evenements": [c.pattern for c in self.confirmations],
            },
            "fenetre_barres": self.window,
            "invalidations": [
                i.to_dict() if isinstance(i, StateCondition) else i.pattern for i in self.invalidations
            ],
        }


@dataclass(frozen=True, slots=True)
class Exit:
    entry: str
    stop: str
    target: str


@dataclass(frozen=True, slots=True)
class Spec:
    config_id: str
    version: int
    family: str
    title: str
    written: date
    """New York date it was written: only the sessions after it are judged."""
    hypothesis: str
    inputs: tuple[str, ...]
    data: tuple[str, ...]
    signal: str
    """Futures root whose rows give the signal (ES: its order flow is the deepest)."""
    instrument: str
    """Futures root of the position: the results are computed with its costs."""
    bar_seconds: int
    fingerprint: str
    """Parameters of the engines it was written for: only rows of the fusion table with it are read."""
    horizons: tuple[str, ...]
    """Horizons judged out of sample; every horizon is described."""
    control: str | None
    """Identifier of the spec it must also beat (chapter 6: the order flow alone is the control group)."""
    evaluation_days: int
    blocks: tuple[Block, ...]
    exit: Exit
    quality: tuple[str, ...]
    test_set: str
    validation_set: str
    results: str
    limits: tuple[str, ...]

    @property
    def name(self) -> str:
        return f"{self.config_id}-v{self.version}"

    def content(self) -> dict[str, Any]:
        return {
            "id": self.config_id,
            "version": self.version,
            "famille": self.family,
            "titre": self.title,
            "ecrite_le": self.written.isoformat(),
            "hypothese": self.hypothesis,
            "entrees": list(self.inputs),
            "donnees_requises": list(self.data),
            "signal": self.signal,
            "instrument": self.instrument,
            "barre_secondes": self.bar_seconds,
            "empreinte_moteurs": self.fingerprint,
            "horizons_juges": list(self.horizons),
            "controle": self.control,
            "jours_evaluation": self.evaluation_days,
            **{block.side: block.content() for block in self.blocks},
            "sortie": {"entree": self.exit.entry, "stop": self.exit.stop, "objectif": self.exit.target},
            "qualite": list(self.quality),
            "jeu_de_test": self.test_set,
            "jeu_de_validation": self.validation_set,
            "resultats": self.results,
            "limites": list(self.limits),
        }

    @property
    def seal(self) -> str:
        """Hash of its content: a spec changed after it was written no longer has its seal."""
        return canonical_hash({"formule": FORMULA_ID, "fiche": self.content()})


# ------------------------------------------------------------------------------------------------ parsing
def _text(raw: Mapping[str, Any], key: str) -> str:
    return " ".join(str(raw[key]).split())


def _texts(raw: Mapping[str, Any], key: str) -> tuple[str, ...]:
    value = raw[key]
    if not isinstance(value, list) or not value:
        raise ValueError(f"« {key} » est une liste non vide")
    return tuple(" ".join(str(item).split()) for item in value)


def _integer(raw: Mapping[str, Any], key: str) -> int:
    value = raw[key]
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"« {key} » est un nombre entier")
    return value


def _event(raw: Any, what: str) -> EventCondition:
    if not isinstance(raw, str):
        raise ValueError(f"{what} : écrire source/GENRE/SENS")
    condition = parse_condition({"evenement": raw})
    if not isinstance(condition, EventCondition):  # parse_condition gives an event for « evenement »
        raise ValueError(f"{what} : {raw!r} n'est pas un événement")
    return condition


def _state(raw: Any, what: str) -> StateCondition:
    if not isinstance(raw, Mapping):
        raise ValueError(f"{what} : écrire « dimension » et « valeur »")
    condition = parse_condition(raw)
    if not isinstance(condition, StateCondition):
        raise ValueError(f"{what} : {dict(raw)!r} n'est pas une condition d'état")
    return condition


def _list(raw: Mapping[str, Any], key: str, side: str) -> list[Any]:
    value = raw.get(key, [])
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"{side}.{key} est une liste")
    return value


def _block(side: str, raw: Any) -> Block:
    if not isinstance(raw, Mapping):
        raise ValueError(f"« {side} » est un bloc de champs ({', '.join(_BLOCK)})")
    unknown = sorted(set(raw) - set(_BLOCK))
    if unknown:
        raise ValueError(f"{side} : champ(s) inconnu(s) : {', '.join(map(str, unknown))}")
    missing = [k for k in ("declencheurs", "confirmations", "fenetre_barres") if k not in raw]
    if missing:
        raise ValueError(f"{side} : champ(s) manquant(s) : {', '.join(missing)}")
    confirmations = raw["confirmations"]
    if not isinstance(confirmations, Mapping) or set(confirmations) != {"requises", "evenements"}:
        raise ValueError(f"{side}.confirmations : écrire « requises » et « evenements »")
    events = confirmations["evenements"] or []
    if not isinstance(events, list):
        raise ValueError(f"{side}.confirmations.evenements est une liste")
    invalidations: list[Condition] = []
    for item in _list(raw, "invalidations", side):
        what = f"{side}.invalidations"
        invalidations.append(_event(item, what) if isinstance(item, str) else _state(item, what))
    return Block(
        side=side,
        direction=SIDES[side],
        context=tuple(_state(c, f"{side}.contexte") for c in _list(raw, "contexte", side)),
        recent=tuple(_state(c, f"{side}.contexte_recent") for c in _list(raw, "contexte_recent", side)),
        triggers=tuple(_event(t, f"{side}.declencheurs") for t in _list(raw, "declencheurs", side)),
        confirmations=tuple(_event(c, f"{side}.confirmations") for c in events),
        required=_integer(confirmations, "requises"),
        window=_integer(raw, "fenetre_barres"),
        invalidations=tuple(invalidations),
    )


def parse_spec(raw: Any) -> Spec:
    """A spec as written in its YAML file (the field names are French); ValueError says what is wrong."""
    if not isinstance(raw, Mapping):
        raise ValueError("une fiche est un bloc de champs (formule, id, version, ...)")
    unknown = sorted(set(raw) - set(_TOP))
    if unknown:
        raise ValueError(f"champ(s) inconnu(s) : {', '.join(map(str, unknown))}")
    missing = [k for k in _TOP if k not in raw and k not in _OPTIONAL]
    if missing:
        raise ValueError(f"champ(s) manquant(s) : {', '.join(missing)}")
    if raw["formule"] != FORMULA_ID:
        raise ValueError(f"formule {raw['formule']!r} : seule {FORMULA_ID} est connue")
    blocks = tuple(_block(side, raw[side]) for side in SIDES if raw.get(side) is not None)
    exit_raw = raw["sortie"]
    if not isinstance(exit_raw, Mapping) or set(exit_raw) != set(_EXIT):
        raise ValueError(f"« sortie » : écrire {', '.join(_EXIT)}")
    horizons = raw["horizons_juges"]
    if not isinstance(horizons, list):
        raise ValueError("« horizons_juges » est une liste")
    try:
        written = date.fromisoformat(str(raw["ecrite_le"]))
    except ValueError as exc:
        raise ValueError(f"ecrite_le {raw['ecrite_le']!r} : date AAAA-MM-JJ (New York)") from exc
    control = raw.get("controle")
    return Spec(
        config_id=str(raw["id"]).strip(),
        version=_integer(raw, "version"),
        family=str(raw["famille"]).strip(),
        title=_text(raw, "titre"),
        written=written,
        hypothesis=_text(raw, "hypothese"),
        inputs=_texts(raw, "entrees"),
        data=_texts(raw, "donnees_requises"),
        signal=str(raw["signal"]).strip(),
        instrument=str(raw["instrument"]).strip(),
        bar_seconds=_integer(raw, "barre_secondes"),
        fingerprint=str(raw["empreinte_moteurs"]).strip(),
        horizons=tuple(str(h).strip() for h in horizons),
        control=None if control is None else str(control).strip(),
        evaluation_days=_integer(raw, "jours_evaluation"),
        blocks=blocks,
        exit=Exit(*(" ".join(str(exit_raw[k]).split()) for k in _EXIT)),
        quality=_texts(raw, "qualite"),
        test_set=_text(raw, "jeu_de_test"),
        validation_set=_text(raw, "jeu_de_validation"),
        results=_text(raw, "resultats"),
        limits=_texts(raw, "limites"),
    )


# ------------------------------------------------------------------------------------------------ checks
def problems(spec: Spec, vocabulary: Vocabulary, settings: ConfigurationSettings, rules: Rules) -> list[str]:
    """Why ``spec`` cannot be evaluated (empty: it can)."""
    out: list[str] = []
    s = spec
    if not _ID.match(s.config_id):
        out.append(f"identifiant {s.config_id!r} : une lettre de A à F, éventuellement suivie d'un chiffre")
    elif s.family != s.config_id[0]:
        out.append(f"famille {s.family!r} : celle de l'identifiant ({s.config_id[0]})")
    if s.version < 1:
        out.append("version : 1 ou plus")
    if not s.title or not s.hypothesis:
        out.append("titre et hypothèse obligatoires : écrivez pourquoi elle devrait fonctionner, avant")
    for root, what in ((s.signal, "signal"), (s.instrument, "instrument")):
        if root not in vocabulary.instruments:
            out.append(f"{what} {root!r} inconnu ({', '.join(sorted(vocabulary.instruments))})")
    if s.bar_seconds <= 0 or _DAY_S % s.bar_seconds:
        out.append(f"barre_secondes {s.bar_seconds} : doit diviser exactement une journée")
    if not _FINGERPRINT.match(s.fingerprint):
        out.append("empreinte_moteurs : 16 caractères hexadécimaux (empreinte de la table de fusion)")
    if not 1 <= len(s.horizons) <= settings.max_judged_horizons:
        out.append(f"{len(s.horizons)} horizon(s) jugé(s) : de 1 à {settings.max_judged_horizons}")
    if len(set(s.horizons)) != len(s.horizons):
        out.append("un horizon jugé deux fois")
    out += [
        f"horizon {h!r} inconnu ({', '.join(vocabulary.horizons)})"
        for h in s.horizons
        if h not in vocabulary.horizons
    ]
    if s.control == s.config_id:
        out.append("une fiche n'est pas son propre contrôle")
    if not settings.min_evaluation_days <= s.evaluation_days <= settings.max_evaluation_days:
        out.append(
            f"jours_evaluation {s.evaluation_days} : entre {settings.min_evaluation_days} et "
            f"{settings.max_evaluation_days} séances"
        )
    if not s.blocks:
        out.append("ni « achat » ni « vente » : au moins un sens")
    for block in s.blocks:
        out += [f"{block.side} : {p}" for p in _block_problems(block, vocabulary, settings, rules)]
    return out


def _block_problems(
    block: Block, vocabulary: Vocabulary, settings: ConfigurationSettings, rules: Rules
) -> list[str]:
    out: list[str] = []
    if not block.triggers:
        out.append("aucun déclencheur")
    if not 1 <= block.window <= settings.max_window_bars:
        out.append(f"fenetre_barres {block.window} : de 1 à {settings.max_window_bars}")
    if not 0 <= block.required <= len(block.confirmations):
        out.append(f"confirmations requises {block.required} : de 0 à {len(block.confirmations)}")
    for condition in (
        *block.context,
        *block.recent,
        *block.triggers,
        *block.confirmations,
        *block.invalidations,
    ):
        out += condition_problems(condition, vocabulary)
    out += [f"déclencheur {t.pattern} : sens obligatoire" for t in block.triggers if t.sens is None]
    out += [f"confirmation {c.pattern} : sens obligatoire" for c in block.confirmations if c.sens is None]
    keys = [c.key for c in (*block.context, *block.recent)]
    if len(set(keys)) != len(keys):
        out.append("deux conditions de contexte portent sur la même dimension")
    events = [
        e.pattern
        for e in (*block.triggers, *block.confirmations, *block.invalidations)
        if isinstance(e, EventCondition)
    ]
    doubled = sorted({p for p in events if events.count(p) > 1})
    out += [f"{p} : à la fois déclencheur, confirmation ou invalidation, ou écrit deux fois" for p in doubled]
    out += _alignment_problems(block, rules)
    return out


def _alignment_problems(block: Block, rules: Rules) -> list[str]:
    """Triggers and confirmations may not be declared (config/contradictions.yaml) to go with the other way;
    an invalidation may not be declared to go with the spec's own way."""
    out: list[str] = []
    for what, items, contrary in (
        ("déclencheur", block.triggers, True),
        ("confirmation", block.confirmations, True),
        ("invalidation", [i for i in block.invalidations if isinstance(i, EventCondition)], False),
    ):
        for item in items:
            if item.sens is None:
                continue
            direction = rules.event_direction(item.pattern)
            if direction is None:
                continue
            if contrary and direction is not block.direction:
                out.append(
                    f"{what} {item.pattern} : supposé accompagner l'autre sens (config/contradictions.yaml)"
                )
            if not contrary and direction is block.direction:
                out.append(
                    f"{what} {item.pattern} : supposée accompagner le sens de la fiche "
                    "(config/contradictions.yaml)"
                )
    return out


def control_of(spec: Spec, specs: Sequence[Spec]) -> Spec | None:
    """The spec ``spec`` must also beat: the last version of its control written on or before the day
    ``spec`` was written (a version written later never changes the judgement of an earlier spec)."""
    if spec.control is None:
        return None
    written = [s for s in specs if s.config_id == spec.control and s.written <= spec.written]
    return max(written, key=lambda s: s.version, default=None)


def set_problems(specs: Sequence[Spec]) -> dict[str, list[str]]:
    """Problems between specs, by spec name: a version given twice, a control that is no spec written on or
    before it, or whose results are in another instrument."""
    out: dict[str, list[str]] = {}
    names = [s.name for s in specs]
    for spec in specs:
        found: list[str] = []
        if names.count(spec.name) > 1:
            found.append("deux fiches de même identifiant et de même version")
        if spec.control is not None:
            control = control_of(spec, specs)
            if control is None:
                found.append(
                    f"contrôle {spec.control} : aucune fiche acceptée écrite au plus tard le "
                    f"{spec.written.isoformat()}"
                )
            elif control.instrument != spec.instrument:
                found.append(
                    f"contrôle {control.name} : positions en {control.instrument}, celles de la fiche en "
                    f"{spec.instrument} (résultats non comparables)"
                )
        if found:
            out[spec.name] = found
    return out
