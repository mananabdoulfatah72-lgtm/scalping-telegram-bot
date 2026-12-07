"""Market structure v1 (spec 4.5) on SYNTHETIC_TEST bars: levels of the day and of the previous one,
opening ranges, VWAP, swings, BOS / MSS, breakouts and their follow-up, consolidations, range
expansion, regimes, continuity breaks and day summaries. Prices and volumes are invented fixtures:
they never represent real market data.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

from fluxes.config.loader import FluxesConfig, load_config
from fluxes.config.models import MarketStructureSettings
from fluxes.contracts.events import NOT_VALIDATED, Nature, Sens
from fluxes.core.calendar import CmeCalendar
from fluxes.core.enums import DataMode, Provenance, QualityStatus
from fluxes.core.errors import ContractViolationError
from fluxes.core.time import datetime_to_ns
from fluxes.core.units import Unit
from fluxes.market_structure.engine import (
    FORMULA_ID,
    Coverage,
    DaySummary,
    Level,
    MarketStructure,
    Regime,
    Segment,
    StructureEvent,
    StructureKind,
    StructureStep,
    SymbolStructure,
    Trend,
)
from fluxes.market_structure.render import event_line, state_to_dict, structure_summary_lines, summary_line
from fluxes.market_structure.store import days_dir, load_history, save_summary, summary_path

pytestmark = pytest.mark.unit
NS = 1_000_000_000
MINUTE = 60 * NS
P = 24000  # 6000.00 in ticks of 0.25
DAY = date(2026, 12, 2)  # a Wednesday
RTH = datetime_to_ns(datetime(2026, 12, 2, 14, 30, tzinfo=UTC))  # 09:30 New York
EVENING = datetime_to_ns(datetime(2026, 12, 2, 1, 0, tzinfo=UTC))  # 20:00 New York on the eve: overnight
K = StructureKind


def ns(year: int, month: int, day: int, hour: int, minute: int) -> int:
    return datetime_to_ns(datetime(year, month, day, hour, minute, tzinfo=UTC))


def params(**changes: Any) -> MarketStructureSettings:
    base: dict[str, Any] = {
        "schema_version": 1,
        "status": "PROVISIONAL",
        "reference_bars": 5,
        "opening_range_minutes": [5, 15],
        "vwap": {"bands_sigma": [1.0, 2.0]},
        "swings": {"pivot_bars": 1},
        "breakout": {"confirm_bars": 2},
        "consolidation": {"bars": 4, "max_range_ref": 1.0},
        "range_expansion": {
            "bar_multiple": 2.5,
            "day_multiple": 1.0,
            "day_history": 20,
            "day_min_history": 2,
        },
        "regime": {"window_bars": 5, "directional_min_er": 0.6, "rotational_max_er": 0.2},
    }
    for key, value in changes.items():
        base[key] = {**base[key], **value} if isinstance(value, dict) else value
    return MarketStructureSettings.model_validate(base)


PARAMS = params()


@dataclass(frozen=True)
class PV:
    price_ticks: int
    volume: int


@dataclass(frozen=True)
class Bar:
    symbol: str
    start_ns: int
    end_ns: int
    open_ticks: int | None
    high_ticks: int | None
    low_ticks: int | None
    close_ticks: int | None
    footprint: tuple[PV, ...]
    gaps: tuple[str, ...] = ()

    def price_gaps(self) -> list[str]:
        return list(self.gaps)


def bar(
    minute: int,
    o: int,
    h: int,
    lo: int,
    c: int,
    *,
    base: int = RTH,
    volume: Sequence[tuple[int, int]] | None = None,
    gaps: Sequence[str] = (),
) -> Bar:
    """A one-minute bar ``minute`` minutes after ``base``; prices in ticks relative to ``P``."""
    start = base + minute * MINUTE
    footprint = tuple(PV(P + p, v) for p, v in volume) if volume is not None else (PV(P + c, 10),)
    return Bar("ESZ6", start, start + MINUTE, P + o, P + h, P + lo, P + c, footprint, tuple(gaps))


def empty(minute: int, *, base: int = RTH) -> Bar:
    """A minute without any trade, fully observed (no gap)."""
    start = base + minute * MINUTE
    return Bar("ESZ6", start, start + MINUTE, None, None, None, None, ())


def flat(minutes: Iterable[int], *, base: int = RTH, c: int = 4) -> list[Bar]:
    return [bar(m, c, c + 4, c - 4, c, base=base) for m in minutes]


@pytest.fixture(scope="module")
def cfg() -> FluxesConfig:
    return load_config(Path(__file__).resolve().parents[2], environ={})


@pytest.fixture(scope="module")
def calendar(cfg: FluxesConfig) -> CmeCalendar:
    return CmeCalendar.from_settings(cfg.sessions.cme_equity_index_futures)


def make(
    cfg: FluxesConfig,
    calendar: CmeCalendar,
    p: MarketStructureSettings = PARAMS,
    history: Iterable[DaySummary] = (),
) -> SymbolStructure:
    return SymbolStructure(
        "ESZ6",
        cfg.instruments["ES"],
        calendar,
        p,
        display_timezone="America/New_York",
        close_grace_ns=2 * NS,
        history=history,
    )


def feed(engine: SymbolStructure, bars: Iterable[Bar]) -> list[StructureStep]:
    return [engine.on_bar(b) for b in bars]


def events(steps: Iterable[StructureStep], *kinds: StructureKind) -> list[StructureEvent]:
    return [e for s in steps for e in s.events if not kinds or e.kind in kinds]


def level(levels: Iterable[Level], key: str) -> Level:
    (found,) = (lv for lv in levels if lv.key == key)
    return found


def summary(day: date, high: int, low: int, last: int, *, partial: str | None = None) -> DaySummary:
    def lv(key: str, label: str, price: int | None) -> Level:
        if price is None:
            return Level(
                key, label, None, Coverage.UNAVAILABLE, note="aucune barre enregistrée dans la fenêtre"
            )
        if partial:
            return Level(key, label, P + price, Coverage.PARTIAL, None, partial)
        return Level(key, label, P + price, Coverage.COMPLETE)

    return DaySummary(
        symbol="ESZ6",
        trading_day=day,
        rth_open=lv("seance.ouverture", "ouverture de la séance", 0),
        rth_high=lv("seance.haut", "plus haut de la séance", high),
        rth_low=lv("seance.bas", "plus bas de la séance", low),
        rth_last=lv("seance.dernier", "dernier prix de la séance", last),
        overnight_high=lv("nuit.haut", "plus haut de la nuit", None),
        overnight_low=lv("nuit.bas", "plus bas de la nuit", None),
    )


# --------------------------------------------------------------------------------------- calendar
def test_calendar_windows_of_a_trading_day(calendar: CmeCalendar) -> None:
    assert calendar.day_start(DAY) == ns(2026, 12, 1, 23, 0)  # 17:00 Chicago on the eve
    assert calendar.rth_window(DAY) == (RTH, ns(2026, 12, 2, 21, 0))
    assert calendar.overnight_window(DAY) == (ns(2026, 12, 1, 23, 0), RTH)
    assert calendar.rth_window(date(2026, 7, 1)) == (ns(2026, 7, 1, 13, 30), ns(2026, 7, 1, 20, 0))  # DST
    assert calendar.trading_day(ns(2026, 12, 1, 23, 0)) == DAY
    assert calendar.trading_day(ns(2026, 12, 1, 22, 59)) == date(2026, 12, 1)


# ----------------------------------------------------------------------------------------- levels
def test_levels_of_the_day_overnight_open_and_opening_range(cfg: FluxesConfig, calendar: CmeCalendar) -> None:
    engine = make(cfg, calendar)
    night = [bar(m, 0, 4, -4, 0) for m in range(-10, 0)]
    night[5] = bar(-5, 0, 8, -4, 0)
    night[7] = bar(-3, 0, 4, -6, 0)
    session = [bar(m, 1, 6, 0, 2) for m in range(5)]
    steps = feed(engine, [*night, *session])

    first = steps[0].events
    assert [e.kind for e in first] == [K.NIVEAU]
    assert first[0].text == (
        "niveaux de la veille : plus haut de la veille, plus bas de la veille et dernier prix de la veille "
        "indisponibles (aucune séance précédente enregistrée pour ce contrat)"
    )
    assert first[0].quality is QualityStatus.DEGRADED and first[0].nature is Nature.FAIT_OBSERVE
    opening = steps[10].events[0]
    assert opening.kind is K.NIVEAU and opening.at_ns == RTH + MINUTE
    assert opening.text == (
        "niveaux de la nuit et ouverture de la séance : plus haut de la nuit 6002.00 (partiel : "
        "enregistrement "
        "commencé à 09:20:00) ; plus bas de la nuit 5998.50 (partiel : enregistrement commencé à 09:20:00) ; "
        "ouverture de la séance 6000.25"
    )
    assert [f.value for f in opening.facts] == [6002.0, 5998.5, 6000.25]
    assert all(f.formula_id == FORMULA_ID and f.unit is Unit.INDEX_POINTS for f in opening.facts)
    assert all(f.provenance is Provenance.INTERNALLY_CALCULATED for f in opening.facts)
    assert all(f.ts_computed_ns == RTH + MINUTE + 2 * NS for f in opening.facts)
    (or5,) = steps[-1].events
    assert (
        or5.text
        == "opening range de 5 min : haut de l'opening range 5 min 6001.50 ; bas de l'opening range 5 min "
        "6000.00"
    )
    assert or5.quality is QualityStatus.OK and or5.at_ns == RTH + 5 * MINUTE

    state = steps[-1].state
    assert state.segment is Segment.SEANCE and state.complete and state.close_ticks == P + 2
    assert level(state.levels, "seance.ouverture") == Level(
        "seance.ouverture", "ouverture de la séance", P + 1, Coverage.COMPLETE, RTH
    )
    assert level(state.levels, "seance.haut").price_ticks == P + 6
    assert level(state.levels, "seance.haut").coverage is Coverage.COMPLETE
    assert level(state.levels, "nuit.haut").price_ticks == P + 8
    assert level(state.levels, "nuit.haut").at_ns == RTH - 5 * MINUTE
    assert level(state.levels, "nuit.bas").coverage is Coverage.PARTIAL
    assert level(state.levels, "or5.bas") == Level(
        "or5.bas", "bas de l'opening range 5 min", P, Coverage.COMPLETE, RTH
    )
    assert level(state.levels, "veille.haut").coverage is Coverage.UNAVAILABLE
    assert steps[3].state.segment is Segment.NUIT


def test_a_recording_started_after_the_open_says_what_is_unavailable(
    cfg: FluxesConfig, calendar: CmeCalendar
) -> None:
    engine = make(cfg, calendar)
    (step,) = feed(engine, [bar(30, 0, 4, -4, 0)])  # 10:00
    texts = [e.text for e in step.events]
    assert texts[1] == (
        "niveaux de la nuit et ouverture de la séance : plus haut de la nuit et plus bas de la nuit "
        "indisponibles (aucune barre enregistrée dans la fenêtre) ; ouverture de la séance indisponible "
        "(enregistrement de la séance commencé à 10:00:00, après l'ouverture)"
    )
    assert texts[2] == (
        "opening ranges de 5 et 15 min : haut de l'opening range 5 min, bas de l'opening range 5 min, haut "
        "de "
        "l'opening range 15 min et bas de l'opening range 15 min indisponibles (aucune barre enregistrée "
        "dans "
        "la fenêtre)"
    )
    high = level(step.state.levels, "seance.haut")
    assert high.coverage is Coverage.PARTIAL and high.note == "enregistrement commencé à 10:00:00"
    assert step.state.vwap_coverage is Coverage.PARTIAL


def test_an_open_bar_with_missing_trades_gives_a_partial_open(
    cfg: FluxesConfig, calendar: CmeCalendar
) -> None:
    engine = make(cfg, calendar)
    steps = feed(engine, [bar(-1, 0, 2, -2, 0), bar(0, 1, 4, 0, 2, gaps=["2 message(s) perdu(s)"])])
    opened = level(steps[-1].state.levels, "seance.ouverture")
    assert opened.coverage is Coverage.PARTIAL and opened.price_ticks == P + 1
    assert opened.note == "1 barre(s) aux transactions incomplètes"
    assert not steps[-1].state.complete and steps[-1].state.close_ticks is None


# ------------------------------------------------------------------------------------------- VWAP
def test_session_vwap_sigma_bands_and_gap_are_exact(cfg: FluxesConfig, calendar: CmeCalendar) -> None:
    engine = make(cfg, calendar)
    night = feed(engine, [bar(-1, 0, 2, -2, 0, volume=[(0, 500)])])
    assert (
        night[0].state.vwap_ticks is None
        and night[0].state.vwap_note == "séance régulière pas encore ouverte"
    )
    steps = feed(
        engine, [bar(0, 0, 2, 0, 2, volume=[(0, 10), (2, 30)]), bar(1, 2, 4, 2, 4, volume=[(4, 20)])]
    )
    state = steps[-1].state
    mean = 140 / 60  # (0 x 10 + 2 x 30 + 4 x 20) / 60, overnight volume excluded
    sigma = math.sqrt(440 / 60 - mean**2)
    assert state.vwap_ticks == pytest.approx(P + mean, abs=1e-9)
    assert state.vwap_sigma_ticks == pytest.approx(sigma, abs=1e-9)
    assert state.vwap_coverage is Coverage.COMPLETE and state.vwap_note is None
    assert [k for k, _, _ in state.vwap_bands] == [1.0, 2.0]
    assert state.vwap_bands[1][2] == pytest.approx(P + mean + 2 * sigma, abs=1e-9)
    assert state.close_vwap_gap_ticks == pytest.approx(4 - mean, abs=1e-9)
    assert state.close_vwap_gap_sigma == pytest.approx((4 - mean) / sigma, abs=1e-9)
    record = state_to_dict(state, cfg.instruments["ES"], lambda t: "-")
    assert record["vwap"]["prix"] == pytest.approx(6000.0 + mean * 0.25, abs=1e-6)
    assert record["ecart_cloture_vwap_ticks"] == round(4 - mean, 4)


# ----------------------------------------------------------------------------------- swings, BOS, MSS
SWINGS = [  # (open, high, low, close), one-minute bars from 20:00 New York on the eve
    (2, 10, 0, 5),
    (5, 14, 4, 10),
    (10, 12, 2, 6),
    (6, 8, -2, 0),
    (0, 6, 0, 4),
    (4, 18, 4, 16),
    (16, 20, 12, 14),
    (14, 16, 8, 10),
    (10, 12, 6, 8),
    (8, 10, 7, 9),
    (7, 8, 0, 2),
    (2, 4, -4, -2),
    (0, 2, -1, 1),
    (0, 1, -8, -6),
]


def swing_bars(rows: Sequence[tuple[int, int, int, int]] = SWINGS, first: int = 0) -> list[Bar]:
    return [bar(first + i, *row, base=EVENING) for i, row in enumerate(rows)]


def test_swings_labels_bos_and_mss(cfg: FluxesConfig, calendar: CmeCalendar) -> None:
    engine = make(cfg, calendar)
    steps = feed(engine, swing_bars())
    found = [
        (steps.index(s), e) for s in steps for e in s.events if e.kind in {K.SOMMET, K.CREUX, K.BOS, K.MSS}
    ]
    assert [(i, e.kind) for i, e in found] == [
        (2, K.SOMMET),
        (4, K.CREUX),
        (5, K.BOS),
        (7, K.SOMMET),
        (9, K.CREUX),
        (10, K.MSS),
        (12, K.CREUX),
        (13, K.BOS),
    ]
    first_high = found[0][1]
    assert first_high.text == (
        "sommet à 6003.50 (barre de 20:01), confirmé par 1 barre(s) complète(s) de part et d'autre : "
        "premier de "
        "la journée ; structure indéterminée"
    )
    assert first_high.window == (EVENING + MINUTE, EVENING + 3 * MINUTE) and first_high.level_ticks == P + 14
    assert found[2][1].text == (
        "BREAK OF STRUCTURE haussier : clôture 6004.00 au-dessus du dernier sommet 6003.50 (barre de 20:01) "
        "; "
        "première cassure de la journée : structure haussière"
    )
    assert "plus haut que le sommet précédent (HH)" in found[3][1].text
    assert [e.sens for _, e in found if e.kind in {K.BOS, K.MSS}] == [Sens.HAUSSE, Sens.BAISSE, Sens.BAISSE]
    assert {e.sens for _, e in found if e.kind in {K.SOMMET, K.CREUX}} == {None}
    assert "plus haut que le creux précédent (HL)" in found[4][1].text
    assert found[5][1].text == (
        "MARKET STRUCTURE SHIFT baissier : clôture 6000.50 sous le dernier creux 6001.50 (barre de 20:08) ; "
        "changement de structure : haussière -> baissière"
    )
    assert "plus bas que le creux précédent (LL)" in found[6][1].text
    assert found[7][1].text.endswith("continuation de la structure baissière")
    assert [f.name for f in found[7][1].facts] == ["cloture", "niveau_casse", "depassement"]
    assert found[7][1].facts[2].value == 2 and found[7][1].facts[2].unit is Unit.TICKS
    state = steps[-1].state
    assert state.trend is Trend.BAISSIERE
    assert (
        state.last_high is not None
        and state.last_high.price_ticks == P + 20
        and state.last_high.label == "HH"
    )
    assert state.last_low is not None and state.last_low.label == "LL"
    assert state.last_low.confirmed_ns == EVENING + 13 * MINUTE
    ids = [e.event_id for _, e in found]
    assert ids[0] == "ESZ6-20261202T010200Z-SOM-1" and len(set(ids)) == len(ids)
    assert all(e.validation == NOT_VALIDATED for _, e in found)


def test_a_hole_resets_the_structure_and_says_why(cfg: FluxesConfig, calendar: CmeCalendar) -> None:
    engine = make(cfg, calendar)
    feed(engine, swing_bars(SWINGS[:6]))  # BOS haussier at the 6th bar
    assert engine._trend is Trend.HAUSSIERE
    steps = feed(engine, swing_bars(SWINGS[6:8], first=8))  # minutes 6 and 7 missing
    assert steps[0].state.trend is Trend.INDETERMINEE and steps[0].state.regime is Regime.INDISPONIBLE
    assert engine.totals.breaks == 1 and engine.totals.resets == 1
    rows = [(14, 16, 8, 10), (10, 22, 10, 20), (20, 21, 15, 16), (16, 24, 16, 23)]
    later = feed(engine, swing_bars(rows, first=10))
    (bos,) = events(later, K.BOS)
    assert bos.text.endswith(
        "première cassure depuis la remise à zéro de la structure (trou de données entre 20:06:00 et "
        "20:08:00) "
        ": structure haussière"
    )


def test_a_minute_without_trades_is_not_a_hole(cfg: FluxesConfig, calendar: CmeCalendar) -> None:
    engine = make(cfg, calendar)
    feed(engine, swing_bars(SWINGS[:6]))
    steps = feed(engine, [empty(6, base=EVENING), *swing_bars(SWINGS[6:9], first=7)])
    assert engine.totals.breaks == 0 and engine.totals.traded == 9 and engine.totals.complete == 10
    assert steps[0].state.complete and steps[0].state.close_ticks is None
    assert steps[-1].state.trend is Trend.HAUSSIERE
    assert [e.kind for e in events(steps, K.SOMMET)] == [K.SOMMET]  # the bar after the empty minute is used


def test_bars_out_of_order_or_of_another_symbol_are_refused(cfg: FluxesConfig, calendar: CmeCalendar) -> None:
    engine = make(cfg, calendar)
    engine.on_bar(bar(1, 0, 1, 0, 0))
    with pytest.raises(ContractViolationError, match="hors de l'ordre"):
        engine.on_bar(bar(0, 0, 1, 0, 0))
    with pytest.raises(ContractViolationError, match="MESZ6"):
        engine.on_bar(replace(bar(2, 0, 1, 0, 0), symbol="MESZ6"))


# -------------------------------------------------------------------------------------- breakouts
OPENING = [bar(m, 4, 8, 0, 4) for m in range(5)]  # opening range 5 min: 6000.00 - 6002.00


def test_breakout_of_the_opening_range_held(cfg: FluxesConfig, calendar: CmeCalendar) -> None:
    engine = make(cfg, calendar)
    steps = feed(engine, [*OPENING, bar(5, 4, 11, 4, 10), bar(6, 10, 13, 9, 12), bar(7, 12, 12, 10, 11)])
    (breakout,) = events(steps, K.CASSURE)
    assert breakout.text == (
        "cassure haussière : clôture 6002.50 au-dessus du haut de l'opening range 5 min (6002.00), clôture "
        "précédente 6001.00 ; suivie sur 2 clôture(s)"
    )
    assert breakout.at_ns == RTH + 6 * MINUTE and breakout.level_ticks == P + 8
    (held,) = events(steps, K.CASSURE_TENUE)
    assert held.event_id == f"{breakout.event_id}-SUIVI" and held.refers_to == breakout.event_id
    assert held.at_ns == RTH + 8 * MINUTE and held.window == (RTH + 5 * MINUTE, RTH + 8 * MINUTE)
    assert "aucune des 2 clôture(s) suivantes revenue de l'autre côté" in held.text


def test_false_breakout_then_breakout_the_other_way(cfg: FluxesConfig, calendar: CmeCalendar) -> None:
    engine = make(cfg, calendar)
    steps = feed(engine, [*OPENING, bar(5, 4, 11, 4, 10), bar(6, 10, 10, 6, 7)])
    false, down = events(steps[-1:], K.FAUSSE_CASSURE, K.CASSURE)
    assert (false.kind, down.kind) == (K.FAUSSE_CASSURE, K.CASSURE)
    (up,) = events(steps[-2:-1], K.CASSURE)
    assert (up.sens, false.sens, down.sens) == (Sens.HAUSSE, Sens.HAUSSE, Sens.BAISSE)
    assert false.text.endswith("ou à son niveau, à la clôture n° 1 sur 2")
    assert down.text.startswith("cassure baissière : clôture 6001.75 sous le haut de l'opening range 5 min")


def test_levels_at_the_same_price_break_together(cfg: FluxesConfig, calendar: CmeCalendar) -> None:
    engine = make(cfg, calendar)
    steps = feed(engine, [bar(-1, 4, 8, 0, 4), *OPENING, bar(5, 4, 11, 4, 10)])
    (breakout,) = events(steps, K.CASSURE)
    assert "au-dessus du plus haut de la nuit et haut de l'opening range 5 min (6002.00)" in breakout.text
    assert breakout.quality is QualityStatus.DEGRADED
    assert breakout.reasons == ("plus haut de la nuit : enregistrement commencé à 09:29:00",)


def test_a_breakout_followed_by_an_incomplete_bar_is_undetermined(
    cfg: FluxesConfig, calendar: CmeCalendar
) -> None:
    engine = make(cfg, calendar)
    steps = feed(
        engine, [*OPENING, bar(5, 4, 11, 4, 10), bar(6, 10, 13, 9, 12, gaps=["1 message(s) perdu(s)"])]
    )
    (undetermined,) = events(steps, K.CASSURE_INDETERMINEE)
    assert undetermined.sens is Sens.HAUSSE
    assert undetermined.text.endswith(
        "indéterminé : barre de 09:36:00 aux transactions incomplètes (1 message(s) perdu(s))"
    )
    assert undetermined.quality is QualityStatus.DEGRADED and not undetermined.facts
    end_events, closed = engine.finish()
    assert closed is not None and not end_events


def test_the_end_of_the_stream_leaves_follow_ups_undetermined(
    cfg: FluxesConfig, calendar: CmeCalendar
) -> None:
    engine = make(cfg, calendar)
    feed(engine, [*OPENING, bar(5, 4, 11, 4, 10)])
    end_events, closed = engine.finish()
    (undetermined,) = end_events
    assert undetermined.kind is K.CASSURE_INDETERMINEE
    assert undetermined.text.endswith("indéterminé : fin du flux avant la fin du suivi")
    assert closed is not None and closed.trading_day == DAY
    assert engine.totals.events[K.CASSURE_INDETERMINEE] == 1


# ----------------------------------------------------------------------- consolidation and expansion
def test_consolidation_exit_and_range_expansion(cfg: FluxesConfig, calendar: CmeCalendar) -> None:
    engine = make(cfg, calendar)
    wide = [bar(m, 4, 8, 0, 4, base=EVENING) for m in range(5)]
    narrow = [bar(m, 4, 6, 2, 4, base=EVENING) for m in range(5, 9)]
    steps = feed(engine, [*wide, *narrow])
    (zone,) = events(steps, K.CONSOLIDATION)
    assert zone.text == (
        "consolidation : 4 barres complètes consécutives depuis 20:05 entre 6000.50 et 6001.50, hauteur 4 "
        "ticks "
        "= 0.50 x l'étendue de référence (8 ticks, médiane des 5 barres précédentes)"
    )
    assert steps[-1].state.consolidation is not None and steps[-1].state.consolidation.high_ticks == P + 6
    out = feed(
        engine,
        [
            bar(9, 4, 30, 4, 28, base=EVENING),
            bar(10, 28, 29, 24, 25, base=EVENING),
            bar(11, 25, 26, 20, 22, base=EVENING),
        ],
    )
    kinds = [e.kind for e in out[0].events]
    assert kinds[:2] == [K.SORTIE_CONSOLIDATION, K.EXPANSION_BARRE]
    exit_, expansion = out[0].events[:2]
    assert (exit_.sens, expansion.sens) == (Sens.HAUSSE, Sens.HAUSSE)
    assert exit_.text.startswith(
        "sortie de consolidation haussière : clôture 6007.00 au-dessus du haut de la"
    )
    assert expansion.text.startswith(
        "expansion de range : étendue vraie 26 ticks = 6.5 x l'étendue de référence (4 ticks, médiane des 5 "
    )
    assert out[0].state.consolidation is None
    assert [e.kind for e in events(out, K.CASSURE_TENUE)] == [K.CASSURE_TENUE]


def test_session_range_against_previous_sessions(cfg: FluxesConfig, calendar: CmeCalendar) -> None:
    history = [summary(date(2026, 11, 30), 40, 0, 20), summary(date(2026, 12, 1), 60, 0, 20)]
    engine = make(cfg, calendar, history=history)
    steps = feed(engine, [bar(0, 0, 20, 0, 10), bar(1, 10, 40, 10, 30), bar(2, 30, 52, 30, 50)])
    (expansion,) = events(steps, K.EXPANSION_SEANCE)
    assert expansion.at_ns == RTH + 3 * MINUTE and expansion.sens is Sens.HAUSSE  # a new high made it
    assert expansion.text == (
        "expansion de la séance : étendue 52 ticks depuis l'ouverture = 1.04 x la médiane des 2 séances "
        "précédentes complètes (50 ticks)"
    )
    assert steps[1].state.session_range_ratio == pytest.approx(40 / 50)
    assert not events(feed(engine, [bar(3, 50, 60, 0, 55)]), K.EXPANSION_SEANCE)  # once per day


# ----------------------------------------------------------------------------------------- regimes
def test_directional_then_rotational_regime(cfg: FluxesConfig, calendar: CmeCalendar) -> None:
    engine = make(cfg, calendar)
    closes = [0, 2, 4, 6, 8, 10, 8, 10, 8]
    rows = [
        (a if i else 0, max(a, b), min(a, b), b)
        for i, (a, b) in enumerate(zip([0, *closes], closes, strict=False))
    ]
    steps = feed(engine, [bar(30 + i, *row) for i, row in enumerate(rows)])
    found = [(steps.index(s), e) for s in steps for e in s.events if e.kind is K.REGIME]
    assert [i for i, _ in found] == [5, 8]
    assert found[0][1].text == (
        "régime directionnel (avant : indisponible) : rendement d'efficacité des clôtures sur 5 barres 1.00 "
        "(déplacement net 10 ticks pour un trajet de 10 ticks) ; 0 croisement(s) de la VWAP de séance"
    )
    assert found[1][1].text.startswith(
        "régime rotationnel (avant : directionnel) : rendement d'efficacité des clôtures sur 5 barres 0.20"
    )
    assert steps[-1].state.regime is Regime.ROTATIONNEL and steps[-1].state.efficiency_ratio == pytest.approx(
        0.2
    )


# ------------------------------------------------------------------------------ days and history
def test_previous_session_levels_come_from_the_day_summaries(
    cfg: FluxesConfig, calendar: CmeCalendar
) -> None:
    engine = make(cfg, calendar, history=[summary(date(2026, 12, 1), 40, -8, 12)])
    (step,) = feed(engine, [bar(-30, 0, 2, -2, 0)])
    assert step.events[0].text == (
        "niveaux de la veille : plus haut de la veille 6010.00 ; plus bas de la veille 5998.00 ; dernier "
        "prix de "
        "la veille 6003.00"
    )
    assert step.events[0].quality is QualityStatus.OK
    gap = make(cfg, calendar, history=[summary(date(2026, 11, 30), 40, -8, 12)])
    (late,) = feed(gap, [bar(-30, 0, 2, -2, 0)])
    high = level(late.state.levels, "veille.haut")
    assert high.coverage is Coverage.PARTIAL and high.note == (
        "séance du 2026-11-30 : 1 jour(s) ouvré(s) sans séance enregistrée depuis (jour férié ou séance non "
        "enregistrée)"
    )
    weekend = make(cfg, calendar, history=[summary(date(2026, 11, 27), 40, -8, 12)])
    (monday,) = feed(weekend, [bar(0, 0, 2, -2, 0, base=ns(2026, 11, 30, 14, 30))])
    assert level(monday.state.levels, "veille.haut").coverage is Coverage.COMPLETE


def test_a_day_closes_into_a_summary_the_next_day_uses(cfg: FluxesConfig, calendar: CmeCalendar) -> None:
    engine = make(cfg, calendar)
    before = ns(2026, 12, 1, 14, 30)
    feed(engine, [bar(m, 2, 9, -3, 4, base=before) for m in range(3)])
    (step,) = feed(engine, [bar(-30, 0, 2, -2, 0)])  # 09:00 on the next trading day
    closed = step.closed_day
    assert closed is not None and closed.trading_day == date(2026, 12, 1)
    assert closed.rth_open == Level(
        "seance.ouverture", "ouverture de la séance", P + 2, Coverage.COMPLETE, before
    )
    assert (
        closed.rth_high.coverage is Coverage.PARTIAL and closed.rth_high.note == "aucune barre après 09:33:00"
    )
    assert closed.rth_range_ticks is None and closed.complete_levels == 1
    assert DaySummary.from_dict(json.loads(json.dumps(closed.to_dict()))) == closed
    assert step.events[0].text.startswith(
        "niveaux de la veille : plus haut de la veille 6002.25 (partiel : séance"
    )
    line = summary_line(closed, cfg.instruments["ES"])
    assert line.startswith("Journée 2026-12-01 ESZ6 : ouverture de la séance 6000.50 (complet) ;")
    assert "plus haut de la nuit indisponible" in line


def test_the_last_price_depends_only_on_the_end_of_the_session(
    cfg: FluxesConfig, calendar: CmeCalendar
) -> None:
    def last_of(bars: list[Bar]) -> tuple[Level, Level]:
        engine = make(cfg, calendar)
        feed(engine, bars)
        _, closed = engine.finish()
        assert closed is not None
        return closed.rth_last, closed.rth_high

    lost = Bar(
        "ESZ6", RTH + 389 * MINUTE, RTH + 390 * MINUTE, None, None, None, None, (), ("1 message(s) perdu(s)",)
    )
    # Recording started at 15:57 New York: the high misses most of the session, the last price nothing.
    last, high = last_of([bar(387, 0, 2, -2, 1), bar(388, 1, 3, 0, 2), bar(389, 2, 4, 1, 3)])
    assert last == Level(
        "seance.dernier", "dernier prix de la séance", P + 3, Coverage.COMPLETE, RTH + 389 * MINUTE
    )
    assert high.coverage is Coverage.PARTIAL and high.note == "enregistrement commencé à 15:57:00"
    # A minute without trades after the last one, fully observed: still complete.
    last, _ = last_of([bar(387, 0, 2, -2, 1), bar(388, 1, 3, 0, 2), empty(389)])
    assert last.coverage is Coverage.COMPLETE and last.price_ticks == P + 2
    # A later trade may be missing: a hole, or a bar with lost messages, after the last trade.
    last, _ = last_of([bar(387, 0, 2, -2, 1), empty(389)])
    assert last.coverage is Coverage.PARTIAL and last.note == "1 trou(s) après la dernière transaction"
    last, _ = last_of([bar(387, 0, 2, -2, 1), bar(388, 1, 3, 0, 2), lost])
    assert last.note == "1 barre(s) aux transactions incomplètes depuis la dernière transaction"
    last, _ = last_of([bar(387, 0, 2, -2, 1), bar(388, 1, 3, 0, 2)])
    assert last.note == "aucune barre après 15:59:00"
    # A hole BEFORE the bar of the last trade cannot change it.
    last, _ = last_of([bar(387, 0, 2, -2, 1), bar(389, 2, 4, 1, 3)])
    assert last.coverage is Coverage.COMPLETE


def test_day_summaries_on_disk(tmp_path: Path) -> None:
    assert days_dir(tmp_path, DataMode.LIVE) == days_dir(tmp_path, DataMode.REPLAY)
    assert days_dir(tmp_path, DataMode.LIVE) == tmp_path / "analytics" / "live" / "market_structure" / "jours"
    assert days_dir(tmp_path, DataMode.SYNTHETIC_TEST).parts[-3] == "synthetic_test"
    folder = days_dir(tmp_path, DataMode.SYNTHETIC_TEST)
    full = summary(date(2026, 12, 1), 40, -8, 12)
    partial = summary(date(2026, 12, 1), 30, -8, 12, partial="enregistrement commencé à 12:00:00")
    assert "enregistré (4/6 niveaux complets)" in save_summary(folder, full)
    assert "conservé : celui déjà enregistré a plus de niveaux complets (4/6 contre 0/6)" in save_summary(
        folder, partial
    )
    loaded, problems = load_history(folder, "ESZ6")
    assert loaded == [full] and not problems
    summary_path(folder, "ESZ6", date(2026, 12, 2)).write_text("{pas du json", encoding="utf-8")
    loaded, problems = load_history(folder, "ESZ6")
    assert loaded == [full] and len(problems) == 1 and problems[0].startswith("ESZ6_2026-12-02.json : ")
    assert load_history(folder, "MESZ6") == ([], [])


def test_dispatcher_loads_each_symbol_history_once(cfg: FluxesConfig, calendar: CmeCalendar) -> None:
    asked: list[str] = []

    def history(symbol: str) -> list[DaySummary]:
        asked.append(symbol)
        return [summary(date(2026, 12, 1), 40, -8, 12)]

    structure = MarketStructure(
        calendar, PARAMS, display_timezone="America/New_York", close_grace_ns=2 * NS, history=history
    )
    spec = cfg.instruments["ES"]
    structure.on_bar(bar(0, 0, 2, -2, 0), spec)
    step = structure.on_bar(bar(1, 0, 2, -2, 0), spec)
    assert asked == ["ESZ6"] and level(step.state.levels, "veille.haut").price_ticks == P + 40
    ((end_events, closed),) = structure.finish()
    assert not end_events and closed is not None


# ----------------------------------------------------------------------------------------- render
def test_event_line_and_summary_lines(cfg: FluxesConfig, calendar: CmeCalendar) -> None:
    engine = make(cfg, calendar)
    steps = feed(engine, swing_bars())
    bos = events(steps, K.BOS)[0]
    line = event_line(bos, lambda t: "20:06:00 EST")
    assert line == (
        "  -> 20:06:00 EST ESZ6 STRUCTURE [fait observé ; NON VALIDÉ STATISTIQUEMENT] : BREAK OF STRUCTURE "
        "haussier : clôture 6004.00 au-dessus du dernier sommet 6003.50 (barre de 20:01) ; première cassure "
        "de "
        "la journée : structure haussière"
    )
    lines = structure_summary_lines(engine)
    assert lines[0].startswith("--- Structure de marché v1 ESZ6 : NON VALIDÉE STATISTIQUEMENT")
    assert (
        "Sommets : 2 ; creux : 3 (pivots de 1 barres) ; Break of Structure : 2 ; Market Structure Shift : 1"
        in lines[2]
    )
