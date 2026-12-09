"""Point-in-time fusion table v1 (docs/formulas/fusion_v1.md): one row per bar of the regular session,
with what every engine knew at its close and, kept apart, what followed.

A row joins, for one ES or MES bar of the regular session:

* the conditions at its close: period of the day, volatility regimes, market structure, options context of
  the context channel, cross-market positions (the context the common replay gives every observation);
* the events of that bar: those of the engines reading the ES stream (order flow, structure, volatility),
  apart by quality, and those of the options engines;
* whether the data each kind of event needs were complete on the bar, and which engines had stopped: an
  event absent from a bar is a known absence only then;
* the future results of its close, per horizon, after costs (``f:`` columns): known once the horizon is
  over, never a condition.

Nothing is filled in: an unknown condition stays INDETERMINE or INDISPONIBLE, a result that could not be
computed keeps its status and no value. Pure: no clock is read.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Final

from fluxes.core.canonical import canonical_hash
from fluxes.core.errors import ContractViolationError
from fluxes.core.time import format_ns_iso, parse_iso8601_to_ns
from fluxes.multi_horizon.outcomes import CostAssumption, Outcome, OutcomeStatus
from fluxes.orderflow.kinds import BOOK_KINDS, PRICE_KINDS

FORMULA_ID: Final = "fusion_v1"
UNKNOWN_VALUES: Final = frozenset({"INDETERMINE", "INDISPONIBLE"})
"""Values of a condition that say nothing (too little data, engine stopped...): such a row is in no group."""
STREAM_SOURCES: Final = ("orderflow", "structure", "volatilite")
"""Engines reading the ES stream: whether one of their events could be seen on a bar is known from the bar's
own data. The options events depend on the FederGEX responses, whose coverage of the bar a row does not give:
they are listed, never used as a condition (v1)."""
PRICES: Final = "prix"
SIDES: Final = "agresseur"
BOOK: Final = "carnet"
DATA_NEEDS: Final = (PRICES, SIDES, BOOK)
_BOOK_KINDS: Final = frozenset(kind.value for kind in BOOK_KINDS)
_FOLLOW_UPS: Final = frozenset(kind.value for kind in PRICE_KINDS)
NO_SENS: Final = "-"
SEPARATOR: Final = " | "
YES: Final = "OUI"
NO: Final = "NON"
CONDITION_PREFIX: Final = "c:"
FUTURE_PREFIX: Final = "f:"
FUTURE_FIELDS: Final = (
    "statut",
    "mouvement_ticks",
    "plus_haut_ticks",
    "plus_bas_ticks",
    "net_achat_usd",
    "net_vente_usd",
)
ID_COLUMNS: Final = (
    "symbole",
    "instrument",
    "jour",
    "barre_debut_utc",
    "connue_utc",
    "connue_locale",
    "qualite_barre",
    "donnees_prix",
    "donnees_agresseur",
    "donnees_carnet",
    "moteurs_arretes",
    "couts",
    "empreinte",
)
EVENT_COLUMNS: Final = ("evenements", "evenements_degrades", "evenements_options")
ACHAT: Final = "ACHAT"
VENTE: Final = "VENTE"


def data_need(source: str, kind: str) -> str | None:
    """What a kind of event of the ES stream needs complete on its bar to be seen, None for another source:
    the order-flow events read from the displayed book (``kinds.BOOK_KINDS``) the book flow, follow-ups,
    rejected breakouts and the structure and volatility engines the traded prices, the other order-flow
    events the aggressor side of every trade."""
    if source == "orderflow":
        if kind in _BOOK_KINDS:
            return BOOK
        return PRICES if kind in _FOLLOW_UPS else SIDES
    if source in STREAM_SOURCES:
        return PRICES
    return None


def event_token(source: str, kind: str, sens: str | None) -> str:
    """``source/KIND/SENS`` (``-`` without a sens): how an event is written in a row."""
    parts = (source, kind, sens or NO_SENS)
    if any(not p or "/" in p or "|" in p for p in parts):
        raise ContractViolationError(f"événement illisible dans la table de fusion : {parts!r}")
    return "/".join(parts)


def costs_text(costs: CostAssumption) -> str:
    """The cost assumption of a row, written in full: rows computed with different costs are never mixed."""
    return (
        f"{costs.model_id} | commission {costs.commission_usd} $ aller-retour | glissement "
        f"{costs.slippage_ticks} tick(s) par côté | tick {costs.tick_value_usd} $ | ordre {costs.order_type} "
        f"| réaction {costs.reaction_ns / 1e9:g} s"
    )


def parameters_fingerprint(parts: Mapping[str, object]) -> str:
    """Short canonical hash of what gives the conditions their meaning (parameters of the engines, bar
    duration, formula versions): a confluence frozen under one fingerprint is evaluated on its rows only."""
    return canonical_hash(dict(parts))[:16]


# ------------------------------------------------------------------------------------------------ rows
@dataclass(frozen=True, slots=True)
class FutureCell:
    """The result of a bar's close at one horizon (docs/formulas/resultats_futurs_v1.md)."""

    status: str
    move_ticks: int | None = None
    up_ticks: int | None = None
    down_ticks: int | None = None
    net_buy_usd: Decimal | None = None
    net_sell_usd: Decimal | None = None

    def net(self, sens: str) -> Decimal | None:
        """Net result of one contract bought (ACHAT) or sold (VENTE) at the entry, after costs."""
        if self.status != OutcomeStatus.COMPLET.value:
            return None
        return self.net_buy_usd if sens == ACHAT else self.net_sell_usd


def future_cell(outcome: Outcome) -> FutureCell:
    return FutureCell(
        outcome.status.value,
        outcome.move_ticks,
        outcome.up_ticks,
        outcome.down_ticks,
        outcome.net_buy_usd,
        outcome.net_sell_usd,
    )


@dataclass(frozen=True, slots=True)
class BarFacts:
    """What the replay knew of a bar of the regular session at its close (before any result)."""

    symbol: str
    instrument: str
    day: date
    """Trading day (CME calendar): the regular session's New York date."""
    bar_start_ns: int
    known_ns: int
    """Close of the bar plus its grace period: from then on the row's conditions and events were known."""
    known_label: str
    bar_quality: str
    complete: Mapping[str, bool]
    """Per data need (prix, agresseur, carnet): complete on the bar."""
    stopped: tuple[str, ...]
    """Engines stopped by an internal error by then: their conditions and events are unknown."""
    costs: str
    fingerprint: str
    conditions: tuple[tuple[str, str], ...]
    events: frozenset[str]
    """Events of the ES stream of quality OK, as ``source/KIND/SENS``."""
    degraded_events: frozenset[str]
    """Events of the ES stream found on data of another quality: neither present nor absent."""
    options_events: frozenset[str]
    """Events of the options engines known during the bar (listed only, v1)."""


@dataclass(frozen=True, slots=True)
class FusionRow:
    facts: BarFacts
    futures: Mapping[str, FutureCell]
    """Per horizon name."""

    @property
    def conditions(self) -> Mapping[str, str]:
        return dict(self.facts.conditions)


class FusionAssembler:
    """Rows of the bars of a replay: the facts are given at the close, the row is complete once the result
    of every horizon came (end of the trading day)."""

    def __init__(self, horizons: Sequence[str]) -> None:
        self.horizons = tuple(horizons)
        self._pending: dict[str, tuple[BarFacts, dict[str, FutureCell]]] = {}

    def bar(self, observation_id: str, facts: BarFacts) -> None:
        if observation_id in self._pending:
            raise ContractViolationError(f"barre {observation_id} donnée deux fois à la table de fusion")
        self._pending[observation_id] = (facts, {})

    def outcome(self, outcome: Outcome) -> FusionRow | None:
        """The row of ``outcome``'s bar once its last horizon came; None before, or for another
        observation."""
        entry = self._pending.get(outcome.observation.observation_id)
        if entry is None:
            return None
        facts, cells = entry
        cells[outcome.horizon.name] = future_cell(outcome)
        if len(cells) < len(self.horizons):
            return None
        del self._pending[outcome.observation.observation_id]
        return FusionRow(facts, {h: cells[h] for h in self.horizons})

    @property
    def unfinished(self) -> int:
        """Bars still waiting for a result (their day not over when the stream stopped)."""
        return len(self._pending)


# ------------------------------------------------------------------------------------------------- CSV
def header(dimensions: Sequence[str], horizons: Sequence[str]) -> list[str]:
    return [
        *ID_COLUMNS,
        *(CONDITION_PREFIX + d for d in dimensions),
        *EVENT_COLUMNS,
        *(f"{FUTURE_PREFIX}{h}:{name}" for h in horizons for name in FUTURE_FIELDS),
    ]


def _number(value: int | Decimal | None) -> str:
    if value is None:
        return ""
    return str(value).replace(".", ",")


def _flag(value: bool) -> str:
    return YES if value else NO


def row_cells(row: FusionRow, dimensions: Sequence[str], horizons: Sequence[str]) -> list[str]:
    f = row.facts
    conditions = dict(f.conditions)
    cells = [
        f.symbol,
        f.instrument,
        f.day.isoformat(),
        format_ns_iso(f.bar_start_ns),
        format_ns_iso(f.known_ns),
        f.known_label,
        f.bar_quality,
        *(_flag(f.complete.get(need, False)) for need in DATA_NEEDS),
        " ".join(f.stopped),
        f.costs,
        f.fingerprint,
        *(conditions.get(d, "") for d in dimensions),
        SEPARATOR.join(sorted(f.events)),
        SEPARATOR.join(sorted(f.degraded_events)),
        SEPARATOR.join(sorted(f.options_events)),
    ]
    for h in horizons:
        c = row.futures[h]
        cells += [
            c.status,
            _number(c.move_ticks),
            _number(c.up_ticks),
            _number(c.down_ticks),
            _number(c.net_buy_usd),
            _number(c.net_sell_usd),
        ]
    return cells


def csv_line(cells: Sequence[str]) -> str:
    """One line of the table: « ; » separated, read as is by a French spreadsheet."""
    out = io.StringIO()
    csv.writer(out, delimiter=";", lineterminator="\n").writerow(cells)
    return out.getvalue()


@dataclass(frozen=True, slots=True)
class FusionTable:
    path: str
    dimensions: tuple[str, ...]
    horizons: tuple[str, ...]
    rows: tuple[FusionRow, ...]
    problems: tuple[str, ...]
    """Lines that could not be read, with the reason: never guessed, left out."""


def _int(text: str) -> int | None:
    return int(text) if text else None


def _decimal(text: str) -> Decimal | None:
    if not text:
        return None
    try:
        return Decimal(text.replace(",", "."))
    except InvalidOperation as exc:
        raise ValueError(f"montant illisible : {text!r}") from exc


def _tokens(text: str) -> frozenset[str]:
    return frozenset(t for t in (p.strip() for p in text.split("|")) if t)


def read_table(name: str, lines: Iterable[str]) -> FusionTable:
    """Read a table written by the common replay. A table whose columns are not those of v1 is refused
    whole (no row read); a line that cannot be read is left out with its reason."""
    reader = csv.reader(lines, delimiter=";")
    try:
        columns = [c.lstrip("﻿") for c in next(reader)]
    except StopIteration:
        return FusionTable(name, (), (), (), (f"{name} : fichier vide",))
    missing = [c for c in (*ID_COLUMNS, *EVENT_COLUMNS) if c not in columns]
    if missing:
        return FusionTable(
            name,
            (),
            (),
            (),
            (f"{name} : pas une table de fusion v1 (colonnes absentes : {', '.join(missing)})",),
        )
    dimensions = tuple(c[len(CONDITION_PREFIX) :] for c in columns if c.startswith(CONDITION_PREFIX))
    horizons: list[str] = []
    for column in columns:
        if column.startswith(FUTURE_PREFIX):
            horizon, _, field_name = column[len(FUTURE_PREFIX) :].rpartition(":")
            if field_name == FUTURE_FIELDS[0]:
                horizons.append(horizon)
    index = {c: i for i, c in enumerate(columns)}
    rows: list[FusionRow] = []
    problems: list[str] = []
    for number, cells in enumerate(reader, start=2):
        if not cells:
            continue
        try:
            rows.append(_row(cells, index, dimensions, horizons))
        except (ValueError, KeyError, IndexError, ContractViolationError) as exc:
            problems.append(f"{name}, ligne {number} : {exc}")
    return FusionTable(name, dimensions, tuple(horizons), tuple(rows), tuple(problems))


def _row(
    cells: Sequence[str], index: Mapping[str, int], dimensions: Sequence[str], horizons: Sequence[str]
) -> FusionRow:
    if len(cells) != len(index):
        raise ValueError(f"{len(cells)} cellule(s) au lieu de {len(index)}")

    def cell(column: str) -> str:
        return cells[index[column]]

    complete = {need: cell(f"donnees_{need}") == YES for need in DATA_NEEDS}
    facts = BarFacts(
        symbol=cell("symbole"),
        instrument=cell("instrument"),
        day=date.fromisoformat(cell("jour")),
        bar_start_ns=parse_iso8601_to_ns(cell("barre_debut_utc")),
        known_ns=parse_iso8601_to_ns(cell("connue_utc")),
        known_label=cell("connue_locale"),
        bar_quality=cell("qualite_barre"),
        complete=complete,
        stopped=tuple(cell("moteurs_arretes").split()),
        costs=cell("couts"),
        fingerprint=cell("empreinte"),
        conditions=tuple((d, cell(CONDITION_PREFIX + d)) for d in dimensions if cell(CONDITION_PREFIX + d)),
        events=_tokens(cell("evenements")),
        degraded_events=_tokens(cell("evenements_degrades")),
        options_events=_tokens(cell("evenements_options")),
    )
    futures: dict[str, FutureCell] = {}
    for h in horizons:
        prefix = f"{FUTURE_PREFIX}{h}:"
        status = cell(prefix + "statut")
        if status not in {s.value for s in OutcomeStatus}:
            raise ValueError(f"statut inconnu à l'horizon {h} : {status!r}")
        futures[h] = FutureCell(
            status,
            _int(cell(prefix + "mouvement_ticks")),
            _int(cell(prefix + "plus_haut_ticks")),
            _int(cell(prefix + "plus_bas_ticks")),
            _decimal(cell(prefix + "net_achat_usd")),
            _decimal(cell(prefix + "net_vente_usd")),
        )
    return FusionRow(facts, futures)
