"""Regimes v2 (docs/formulas/regimes_v2.md), a study apart frozen before its own window: the regime known
before each bar at two thresholds fixed in advance, each side of the frozen confluences and of the specs in
each regime against the bars of the same session, regime and side, Holm at each of the two looks, the rule of
classification fixed in advance, the register and the specs never written (SYNTHETIC_TEST rows only: every
effect is planted on purpose, never measured on a market)."""

from __future__ import annotations

import functools
import json
import math
import random
import shutil
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from fluxes import cli
from fluxes.config.loader import FluxesConfig, load_config
from fluxes.config.models import ConfigurationSettings, ConfluenceSettings
from fluxes.configurations.engine import HOLDING_FAMILIES, occurrences
from fluxes.configurations.evaluation import Market
from fluxes.configurations.spec import Spec, parse_spec
from fluxes.contradictions.engine import Rules
from fluxes.core.enums import Direction
from fluxes.core.time import NS_PER_S, datetime_to_ns
from fluxes.discovery import regime_study as v1
from fluxes.discovery import regime_v2 as rv
from fluxes.discovery import regime_v2_render as render
from fluxes.intelligence import fusion
from fluxes.intelligence.fusion import ACHAT, BOOK, PRICES, SIDES, VENTE, BarFacts, FusionRow, FutureCell
from fluxes.multi_horizon.outcomes import CostAssumption, cost_assumption, horizons_from
from fluxes.multi_horizon.position import outcome, risk_stop_ticks
from fluxes.validation.confluences import Confluence, Frozen, StateCondition, frozen_to_dict, one_contract

SHIPPED_SEAL = "39aa116a5f8f8785"
"""The seal of the definition frozen on 2026-12-14 before the open: any change to v2 shows here first."""
ROOT = Path(__file__).resolve().parents[2]
FP = "0123456789abcdef"
HORIZON = "15 min"
FIVE = "5 min"
STEP = v1.STEP_HORIZON
BARS = 60
ALL_DATA = {"prix": True, "agresseur": True, "carnet": True}
HOT = StateCondition("volatilite", "FORTE")
REGIME = v1.RegimeSettings(reaction_ns=5 * NS_PER_S)
SETTINGS = ConfluenceSettings(
    schema_version=1,
    status="PROVISIONAL",
    alpha=0.05,
    replicates=999,
    seed=11,
    confidence=0.9,
    default_evaluation_days=10,
    min_evaluation_days=5,
    max_evaluation_days=120,
    min_present=10,
    min_present_days=3,
    min_compared=10,
    ok_bars_only=True,
    candidates_file="research/private/confluences.yaml",
    register_file="research/private/confluences_gelees.jsonl",
)
SPEC_SETTINGS = ConfigurationSettings(
    schema_version=1,
    status="PROVISIONAL",
    specs_dir="research/specs",
    alpha=0.05,
    replicates=999,
    seed=20261209,
    confidence=0.95,
    min_evaluation_days=5,
    max_evaluation_days=120,
    min_trades=10,
    min_trade_days=3,
    min_compared=10,
    max_judged_horizons=2,
    max_window_bars=10,
    ok_bars_only=True,
)
KINDS = (
    *("down", "up", "down", "up", "flat", "down", "up", "down", "up", "down"),
    *("up", "down", "up", "flat", "down", "up", "down", "up", "down", "up"),
)
"""Twenty sessions of the window: nine falling, nine rising, two flat."""
UP = "structure/CASSURE_TENUE/HAUSSE"
DOWN = "structure/CASSURE_TENUE/BAISSE"
STACKED_BUY = "orderflow/DESEQUILIBRES_EMPILES/ACHAT"
STACKED_SELL = "orderflow/DESEQUILIBRES_EMPILES/VENTE"
BELOW = {"options_spot_zero_gamma": "AU_DESSOUS"}
ES_CONDITIONS: dict[str, str] = {
    "periode": "MATINEE",
    "volatilite": "NORMALE",
    "tendance_volatilite": "STABLE",
    "directionnalite": "RANGE",
    "regime_structure": "ROTATIONNEL",
    "options_fraicheur": "OK",
    "options_spot_zero_gamma": "AU_DESSUS",
    "options_gex_vol": "NEGATIF",
    "options_gex_oi": "NEGATIF",
    "intermarche_correspondance": "OK",
}


# ------------------------------------------------------------------------------------------- helpers
def archive(k: int) -> date:
    """A discovery session ``k`` days before the last one."""
    return rv.LAST_DISCOVERY - timedelta(days=k)


def window(k: int) -> date:
    """The ``k``-th session of the window (1: the day of the freeze)."""
    return rv.FROZEN_ON + timedelta(days=k - 1)


def open_ns(day: date) -> int:
    """09:30 New York: 14:30 UTC from November to March."""
    return datetime_to_ns(datetime(day.year, day.month, day.day, 14, 30, tzinfo=UTC))


def _move(step: int) -> FutureCell:
    return FutureCell("COMPLET", step, 1, 1, Decimal("0"), Decimal("0"))


def bar(
    day: date, minute: int, step: int, *, hot: bool = False, buy: float = 0.0, sell: float = 0.0
) -> FusionRow:
    """A bar of MES from 09:30 New York + ``minute``, known 62 s after its start, with its move at one
    minute (``step`` ticks) and its results at 15 min."""
    start = open_ns(day) + minute * 60 * NS_PER_S
    facts = BarFacts(
        symbol="MESZ6",
        instrument="MES",
        day=day,
        bar_start_ns=start,
        known_ns=start + 62 * NS_PER_S,
        known_label="test",
        bar_quality="OK",
        complete=ALL_DATA,
        stopped=(),
        costs="test",
        fingerprint=FP,
        conditions=(("periode", "OUVERTURE"), ("volatilite", "FORTE" if hot else "NORMALE")),
        events=frozenset(),
        degraded_events=frozenset(),
        options_events=frozenset(),
    )
    result = FutureCell("COMPLET", 0, 0, 0, Decimal(f"{buy:.2f}"), Decimal(f"{sell:.2f}"))
    return FusionRow(facts, {HORIZON: result, STEP: _move(step)})


def steps(kind: str) -> list[int]:
    """One-minute moves of a session: rising (0, 1, 2 ticks), falling, flat (+1, -1 in turn), or weakly
    falling or rising (flat with one move in five against: 1.0 <= |t| < 1.96 once classified)."""
    if kind == "up":
        return [i % 3 for i in range(BARS)]
    if kind == "down":
        return [-(i % 3) for i in range(BARS)]
    flat = [1 if i % 2 == 0 else -1 for i in range(BARS)]
    if kind == "flat":
        return flat
    weak_down = [-1 if i % 5 == 0 else x for i, x in enumerate(flat)]
    return weak_down if kind == "weak_down" else [-x for x in weak_down]


def market(
    plan: Sequence[tuple[date, str]], *, sell_edge_down: float = 0.0, seed: int = 5
) -> list[FusionRow]:
    """Sessions of ``plan``; one bar in two is HOT. In a falling session, selling a HOT bar earns
    ``sell_edge_down`` dollars more than selling another bar; nothing elsewhere. A shift per session shared
    by its bars; 2.50 $ of costs a side."""
    rng = random.Random(seed)
    out: list[FusionRow] = []
    for day, kind in plan:
        shift = rng.gauss(0.0, 3.0)
        edge = sell_edge_down if kind == "down" else 0.0
        for i, step in enumerate(steps(kind)):
            hot = i % 2 == 0
            base = shift + rng.gauss(0.0, 10.0) - (edge if hot else 0.0)
            out.append(bar(day, i, step, hot=hot, buy=base - 2.5, sell=-base - 2.5))
    return out


def frozen(
    sens: str = VENTE,
    name: str = "R1",
    day: date = rv.CONFLUENCES_FROZEN_BY,
    previous: str = "",
    rank: int = 0,
) -> Frozen:
    confluence = Confluence(name, "écrite avant toute évaluation (test)", "MES", sens, HORIZON, (HOT,), 20)
    start = datetime_to_ns(datetime(day.year, day.month, day.day, 22, 0, tzinfo=UTC))
    return Frozen(confluence, start + rank, day, FP, previous)


def study(
    rows: Sequence[FusionRow],
    register: Sequence[Frozen],
    *,
    specs: Sequence[Spec] = (),
    markets: Mapping[str, Market] | None = None,
    found: Mapping[str, Any] | None = None,
) -> rv.StudyV2:
    return rv.run(
        register=register,
        specs=specs,
        rows=rows,
        regime_settings=REGIME,
        confluence_settings=SETTINGS,
        markets=markets or {},
        found=found or {},
        durations={HORIZON: 900 * NS_PER_S, FIVE: 300 * NS_PER_S},
        reaction_ns=5 * NS_PER_S,
    )


PLAN = [(archive(2), "down"), (archive(1), "up"), (archive(0), "weak_down")]
PLAN += [(window(k), kind) for k, kind in enumerate(KINDS, start=1)]


@functools.cache
def planted() -> rv.StudyV2:
    """Three discovery sessions and the twenty of the first look; selling the confluence earns more in
    falling sessions only."""
    return study(market(PLAN, sell_edge_down=12.0), [frozen(VENTE)])


def cell(s: rv.StudyV2, side: str, regime: str, part: str, threshold: float = rv.PRIMARY) -> rv.Cell:
    [found] = [
        c
        for c in s.cells
        if (c.side, c.regime, c.part, c.threshold) == (side, regime, part, threshold) and c.system == "R1"
    ]
    return found


def labels_of(rows: Sequence[FusionRow]) -> tuple[list[rv.BarLabel], rv.Audit]:
    chosen = one_contract(rows)
    labels, audit, _ = rv.label_bars(rows, chosen, v1.label_regimes(rows, chosen, REGIME), REGIME)
    return sorted(labels.values(), key=lambda b: (b.day, b.start_ns)), audit


# ------------------------------------------------------------------------------------------- definition
def test_the_definition_is_sealed_and_rests_on_v1_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    assert rv.seal() == SHIPPED_SEAL
    d = rv.definition()
    assert d["seuil_primaire"] == 1.0 and d["seuil_sensibilite"] == 1.96
    assert d["regards"] == [20, 40] and d["alpha_par_regard"] == 0.025
    assert d["minimums"] == [30, 8] and d["confluences_attendues"] == 4
    assert d["fiches"] == ["A-v1", "B-v1", "C-v1", "D1-v1", "D2-v1", "E-v1", "F-v1"]
    assert (rv.FROZEN_ON.isoformat(), rv.LAST_DISCOVERY.isoformat()) == ("2026-12-14", "2026-12-13")
    rv.check_v1()
    monkeypatch.setattr(v1, "THRESHOLD", 2.0)
    with pytest.raises(RuntimeError, match="regimes_confluences_v1 a changé"):
        rv.check_v1()


# ------------------------------------------------------------------------------------- no future data
def test_the_regime_is_the_t_of_the_drift_since_the_open_at_both_thresholds() -> None:
    moves = steps("weak_down")
    labels, _ = labels_of(market([(window(1), "weak_down")]))
    assert len(labels) == BARS
    for i, lab in enumerate(labels):
        n = max(0, i - 1)  # bars 0 .. i-2 ended, with the margin, before bar i is known
        assert lab.steps == n
        if n < v1.MIN_STEPS:
            assert lab.primary == lab.sensitivity == v1.INDETERMINE
            continue
        x = moves[:n]
        m = sum(x) / n
        s2 = sum((v - m) ** 2 for v in x) / (n - 1)
        t = m / math.sqrt(s2 / n)
        assert lab.t == pytest.approx(t)
        assert 1.0 <= -t < 1.96
        assert (lab.primary, lab.sensitivity) == (v1.BAISSIER, v1.LATERAL)
    # the bound counts as directional; fewer than 30 moves: no regime
    assert v1.regime_of(1.0, 30, REGIME, rv.PRIMARY) == v1.HAUSSIER
    assert v1.regime_of(-1.0, 30, REGIME, rv.PRIMARY) == v1.BAISSIER
    assert v1.regime_of(0.999, 30, REGIME, rv.PRIMARY) == v1.LATERAL
    assert v1.regime_of(-1.5, 30, REGIME, rv.SENSITIVITY) == v1.LATERAL
    assert v1.regime_of(5.0, 29, REGIME, rv.PRIMARY) == v1.INDETERMINE


def test_a_regime_rests_only_on_moves_ended_before_its_bar() -> None:
    rows = market([(window(1), "down"), (window(2), "up")])
    labels, audit = labels_of(rows)
    assert audit.bars == 2 * BARS and audit.classified == 2 * (BARS - 31)
    assert audit.differences == 0 and audit.late == 0
    assert audit.min_gap_ns == 55 * NS_PER_S  # >= the margin of 30 s
    reference = {(b.day, b.start_ns): (b.steps, b.t, b.primary, b.sensitivity) for b in labels}

    def key(b: rv.BarLabel) -> tuple[int, float, str, str]:
        return b.steps, b.t, b.primary, b.sensitivity

    for cut in (31, 40, 59):
        # what follows bar ``cut`` (its own move and the previous bar's, not ended yet) is rewritten
        changed = [
            FusionRow(r.facts, {**r.futures, STEP: _move(99)})
            if r.facts.bar_start_ns >= open_ns(r.facts.day) + (cut - 1) * 60 * NS_PER_S
            else r
            for r in rows
        ]
        after, check = labels_of(changed)
        assert check.differences == 0
        for b in after:
            if b.start_ns <= open_ns(b.day) + cut * 60 * NS_PER_S:
                assert key(b) == reference[(b.day, b.start_ns)]
        # the table cut at bar ``cut`` gives the same regime to every bar up to it
        cut_rows = [r for r in rows if r.facts.bar_start_ns <= open_ns(r.facts.day) + cut * 60 * NS_PER_S]
        for b in labels_of(cut_rows)[0]:
            assert key(b) == reference[(b.day, b.start_ns)]


def test_the_audit_catches_a_regime_that_looked_ahead() -> None:
    rows = market([(window(1), "down")])
    chosen = one_contract(rows)
    leaky = replace(REGIME, margin_ns=-120 * NS_PER_S)  # its own move and the next one counted
    _, audit, _ = rv.label_bars(rows, chosen, v1.label_regimes(rows, chosen, leaky), REGIME)
    assert audit.differences > 0
    _, audit, _ = rv.label_bars(rows, chosen, v1.label_regimes(rows, chosen, leaky), leaky)
    assert audit.differences == 0 and audit.late > 0 and audit.min_gap_ns is not None
    assert audit.min_gap_ns < 0


# ------------------------------------------------------------------------------------------- calendar
def test_the_calendar_of_discovery_and_of_the_two_looks() -> None:
    assert (rv.FROZEN_ON - rv.LAST_DISCOVERY).days == 1
    days = [archive(k) for k in range(4)] + [window(k) for k in range(1, 46)]
    cal = rv.calendar(days, [archive(3)])
    assert cal.archive == (archive(2), archive(1), archive(0))
    assert cal.left_out == (archive(3),)
    assert cal.days(rv.LOOK_1) == tuple(window(k) for k in range(1, 21))
    assert cal.days(rv.LOOK_2) == tuple(window(k) for k in range(1, 41))
    assert cal.days(rv.LATER) == tuple(window(k) for k in range(41, 46))
    assert cal.complete(rv.LOOK_1) and cal.complete(rv.LOOK_2)
    assert cal.part_of(archive(3)) is None and cal.part_of(archive(0)) == rv.ARCHIVE
    assert cal.part_of(window(1)) == rv.WINDOW and cal.part_of(window(41)) == rv.LATER
    short = rv.calendar(days[:11])
    assert len(short.window) == 7 and short.later == ()
    assert not short.complete(rv.LOOK_1) and not short.complete(rv.LOOK_2)


# --------------------------------------------------------------------------------------- distribution
def test_the_regimes_per_session_and_per_half_hour_at_both_thresholds() -> None:
    s = planted()
    lines = {line.day: line for line in s.sessions}
    assert len(lines) == len(PLAN)
    weak = lines[archive(0)]
    assert (weak.instrument, weak.part, weak.bars) == ("MES", rv.ARCHIVE, BARS)
    assert weak.counts[0] == {v1.INDETERMINE: 31, v1.BAISSIER: 29}
    assert weak.counts[1] == {v1.INDETERMINE: 31, v1.LATERAL: 29}
    assert weak.episodes[0] == {v1.BAISSIER: 1}
    assert weak.final_t is not None and -1.96 < weak.final_t <= -1.0
    assert weak.drift_ticks == sum(steps("weak_down"))
    assert lines[window(1)].part == rv.WINDOW
    slots = [x for x in s.slots if x.part == rv.ARCHIVE]
    assert [(x.start, x.local) for x in slots] == [("09:30", "15:30"), ("10:00", "16:00")]
    assert sum(sum(x.counts[0].values()) for x in slots) == 3 * BARS
    assert slots[0].counts[0] == {v1.INDETERMINE: 90}  # bars 0 to 29 of the three sessions
    assert slots[1].counts[0][v1.INDETERMINE] == 3  # bar 30
    available = {(a.part, a.threshold, a.regime): a for a in s.available if a.instrument == "MES"}
    bull = available[(rv.ARCHIVE, rv.PRIMARY, v1.HAUSSIER)]
    assert (bull.bars, bull.sessions, bull.episodes, bull.enough) == (29, 1, 1, False)
    bear = available[(rv.ARCHIVE, rv.PRIMARY, v1.BAISSIER)]
    assert (bear.bars, bear.sessions) == (58, 2)
    assert available[(rv.ARCHIVE, rv.SENSITIVITY, v1.BAISSIER)].sessions == 1
    assert available[(rv.WINDOW, rv.PRIMARY, v1.BAISSIER)].sessions == 9
    assert available[(rv.WINDOW, rv.PRIMARY, v1.BAISSIER)].enough
    assert rv.slot_of(open_ns(window(1)) + 44 * 60 * NS_PER_S, window(1), REGIME) == "10:00"
    july = date(2027, 7, 1)  # summer time: 09:30 New York is 13:30 UTC
    summer = datetime_to_ns(datetime(2027, 7, 1, 13, 30, tzinfo=UTC)) + 31 * 60 * NS_PER_S
    assert rv.slot_of(summer, july, REGIME) == "10:00"


# ------------------------------------------------------------------------------------- tested results
def test_a_sell_edge_planted_in_falling_sessions_is_found_on_its_side_and_regime_only() -> None:
    s = planted()
    assert s.confluences == ("R1",) and s.ignored == () and len(s.missing_specs) == 7
    assert s.family == 6 and s.min_sessions == 8  # 2^8 > 6 / 0.025
    assert len(s.cells) == 4 * 2 * 7
    assert len(s.calendar.window) == 20 and s.calendar.complete(rv.LOOK_1)
    sold = cell(s, VENTE, v1.BAISSIER, rv.LOOK_1)
    assert (sold.n, sold.sessions, sold.sessions_part) == (9 * 14, 9, 20)
    assert sold.mean > 0 and sold.excess > 0 and sold.reference < sold.mean
    assert sold.p_net is not None and sold.p_net[1] == pytest.approx(1 / 2**9) and sold.p_net[2] == 9
    assert sold.p_value == pytest.approx(1 / 2**9)
    assert sold.adjusted == pytest.approx(6 / 2**9)
    assert sold.status == rv.VALIDATED
    assert sold.trades.count == 9 * 2  # 15 min apart: two of the fourteen HOT bars of each session
    assert sold.exposure == 9 * 29
    bought = cell(s, ACHAT, v1.BAISSIER, rv.LOOK_1)
    assert bought.n == sold.n and bought.mean < 0 and bought.status == rv.NOT_VALIDATED
    for side in (ACHAT, VENTE):
        assert cell(s, side, v1.HAUSSIER, rv.LOOK_1).status == rv.NOT_VALIDATED
        flat = cell(s, side, v1.LATERAL, rv.LOOK_1)
        assert flat.status == rv.INSUFFICIENT and flat.missing == (
            "28 observation(s) < 30",
            "2 séance(s) < 8",
        )
        assert flat.p_value is None
        assert cell(s, side, v1.BAISSIER, rv.LOOK_2).status == "EN ATTENTE (20/40 séances)"
        found = cell(s, side, v1.BAISSIER, rv.ARCHIVE)
        assert found.status == rv.EXPLORATORY and found.p_value is not None  # 2 sessions, 28 bars
    every = cell(s, VENTE, v1.EVERY, rv.LOOK_1)
    assert not every.in_family and every.status == rv.DESCRIBED and every.n == 18 * 14 + 2 * 14
    loose = cell(s, VENTE, v1.BAISSIER, rv.LOOK_1, rv.SENSITIVITY)
    assert not loose.in_family and loose.n == sold.n and loose.p_value is None
    [verdict] = s.verdicts
    assert verdict.label == rv.BEARISH
    assert verdict.validated == ((VENTE, v1.BAISSIER, rv.LOOK_1),)
    assert verdict.notes == (f"VENTE en BAISSIER ({rv.LOOK_1}) : même sens au seuil 1,96 (126 observations)",)
    assert verdict.unjudged == (f"{v1.LATERAL} (28 observation(s) sur 2 séance(s))",)
    assert s.audit.differences == 0 and s.audit.late == 0


def test_without_an_edge_no_cell_is_validated() -> None:
    s = study(market(PLAN, seed=6), [frozen(VENTE)])
    statuses = {c.status for c in s.cells if c.part == rv.LOOK_1 and c.in_family}
    assert rv.VALIDATED not in statuses and rv.NOT_VALIDATED in statuses
    [verdict] = s.verdicts
    assert verdict.label == rv.NONE and verdict.reason == f"aucune cellule validée ({rv.LOOK_1})"


def test_before_the_first_look_nothing_is_judged() -> None:
    s = study(market(PLAN[:8], sell_edge_down=12.0), [frozen(VENTE)])
    assert len(s.calendar.window) == 5
    for c in s.cells:
        if c.part == rv.LOOK_1:
            assert c.status == "EN ATTENTE (5/20 séances)" and c.adjusted is None
        elif c.part == rv.LOOK_2:
            assert c.status == "EN ATTENTE (5/40 séances)"
        assert c.status != rv.VALIDATED
    [verdict] = s.verdicts
    assert verdict.label == rv.NONE and verdict.reason.startswith("pas encore jugée : 5/20 séance(s)")
    assert verdict.validated == () and verdict.unjudged == ()


def test_a_cell_of_the_other_sign_at_1_96_is_fragile_and_changes_nothing() -> None:
    s = planted()
    loose = cell(s, VENTE, v1.BAISSIER, rv.LOOK_1, rv.SENSITIVITY)
    cells = [replace(c, mean=-1.0) if c is loose else c for c in s.cells]
    [verdict] = rv.verdicts(s.systems, cells, s.calendar)
    assert verdict.label == rv.BEARISH
    assert verdict.notes == (
        f"VENTE en BAISSIER ({rv.LOOK_1}) : FRAGILE au seuil 1,96 (net -1,00 $, écart "
        f"{rv._fr(loose.excess)} $)",
    )
    cells = [replace(c, n=3) if c is loose else c for c in s.cells]
    [verdict] = rv.verdicts(s.systems, cells, s.calendar)
    assert verdict.notes[0].endswith("non vérifiable au seuil 1,96 (3 observation(s))")


def test_holm_over_the_family_with_a_missing_p_counted_one() -> None:
    template = cell(planted(), VENTE, v1.BAISSIER, rv.LOOK_1)
    good = replace(template, system="X1", status="", adjusted=None, mean=5.0, excess=1.0)
    cells = [
        replace(good, p_net=(0.0005, 0.001, 9), p_excess=(0.0002, 0.0004, 9)),
        replace(good, system="X2", p_net=(0.01, 0.02, 9), p_excess=(0.001, 0.002, 9)),
        replace(good, system="X3", p_net=None, p_excess=None),
        replace(good, system="X4", p_net=(0.0001, 0.0002, 9), p_excess=(0.0001, 0.0002, 9), mean=-1.0),
        replace(good, system="X5", in_family=False, p_net=None, p_excess=None, status=rv.DESCRIBED),
    ]
    out = rv.correct(cells, rv.LOOK_1, True)
    assert [c.adjusted for c in out] == pytest.approx([0.003, 0.04, None, 0.0008, None])
    assert [c.status for c in out] == [
        rv.VALIDATED,
        rv.NOT_VALIDATED,  # 0.04 > 0.025
        rv.INSUFFICIENT,
        rv.NOT_VALIDATED,  # its net is negative
        rv.DESCRIBED,
    ]
    explored = rv.correct(
        [replace(c, part=rv.ARCHIVE, status=rv.EXPLORATORY) for c in cells], rv.ARCHIVE, True
    )
    assert {c.status for c in explored} == {rv.EXPLORATORY}
    assert explored[0].adjusted == pytest.approx(0.003)


def test_the_rule_of_classification_fixed_in_advance() -> None:
    assert rv.classify([]) == rv.NONE
    assert rv.classify([(VENTE, v1.BAISSIER)]) == rv.BEARISH
    assert rv.classify([(ACHAT, v1.HAUSSIER)]) == rv.BULLISH
    assert rv.classify([(VENTE, v1.LATERAL)]) == rv.LATERAL_ONLY
    assert rv.classify([(VENTE, v1.BAISSIER), (VENTE, v1.LATERAL)]) == rv.SEVERAL
    assert rv.classify([(VENTE, v1.BAISSIER), (ACHAT, v1.HAUSSIER)]) == rv.BOTH_SIDES
    assert rv.classify([(VENTE, v1.BAISSIER), (ACHAT, v1.BAISSIER)]) == rv.BOTH_SIDES


def test_a_confluence_frozen_after_the_13th_is_outside_v2() -> None:
    first = frozen(VENTE)
    late = frozen(ACHAT, "R2", day=rv.FROZEN_ON, previous=first.seal, rank=1)
    s = study(market(PLAN[:2]), [first, late])
    assert s.confluences == ("R1",) and s.ignored == ("R2",) and s.family == 6
    console = render.console_lines(s)
    assert any(
        "1 confluence(s) gelée(s) au plus tard le 2026-12-13 dans ce registre, 4 au gel" in x for x in console
    )
    assert any("hors de la V2 : R2." in x for x in console)


# ------------------------------------------------------------------------------------------- the specs
@functools.cache
def config() -> FluxesConfig:
    return load_config()


@functools.cache
def rules() -> Rules:
    return Rules(config().contradictions)


def costs(root: str) -> CostAssumption:
    spec = next(s for s in config().instruments.values() if s.root == root)
    return cost_assumption(config().costs, config().horizons, spec)


def es_bar(day: date, minute: int, move: int, step: int, events: Iterable[str] = ()) -> FusionRow:
    start = open_ns(day) + minute * 60 * NS_PER_S
    conditions = {**ES_CONDITIONS, **(BELOW if events else {})}
    facts = BarFacts(
        symbol="ESZ6",
        instrument="ES",
        day=day,
        bar_start_ns=start,
        known_ns=start + 61 * NS_PER_S,
        known_label=f"{day} m{minute}",
        bar_quality="OK",
        complete={PRICES: True, SIDES: True, BOOK: True},
        stopped=(),
        costs="test",
        fingerprint=FP,
        conditions=tuple(conditions.items()),
        events=frozenset(events),
        degraded_events=frozenset(),
        options_events=frozenset(),
    )
    five = FutureCell("COMPLET", move, max(move, 0), max(-move, 0))
    return FusionRow(facts, {FIVE: five, STEP: FutureCell("COMPLET", step, max(step, 0), max(-step, 0))})


def es_session(day: date, kind: str) -> list[FusionRow]:
    """60 bars of ES: the buy configuration met at minutes 35 and 36 (+8 ticks in five minutes), the sell one
    at 45 (-8 ticks), +-3 ticks elsewhere."""
    out = []
    for minute, step in enumerate(steps(kind)):
        if minute in (35, 36):
            out.append(es_bar(day, minute, 8, step, [UP, STACKED_BUY]))
        elif minute == 45:
            out.append(es_bar(day, minute, -8, step, [DOWN, STACKED_SELL]))
        else:
            out.append(es_bar(day, minute, 3 if minute % 2 else -3, step))
    return out


def raw_spec() -> dict[str, Any]:
    block = {
        "contexte": [{"dimension": "options_spot_zero_gamma", "valeur": "AU_DESSOUS"}],
        "fenetre_barres": 3,
        "invalidations": [],
    }
    return {
        "formule": "configurations_v1",
        "id": "B",
        "version": 1,
        "famille": "B",
        "titre": "Cassure tenue sous le zéro gamma (test)",
        "ecrite_le": "2026-12-01",
        "hypothese": "Écrite avant les séances qui la jugent.",
        "entrees": ["Structure et order flow"],
        "donnees_requises": ["Table de fusion"],
        "signal": "ES",
        "instrument": "MES",
        "barre_secondes": 60,
        "empreinte_moteurs": FP,
        "horizons_juges": [FIVE],
        "jours_evaluation": 5,
        "achat": {
            **block,
            "declencheurs": [UP],
            "confirmations": {"requises": 1, "evenements": [STACKED_BUY]},
        },
        "vente": {
            **block,
            "declencheurs": [DOWN],
            "confirmations": {"requises": 1, "evenements": [STACKED_SELL]},
        },
        "sortie": {"entree": "au marché", "stop": "stop de risque", "objectif": "sortie au temps"},
        "qualite": ["barres OK"],
        "jeu_de_test": "séances de développement",
        "jeu_de_validation": "séances après l'écriture",
        "resultats": "aucun",
        "limites": ["sortie au temps"],
    }


def test_a_spec_is_taken_one_position_at_a_time_on_each_side_in_the_regime_of_its_bar() -> None:
    spec = parse_spec(raw_spec())
    rows = [r for k, kind in enumerate(("up", "down", "flat"), start=1) for r in es_session(window(k), kind)]
    chosen = one_contract(rows)
    mes = costs("MES")
    stop = risk_stop_ticks(mes, 250)  # type: ignore[arg-type]
    market_ = Market(rows, chosen, mes, stop, SPEC_SETTINGS)
    horizons = horizons_from(config().horizons)
    families = {h.name: HOLDING_FAMILIES[h.family] for h in horizons if h.family in HOLDING_FAMILIES}
    found = occurrences(spec, market_.spec_rows(spec), rules(), families)
    labels = {(b.instrument, b.day, b.start_ns): b for b in labels_of(rows)[0]}
    [system] = rv.configuration_systems(
        spec, market_, found, {FIVE: 300 * NS_PER_S}, 5 * NS_PER_S, labels, REGIME
    )
    assert (system.name, system.kind, system.instrument, system.horizon) == (
        "B-v1",
        rv.CONFIGURATION,
        "ES",
        FIVE,
    )
    assert system.frozen_side is None and system.spacing_s == 0
    assert system.population == 3 * BARS
    buys, sells = system.observations[ACHAT], system.observations[VENTE]
    assert len(buys) == 3 and len(sells) == 3  # one position a session and side
    assert system.excluded == {"signal pendant une position ouverte": 3}  # minute 36, while 35 is open
    assert [o.labels[0] for o in buys] == [v1.HAUSSIER, v1.BAISSIER, v1.LATERAL]
    win = outcome(FutureCell("COMPLET", 8, 8, 0), Direction.LONG, mes, stop)
    assert win is not None and buys[0].net == pytest.approx(float(win.net))
    reference = buys[0].references[0]
    assert reference is not None and reference < buys[0].net
    s = study(rows, [frozen(VENTE)], specs=[spec], markets={"MES": market_}, found={spec.name: found})
    assert [x.name for x in s.systems] == ["R1", "B-v1"] and s.family == 12
    assert "B-v1" not in s.missing_specs
    assert sorted({line.instrument for line in s.sessions}) == ["ES"]  # no MES bar here
    lateral = [c for c in s.cells if c.system == "B-v1" and c.part == rv.LOOK_1 and c.threshold == rv.PRIMARY]
    assert {(c.side, c.regime): c.n for c in lateral if c.regime != v1.EVERY} == {
        (side, regime): 1 for side in (ACHAT, VENTE) for regime in v1.REGIMES
    }


# ---------------------------------------------------------------------------------------------- report
def test_the_report_tables_and_console() -> None:
    s = planted()
    text = "\n".join(render.report(s, ["En-tête"], "uv run fluxes recherche regimes-v2"))
    for title in (
        "## 1. Question et systèmes étudiés",
        "## 2. Définition mathématique du régime et du seuil |t| >= 1,0",
        "## 3. Aucune information future : contrôle",
        "### 4.1 Par séance (MES)",
        "### 4.2 Par tranche de 30 minutes (MES)",
        "### 4.3 Véritables observations disponibles",
        "## 5. Résultats par système : ACHAT et VENTE séparés, par régime (seuil 1,0)",
        "## 6. Sensibilité : seuil 1,0 et seuil 1,96 côte à côte",
        "## 7. Règle de classement (fixée avant la fenêtre) et verdicts",
        "## 8. Échantillons insuffisants et séances nécessaires",
        "## 9. Limites",
        "## 10. Reproduction",
    ):
        assert title in text
    assert f"**Sceau de la définition : `{rv.seal()}`**" in text
    assert f"| {len(PLAN) * BARS} | {len(PLAN) * 29} | 0 | 0 | 55 s | RÉUSSI |" in text
    assert (
        "**INSUFFISANT** (MES, haussier, seuil 1,0) : 29 barre(s) sur 1 séance(s) des 3 séances de découverte"
        in text
    )
    assert "il faudrait environ 24 séances pour en voir 8 en régime haussier" in text
    assert f"| R1 | 15 min | {rv.BEARISH} | validée : VENTE en BAISSIER ({rv.LOOK_1}) |" in text
    assert "| 2026-12-13 | découverte | 60 | 29 / 0 / 0 / 31 | 1 / 0 / 0 | 0 / 29 / 0 / 31 |" in text
    assert "| découverte | 09:30 | 15:30 | 0 / 0 / 0 / 90 | 0 / 0 / 0 / 90 |" in text
    assert (
        render.concordance(
            cell(s, VENTE, v1.BAISSIER, rv.LOOK_1), cell(s, VENTE, v1.BAISSIER, rv.LOOK_1, rv.SENSITIVITY)
        )
        == "même signe (net et écart)"
    )
    assert len(render.cells_csv(s).splitlines()) == 1 + len(s.cells)
    assert len(render.distribution_csv(s).splitlines()) == 1 + len(s.sessions) + len(s.slots)
    bars = render.bars_csv(s, "America/New_York").splitlines()
    assert len(bars) == 1 + len(PLAN) * BARS and bars[1].split(";")[2:4] == ["09:30:00", "09:31:02"]
    console = render.console_lines(s)
    assert console[0].startswith(f"Régimes V2 (regimes_v2, sceau {rv.seal()}")
    assert console[2].endswith(": RÉUSSI.")
    assert any(line.startswith("  R1 15 min VENTE : baissier 28/2") for line in console)
    assert f"  R1 15 min : {rv.BEARISH} (validée : VENTE en BAISSIER ({rv.LOOK_1}))" in console


def test_console_gives_the_regimes_of_the_window_then_of_each_of_its_sessions() -> None:
    s = planted()
    window = [line for line in s.sessions if line.part == rv.WINDOW]
    assert [line.day for line in window] == list(s.calendar.window) and len(window) == rv.LOOKS[0]
    [inst] = sorted({line.instrument for line in window})

    def together(k: int) -> str:
        return ", ".join(
            f"{render.NAMES[regime]} {sum(line.counts[k].get(regime, 0) for line in window)} barres sur "
            f"{sum(1 for line in window if line.counts[k].get(regime, 0))} séance(s)"
            for regime in rv.REGIMES
        )

    head = (
        f"Fenêtre ({rv.LOOKS[0]}/{rv.LOOKS[1]} séances, {inst}) : seuil 1,0 : {together(0)} ; seuil 1,96 : "
        f"{together(1)} (un test demande au moins {rv.MIN_SESSIONS} séances avec le régime, une "
        f"validation au moins {s.min_sessions})."
    )
    console = render.console_lines(s)
    start = console.index(head)  # the window as a whole, from the same counts as each session
    assert console.index(next(x for x in console if x.startswith("Découverte ("))) < start
    for line, text in zip(window, console[start + 1 : start + 1 + len(window)], strict=True):
        counts = [
            ", ".join(f"{render.NAMES[r]} {line.counts[k].get(r, 0)}" for r in render.ORDER) for k in (0, 1)
        ]
        assert text == (
            f"  {line.day.isoformat()} ({line.bars} barres) : seuil 1,0 : {counts[0]} ; "
            f"seuil 1,96 : {counts[1]}"
        )
    assert console[start + 1 + len(window)].startswith("Par système en découverte")
    assert sum(line.counts[1].get(v1.BAISSIER, 0) for line in window) > 0  # the falling sessions show


def test_console_has_no_window_regimes_before_the_window() -> None:
    s = study(market(PLAN[:3]), [frozen(VENTE)])
    assert not s.calendar.window
    assert not any(x.startswith("Fenêtre (") for x in render.console_lines(s))


# ------------------------------------------------------------------------------------------- command line
@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copytree(ROOT / "research" / "specs", tmp_path / "research" / "specs")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def _write_table(path: Path, rows: Sequence[FusionRow]) -> None:
    dimensions, horizons = ("periode", "volatilite"), (STEP, HORIZON)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        handle.write(fusion.csv_line(fusion.header(dimensions, horizons)))
        for item in rows:
            handle.write(fusion.csv_line(fusion.row_cells(item, dimensions, horizons)))


def test_the_command_reads_the_register_and_the_specs_and_writes_neither(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    register_path = project / "research" / "private" / "confluences_gelees.jsonl"
    assert cli.main(["recherche", "regimes-v2"]) == 1
    assert "Aucune confluence gelée" in capsys.readouterr().out
    register_path.parent.mkdir(parents=True, exist_ok=True)
    register_path.write_text(json.dumps(frozen_to_dict(frozen(VENTE))) + "\n", encoding="utf-8")
    written = register_path.read_bytes()
    specs = sorted((project / "research" / "specs").rglob("*.yaml"))
    before = {p: p.read_bytes() for p in specs}
    plan = [
        (archive(2), "down"),
        (archive(1), "up"),
        (archive(0), "flat"),
        (window(1), "down"),
        (window(2), "up"),
    ]
    _write_table(
        project / "reports" / "resultats" / "fusion_rejeu_tout.csv", market(plan, sell_edge_down=12.0)
    )
    # a session of the window is never left out; a date must be one of the sessions
    assert cli.main(["recherche", "regimes-v2", "--sans-seance", window(1).isoformat()]) == 1
    assert "appartient à la fenêtre de regimes_v2" in capsys.readouterr().out
    assert cli.main(["recherche", "regimes-v2", "--sans-seance", "2026-13-01"]) == 1
    assert "date AAAA-MM-JJ attendue" in capsys.readouterr().out
    assert cli.main(["recherche", "regimes-v2", "--sans-seance", archive(5).isoformat()]) == 1
    assert f"pas de séance le {archive(5).isoformat()}" in capsys.readouterr().out
    assert not (project / "reports" / "recherche").exists()
    assert cli.main(["recherche", "regimes-v2", "--sans-seance", archive(2).isoformat()]) == 0
    out = capsys.readouterr().out
    assert f"Régimes V2 (regimes_v2, sceau {rv.seal()}" in out
    assert "Fenêtre de la V2 : 2 séance(s) enregistrée(s) depuis le 2026-12-14" in out
    assert "Verdicts : aucun avant le premier regard (2/20 séances)" in out
    assert register_path.read_bytes() == written
    assert {p: p.read_bytes() for p in specs} == before
    [folder] = (project / "reports" / "recherche").iterdir()
    assert sorted(p.name for p in folder.iterdir()) == [
        "8_regimes_v2.md",
        "8_regimes_v2_barres.csv",
        "8_regimes_v2_cellules.csv",
        "8_regimes_v2_repartition.csv",
        "provenance.json",
    ]
    provenance = json.loads((folder / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["formule"] == rv.FORMULA_ID and provenance["sceau_definition"] == rv.seal()
    assert provenance["code_regime_v2_sha256"] == rv.code_digest() and len(rv.code_digest()) == 16
    assert provenance["seances_laissees_de_cote"] == [archive(2).isoformat()]
    assert provenance["decouverte"] == [archive(1).isoformat(), archive(0).isoformat()]
    assert provenance["fenetre"] == [window(1).isoformat(), window(2).isoformat()]
    assert provenance["sceaux_confluences"] == [frozen(VENTE).seal]
    assert provenance["tests_par_regard"] == (1 + 14) * 6  # the confluence and the specs' 14 horizons
    assert provenance["controle_sans_information_future"]["differences"] == 0
    assert (
        provenance["commande"] == f"uv run fluxes recherche regimes-v2 --sans-seance {archive(2).isoformat()}"
    )
    report = (folder / "8_regimes_v2.md").read_text(encoding="utf-8")
    assert f"Séance(s) de découverte laissée(s) de côté : {archive(2).isoformat()}" in report
    assert cli.main(["recherche", "regimes-v2", "--sans-fichier"]) == 0
    assert len(list((project / "reports" / "recherche").iterdir())) == 1
    assert register_path.read_bytes() == written
