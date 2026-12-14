"""Regimes of the frozen confluences (regimes_confluences_v1), a study apart from their judgment: regimes
known before each bar, the protocol's test and the exact test by session within each regime and side, the
classification fixed in advance, the register never written (SYNTHETIC_TEST rows only: every effect is
planted on purpose, never measured on a market)."""

from __future__ import annotations

import json
import math
import random
import shutil
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from fluxes import cli
from fluxes.config.models import ConfluenceSettings
from fluxes.core.time import NS_PER_S, datetime_to_ns
from fluxes.discovery import regime_render
from fluxes.discovery import regime_study as rs
from fluxes.intelligence import fusion
from fluxes.intelligence.fusion import ACHAT, VENTE, BarFacts, FusionRow, FutureCell
from fluxes.validation.confluences import (
    Confluence,
    Frozen,
    GroupStats,
    RowView,
    StateCondition,
    evaluate,
    frozen_to_dict,
    group_stats,
    holm,
    one_contract,
    percentile_interval,
)

ROOT = Path(__file__).resolve().parents[2]
FREEZE_DAY = date(2026, 12, 8)
FP = "0123456789abcdef"
HORIZON = "15 min"
STEP = rs.STEP_HORIZON
BARS = 60
ALL_DATA = {"prix": True, "agresseur": True, "carnet": True}
HOT = StateCondition("volatilite", "FORTE")
REGIME = rs.RegimeSettings(reaction_ns=5 * NS_PER_S)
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
KINDS = (
    *("down", "up", "down", "up", "flat", "down", "up", "down", "up", "down"),
    *("up", "down", "up", "flat", "down", "up", "down", "up", "down", "up"),
)
"""Twenty sessions after the freeze: nine falling, nine rising, two flat."""
KINDS_8 = (
    *("down", "up", "flat", "down", "up", "down", "up", "flat", "down", "up"),
    *("down", "up", "flat", "down", "up", "down", "up", "flat", "down", "up"),
)
"""Twenty sessions: eight falling, eight rising, four flat."""
KINDS_4 = ("down", "up", "down", "flat", "up", "down", "up", "flat", "down", "up")
"""Ten sessions: four falling, four rising, two flat."""


# ------------------------------------------------------------------------------------------- helpers
def after(k: int) -> date:
    return FREEZE_DAY + timedelta(days=k)


def before(k: int) -> date:
    return FREEZE_DAY - timedelta(days=k)


def bar(
    day: date,
    minute: int,
    step: int,
    *,
    hot: bool = False,
    buy: float | None = 0.0,
    sell: float | None = 0.0,
    period: str = "OUVERTURE",
) -> FusionRow:
    """A bar of MES from 09:30 New York (14:30 UTC in December) + ``minute``, known 62 s after its start, with
    its move at one minute (``step`` ticks) and its results at 15 min (None: incomplete)."""
    start = (
        datetime_to_ns(datetime(day.year, day.month, day.day, 14, 30, tzinfo=UTC)) + minute * 60 * NS_PER_S
    )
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
        conditions=(("periode", period), ("volatilite", "FORTE" if hot else "NORMALE")),
        events=frozenset(),
        degraded_events=frozenset(),
        options_events=frozenset(),
    )

    def money(value: float | None) -> Decimal | None:
        return None if value is None else Decimal(f"{value:.2f}")

    result = FutureCell("COMPLET" if buy is not None else "INCOMPLET", 0, 0, 0, money(buy), money(sell))
    return FusionRow(facts, {HORIZON: result, STEP: _move(step)})


def _move(step: int) -> FutureCell:
    return FutureCell("COMPLET", step, 1, 1, Decimal("0"), Decimal("0"))


def steps(kind: str) -> list[int]:
    """One-minute moves of a session: rising (0, 1, 2 ticks), falling, or flat (+1, -1 in turn)."""
    if kind == "up":
        return [i % 3 for i in range(BARS)]
    if kind == "down":
        return [-(i % 3) for i in range(BARS)]
    return [1 if i % 2 == 0 else -1 for i in range(BARS)]


def market(
    plan: Sequence[tuple[date, str]],
    *,
    sell_edge_down: float = 0.0,
    buy_edge_up: float = 0.0,
    seed: int = 5,
    early_results: bool = True,
) -> list[FusionRow]:
    """Sessions of ``plan``; one bar in two is HOT. In a falling session, selling a HOT bar earns
    ``sell_edge_down`` dollars more than selling another bar; in a rising one, buying a HOT bar earns
    ``buy_edge_up`` more; nothing elsewhere. A shift per session shared by its bars; 2.50 $ of costs a side.
    ``early_results`` False: no result for the first 31 bars (those without a regime)."""
    rng = random.Random(seed)
    out: list[FusionRow] = []
    for day, kind in plan:
        shift = rng.gauss(0.0, 3.0)
        edge_buy = buy_edge_up if kind == "up" else 0.0
        edge_sell = sell_edge_down if kind == "down" else 0.0
        for i, step in enumerate(steps(kind)):
            hot = i % 2 == 0
            base = shift + rng.gauss(0.0, 10.0) + (edge_buy - edge_sell if hot else 0.0)
            known = early_results or i > 30
            out.append(
                bar(
                    day,
                    i,
                    step,
                    hot=hot,
                    buy=base - 2.5 if known else None,
                    sell=-base - 2.5 if known else None,
                )
            )
    return out


def frozen(sens: str = VENTE, name: str = "R1", days: int = 20, previous: str = "", rank: int = 0) -> Frozen:
    confluence = Confluence(name, "écrite avant toute évaluation (test)", "MES", sens, HORIZON, (HOT,), days)
    start = datetime_to_ns(datetime(2026, 12, 8, 21, 0, tzinfo=UTC))
    return Frozen(confluence, start + rank, FREEZE_DAY, FP, previous)


def key(regime: rs.BarRegime) -> tuple[str, int, float | None]:
    return regime.label, regime.steps, None if math.isnan(regime.t) else regime.t


def cells(cells_of_part: Sequence[rs.CellResult]) -> dict[str, rs.CellResult]:
    return {c.spec.key: c for c in cells_of_part}


# ------------------------------------------------------------------------------------------- regimes
def test_the_drift_statistic_and_the_thresholds() -> None:
    assert rs.drift_t(3.0, 3.0, 3) == math.inf
    assert rs.drift_t(-2.0, 2.0, 2) == -math.inf
    assert rs.drift_t(0.0, 0.0, 5) == 0.0
    assert rs.drift_t(2.0, 4.0, 2) == pytest.approx(1.0)  # moves 2 and 0: mean 1, variance 2
    assert rs.regime_of(1.96, 30, REGIME) == rs.HAUSSIER
    assert rs.regime_of(-1.96, 30, REGIME) == rs.BAISSIER
    assert rs.regime_of(1.5, 30, REGIME) == rs.LATERAL
    assert rs.regime_of(1.5, 30, REGIME, rs.SENSITIVITY_THRESHOLD) == rs.HAUSSIER
    assert rs.regime_of(9.0, 29, REGIME) == rs.INDETERMINE
    assert rs.regime_of(math.nan, 40, REGIME) == rs.INDETERMINE


def test_a_regime_rests_only_on_moves_ended_before_its_bar() -> None:
    """The move of the bar just before, and every later one, can change at will: the regime of a bar does
    not move (no look-ahead). Each bar rests on the moves of the bars two minutes back or more."""
    rng = random.Random(1)
    day = after(1)
    rows = [bar(day, i, rng.choice((-2, -1, 0, 1, 2, 3))) for i in range(BARS)]
    chosen = one_contract(rows)
    first = rs.label_regimes(rows, chosen, REGIME)
    assert [r.steps for r in first] == [max(0, i - 1) for i in range(BARS)]
    assert {r.label for r in first[:31]} == {rs.INDETERMINE} and first[31].label != rs.INDETERMINE
    for cut in (31, 40, 59):
        changed = [
            FusionRow(r.facts, {**r.futures, STEP: _move(rng.choice((-9, 9)))}) if i >= cut - 1 else r
            for i, r in enumerate(rows)
        ]
        again = rs.label_regimes(changed, chosen, REGIME)
        assert [key(r) for r in again[: cut + 1]] == [key(r) for r in first[: cut + 1]]
    # the move of the bar just before does count one bar later
    changed = [
        FusionRow(r.facts, {**r.futures, STEP: _move(50)}) if i == 40 else r for i, r in enumerate(rows)
    ]
    again = rs.label_regimes(changed, chosen, REGIME)
    assert key(again[41]) == key(first[41]) and key(again[42]) != key(first[42])


def test_rising_falling_and_flat_sessions() -> None:
    rows = market([(after(1), "up"), (after(2), "down"), (after(3), "flat")])
    labels = rs.label_regimes(rows, one_contract(rows), REGIME)
    by_day: dict[date, list[str]] = {}
    for row, regime in zip(rows, labels, strict=True):
        by_day.setdefault(row.facts.day, []).append(regime.label)
    for day, expected in ((after(1), rs.HAUSSIER), (after(2), rs.BAISSIER), (after(3), rs.LATERAL)):
        assert by_day[day][:31] == [rs.INDETERMINE] * 31
        assert set(by_day[day][31:]) == {expected}


def test_only_the_moves_of_the_regular_session_count() -> None:
    """Forty bars before 09:30 New York rising hard change nothing to the regimes of the session."""
    day = after(1)
    regular = [bar(day, i, s) for i, s in enumerate(steps("flat"))]
    early = [bar(day, i - 40, 3) for i in range(40)]
    alone = rs.label_regimes(regular, one_contract(regular), REGIME)
    both = early + regular
    mixed = rs.label_regimes(both, one_contract(both), REGIME)
    assert [key(r) for r in mixed[40:]] == [key(r) for r in alone]
    assert {r.label for r in mixed[:40]} == {rs.INDETERMINE}
    assert {r.label for r in alone[31:]} == {rs.LATERAL}


# ------------------------------------------------------------------------------------------- the test
def test_a_cell_holding_every_bar_reproduces_the_protocol() -> None:
    """Every session rising and no result before the regime is known: the cell (VENTE, HAUSSIER) holds the
    very bars the protocol judges; its groups are the protocol's, and the draws of the protocol give, bar
    for bar, the protocol's p-values and interval."""
    rows = market([(after(k), "up") for k in range(1, 11)], buy_edge_up=4.0, early_results=False)
    item = frozen(VENTE, days=10)
    [protocol] = evaluate([item], rows, SETTINGS)
    views = [RowView(r, dict(r.facts.conditions)) for r in rows]
    chosen = one_contract(rows)
    labels = rs.label_regimes(rows, chosen, REGIME)
    items, excluded = rs.entries(item, views, chosen, labels, REGIME, SETTINGS)
    assert dict(excluded) == dict(protocol.excluded) == {"résultat incomplet ou absent à 15 min": 310}
    assert {e.regime for e in items} == {rs.HAUSSIER}
    spec = rs.CellSpec(VENTE, rs.HAUSSIER, True)
    arrays = rs.cell_arrays(item, items, spec, protocol.days)
    present = group_stats(arrays.present_sum, arrays.present_n)
    groups = [group_stats(s, n) for s, n in zip(arrays.group_sum, arrays.group_n, strict=True)]
    assert present == protocol.present
    assert groups == [c.group for c in protocol.comparisons]
    p_values, means = rs.bootstrap(
        present,
        groups,
        arrays.present_sum,
        arrays.present_n,
        arrays.group_sum,
        arrays.group_n,
        SETTINGS.replicates,
        f"{SETTINGS.seed}|{item.seal}",
    )
    assert p_values == [c.p_value for c in protocol.comparisons]
    assert max(p_values) == protocol.p_value
    assert percentile_interval(means, SETTINGS.confidence) == protocol.interval
    # the study draws with its own seed, on the same groups
    [study] = rs.run([item], rows, SETTINGS, REGIME).studies
    cell = cells(study.window)["VENTE|HAUSSIER"]
    assert cell.present == protocol.present
    assert [c.group for c in cell.comparisons] == groups
    assert cell.p_value is not None and cell.adjusted_p is not None


def test_a_bearish_edge_is_found_in_the_bearish_regime_only() -> None:
    plan = [(after(k), kind) for k, kind in enumerate((*KINDS, "down", "down"), start=1)]
    result = rs.run([frozen(VENTE)], market(plan, sell_edge_down=12.0), SETTINGS, REGIME)
    assert result.family == 8
    [study] = result.studies
    assert study.window_days == tuple(after(k) for k in range(1, 21))
    assert study.later_days == (after(21), after(22))
    window = cells(study.window)
    bearish = window["VENTE|BAISSIER"]
    assert bearish.status == rs.VALIDATED and bearish.present.days == 9
    assert bearish.p_sessions == pytest.approx(1 / 2**9)  # every session better: the smallest possible
    assert bearish.p_bootstrap is not None and bearish.p_bootstrap <= bearish.p_sessions
    assert bearish.adjusted_p == pytest.approx(8 / 2**9)
    for name in ("ACHAT|BAISSIER", "VENTE|HAUSSIER", "ACHAT|HAUSSIER", "ACHAT|TOUS"):
        assert window[name].status == rs.NOT_BETTER, name
    lateral = window["VENTE|LATERAL"]
    assert lateral.status == rs.INSUFFICIENT and lateral.p_value is None
    assert lateral.reasons == ("présente sur 2 séance(s) (minimum 3)",)
    assert lateral.sessions_needed == 10  # two sessions in twenty: one more needs ten
    frozen_side = window["VENTE|TOUS"]
    assert frozen_side.status == rs.NOT_TESTED and frozen_side.p_value is None
    assert study.verdict == rs.BEARISH_ONLY
    assert study.verdict_reason.startswith("validées : VENTE sur régime BAISSIER")
    assert {c.status for c in study.later} == {rs.DESCRIBED}
    assert all(c.p_value is None for c in study.later)
    assert study.unknown_regime == 31 * 22


def test_a_symmetric_edge_is_exploitable_both_ways() -> None:
    plan = [(after(k), kind) for k, kind in enumerate(KINDS, start=1)]
    rows = market(plan, sell_edge_down=12.0, buy_edge_up=12.0)
    [study] = rs.run([frozen(VENTE)], rows, SETTINGS, REGIME).studies
    window = cells(study.window)
    assert window["VENTE|BAISSIER"].status == rs.VALIDATED
    assert window["ACHAT|HAUSSIER"].status == rs.VALIDATED
    assert window["ADAPTEE|TOUS"].status == rs.VALIDATED
    assert window["ACHAT|TOUS"].status == rs.NOT_BETTER  # buying everywhere: the edges cancel
    assert study.verdict == rs.BOTH


@pytest.mark.parametrize("seed", [5, 8])
def test_the_test_by_session_stops_a_false_validation(seed: int) -> None:
    """No effect planted, four sessions a regime: the protocol's bootstrap alone would validate a cell (Holm
    over the family on its p); with the test by session as well, none is."""
    plan = [(after(k), kind) for k, kind in enumerate(KINDS_4, start=1)]
    [study] = rs.run([frozen(VENTE, days=10)], market(plan, seed=seed), SETTINGS, REGIME).studies
    tested = [c for c in study.window if c.spec.tested]
    alone = holm([1.0 if c.p_bootstrap is None else c.p_bootstrap for c in tested])
    assert min(alone) <= SETTINGS.alpha
    assert not [c for c in study.window if c.status == rs.VALIDATED]
    assert study.verdict == rs.NONE


@pytest.mark.parametrize("seed", [5, 8, 13])
def test_no_edge_is_no_edge(seed: int) -> None:
    """No effect planted, nine sessions a regime: nothing is validated."""
    plan = [(after(k), kind) for k, kind in enumerate(KINDS, start=1)]
    [study] = rs.run([frozen(VENTE)], market(plan, seed=seed), SETTINGS, REGIME).studies
    assert not [c for c in study.window if c.status == rs.VALIDATED]
    assert study.verdict == rs.NONE
    assert study.verdict_reason == "aucune cellule validée sur la fenêtre (2 à l'échantillon insuffisant)"


def test_the_discovery_sessions_are_described_never_tested() -> None:
    plan = [(before(k), "down") for k in range(5, 0, -1)] + [(FREEZE_DAY, "down")]
    rows = market(plan, sell_edge_down=12.0)
    [study] = rs.run([frozen(VENTE)], rows, SETTINGS, REGIME).studies
    assert study.archive_days == tuple(d for d, _ in plan)
    assert study.window_days == () and study.later == ()
    assert {c.status for c in study.archive} == {rs.EXPLORATORY}
    assert all(c.p_value is None and c.adjusted_p is None for c in study.archive)
    assert {c.status for c in study.window} == {rs.PENDING}
    assert study.verdict == rs.NONE
    assert study.verdict_reason.startswith("pas encore jugée : 0 séance(s) sur les 20 de la fenêtre")
    archive = cells(study.archive)
    assert archive["VENTE|BAISSIER"].present.days == 6 and archive["VENTE|BAISSIER"].trades.count > 0
    # a discovery session set aside, a partial one for instance
    result = rs.run([frozen(VENTE)], rows, SETTINGS, REGIME, left_out=[before(5)])
    [study] = result.studies
    assert study.archive_days == tuple(d for d, _ in plan[1:])
    # the console totals leave the session set aside out, and name it
    aside = sum(sum(c.values()) for _, d, c, _ in result.by_day if d == before(5))
    kept = sum(sum(c.values()) for _, d, c, _ in result.by_day if d != before(5))
    first = regime_render.console_lines(result)[0]
    assert f"laissée(s) de côté, hors totaux : {before(5).isoformat()} ({aside} barres)" in first
    strict, loose = first.split(" ; au seuil 1,00 (décrit seulement) : ")
    labels = ("baissier", "latéral", "haussier", "indéterminé")
    words = strict.replace(",", "").split()
    assert sum(int(words[i + 1]) for i, w in enumerate(words) if w in labels) == kept
    words = loose.split(" ; laissée(s)")[0].replace(",", "").split()
    counted = sum(int(words[i + 1]) for i, w in enumerate(words) if w in labels)
    assert 0 < counted <= kept  # the looser threshold labels the same bars, the first half-hour aside


def test_an_incomplete_window_waits() -> None:
    rows = market([(after(k), "down") for k in range(1, 6)], sell_edge_down=12.0)
    result = rs.run([frozen(VENTE)], rows, SETTINGS, REGIME)
    [study] = result.studies
    assert len(study.window_days) == 5
    assert {c.status for c in study.window} == {rs.PENDING}
    assert all(c.p_value is None for c in study.window)
    assert study.verdict == rs.NONE and "5 séance(s) sur les 20" in study.verdict_reason
    assert result.family == 8


def _holm_matches(result: rs.RegimeStudy) -> None:
    """The adjusted p of every tested cell of the window is Holm's over the whole family (p = 1 untested)."""
    tested = [c for study in result.studies for c in study.window if c.spec.tested]
    assert len(tested) == result.family
    raw = [1.0 if c.p_value is None else c.p_value for c in tested]
    for cell, adjusted in zip(tested, holm(raw), strict=True):
        if cell.p_value is not None:
            assert cell.adjusted_p == pytest.approx(adjusted)


def test_holm_runs_over_every_confluence() -> None:
    """Eight falling sessions (a cell's p cannot go under 1 / 2^8): validated in a family of 8 tests, no
    longer once a second confluence doubles the family (Holm over all 16)."""
    first = frozen(VENTE)
    second = frozen(ACHAT, name="R2", previous=first.seal, rank=1)
    plan = [(after(k), kind) for k, kind in enumerate(KINDS_8, start=1)]
    rows = market(plan, sell_edge_down=12.0)
    alone = rs.run([first], rows, SETTINGS, REGIME)
    cell = cells(alone.studies[0].window)["VENTE|BAISSIER"]
    assert cell.status == rs.VALIDATED and cell.p_value == pytest.approx(1 / 2**8)
    _holm_matches(alone)
    result = rs.run([first, second], rows, SETTINGS, REGIME)
    assert result.family == 16
    _holm_matches(result)
    for study in result.studies:
        cell = cells(study.window)["VENTE|BAISSIER"]
        assert cell.p_value == pytest.approx(1 / 2**8)
        assert cell.status == rs.NOT_BETTER and cell.adjusted_p is not None and cell.adjusted_p > 0.05
    assert rs.sessions_for_validation(8, 0.05) == 8
    assert rs.sessions_for_validation(16, 0.05) == 9
    assert rs.sessions_for_validation(32, 0.05) == 10
    assert rs.sessions_for_validation(0, 0.05) == 0


def test_the_day_bootstrap_alone_is_too_permissive_with_few_sessions() -> None:
    """With no effect and four sessions, the protocol's bootstrap rejects at 5 % far more than one time in
    twenty; the test by session never does (it cannot go under 1 / 2^4)."""
    rng = random.Random(20261214)
    boot = flip = 0
    trials = 300
    for trial in range(trials):
        diffs = [rng.gauss(0.0, 1.0) for _ in range(4)]
        present_sum, present_n = [d * 10 for d in diffs], [10] * 4
        group_sum, group_n = [[0.0] * 4], [[10] * 4]
        present = group_stats(present_sum, present_n)
        groups = [group_stats(group_sum[0], group_n[0])]
        p_boot, _ = rs.bootstrap(present, groups, present_sum, present_n, group_sum, group_n, 199, str(trial))
        p_flip, compared = rs.sign_flip(present_sum, present_n, group_sum[0], group_n[0], 199, str(trial))
        assert compared == 4
        boot += p_boot[0] <= 0.05
        flip += p_flip <= 0.05
    assert boot / trials > 0.09
    assert flip == 0


def test_the_test_by_session() -> None:
    p, k = rs.sign_flip([3.0, 4.0, 5.0], [1, 1, 1], [0.0, 0.0, 0.0], [1, 1, 1], 999, "s")
    assert (p, k) == (pytest.approx(1 / 8), 3)
    p, k = rs.sign_flip([3.0, -4.0, 5.0], [1, 1, 1], [0.0, 0.0, 0.0], [1, 1, 1], 999, "s")
    assert (p, k) == (pytest.approx(3 / 8), 3)  # +3 -4 +5 = 4: reached by (+,-,+), (-,-,+), (+,+,+)
    # a session without bars of one group is not compared
    assert rs.sign_flip([3.0, 4.0], [1, 0], [0.0, 1.0], [1, 1], 999, "s")[1] == 1
    assert rs.sign_flip([1.0], [1], [0.0], [0], 999, "s") == (1.0, 0)
    # beyond EXACT_MAX sessions, seeded draws: every session better, no draw reaches it
    p, k = rs.sign_flip([1.0] * 20, [1] * 20, [0.0] * 20, [1] * 20, 999, "s")
    assert (p, k) == (pytest.approx(1 / 1000), 20)


# ------------------------------------------------------------------------------------------- arithmetic
def test_trades_one_position_at_a_time() -> None:
    d1, d2 = after(1), after(2)
    minute = 60 * NS_PER_S
    bars = [
        (d1, 0, 10.0, "OUVERTURE"),
        (d1, minute, 5.0, "OUVERTURE"),  # inside the first trade: skipped
        (d1, 7 * minute, -4.0, "MATINEE"),
        (d2, 0, 2.0, "OUVERTURE"),
    ]
    t = rs.trade_stats(bars, 300)
    assert (t.count, t.wins, t.total) == (3, 2, 8.0)
    assert t.mean == pytest.approx(8 / 3)
    assert t.profit_factor == pytest.approx(3.0)
    assert t.max_drawdown == pytest.approx(4.0)
    assert t.by_session == ((d1, 3, 2, 6.0), (d2, 1, 1, 2.0))
    assert t.by_period == (("OUVERTURE", 2, 12.0), ("MATINEE", 1, -4.0))
    assert t.best_share == pytest.approx(0.75)
    assert t.without_best == pytest.approx(2.0)
    end = rs.trade_stats(bars, None)  # end of session: one trade per session
    assert (end.count, end.total, end.profit_factor) == (2, 12.0, math.inf)
    empty = rs.trade_stats([], 300)
    assert empty.count == 0 and math.isnan(empty.mean) and math.isnan(empty.profit_factor)


def test_sessions_needed_at_the_rates_seen() -> None:
    present = GroupStats(6, 2, 1.0)
    groups = [GroupStats(40, 5, 0.0)]
    assert rs.sessions_needed(present, groups, 5, SETTINGS) == 4  # 4 more bars at 6 in 5 sessions
    assert rs.sessions_needed(present, groups, 5, SETTINGS, from_none=True) == 9  # 10 bars at 6 in 5
    assert rs.sessions_needed(GroupStats(0, 0, None), groups, 5, SETTINGS) is None
    assert rs.sessions_needed(GroupStats(30, 5, 1.0), groups, 5, SETTINGS) == 0
    assert rs.sessions_needed(present, groups, 0, SETTINGS) is None


def test_the_adapted_side_follows_the_regime() -> None:
    assert rs.side_for(rs.ADAPTED, rs.HAUSSIER, VENTE) == ACHAT
    assert rs.side_for(rs.ADAPTED, rs.BAISSIER, ACHAT) == VENTE
    assert rs.side_for(rs.ADAPTED, rs.LATERAL, VENTE) == VENTE
    assert rs.side_for(VENTE, rs.HAUSSIER, ACHAT) == VENTE
    assert rs.side_for(ACHAT, rs.INDETERMINE, ACHAT) is None
    specs = rs.cell_specs(VENTE)
    assert [s.key for s in specs] == [
        "VENTE|BAISSIER",
        "ACHAT|BAISSIER",
        "VENTE|LATERAL",
        "ACHAT|LATERAL",
        "VENTE|HAUSSIER",
        "ACHAT|HAUSSIER",
        "VENTE|TOUS",
        "ACHAT|TOUS",
        "ADAPTEE|TOUS",
    ]
    assert [s.tested for s in specs].count(False) == 1 and not specs[6].tested


# ------------------------------------------------------------------------------------------- report
def test_the_report_keeps_exploratory_and_tested_apart() -> None:
    plan = [(before(2), "down"), (before(1), "up"), (FREEZE_DAY, "flat")]
    plan += [(after(k), kind) for k, kind in enumerate(KINDS, start=1)]
    result = rs.run([frozen(VENTE)], market(plan, sell_edge_down=12.0), SETTINGS, REGIME)
    lines = regime_render.report(result, ["Commande : `test`"], "test", SETTINGS)
    text = "\n".join(lines)
    assert lines[0] == "# Rapport 7 : régimes des confluences gelées (étude séparée)"
    assert regime_render.STAMP in text
    for title in (
        "## 2. Régimes",
        "## 3. Par confluence",
        "## 4. Échantillons insuffisants",
        "## 5. Sensibilité du seuil",
        "## 6. Règle de classement",
        "## 7. Limites",
    ):
        assert title in text
    assert "**Classement (règle fixée d'avance, section 6) : spécialisée dans les marchés baissiers**" in text
    assert "#### Séances de découverte (3 : 2026-12-06, 2026-12-07, 2026-12-08)" in text
    assert "VALIDÉE PAR L'ÉTUDE" in text and "EXPLORATOIRE" in text
    assert "stop" not in text.lower()
    table = regime_render.cells_csv(result).splitlines()
    assert table[0].startswith("confluence;partie;sens;regime;dans_la_famille")
    assert len(table) == 1 + 9 + 9  # discovery and window, nothing after the window
    bars = regime_render.bars_csv(result, "America/New_York").splitlines()
    assert bars[0] == "instrument;jour;debut_ny;pas;t_derive;regime;regime_seuil_1"
    assert len(bars) == 1 + 23 * BARS and bars[1].split(";")[2] == "09:30"
    assert "une cellule ne peut l'être qu'avec au moins 8 séances comparées" in text
    console = regime_render.console_lines(result)
    assert console[1].startswith("  R1 (VENTE 15 min) : spécialisée dans les marchés baissiers")


# ------------------------------------------------------------------------------------------- command line
@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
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


def test_the_command_reads_the_register_and_never_writes_it(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    register_path = project / "research" / "private" / "confluences_gelees.jsonl"
    assert cli.main(["recherche", "regimes"]) == 1
    assert "Aucune confluence gelée" in capsys.readouterr().out
    register_path.parent.mkdir(parents=True, exist_ok=True)
    register_path.write_text(json.dumps(frozen_to_dict(frozen(VENTE))) + "\n", encoding="utf-8")
    written = register_path.read_bytes()
    plan = [(before(2), "down"), (before(1), "up"), (FREEZE_DAY, "flat")]
    plan += [(after(k), kind) for k, kind in enumerate(KINDS, start=1)]
    _write_table(
        project / "reports" / "resultats" / "fusion_rejeu_tout.csv", market(plan, sell_edge_down=12.0)
    )
    # a session of the protocol's window is never left out; a date must be one of the sessions
    assert cli.main(["recherche", "regimes", "--sans-seance", after(1).isoformat()]) == 1
    assert "suit le gel du 2026-12-08" in capsys.readouterr().out
    assert cli.main(["recherche", "regimes", "--sans-seance", "2026-13-01"]) == 1
    assert "date AAAA-MM-JJ attendue" in capsys.readouterr().out
    assert cli.main(["recherche", "regimes", "--sans-seance", before(3).isoformat()]) == 1
    assert "pas de séance le 2026-12-05" in capsys.readouterr().out
    assert not (project / "reports" / "recherche").exists()
    assert cli.main(["recherche", "regimes", "--sans-seance", before(2).isoformat()]) == 0
    out = capsys.readouterr().out
    assert "R1 (VENTE 15 min) : spécialisée dans les marchés baissiers" in out
    assert register_path.read_bytes() == written
    [folder] = (project / "reports" / "recherche").iterdir()
    assert sorted(p.name for p in folder.iterdir()) == [
        "7_regimes_barres.csv",
        "7_regimes_cellules.csv",
        "7_regimes_confluences.md",
        "provenance.json",
    ]
    report = (folder / "7_regimes_confluences.md").read_text(encoding="utf-8")
    assert "Séance(s) de découverte laissée(s) de côté : 2026-12-06" in report
    assert "#### Séances de découverte (2 : 2026-12-07, 2026-12-08)" in report
    provenance = json.loads((folder / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["formule"] == rs.FORMULA_ID
    assert provenance["seances_laissees_de_cote"] == ["2026-12-06"]
    assert provenance["sceaux"] == [frozen(VENTE).seal]
    assert provenance["commande"] == "uv run fluxes recherche regimes --sans-seance 2026-12-06"
    assert cli.main(["recherche", "regimes", "--sans-fichier"]) == 0
    assert len(list((project / "reports" / "recherche").iterdir())) == 1
    assert register_path.read_bytes() == written
