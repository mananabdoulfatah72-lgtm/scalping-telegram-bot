"""Synthetic fusion rows for the tests of the discovery engine and of the laboratory (SYNTHETIC_TEST only:
every effect is planted on purpose, never measured on a market)."""

from __future__ import annotations

import random
from collections.abc import Iterable, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from fluxes.config.models import DescriptiveSettings, DiscoverySettings
from fluxes.core.time import NS_PER_S, datetime_to_ns
from fluxes.discovery.dataset import Observations
from fluxes.intelligence import fusion
from fluxes.intelligence.fusion import BarFacts, FusionRow, FutureCell
from fluxes.validation.confluences import EventCondition, StateCondition

FP = "0123456789abcdef"
HORIZONS = ("5 min", "15 min")
ALL_DATA = {"prix": True, "agresseur": True, "carnet": True}
ABSORPTION = "orderflow/ABSORPTION_POTENTIELLE/BID"
HOT = StateCondition("volatilite", "FORTE")
ABSORBED = EventCondition("orderflow", "ABSORPTION_POTENTIELLE", "BID")
FIRST = date(2027, 1, 4)
SETTINGS = DiscoverySettings(
    schema_version=1,
    status="PROVISIONAL",
    instrument="ES",
    max_conditions=2,
    exploration_share=0.6,
    embargo_days=1,
    min_exploration_days=10,
    min_validation_days=10,
    min_present=30,
    min_present_days=5,
    min_compared=30,
    max_candidates=5,
    max_overlap=0.8,
    alpha=0.05,
    replicates=999,
    seed=7,
    confidence=0.9,
    prospective_days=20,
    ok_bars_only=True,
    library_dir="research/private/decouverte",
    position="MES",
    descriptive=DescriptiveSettings(
        horizons=HORIZONS,
        event_horizons=HORIZONS,
        regimes=("periode", "volatilite", "structure"),
        promising_score=2.0,
        stable_share=0.75,
        min_present=10,
        min_present_days=2,
        min_compared=10,
        max_candidates=10,
        placebo_draws=5,
        min_dependency_bars=20,
        top=5,
    ),
)


def sessions(n: int) -> list[date]:
    return [FIRST + timedelta(days=k) for k in range(n)]


def row(
    day: date,
    minute: int,
    *,
    conditions: Iterable[tuple[str, str]] = (),
    events: Iterable[str] = (),
    degraded: Iterable[str] = (),
    options_events: Iterable[str] = (),
    buy: float | None = 0.0,
    sell: float | None = 0.0,
    move: int | None = 0,
    status: str = "COMPLET",
    symbol: str = "ESZ6",
    instrument: str = "ES",
    fingerprint: str = FP,
    quality: str = "OK",
    costs: str = "test",
) -> FusionRow:
    start = (
        datetime_to_ns(datetime(day.year, day.month, day.day, 14, 30, tzinfo=UTC)) + minute * 60 * NS_PER_S
    )
    facts = BarFacts(
        symbol=symbol,
        instrument=instrument,
        day=day,
        bar_start_ns=start,
        known_ns=start + 62 * NS_PER_S,
        known_label="test",
        bar_quality=quality,
        complete=ALL_DATA,
        stopped=(),
        costs=costs,
        fingerprint=fingerprint,
        conditions=tuple(conditions),
        events=frozenset(events),
        degraded_events=frozenset(degraded),
        options_events=frozenset(options_events),
    )

    def money(value: float | None) -> Decimal | None:
        return None if value is None else Decimal(f"{value:.2f}")

    cell = FutureCell(status, move, 6, 3, money(buy), money(sell))
    return FusionRow(facts, dict.fromkeys(HORIZONS, cell))


def market(days: Sequence[date], effect: float, seed: int = 5, bars: int = 60) -> list[FusionRow]:
    """volatilite FORTE on about half the bars and an absorption at the bid on about a third, drawn apart;
    bought, a bar with BOTH earns ``effect`` dollars more (one of them alone: nothing); the structure changes
    nothing. A shift per day, shared by its bars. The move of each bar, in ticks, is the same number (what a
    position repriced by ``reprice`` reads)."""
    rng = random.Random(seed)
    out: list[FusionRow] = []
    for day in days:
        shift = rng.gauss(0.0, 5.0)
        for i in range(bars):
            hot, absorbed = rng.random() < 0.5, rng.random() < 0.3
            value = shift + (effect if hot and absorbed else 0.0) + rng.gauss(0.0, 10.0)
            out.append(
                row(
                    day,
                    i,
                    conditions=(
                        ("volatilite", "FORTE" if hot else "NORMALE"),
                        ("structure", rng.choice(("HAUSSIERE", "BAISSIERE"))),
                    ),
                    events=(ABSORPTION,) if absorbed else (),
                    buy=value,
                    sell=-value - 5.0,
                    move=round(value),
                )
            )
    return out


def literal_index(obs: Observations, condition: object) -> int:
    return next(i for i, literal in enumerate(obs.literals) if literal.condition == condition)


def write_table(
    path: Path, rows: Sequence[FusionRow], dimensions: Sequence[str] = ("volatilite", "structure")
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        handle.write(fusion.csv_line(fusion.header(dimensions, HORIZONS)))
        for item in rows:
            handle.write(fusion.csv_line(fusion.row_cells(item, dimensions, HORIZONS)))
