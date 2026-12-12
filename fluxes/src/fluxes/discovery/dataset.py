"""Observation matrix of the discovery engine v1 (docs/formulas/decouverte_v1.md §3 and §4).

Rows: the bars of the fusion tables of one instrument (each day the contract with the most bars, one set of
engine parameters, quality OK when asked), in time order. Columns: literals, a state of an engine
(``dimension = value``) or an event of the ES stream (``source/KIND/SENS``), each TRUE, FALSE or UNKNOWN at
the close of the bar exactly as a frozen confluence reads it (``fluxes.validation.confluences``). Targets,
kept apart: the net result after costs of one contract bought and sold at each horizon, and the excursions.

Only what a row knew at its close becomes a literal: building the literals never reads a future column. The
options events (the FederGEX coverage of a bar is not known) and the quality columns are not literals
(fusion_v1, section 6). The results are those of the contract TRADED (``reprice``: MES), not of the ES rows:
the move in ticks of the ES row (same index, same grid), the MES commission and slippage, the risk stop of
the risk policy, exactly as the configurations A to F count a position. Pure: no clock, no file.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import Final

import numpy as np
from numpy.typing import NDArray

from fluxes.configurations.evaluation import outcome
from fluxes.core.enums import Direction
from fluxes.intelligence.fusion import (
    ACHAT,
    NO_SENS,
    STREAM_SOURCES,
    UNKNOWN_VALUES,
    VENTE,
    FusionRow,
    FutureCell,
)
from fluxes.multi_horizon.outcomes import CostAssumption
from fluxes.validation.confluences import (
    OK_QUALITY,
    Condition,
    EventCondition,
    StateCondition,
    one_contract,
    row_view,
)

SIDES: Final = (ACHAT, VENTE)
_VOLATILITY: Final = frozenset({"volatilite", "tendance_volatilite", "directionnalite", "volume"})
_STRUCTURE: Final = frozenset({"structure", "regime_structure"})


class DatasetRefusedError(ValueError):
    """The tables cannot give one coherent set of observations (said why)."""


def state_family(dimension: str) -> str:
    """Family of data of a condition of the fusion table (fusion_v1, section 3)."""
    if dimension == "periode":
        return "temps"
    if dimension in _VOLATILITY:
        return "volatilite"
    if dimension in _STRUCTURE:
        return "structure"
    if dimension.startswith("options_"):
        return "options"
    if dimension.startswith("intermarche_"):
        return "intermarche"
    return "autre"


@dataclass(frozen=True, slots=True)
class Literal:
    condition: Condition
    family: str
    """temps, volatilite, structure, options, intermarche (states) or the source of an event."""
    group: str
    """Literals of one group are never combined: the values of one dimension, the sens of one event kind."""

    @property
    def label(self) -> str:
        return self.condition.label

    @property
    def dimension(self) -> str | None:
        """The dimension of a state literal (None for an event)."""
        condition = self.condition
        return condition.dimension if isinstance(condition, StateCondition) else None


@dataclass(frozen=True, slots=True)
class Observations:
    instrument: str
    fingerprint: str
    rows: tuple[FusionRow, ...]
    """The bars kept, in time order (the row index of every array)."""
    days: tuple[date, ...]
    day_of_row: NDArray[np.int64]
    literals: tuple[Literal, ...]
    true: NDArray[np.bool_]
    """rows x literals: the literal holds (TRUE)."""
    known: NDArray[np.bool_]
    """rows x literals: TRUE or FALSE (UNKNOWN otherwise: no group may count the row)."""
    horizons: tuple[str, ...]
    eligible: NDArray[np.bool_]
    """rows x horizons: the result at that horizon is complete."""
    net: NDArray[np.float64]
    """rows x horizons x sides (ACHAT, VENTE): net result after costs, in dollars; 0 when not eligible."""
    move: NDArray[np.float64]
    """rows x horizons: move in ticks from the entry to the end of the horizon, before costs (bought: as is;
    sold: its opposite); NaN when not eligible."""
    favourable: NDArray[np.float64]
    """rows x horizons x sides: best excursion in ticks within the horizon; NaN when not known."""
    adverse: NDArray[np.float64]
    """rows x horizons x sides: worst excursion in ticks within the horizon; NaN when not known."""
    excluded: Mapping[str, int]
    costs: str
    """The cost assumption of every row kept (commission, slippage, order type: one, never mixed)."""
    digest: str
    """Hash of every row kept (identifiers, conditions, events, results): the data of a run, traced."""


@dataclass(frozen=True, slots=True)
class Pricing:
    """The position whose results are judged: one contract of ``costs.instrument`` entered where the rows
    enter (first trade at least the reaction time after the bar is known, market order), on the same grid of
    ticks as the rows, with its own costs and the risk stop of the risk policy (None: no stop)."""

    costs: CostAssumption
    stop_ticks: int | None

    def text(self, rows_costs: str) -> str:
        """The cost assumption written in each repriced row: the position's, then the rows' own (entry and
        move): tables computed with different conventions are still never mixed."""
        c = self.costs
        stop = (
            "sans stop de risque"
            if self.stop_ticks is None
            else f"stop de risque {self.stop_ticks} tick(s), coûts compris"
        )
        return (
            f"position {c.instrument} : commission {c.commission_usd} $ aller-retour | glissement "
            f"{c.slippage_ticks} tick(s) par côté | tick {c.tick_value_usd} $ | ordre {c.order_type} | "
            f"{stop} (entrée et mouvement en ticks de la table : {rows_costs})"
        )


def reprice(rows: Sequence[FusionRow], pricing: Pricing) -> list[FusionRow]:
    """``rows`` with the results of the position of ``pricing`` in place of their own: for each cell, the
    move and the excursions in ticks of the row (unchanged), the net result of one contract bought and sold
    with the position's costs, out at the risk stop when the adverse excursion of the window reaches it (the
    order of the extremes is not known: the stop is assumed first). A cell without its ticks has no result.
    The conditions, events and every other fact are left as they are."""
    texts: dict[str, str] = {}
    out: list[FusionRow] = []
    for row in rows:
        original = row.facts.costs
        text = texts.get(original)
        if text is None:
            text = texts[original] = pricing.text(original)
        futures = {name: _priced(cell, pricing) for name, cell in row.futures.items()}
        out.append(FusionRow(replace(row.facts, costs=text), futures))
    return out


def _priced(cell: FutureCell, pricing: Pricing) -> FutureCell:
    bought = outcome(cell, Direction.LONG, pricing.costs, pricing.stop_ticks)
    sold = outcome(cell, Direction.SHORT, pricing.costs, pricing.stop_ticks)
    return FutureCell(
        cell.status,
        cell.move_ticks,
        cell.up_ticks,
        cell.down_ticks,
        None if bought is None else bought.net,
        None if sold is None else sold.net,
    )


def vocabulary(rows: Sequence[FusionRow]) -> tuple[Literal, ...]:
    """Every state value and every event of the ES stream met in ``rows``, as literals (sorted)."""
    states: dict[str, set[str]] = {}
    events: set[tuple[str, str, str]] = set()
    for row in rows:
        for dimension, value in row.facts.conditions:
            if value and value not in UNKNOWN_VALUES:
                states.setdefault(dimension, set()).add(value)
        for token in (*row.facts.events, *row.facts.degraded_events):
            source, _, rest = token.partition("/")
            kind, _, sens = rest.partition("/")
            if source in STREAM_SOURCES and kind:
                events.add((source, kind, sens))
    literals = [
        Literal(StateCondition(dimension, value), state_family(dimension), f"etat:{dimension}")
        for dimension in sorted(states)
        for value in sorted(states[dimension])
    ]
    literals += [
        Literal(
            EventCondition(source, kind, None if sens in ("", NO_SENS) else sens),
            source,
            f"evenement:{source}/{kind}",
        )
        for source, kind, sens in sorted(events)
    ]
    return tuple(literals)


def build(
    rows: Sequence[FusionRow], instrument: str, fingerprint: str | None, ok_bars_only: bool
) -> Observations:
    """The observations of ``instrument`` in ``rows`` (all the rows of the tables, every instrument)."""
    own = [r for r in rows if r.facts.instrument == instrument]
    if not own:
        raise DatasetRefusedError(f"aucune barre {instrument} dans les tables de fusion")
    prints = Counter(r.facts.fingerprint for r in own)
    if fingerprint is None:
        if len(prints) > 1:
            listed = ", ".join(f"{p} ({n} barres)" for p, n in prints.most_common())
            raise DatasetRefusedError(
                f"plusieurs empreintes des moteurs dans les tables ({listed}) : des paramètres différents ne "
                "se mélangent jamais ; choisissez-en une (--empreinte)"
            )
        fingerprint = next(iter(prints))
    elif fingerprint not in prints:
        raise DatasetRefusedError(f"aucune barre {instrument} avec l'empreinte {fingerprint}")
    chosen = one_contract(rows)
    excluded: Counter[str] = Counter()
    kept: list[FusionRow] = []
    for row in own:
        facts = row.facts
        if facts.symbol != chosen[(facts.instrument, facts.day)]:
            excluded["autre contrat du même instrument le même jour"] += 1
        elif facts.fingerprint != fingerprint:
            excluded["paramètres des moteurs différents"] += 1
        elif ok_bars_only and facts.bar_quality != OK_QUALITY:
            excluded["barre de qualité autre que OK"] += 1
        else:
            kept.append(row)
    if not kept:
        raise DatasetRefusedError(f"aucune barre {instrument} utilisable ({dict(excluded)})")
    costs = sorted({r.facts.costs for r in kept})
    if len(costs) > 1:
        raise DatasetRefusedError(
            "plusieurs hypothèses de coûts dans les barres retenues : des résultats calculés avec des coûts "
            f"différents ne se mélangent jamais ({' / '.join(costs)})"
        )
    kept.sort(key=lambda r: (r.facts.day, r.facts.bar_start_ns))
    literals = vocabulary(kept)
    true, known = _literal_matrix(kept, literals)
    horizons = tuple(h for h in kept[0].futures if all(h in r.futures for r in kept))
    eligible, net, move, favourable, adverse = _targets(kept, horizons)
    days = tuple(sorted({r.facts.day for r in kept}))
    index = {day: i for i, day in enumerate(days)}
    return Observations(
        instrument=instrument,
        fingerprint=fingerprint,
        rows=tuple(kept),
        days=days,
        day_of_row=np.array([index[r.facts.day] for r in kept], dtype=np.int64),
        literals=literals,
        true=true,
        known=known,
        horizons=horizons,
        eligible=eligible,
        net=net,
        move=move,
        favourable=favourable,
        adverse=adverse,
        excluded=dict(excluded),
        costs=costs[0],
        digest=_digest(kept, horizons),
    )


def _literal_matrix(
    rows: Sequence[FusionRow], literals: Sequence[Literal]
) -> tuple[NDArray[np.bool_], NDArray[np.bool_]]:
    """TRUE and KNOWN of every literal on every row, read only from what the row knew at its close."""
    true = np.zeros((len(rows), len(literals)), dtype=bool)
    known = np.zeros((len(rows), len(literals)), dtype=bool)
    by_dimension: dict[str, list[tuple[int, str]]] = {}
    events: list[tuple[int, Condition]] = []
    for j, literal in enumerate(literals):
        condition = literal.condition
        if isinstance(condition, StateCondition):
            by_dimension.setdefault(condition.dimension, []).append((j, condition.value))
        else:
            events.append((j, condition))
    for i, row in enumerate(rows):
        view = row_view(row)
        for dimension, values in by_dimension.items():
            value = view.conditions.get(dimension)
            if value is None or value in UNKNOWN_VALUES:
                continue
            for j, wanted in values:
                known[i, j] = True
                true[i, j] = value == wanted
        for j, condition in events:
            result = condition.test(view)
            if result is not None:
                known[i, j] = True
                true[i, j] = result
    return true, known


def _targets(
    rows: Sequence[FusionRow], horizons: Sequence[str]
) -> tuple[
    NDArray[np.bool_], NDArray[np.float64], NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]
]:
    shape = (len(rows), len(horizons), len(SIDES))
    eligible = np.zeros(shape[:2], dtype=bool)
    net = np.zeros(shape)
    move = np.full(shape[:2], np.nan)
    favourable = np.full(shape, np.nan)
    adverse = np.full(shape, np.nan)
    for i, row in enumerate(rows):
        for h, name in enumerate(horizons):
            cell = row.futures[name]
            buy, sell = cell.net(ACHAT), cell.net(VENTE)
            if buy is None or sell is None:
                continue
            eligible[i, h] = True
            net[i, h] = (float(buy), float(sell))
            if cell.move_ticks is not None:
                move[i, h] = cell.move_ticks
            if cell.up_ticks is not None and cell.down_ticks is not None:
                favourable[i, h] = (cell.up_ticks, cell.down_ticks)
                adverse[i, h] = (cell.down_ticks, cell.up_ticks)
    return eligible, net, move, favourable, adverse


def _digest(rows: Sequence[FusionRow], horizons: Sequence[str]) -> str:
    digest = hashlib.sha256()
    for row in rows:
        f = row.facts
        cells = [
            f"{h}={c.status},{c.move_ticks},{c.up_ticks},{c.down_ticks},{c.net_buy_usd},{c.net_sell_usd}"
            for h in horizons
            for c in (row.futures[h],)
        ]
        digest.update(
            "|".join(
                (
                    f.symbol,
                    str(f.bar_start_ns),
                    f.fingerprint,
                    f.costs,
                    ";".join(f"{d}={v}" for d, v in sorted(f.conditions)),
                    ";".join(sorted(f.events)),
                    ";".join(sorted(f.degraded_events)),
                    ";".join(cells),
                )
            ).encode()
        )
        digest.update(b"\n")
    return digest.hexdigest()[:16]


# ------------------------------------------------------------------------------------------------ split
@dataclass(frozen=True, slots=True)
class Split:
    """Sessions of exploration (the oldest), of embargo and of validation (the most recent). The test is
    never here: it is made of the sessions after the freeze of a validated candidate."""

    exploration: tuple[date, ...]
    embargo: tuple[date, ...]
    validation: tuple[date, ...]
    exploration_ready: bool
    validation_ready: bool
    reasons: tuple[str, ...]


def split_days(
    days: Sequence[date], share: float, embargo: int, min_exploration: int, min_validation: int
) -> Split:
    ordered = sorted(days)
    cut = int(len(ordered) * share)
    exploration = tuple(ordered[:cut])
    gap = tuple(ordered[cut : cut + embargo])
    validation = tuple(ordered[cut + embargo :])
    reasons: list[str] = []
    if len(exploration) < min_exploration:
        reasons.append(f"exploration : {len(exploration)} séance(s), {min_exploration} au moins")
    if len(validation) < min_validation:
        reasons.append(f"validation : {len(validation)} séance(s), {min_validation} au moins")
    explore_ok = len(exploration) >= min_exploration
    return Split(
        exploration,
        gap,
        validation,
        explore_ok,
        explore_ok and len(validation) >= min_validation,
        tuple(reasons),
    )


def family_coverage(obs: Observations) -> dict[str, tuple[int, float]]:
    """Per family of data: its literals, and the share of bars where at least one of them is known."""
    out: dict[str, tuple[int, float]] = {}
    families = sorted({literal.family for literal in obs.literals})
    rows = max(1, len(obs.rows))
    for family in families:
        columns = [j for j, literal in enumerate(obs.literals) if literal.family == family]
        known = obs.known[:, columns].any(axis=1)
        out[family] = (len(columns), float(known.sum()) / rows)
    return out
