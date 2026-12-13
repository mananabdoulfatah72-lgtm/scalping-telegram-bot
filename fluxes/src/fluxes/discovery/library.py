"""Validation and library of the discovery engine v1 (docs/formulas/decouverte_v1.md §6 and §7).

Validation: the rules the search kept are judged on the sessions of validation, never seen by the search,
by the very protocol of the frozen confluences (``fluxes.validation.confluences.evaluate``): PRESENTE against
ABSENTE and against each literal left out, bootstrap by session, Holm's correction over the rules sent. A
rule that passes is a CANDIDATE, not a strategy: its test is made of the sessions after its freeze (fluxes
confluences geler), then the shadow mode.

Library: an append-only JSON-lines file, each line sealed with the seal of the line before it: a run and its
candidates are never rewritten, a line taken out or changed is seen.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Final

import numpy as np
import yaml

from fluxes.config.models import ConfluenceSettings, DiscoverySettings
from fluxes.core.canonical import canonical_hash
from fluxes.core.time import NS_PER_S
from fluxes.discovery.dataset import SIDES, Observations, Split
from fluxes.discovery.search import SCORE_METHOD, Cell, RuleStats, SearchResult
from fluxes.intelligence.fusion import FusionRow
from fluxes.validation.confluences import Confluence, Evaluation, Frozen, Verdict, evaluate

FORMULA_ID: Final = "decouverte_v1"
VALIDATED: Final = "VALIDEE"
"""Better than ABSENTE and than each literal left out on the sessions of validation, after Holm, with a
positive mean net result after costs there."""
REJECTED: Final = "REJETEE"
INSUFFICIENT: Final = "ECHANTILLON_INSUFFISANT"
WAITING: Final = "EN_ATTENTE"
EXPLORATORY: Final = "EXPLORATOIRE"
"""Found by the search, not judged: too few sessions of validation."""
_STATUS: Final[Mapping[Verdict, str]] = {
    Verdict.SUPERIEURE_HORS_ECHANTILLON: VALIDATED,
    Verdict.NON_SUPERIEURE: REJECTED,
    Verdict.ECHANTILLON_INSUFFISANT: INSUFFICIENT,
    Verdict.EN_ATTENTE: WAITING,
}
LIBRARY_FILE: Final = "bibliotheque.jsonl"
MAX_DAYS: Final = 250
"""Sessions of validation read at most (the bound of the protocol of the confluences)."""


class LibraryError(ValueError):
    """The library cannot be appended to (its chain is broken): nothing is written."""


@dataclass(frozen=True, slots=True)
class Candidate:
    number: int
    stats: RuleStats
    confluence: Confluence
    evaluation: Evaluation | None
    """None when the validation could not be made (too few sessions)."""
    status: str
    note: str = ""
    """Why it was not judged (EXPLORATOIRE)."""


def run_id(obs: Observations, settings: DiscoverySettings) -> str:
    """The same data with the same conventions give the same run (its validation draws included): running
    it again changes nothing, and a verdict cannot be drawn again until it pleases."""
    return canonical_hash(
        {
            "formule": FORMULA_ID,
            "score": SCORE_METHOD,
            "donnees": obs.digest,
            "parametres": settings.search_conventions(),
        }
    )[:12]


def candidate_id(run: str, number: int) -> str:
    """Accepted as a confluence id (letters, digits, - and _; at most 40 characters)."""
    return f"DEC-{run[:8]}-{number:02d}"


def _money(value: float) -> str:
    return f"{value:+.2f} $"


def hypothesis(obs: Observations, stats: RuleStats, run: str) -> str:
    rule = stats.rule
    conditions = " ET ".join(obs.literals[i].label for i in rule.literals)
    return (
        f"Générée par la découverte {run} ({FORMULA_ID}) : {conditions} ; {SIDES[rule.side]} à "
        f"{obs.horizons[rule.horizon]}. Exploration : {_money(stats.present_mean)} par barre et contrat "
        f"après coûts sur {stats.present_n} barres ({stats.present_days} séances), contre "
        f"{_money(stats.absent_mean)} en son absence. Une hypothèse, jamais un signal : jugée sur des "
        "séances tenues à l'écart, puis sur les séances après son gel."
    )


def confluence_of(obs: Observations, stats: RuleStats, run: str, number: int, days: int) -> Confluence:
    rule = stats.rule
    return Confluence(
        confluence_id=candidate_id(run, number),
        hypothesis=hypothesis(obs, stats, run),
        instrument=obs.instrument,
        sens=SIDES[rule.side],
        horizon=obs.horizons[rule.horizon],
        conditions=tuple(obs.literals[i].condition for i in rule.literals),
        evaluation_days=days,
    )


def _midnight_ns(day: date) -> int:
    return int(datetime(day.year, day.month, day.day, tzinfo=UTC).timestamp()) * NS_PER_S


def validation_settings(settings: DiscoverySettings, days: int) -> ConfluenceSettings:
    """The protocol of the frozen confluences with the conventions of the discovery (same test, same
    minimums in the block of validation)."""
    return ConfluenceSettings.model_validate(
        {
            "schema_version": 1,
            "status": "PROVISIONAL",
            "alpha": settings.alpha,
            "replicates": settings.replicates,
            "seed": settings.seed,
            "confidence": settings.confidence,
            "default_evaluation_days": min(max(days, settings.min_validation_days), MAX_DAYS),
            "min_evaluation_days": settings.min_validation_days,
            "max_evaluation_days": MAX_DAYS,
            "min_present": settings.min_present,
            "min_present_days": settings.min_present_days,
            "min_compared": settings.min_compared,
            "ok_bars_only": settings.ok_bars_only,
            "candidates_file": settings.library_dir,
            "register_file": settings.library_dir,
        }
    )


def validation_days(obs: Observations, split: Split, horizon: int) -> int:
    """Sessions of validation with at least one complete result at ``horizon``."""
    wanted = [obs.days.index(day) for day in split.validation]
    mask = np.isin(obs.day_of_row, wanted) & obs.eligible[:, horizon]
    return min(int(np.unique(obs.day_of_row[mask]).size), MAX_DAYS)


def validate(
    obs: Observations,
    split: Split,
    result: SearchResult,
    rows: Sequence[FusionRow],
    settings: DiscoverySettings,
    run: str,
) -> list[Candidate]:
    """Judge the retained rules on the sessions of validation, never seen by the search; Holm's correction
    over the rules judged."""
    candidates: list[Candidate] = []
    judged: list[tuple[int, RuleStats, Confluence]] = []
    for number, stats in enumerate(result.retained, start=1):
        days = validation_days(obs, split, stats.rule.horizon)
        confluence = confluence_of(obs, stats, run, number, max(days, 1))
        if not split.validation_ready:
            note = "validation impossible : " + " ; ".join(split.reasons)
            candidates.append(Candidate(number, stats, confluence, None, EXPLORATORY, note))
        elif days < settings.min_validation_days:
            note = (
                f"validation impossible : {days} séance(s) de validation avec un résultat complet à "
                f"{obs.horizons[stats.rule.horizon]}, {settings.min_validation_days} au moins"
            )
            candidates.append(Candidate(number, stats, confluence, None, EXPLORATORY, note))
        else:
            judged.append((number, stats, confluence))
    if judged:
        last_unseen = (split.embargo or split.exploration)[-1]
        register: list[Frozen] = []
        previous = ""
        for _, _, confluence in judged:
            frozen = Frozen(confluence, _midnight_ns(last_unseen), last_unseen, obs.fingerprint, previous)
            register.append(frozen)
            previous = frozen.seal
        unseen = set(split.exploration)
        validation_rows = [r for r in rows if r.facts.day not in unseen]
        longest = max(c.evaluation_days for _, _, c in judged)
        evaluations = evaluate(register, validation_rows, validation_settings(settings, longest))
        for (number, stats, confluence), evaluation in zip(judged, evaluations, strict=True):
            status, note = _STATUS[evaluation.verdict], ""
            mean = evaluation.present.mean
            if status == VALIDATED and (mean is None or mean <= 0):
                status = REJECTED
                note = (
                    "supérieure à ses groupes de comparaison, mais son résultat net moyen après coûts "
                    "n'est pas positif sur la validation : aucune valeur pour un trade"
                )
            candidates.append(Candidate(number, stats, confluence, evaluation, status, note))
    return sorted(candidates, key=lambda c: c.number)


# ------------------------------------------------------------------------------------------------ records
def _rounded(value: float | None) -> float | None:
    return None if value is None else round(value, 4)


def run_record(
    run: str,
    created_ns: int,
    obs: Observations,
    split: Split,
    result: SearchResult,
    settings: DiscoverySettings,
    tables: str,
) -> dict[str, Any]:
    def block(days: Sequence[date]) -> dict[str, Any]:
        return {
            "seances": len(days),
            "du": days[0].isoformat() if days else None,
            "au": days[-1].isoformat() if days else None,
        }

    return {
        "type": "execution",
        "execution": run,
        "formule": FORMULA_ID,
        "score": SCORE_METHOD,
        "le_utc": datetime.fromtimestamp(created_ns / NS_PER_S, UTC).isoformat(timespec="seconds"),
        "instrument": obs.instrument,
        "empreinte_moteurs": obs.fingerprint,
        "couts": obs.costs,
        "donnees": obs.digest,
        "tables": tables,
        "barres": len(obs.rows),
        "exploration": block(split.exploration),
        "embargo": block(split.embargo),
        "validation": block(split.validation),
        "litteraux": len(obs.literals),
        "litteraux_utilisables": result.literals_usable,
        "hypotheses_comparees": result.examined,
        "hypotheses_jugeables": result.judgeable,
        "hypotheses_meilleures_en_exploration": result.beating,
        "candidates_envoyees_en_validation": len(result.retained),
        "parametres": settings.search_conventions(),
    }


def _cell(cell: Cell) -> dict[str, Any]:
    return {"cellule": cell.label, "barres": cell.n, "seances": cell.days, "moyenne_usd": _rounded(cell.mean)}


def candidate_record(run: str, obs: Observations, candidate: Candidate) -> dict[str, Any]:
    stats = candidate.stats
    record: dict[str, Any] = {
        "type": "candidate",
        "execution": run,
        "id": candidate.confluence.confluence_id,
        "statut": candidate.status,
        "note": candidate.note,
        "regle": {
            "instrument": obs.instrument,
            "sens": candidate.confluence.sens,
            "horizon": candidate.confluence.horizon,
            "conditions": [c.to_dict() for c in candidate.confluence.conditions],
            "familles": sorted({obs.literals[i].family for i in stats.rule.literals}),
        },
        "exploration": {
            "barres": stats.present_n,
            "seances": stats.present_days,
            "moyenne_presente_usd": _rounded(stats.present_mean),
            "barres_absente": stats.absent_n,
            "moyenne_absente_usd": _rounded(stats.absent_mean),
            "difference_usd": _rounded(stats.difference),
            "score": _rounded(stats.score),
            "sans": [
                {"condition": obs.literals[i].label, "barres": n, "moyenne_usd": _rounded(mean)}
                for i, n, mean in stats.without
            ],
            "reference_marche_usd": _rounded(stats.reference_mean),
            "excursion_favorable_mediane_ticks": _rounded(stats.favourable_median),
            "excursion_defavorable_mediane_ticks": _rounded(stats.adverse_median),
            "par_horizon": [_cell(c) for c in stats.by_horizon],
            "par_contexte": [_cell(c) for c in stats.by_regime],
        },
        "validation": None,
    }
    evaluation = candidate.evaluation
    if evaluation is not None:
        record["validation"] = {
            "verdict": evaluation.verdict.value,
            "raisons": list(evaluation.reasons),
            "seances": len(evaluation.days),
            "barres": evaluation.present.n,
            "moyenne_presente_usd": _rounded(evaluation.present.mean),
            "intervalle_usd": None
            if evaluation.interval is None
            else [_rounded(evaluation.interval[0]), _rounded(evaluation.interval[1])],
            "comparaisons": [
                {
                    "groupe": c.name,
                    "barres": c.group.n,
                    "moyenne_usd": _rounded(c.group.mean),
                    "difference_usd": _rounded(c.difference),
                    "p": _rounded(c.p_value),
                }
                for c in evaluation.comparisons
            ],
            "p": _rounded(evaluation.p_value),
            "p_ajustee_holm": _rounded(evaluation.adjusted_p),
            "famille_holm": evaluation.family,
        }
    return record


# ------------------------------------------------------------------------------------------------ library
def read_library(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """The records of the library and, if any, why its chain is broken (a line changed, taken out)."""
    if not path.is_file():
        return [], []
    records: list[dict[str, Any]] = []
    problems: list[str] = []
    previous = ""
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            problems.append(f"ligne {number} illisible : {exc}")
            break
        seal = record.pop("sceau", None)
        if record.get("precedent") != previous:
            problems.append(f"ligne {number} : la chaîne est rompue (une ligne retirée ou déplacée)")
        if seal != canonical_hash(record):
            problems.append(f"ligne {number} : contenu modifié après son écriture")
        record["sceau"] = seal
        records.append(record)
        previous = seal if isinstance(seal, str) else ""
    return records, problems


def append_records(path: Path, records: Sequence[Mapping[str, Any]]) -> None:
    """Append ``records`` to the library, each sealed with the seal of the line before it."""
    existing, problems = read_library(path)
    if problems:
        raise LibraryError("bibliothèque refusée, rien n'est écrit : " + " ; ".join(problems))
    previous = str(existing[-1]["sceau"]) if existing else ""
    lines: list[str] = []
    for record in records:
        body = {**record, "precedent": previous}
        seal = canonical_hash(body)
        lines.append(json.dumps({**body, "sceau": seal}, ensure_ascii=False, sort_keys=True))
        previous = seal
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write("".join(line + "\n" for line in lines))


def freeze_file(candidates: Sequence[Candidate], settings: DiscoverySettings) -> str | None:
    """The VALIDATED candidates, in the format of ``fluxes confluences geler --fichier`` (protocol
    confluences_v2: judged in the position of the discovery, on the ``prospective_days`` sessions after their
    freeze); None when there is none."""
    validated = [c for c in candidates if c.status == VALIDATED]
    if not validated:
        return None
    items = []
    for c in validated:
        content = c.confluence.content()
        items.append(
            {
                "id": content["id"],
                "hypothese": content["hypothese"],
                "instrument": content["instrument"],
                "position": settings.position,
                "sens": content["sens"],
                "horizon": content["horizon"],
                "jours_evaluation": settings.prospective_days,
                "conditions": content["conditions"],
            }
        )
    header = (
        "# Candidates VALIDEES par la decouverte (decouverte_v1) : des hypotheses, jamais des signaux.\n"
        "# Pour les juger sur les seances APRES leur gel : fluxes confluences geler --fichier <ce fichier>\n"
        f"# La decouverte les a jugees en position {settings.position} ; « fluxes confluences evaluer » les\n"
        "# juge de meme (protocole confluences_v2 : la position, ses couts et son stop figes au gel).\n"
    )
    return header + yaml.safe_dump({"confluences": items}, allow_unicode=True, sort_keys=False, width=110)
