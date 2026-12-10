"""Comparison of confluences frozen before their evaluation, v1 (docs/formulas/confluences_v1.md).

A confluence is a set of conditions known at the close of a bar of the regular session (states of the engines,
events of the ES stream), with a side (ACHAT, VENTE), a horizon and an instrument. It is written with its
hypothesis and frozen BEFORE the days it is judged on: only the sessions after the day of its freeze count,
and only the first ``jours_evaluation`` of them, a number fixed at the freeze (no stopping when the result
looks good). Its rows are those of the fusion table with the same parameters fingerprint as at the freeze.

On those days, among the bars whose result at the horizon is complete:

* PRESENTE: every condition holds;
* ABSENTE: every condition is known and at least one does not;
* for each condition, when there are several, SANS that condition: every other one holds, that one is known
  and does not (ablation: what it adds to the others).

A bar where a condition is unknown (INDETERMINE, INDISPONIBLE, engine stopped, data incomplete for that kind
of event, event on degraded data) is in no group: nothing is filled in.

Statistic: difference of the mean net result per bar, after costs, on the side of the confluence, between
PRESENTE and each comparison group. The days are resampled with replacement (bootstrap by day): the bars of
one day overlap and are not independent, the days are taken as independent. One-sided p-value of "not
better". The confluence is better than all its comparisons only if each one says so (intersection-union
test): its p-value is the largest. The p-values of all the frozen confluences (those not testable count as 1)
are corrected together by Holm's method. Verdicts: EN_ATTENTE, ECHANTILLON_INSUFFISANT, NON_SUPERIEURE,
SUPERIEURE_HORS_ECHANTILLON: never "rentable". The mean net result is described apart, with its interval.

Pure: no clock is read; the draws come from a generator seeded by the settings and the confluence's seal.
"""

from __future__ import annotations

import random
import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Any, Final

from fluxes.config.models import ConfluenceSettings
from fluxes.core.canonical import canonical_hash
from fluxes.core.errors import ContractViolationError
from fluxes.core.time import format_ns_iso, parse_iso8601_to_ns
from fluxes.intelligence.fusion import (
    ACHAT,
    FUTURE_PREFIX,
    STREAM_SOURCES,
    UNKNOWN_VALUES,
    VENTE,
    FusionRow,
    data_need,
)

FORMULA_ID: Final = "confluences_v1"
SIDES: Final = (ACHAT, VENTE)
MAX_CONDITIONS: Final = 4
OK_QUALITY: Final = "OK"
ABSENT_GROUP: Final = "absente"
_ID: Final = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")
EXAMPLE_PREFIX: Final = "EXEMPLE"
"""Identifiers of the template (research/confluences_exemple.yaml): never frozen."""


class Verdict(StrEnum):
    EN_ATTENTE = "EN_ATTENTE"
    """Fewer sessions after the freeze than the number fixed at the freeze."""
    ECHANTILLON_INSUFFISANT = "ECHANTILLON_INSUFFISANT"
    """The fixed sessions are there, but the confluence or a comparison group is too rare in them."""
    NON_SUPERIEURE = "NON_SUPERIEURE"
    SUPERIEURE_HORS_ECHANTILLON = "SUPERIEURE_HORS_ECHANTILLON"
    """Better than its absence and than each of its conditions removed, out of sample, after correction for
    multiple tests. Not a profitability: the next step is the shadow mode."""


# ------------------------------------------------------------------------------------------- conditions
@dataclass(frozen=True, slots=True)
class RowView:
    """A row with its conditions as a mapping (read once): what every condition is tested on."""

    row: FusionRow
    conditions: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class StateCondition:
    dimension: str
    value: str

    @property
    def key(self) -> str:
        return f"etat:{self.dimension}"

    @property
    def label(self) -> str:
        return f"{self.dimension} = {self.value}"

    def to_dict(self) -> dict[str, str]:
        return {"dimension": self.dimension, "valeur": self.value}

    def test(self, view: RowView) -> bool | None:
        """True or False when the row's value is known, None when it is not."""
        value = view.conditions.get(self.dimension)
        if value is None or value in UNKNOWN_VALUES:
            return None
        return value == self.value


@dataclass(frozen=True, slots=True)
class EventCondition:
    source: str
    kind: str
    sens: str | None
    """None: whatever its sens (or without one)."""

    @property
    def pattern(self) -> str:
        return f"{self.source}/{self.kind}" + (f"/{self.sens}" if self.sens else "")

    @property
    def key(self) -> str:
        return f"evenement:{self.source}/{self.kind}/{self.sens or '*'}"

    @property
    def label(self) -> str:
        return f"événement {self.pattern}"

    def to_dict(self) -> dict[str, str]:
        return {"evenement": self.pattern}

    def matches(self, token: str) -> bool:
        source, _, rest = token.partition("/")
        kind, _, sens = rest.partition("/")
        return source == self.source and kind == self.kind and (self.sens is None or sens == self.sens)

    def test(self, view: RowView) -> bool | None:
        """Present when an event of quality OK matches; absent only when it could have been seen: engine
        running, the data its kind needs complete on the bar, no matching event on degraded data."""
        facts = view.row.facts
        if any(self.matches(t) for t in facts.events):
            return True
        if any(self.matches(t) for t in facts.degraded_events) or self.source in facts.stopped:
            return None
        need = data_need(self.source, self.kind)
        if need is None or not facts.complete.get(need, False):
            return None
        return False


Condition = StateCondition | EventCondition


def row_view(row: FusionRow) -> RowView:
    """The view the conditions are tested on (also read by the discovery engine: the same semantics)."""
    return RowView(row, dict(row.facts.conditions))


def parse_condition(raw: Any) -> Condition:
    if not isinstance(raw, Mapping):
        raise ValueError("une condition est soit « dimension » et « valeur », soit « evenement »")
    keys = set(raw)
    if keys == {"dimension", "valeur"}:
        return StateCondition(str(raw["dimension"]).strip(), str(raw["valeur"]).strip())
    if keys == {"evenement"}:
        parts = str(raw["evenement"]).strip().split("/")
        if len(parts) not in (2, 3) or not all(parts):
            raise ValueError(f"événement {raw['evenement']!r} : écrire source/GENRE ou source/GENRE/SENS")
        return EventCondition(parts[0], parts[1], parts[2] if len(parts) == 3 else None)
    raise ValueError(
        f"condition {dict(raw)!r} : clés attendues « dimension » et « valeur », ou « evenement »"
    )


# ------------------------------------------------------------------------------------------- confluences
@dataclass(frozen=True, slots=True)
class Confluence:
    confluence_id: str
    hypothesis: str
    """Why it should work, written before its evaluation."""
    instrument: str
    sens: str
    horizon: str
    conditions: tuple[Condition, ...]
    evaluation_days: int
    """Sessions after the freeze on which it is judged, fixed at the freeze."""

    def content(self) -> dict[str, Any]:
        return {
            "id": self.confluence_id,
            "hypothese": self.hypothesis,
            "instrument": self.instrument,
            "sens": self.sens,
            "horizon": self.horizon,
            "conditions": [c.to_dict() for c in self.conditions],
            "jours_evaluation": self.evaluation_days,
        }

    @property
    def content_digest(self) -> str:
        return canonical_hash(self.content())

    def describe(self) -> str:
        return " ET ".join(c.label for c in self.conditions)


def parse_confluence(raw: Any, default_days: int) -> Confluence:
    """A confluence as written in the candidates file (the field names are French)."""
    if not isinstance(raw, Mapping):
        raise ValueError("chaque confluence est un bloc de champs (id, hypothese, instrument, ...)")
    allowed = {"id", "hypothese", "instrument", "sens", "horizon", "conditions", "jours_evaluation"}
    unknown = sorted(set(raw) - allowed)
    if unknown:
        raise ValueError(f"champ(s) inconnu(s) : {', '.join(map(str, unknown))}")
    missing = [k for k in ("id", "hypothese", "instrument", "sens", "horizon", "conditions") if k not in raw]
    if missing:
        raise ValueError(f"champ(s) manquant(s) : {', '.join(missing)}")
    conditions = raw["conditions"]
    if not isinstance(conditions, list):
        raise ValueError("« conditions » est une liste")
    days = raw.get("jours_evaluation", default_days)
    if not isinstance(days, int) or isinstance(days, bool):
        raise ValueError("« jours_evaluation » est un nombre entier de séances")
    return Confluence(
        confluence_id=str(raw["id"]).strip(),
        hypothesis=" ".join(str(raw["hypothese"]).split()),
        instrument=str(raw["instrument"]).strip(),
        sens=str(raw["sens"]).strip(),
        horizon=str(raw["horizon"]).strip(),
        conditions=tuple(parse_condition(c) for c in conditions),
        evaluation_days=days,
    )


@dataclass(frozen=True, slots=True)
class Vocabulary:
    """What a confluence may refer to: the conditions of the common replay with every known value each can
    take, the kinds of event of the ES stream, the horizons and the instruments."""

    values: Mapping[str, frozenset[str]]
    """Per dimension, its known values (INDETERMINE and INDISPONIBLE are never conditions)."""
    event_kinds: Mapping[str, frozenset[str]]
    sens: Mapping[str, frozenset[str]]
    """Sides an event can carry, per ``source/KIND`` or else per ``source``."""
    horizons: tuple[str, ...]
    instruments: frozenset[str]


def problems(confluence: Confluence, vocabulary: Vocabulary, settings: ConfluenceSettings) -> list[str]:
    """Why ``confluence`` cannot be frozen (empty: it can)."""
    out: list[str] = []
    c = confluence
    if not _ID.match(c.confluence_id):
        out.append("identifiant : 1 à 40 lettres, chiffres, « - » ou « _ »")
    if c.confluence_id.upper().startswith(EXAMPLE_PREFIX):
        out.append(
            "identifiant d'exemple : un exemple ne se gèle pas ; écrivez votre hypothèse sous votre "
            "propre identifiant"
        )
    if not c.hypothesis:
        out.append("hypothèse vide : écrivez pourquoi elle devrait fonctionner, avant de l'évaluer")
    if c.instrument not in vocabulary.instruments:
        out.append(f"instrument {c.instrument!r} inconnu ({', '.join(sorted(vocabulary.instruments))})")
    if c.sens not in SIDES:
        out.append(f"sens {c.sens!r} : ACHAT ou VENTE")
    if c.horizon not in vocabulary.horizons:
        out.append(f"horizon {c.horizon!r} inconnu ({', '.join(vocabulary.horizons)})")
    if not settings.min_evaluation_days <= c.evaluation_days <= settings.max_evaluation_days:
        out.append(
            f"jours_evaluation {c.evaluation_days} : entre {settings.min_evaluation_days} et "
            f"{settings.max_evaluation_days} séances"
        )
    if not 1 <= len(c.conditions) <= MAX_CONDITIONS:
        out.append(f"{len(c.conditions)} condition(s) : de 1 à {MAX_CONDITIONS}")
    keys = [condition.key for condition in c.conditions]
    if len(set(keys)) != len(keys):
        out.append("deux conditions portent sur la même dimension ou le même événement")
    for condition in c.conditions:
        out.extend(condition_problems(condition, vocabulary))
    return out


def condition_problems(condition: Condition, vocabulary: Vocabulary) -> list[str]:
    if isinstance(condition, StateCondition):
        if condition.dimension.startswith(FUTURE_PREFIX) or condition.dimension.startswith("futur"):
            return [f"{condition.dimension} : un résultat futur n'est jamais une condition"]
        known = vocabulary.values.get(condition.dimension)
        if known is None:
            return [f"dimension {condition.dimension!r} inconnue du rejeu commun"]
        if condition.value in UNKNOWN_VALUES:
            return [f"{condition.label} : une valeur inconnue n'est pas une condition"]
        if condition.value not in known:
            choices = ", ".join(sorted(known - UNKNOWN_VALUES))
            return [f"{condition.label} : valeur impossible (valeurs possibles : {choices})"]
        return []
    if condition.source not in STREAM_SOURCES:
        return [
            f"{condition.label} : seuls les événements du flux ES ({', '.join(STREAM_SOURCES)}) sont des "
            "conditions en v1 ; le contexte options passe par les dimensions options_…"
        ]
    if condition.kind not in vocabulary.event_kinds.get(condition.source, frozenset()):
        return [f"{condition.label} : genre d'événement inconnu de {condition.source}"]
    if condition.sens is not None:
        allowed = vocabulary.sens.get(
            f"{condition.source}/{condition.kind}", vocabulary.sens.get(condition.source, frozenset())
        )
        if condition.sens not in allowed:
            choices = ", ".join(sorted(allowed)) or "aucun"
            return [f"{condition.label} : sens impossible pour ce genre (sens possibles : {choices})"]
    return []


@dataclass(frozen=True, slots=True)
class Frozen:
    confluence: Confluence
    frozen_ns: int
    frozen_day: date
    """New York date of the freeze: the sessions of the following days only are evaluated."""
    fingerprint: str
    """Parameters of the engines when it was frozen: only rows with the same fingerprint count."""
    previous: str = ""
    """Seal of the register's line before it ("" for the first): a line taken out of the register breaks
    the chain, and a confluence that failed cannot leave the correction for multiple tests unnoticed."""

    @property
    def seal(self) -> str:
        return canonical_hash(
            {
                "formule": FORMULA_ID,
                "confluence": self.confluence.content(),
                "gelee_ns": self.frozen_ns,
                "jour_du_gel": self.frozen_day.isoformat(),
                "empreinte": self.fingerprint,
                "precedent": self.previous,
            }
        )


def frozen_to_dict(frozen: Frozen) -> dict[str, Any]:
    return {
        "formule": FORMULA_ID,
        "confluence": frozen.confluence.content(),
        "gelee_utc": format_ns_iso(frozen.frozen_ns),
        "jour_du_gel": frozen.frozen_day.isoformat(),
        "empreinte": frozen.fingerprint,
        "precedent": frozen.previous,
        "sceau": frozen.seal,
    }


def frozen_from_dict(raw: Mapping[str, Any]) -> Frozen:
    """A line of the register, refused when its seal does not match its content (changed after the freeze)."""
    try:
        frozen = Frozen(
            parse_confluence(raw["confluence"], 0),
            parse_iso8601_to_ns(str(raw["gelee_utc"])),
            date.fromisoformat(str(raw["jour_du_gel"])),
            str(raw["empreinte"]),
            str(raw["precedent"]),
        )
        seal = str(raw["sceau"])
    except (KeyError, TypeError, ValueError, ContractViolationError) as exc:
        raise ValueError(f"ligne du registre illisible ({exc})") from exc
    if frozen.seal != seal:
        raise ValueError(
            f"{frozen.confluence.confluence_id} : modifiée après son gel (sceau différent) : refusée"
        )
    return frozen


def chain_problems(register: Sequence[Frozen]) -> list[str]:
    """Why the register's lines do not follow each other (empty: they do): each line names the seal of the
    one before it, the times of freeze never go back, an identifier is frozen once."""
    out: list[str] = []
    previous: Frozen | None = None
    seen: set[str] = set()
    for number, frozen in enumerate(register, start=1):
        name = frozen.confluence.confluence_id
        expected = "" if previous is None else previous.seal
        if frozen.previous != expected:
            out.append(
                f"ligne {number} ({name}) : ne suit pas la ligne précédente du registre (ligne retirée, "
                "déplacée ou ajoutée à la main)"
            )
        if previous is not None and frozen.frozen_ns < previous.frozen_ns:
            out.append(f"ligne {number} ({name}) : gelée avant la ligne précédente")
        if name in seen:
            out.append(f"ligne {number} : {name} déjà gelée plus haut dans le registre")
        seen.add(name)
        previous = frozen
    return out


# ------------------------------------------------------------------------------------------- evaluation
@dataclass(frozen=True, slots=True)
class GroupStats:
    n: int
    days: int
    mean: float | None


@dataclass(frozen=True, slots=True)
class Comparison:
    name: str
    """``absente``, or ``sans <condition>``."""
    group: GroupStats
    difference: float | None
    """Mean of PRESENTE minus mean of the group, in dollars per bar and contract."""
    p_value: float | None
    days_compared: int
    """Days where both groups have bars."""
    days_better: int
    """Of those, days where the confluence's mean is above the group's."""


@dataclass(frozen=True, slots=True)
class Evaluation:
    frozen: Frozen
    verdict: Verdict
    reasons: tuple[str, ...]
    days: tuple[date, ...]
    """Sessions evaluated (at most ``evaluation_days``, the first after the freeze)."""
    later_days: int
    """Eligible sessions after the window: never used for this verdict."""
    excluded: Mapping[str, int]
    present: GroupStats
    interval: tuple[float, float] | None
    """Bootstrap-by-day interval of the mean net result of PRESENTE (confidence of the settings)."""
    comparisons: tuple[Comparison, ...]
    p_value: float | None
    """Largest of the comparisons' p-values (intersection-union)."""
    adjusted_p: float | None
    """Holm-corrected over every frozen confluence of the register."""
    family: int


def one_contract(rows: Iterable[FusionRow]) -> dict[tuple[str, date], str]:
    """Per instrument and day, the contract with the most rows (two contracts of one root the same day, at a
    roll, describe one market: one is kept, the same for every confluence and configuration)."""
    counts: Counter[tuple[str, date, str]] = Counter(
        (r.facts.instrument, r.facts.day, r.facts.symbol) for r in rows
    )
    chosen: dict[tuple[str, date], str] = {}
    for (instrument, day, symbol), n in sorted(counts.items(), key=lambda kv: (kv[0], -kv[1])):
        best = chosen.get((instrument, day))
        if best is None or n > counts[(instrument, day, best)]:
            chosen[(instrument, day)] = symbol
    return chosen


def evaluate(
    register: Sequence[Frozen], rows: Sequence[FusionRow], settings: ConfluenceSettings
) -> list[Evaluation]:
    views = [RowView(r, dict(r.facts.conditions)) for r in rows]
    chosen = one_contract(v.row for v in views)
    partial = [_evaluate(f, views, chosen, settings) for f in register]
    tested = [e.p_value for e in partial]
    adjusted = holm([1.0 if p is None else p for p in tested])
    out: list[Evaluation] = []
    for evaluation, p, adj in zip(partial, tested, adjusted, strict=True):
        if p is None:
            out.append(evaluation)
            continue
        verdict = Verdict.SUPERIEURE_HORS_ECHANTILLON if adj <= settings.alpha else Verdict.NON_SUPERIEURE
        out.append(
            Evaluation(
                evaluation.frozen,
                verdict,
                evaluation.reasons,
                evaluation.days,
                evaluation.later_days,
                evaluation.excluded,
                evaluation.present,
                evaluation.interval,
                evaluation.comparisons,
                p,
                adj,
                len(register),
            )
        )
    return out


def holm(p_values: Sequence[float]) -> list[float]:
    """Holm's step-down adjustment: valid whatever the dependence between the tests."""
    m = len(p_values)
    order = sorted(range(m), key=lambda i: p_values[i])
    adjusted = [1.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p_values[i]))
        adjusted[i] = running
    return adjusted


def _groups(conditions: Sequence[Condition]) -> list[str]:
    names = [ABSENT_GROUP]
    if len(conditions) > 1:
        names += [f"sans {c.label}" for c in conditions]
    return names


def _membership(tests: Sequence[bool | None]) -> tuple[bool, list[bool]] | None:
    """(present, member of each comparison group), None when a condition is unknown (no group)."""
    if any(t is None for t in tests):
        return None
    if all(tests):
        return True, [False] * (1 + (len(tests) if len(tests) > 1 else 0))
    member = [True]  # absent: every condition known, one at least false
    if len(tests) > 1:
        member += [
            not tests[j] and all(tests[i] for i in range(len(tests)) if i != j) for j in range(len(tests))
        ]
    return False, member


def _evaluate(
    frozen: Frozen,
    views: Sequence[RowView],
    chosen: Mapping[tuple[str, date], str],
    settings: ConfluenceSettings,
) -> Evaluation:
    c = frozen.confluence
    excluded: Counter[str] = Counter()
    eligible: list[tuple[date, float, tuple[bool | None, ...]]] = []
    for view in views:
        f = view.row.facts
        if f.instrument != c.instrument:
            continue
        if f.symbol != chosen[(f.instrument, f.day)]:
            excluded["autre contrat du même instrument le même jour"] += 1
        elif f.day <= frozen.frozen_day:
            excluded["séance du gel ou antérieure"] += 1
        elif f.fingerprint != frozen.fingerprint:
            excluded["paramètres des moteurs différents de ceux du gel"] += 1
        elif settings.ok_bars_only and f.bar_quality != OK_QUALITY:
            excluded["barre de qualité autre que OK"] += 1
        else:
            cell = view.row.futures.get(c.horizon)
            net = None if cell is None else cell.net(c.sens)
            if net is None:
                excluded[f"résultat incomplet ou absent à {c.horizon}"] += 1
            else:
                eligible.append((f.day, float(net), tuple(cond.test(view) for cond in c.conditions)))
    all_days = sorted({day for day, _, _ in eligible})
    days = all_days[: c.evaluation_days]
    window = set(days)
    names = _groups(c.conditions)
    index = {day: i for i, day in enumerate(days)}
    present_sum = [0.0] * len(days)
    present_n = [0] * len(days)
    group_sum = [[0.0] * len(days) for _ in names]
    group_n = [[0] * len(days) for _ in names]
    for day, value, tests in eligible:
        if day not in window:
            continue
        membership = _membership(tests)
        if membership is None:
            excluded[
                "condition inconnue à cette barre (indéterminée, moteur arrêté, données incomplètes)"
            ] += 1
            continue
        i = index[day]
        is_present, member = membership
        if is_present:
            present_sum[i] += value
            present_n[i] += 1
        for g, inside in enumerate(member):
            if inside:
                group_sum[g][i] += value
                group_n[g][i] += 1
    present = group_stats(present_sum, present_n)
    groups = [group_stats(group_sum[g], group_n[g]) for g in range(len(names))]
    later = len(all_days) - len(days)
    base = {
        "frozen": frozen,
        "days": tuple(days),
        "later_days": later,
        "excluded": dict(excluded),
        "present": present,
    }
    if len(days) < c.evaluation_days:
        return _without_test(
            base,
            Verdict.EN_ATTENTE,
            (f"{len(days)} séance(s) évaluable(s) après le gel sur les {c.evaluation_days} fixées au gel",),
            names,
            groups,
            present_sum,
            present_n,
            group_sum,
            group_n,
        )
    reasons: list[str] = []
    if present.n < settings.min_present:
        reasons.append(f"présente {present.n} fois (minimum {settings.min_present})")
    if present.days < settings.min_present_days:
        reasons.append(f"présente sur {present.days} séance(s) (minimum {settings.min_present_days})")
    for name, stats in zip(names, groups, strict=True):
        if stats.n < settings.min_compared:
            reasons.append(f"groupe {name} : {stats.n} barre(s) (minimum {settings.min_compared})")
    if reasons:
        return _without_test(
            base,
            Verdict.ECHANTILLON_INSUFFISANT,
            tuple(reasons),
            names,
            groups,
            present_sum,
            present_n,
            group_sum,
            group_n,
        )
    rng = random.Random(f"{settings.seed}|{frozen.seal}")  # noqa: S311 - statistics, reproducible by design
    observed: list[float] = []
    for stats in groups:
        if present.mean is None or stats.mean is None:  # excluded by the minimums just checked
            raise ContractViolationError("moyenne absente malgré les minimums d'échantillon")
        observed.append(present.mean - stats.mean)
    exceed = [0] * len(names)
    means: list[float] = []
    count = len(days)
    for _ in range(settings.replicates):
        drawn = Counter(rng.randrange(count) for _ in range(count))
        n_p = sum(present_n[i] * k for i, k in drawn.items())
        mean_p = sum(present_sum[i] * k for i, k in drawn.items()) / n_p if n_p else None
        if mean_p is not None:
            means.append(mean_p)
        for g in range(len(names)):
            n_g = sum(group_n[g][i] * k for i, k in drawn.items())
            if mean_p is None or n_g == 0:
                exceed[g] += 1  # undefined draw: counted against the confluence (conservative)
                continue
            difference = mean_p - sum(group_sum[g][i] * k for i, k in drawn.items()) / n_g
            if difference - observed[g] >= observed[g]:
                exceed[g] += 1
    p_values = [(1 + e) / (settings.replicates + 1) for e in exceed]
    comparisons = tuple(
        compare_groups(name, stats, present, p, present_sum, present_n, group_sum[g], group_n[g])
        for g, (name, stats, p) in enumerate(zip(names, groups, p_values, strict=True))
    )
    return Evaluation(
        frozen,
        Verdict.NON_SUPERIEURE,
        (),
        tuple(days),
        later,
        dict(excluded),
        present,
        percentile_interval(means, settings.confidence),
        comparisons,
        max(p_values),
        None,
        0,
    )


def _without_test(
    base: Mapping[str, Any],
    verdict: Verdict,
    reasons: tuple[str, ...],
    names: Sequence[str],
    groups: Sequence[GroupStats],
    present_sum: Sequence[float],
    present_n: Sequence[int],
    group_sum: Sequence[Sequence[float]],
    group_n: Sequence[Sequence[int]],
) -> Evaluation:
    present: GroupStats = base["present"]
    comparisons = tuple(
        compare_groups(name, stats, present, None, present_sum, present_n, group_sum[g], group_n[g])
        for g, (name, stats) in enumerate(zip(names, groups, strict=True))
    )
    return Evaluation(
        base["frozen"],
        verdict,
        reasons,
        base["days"],
        base["later_days"],
        base["excluded"],
        present,
        None,
        comparisons,
        None,
        None,
        0,
    )


def group_stats(sums: Sequence[float], counts: Sequence[int]) -> GroupStats:
    n = sum(counts)
    return GroupStats(n, sum(1 for k in counts if k), sum(sums) / n if n else None)


def compare_groups(
    name: str,
    stats: GroupStats,
    present: GroupStats,
    p_value: float | None,
    present_sum: Sequence[float],
    present_n: Sequence[int],
    group_sum: Sequence[float],
    group_n: Sequence[int],
) -> Comparison:
    both = [i for i in range(len(present_n)) if present_n[i] and group_n[i]]
    better = sum(1 for i in both if present_sum[i] / present_n[i] > group_sum[i] / group_n[i])
    difference = None if present.mean is None or stats.mean is None else present.mean - stats.mean
    return Comparison(name, stats, difference, p_value, len(both), better)


def percentile_interval(values: Sequence[float], confidence: float) -> tuple[float, float] | None:
    """Percentile interval (nearest rank) of the bootstrap means."""
    if not values:
        return None
    ordered = sorted(values)
    tail = (1.0 - confidence) / 2.0
    low = ordered[max(0, int(tail * len(ordered)))]
    high = ordered[min(len(ordered) - 1, int((1.0 - tail) * len(ordered)))]
    return low, high
