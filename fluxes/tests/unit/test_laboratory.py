"""Quantitative laboratory (SYNTHETIC_TEST rows only: every effect below is planted on purpose, never measured
on a market). An options event is a literal known only when it could have been seen; an event study counts
each held position once, gives an interval clustered by session and compares with the bars without the event,
within the same period of the day too; the walk-forward and the models never read the session they measure;
an hypothesis is PROMETTEUSE only when every check holds; every report says EXPLORATOIRE - NON VALIDÉ and how
to run it again."""

from __future__ import annotations

import csv
import io
import json
import math
import re
import shutil
from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest
import yaml

from discovery_synthetic import (
    ABSORBED,
    ABSORPTION,
    FP,
    HORIZONS,
    HOT,
    SETTINGS,
    literal_index,
    market,
    row,
    sessions,
    write_table,
)
from fluxes import cli
from fluxes.discovery import lab_render, laboratory
from fluxes.discovery.dataset import Observations, build, split_days
from fluxes.discovery.descriptive import NON_VALIDATED, Effect, effects
from fluxes.intelligence.fusion import FusionRow
from fluxes.validation.confluences import EventCondition, StateCondition

ROOT = Path(__file__).resolve().parents[2]
SPX_DEX = "options SPX/SIGNE_DEX_POSITIF/-"
SPY_CROSS = "options SPY/CROISEMENT_ZERO_GAMMA/HAUSSE"
DEX = EventCondition("options SPX", "SIGNE_DEX_POSITIF", None)
CROSS = EventCondition("options SPY", "CROISEMENT_ZERO_GAMMA", "HAUSSE")
DIMENSIONS = ("volatilite", "structure", "options_fraicheur", "periode")


def with_context(rows: Sequence[FusionRow], bars: int) -> list[FusionRow]:
    """``rows`` (``bars`` a session) with the SPX context fresh except one bar in seven, the first half of
    each session in the morning, an SPX event one bar in eleven and an SPY event one bar in thirteen."""
    out: list[FusionRow] = []
    for i, r in enumerate(rows):
        conditions = (
            *r.facts.conditions,
            ("options_fraicheur", "OK" if i % 7 else "PERIME"),
            ("periode", "MATINEE" if i % bars < bars // 2 else "MIDI"),
        )
        events = {SPX_DEX} if i % 11 == 0 else set()
        if i % 13 == 0:
            events.add(SPY_CROSS)
        out.append(
            FusionRow(replace(r.facts, conditions=conditions, options_events=frozenset(events)), r.futures)
        )
    return out


def observations(rows: Sequence[FusionRow]) -> Observations:
    return build(rows, "ES", None, True)


def lab_of(rows: Sequence[FusionRow]) -> laboratory.Laboratory:
    obs = observations(rows)
    return laboratory.run(obs, split_days(obs.days, 0.6, 1, 10, 10), SETTINGS)


def shifted_session(rows: Sequence[FusionRow], day: date, shift: float) -> list[FusionRow]:
    """``rows`` with the results of the session ``day`` moved by ``shift`` dollars (nothing else)."""
    out: list[FusionRow] = []
    for r in rows:
        if r.facts.day != day:
            out.append(r)
            continue
        cell = next(iter(r.futures.values()))
        moved = replace(
            cell,
            net_buy_usd=None if cell.net_buy_usd is None else cell.net_buy_usd + Decimal(str(shift)),
            net_sell_usd=None if cell.net_sell_usd is None else cell.net_sell_usd - Decimal(str(shift)),
        )
        out.append(FusionRow(r.facts, dict.fromkeys(HORIZONS, moved)))
    return out


# ------------------------------------------------------------------------------------------- options events
def test_an_options_event_is_known_only_when_it_could_have_been_seen() -> None:
    day = sessions(1)[0]
    rows = [
        row(day, 0, conditions=(("options_fraicheur", "OK"),), options_events=(SPX_DEX,)),
        row(day, 1, conditions=(("options_fraicheur", "OK"),)),
        row(day, 2, conditions=(("options_fraicheur", "PERIME"),)),
        row(day, 3, conditions=(("options_fraicheur", "OK"),), options_events=(f"{SPX_DEX} (DEGRADE)",)),
        row(day, 4, conditions=(("options_fraicheur", "ABSENTE"),), options_events=(SPY_CROSS,)),
    ]
    base = observations(rows)
    obs, outside = laboratory.with_options_events(base)
    dex, cross = literal_index(obs, DEX), literal_index(obs, CROSS)
    assert outside == frozenset({dex, cross}) and len(obs.literals) == len(base.literals) + 2
    assert obs.literals[dex].family == laboratory.SPX_EVENTS
    assert obs.literals[cross].family == laboratory.SPY_EVENTS
    # seen: TRUE; fresh and not seen: known absent; stale, or seen on degraded data: unknown
    assert obs.true[:, dex].tolist() == [True, False, False, False, False]
    assert obs.known[:, dex].tolist() == [True, True, False, False, False]
    assert obs.true[:, cross].tolist() == [False, False, False, False, True]
    assert obs.known[:, cross].tolist() == [True, True, False, True, True]
    # the literals of the table are untouched
    assert np.array_equal(obs.true[:, : len(base.literals)], base.true)
    assert laboratory.with_options_events(observations(rows[1:3]))[1] == frozenset()


# ------------------------------------------------------------------------------------------- event studies
def test_the_mean_error_is_clustered_by_session_and_the_interval_follows_student() -> None:
    values = np.array([1.0, 2.0, 3.0, 4.0])
    mean, error, days = laboratory.clustered_mean(values, np.array([0, 0, 1, 1]))
    assert (mean, days) == (2.5, 2) and error == pytest.approx(1.0)
    assert laboratory.interval(mean, error, days) == pytest.approx((2.5 - 12.706, 2.5 + 12.706))
    assert laboratory.clustered_mean(values, np.zeros(4, dtype=np.int64))[1:] == (None, 1)
    assert laboratory.clustered_mean(np.array([]), np.array([], dtype=np.int64)) == (None, None, 0)
    assert laboratory.t975(0) is None and laboratory.t975(4) == 2.776 and laboratory.t975(500) == 2.042


def test_with_two_sessions_a_clustered_error_near_zero_never_makes_a_promising_literal() -> None:
    # the same session means: the error clustered by session is zero, the conventional one is not
    values = np.array([0.0, 10.0, 4.0, 6.0])
    mean, error, days = laboratory.clustered_mean(values, np.array([0, 0, 1, 1]))
    assert (mean, days) == (5.0, 2) and error == pytest.approx(math.sqrt(52 / 3 / 4))
    # FORTE earns 20 dollars more than NORMALE in each of two sessions, to the cent, spread 15 within: the
    # clustered error is 0.01 dollar (a score of 2000 before the floor), the conventional one about 3.4
    rows = []
    for d, day in enumerate(sessions(2)):
        for i in range(40):
            hot = i % 2 == 0
            value = (20.0 + (0.01 if d == 0 else -0.01) if hot else 0.0) + (15.0 if (i // 2) % 2 else -15.0)
            conditions = (("volatilite", "FORTE" if hot else "NORMALE"),)
            rows.append(row(day, i, conditions=conditions, buy=value, sell=-value))
    obs = observations(rows)
    found = {(e.literal, e.side, e.horizon): e for e in effects(obs, np.arange(len(rows)), SETTINGS)}
    hot = found[(literal_index(obs, HOT), 0, 0)]
    present = np.array([float(r.futures[HORIZONS[0]].net_buy_usd or 0) for r in rows[0::2]])
    absent = np.array([float(r.futures[HORIZONS[0]].net_buy_usd or 0) for r in rows[1::2]])
    conventional = present.var(ddof=1) / present.size + absent.var(ddof=1) / absent.size
    expected = (present.mean() - absent.mean()) / math.sqrt(conventional) * 1.959964 / 12.706
    assert hot.compared_days == 2 and hot.score == pytest.approx(expected)
    assert hot.score is not None and hot.score < SETTINGS.descriptive.promising_score
    assert laboratory.classify([hot], {}, SETTINGS)[0].status != laboratory.PROMISING


def test_an_event_study_counts_each_held_position_once() -> None:
    days = sessions(3)
    rows = [
        row(day, minute, events=(ABSORPTION,) if minute < 30 else (), buy=float(minute + 10 * d), sell=-1.0)
        for d, day in enumerate(days)
        for minute in range(40)
    ]
    obs = observations(rows)
    studies = laboratory.event_studies(obs, SETTINGS)
    event = literal_index(obs, ABSORBED)
    five, fifteen = (
        next(s for s in studies if s.literal == event and s.side == 0 and s.horizon == h) for h in (0, 1)
    )
    assert (five.n, five.days, five.independent, fifteen.independent) == (90, 3, 18, 6)
    every = [float(m + 10 * d) for d in range(3) for m in range(30)]
    assert five.mean == pytest.approx(sum(every) / 90)
    spaced = [float(m + 10 * d) for d in range(3) for m in range(0, 30, 5)]
    assert five.spaced_mean == pytest.approx(sum(spaced) / len(spaced))
    sums = [sum(float(m + 10 * d) - five.mean for m in range(30)) for d in range(3)]
    error = math.sqrt(sum(x * x for x in sums) * 3 / 2) / 90
    assert five.error == pytest.approx(error)
    assert (five.low, five.high) == pytest.approx((five.mean - 4.303 * error, five.mean + 4.303 * error))
    # against the bars without it (minutes 30 to 39) and the move before costs
    without = [float(m + 10 * d) for d in range(3) for m in range(30, 40)]
    assert five.effect.absent_mean == pytest.approx(sum(without) / 30)
    assert five.gross_ticks == 0.0 and five.win_rate == pytest.approx(89 / 90)
    # at the end of the session, one position a session
    rows_of_day = np.zeros(6, dtype=np.int64)
    starts = np.arange(6, dtype=np.int64) * 60_000_000_000
    held = laboratory._independent(starts, rows_of_day, np.ones(6, dtype=bool), None)
    assert held.tolist() == [0]


def test_the_same_period_takes_the_hour_of_the_day_out() -> None:
    """The event comes only in the morning, when every bar earns 20 dollars: better than the bars without it,
    but not within its own period."""
    rows = [
        row(
            day,
            minute,
            conditions=(("periode", "MATINEE" if minute < 20 else "MIDI"),),
            events=(ABSORPTION,) if minute < 20 and minute % 2 == 0 else (),
            buy=20.0 if minute < 20 else 0.0,
            sell=-20.0 if minute < 20 else 0.0,
        )
        for day in sessions(3)
        for minute in range(40)
    ]
    obs = observations(rows)
    event = literal_index(obs, ABSORBED)
    study = next(s for s in laboratory.event_studies(obs, SETTINGS) if s.literal == event and s.side == 0)
    assert study.effect.difference == pytest.approx(20.0 - 20.0 * 10 / 30)
    assert study.same_period == pytest.approx(0.0)


# --------------------------------------------------------------------------------------- information, regimes
def test_the_information_ranks_a_predictive_literal_above_noise() -> None:
    obs = observations(market(sessions(6), effect=40.0, bars=80))
    bits = {(i.literal, i.horizon): i.bits for i in laboratory.information(obs)}
    hot = literal_index(obs, HOT)
    noise = literal_index(obs, StateCondition("structure", "HAUSSIERE"))
    assert all(value >= 0.0 for value in bits.values())
    assert bits[(hot, 0)] > bits[(noise, 0)]


def test_a_regime_cell_compares_with_the_same_regime_without_the_event() -> None:
    rows = [
        row(
            day,
            minute,
            conditions=(("volatilite", "FORTE" if minute % 2 else "NORMALE"),),
            events=(ABSORPTION,) if minute % 3 == 0 else (),
            buy=float(minute),
            sell=-float(minute),
        )
        for day in sessions(2)
        for minute in range(12)
    ]
    obs = observations(rows)
    cells = laboratory.regimes(obs, ("volatilite",))
    event, hot = literal_index(obs, ABSORBED), literal_index(obs, HOT)
    cell = next(c for c in cells if (c.literal, c.regime, c.side, c.horizon) == (event, hot, 0, 0))
    # FORTE: odd minutes; with the event: 3 and 9; without: 1, 5, 7, 11 (each session)
    assert (cell.n, cell.days, cell.mean) == (4, 2, 6.0)
    assert (cell.control_n, cell.control_mean) == (8, 6.0)


# ------------------------------------------------------------------------------------------- out of sample
def test_the_walk_forward_never_reads_the_session_it_measures() -> None:
    rows = market(sessions(5), effect=30.0, bars=80)
    days = sessions(5)
    first = lab_of(rows).forward
    assert first and all(f.tested not in f.searched and max(f.searched) < f.tested for f in first)
    assert {f.tested for f in first} == set(days[2:])
    later = lab_of(shifted_session(rows, days[-1], 50.0)).forward
    before = [f for f in first if f.tested == days[-1]]
    after = [f for f in later if f.tested == days[-1]]
    assert [f.stats for f in before] == [f.stats for f in after]
    assert [f.mean for f in before] != [f.mean for f in after]


def test_each_model_is_judged_on_a_session_it_never_learned_from() -> None:
    """The options event carries the effect: only the models that read SPX see it."""
    days = sessions(5)
    base = with_context(market(days, effect=0.0, bars=80), 80)
    rows = [
        FusionRow(r.facts, dict.fromkeys(HORIZONS, replace(cell, net_buy_usd=cell.net_buy_usd + Decimal(40))))
        if SPX_DEX in r.facts.options_events
        and (cell := next(iter(r.futures.values()))).net_buy_usd is not None
        else r
        for r in base
    ]
    lab = lab_of(rows)
    names = [name for name, _ in laboratory.MODELS]
    assert len(lab.folds) == len(names) * len(HORIZONS) * len(days)
    summary = {(s.model, s.horizon): s for s in lab_render.model_summaries(lab.folds)}
    es, spx = summary[(names[0], 0)], summary[(names[1], 0)]
    assert spx.correlation is not None and es.correlation is not None
    assert spx.correlation > es.correlation and spx.beats >= 4
    obs = lab.description.described
    for fold in lab.folds:
        families = dict(laboratory.MODELS)[fold.model]
        assert fold.features <= sum(1 for lit in obs.literals if lit.family in families)
    # the session left out is never learned: its own results change nothing of what the model takes on it
    moved = lab_of(shifted_session(rows, days[2], 25.0))
    same = [(f.model, f.horizon, f.taken, f.train_bars) for f in lab.folds if f.tested == days[2]]
    assert same == [(f.model, f.horizon, f.taken, f.train_bars) for f in moved.folds if f.tested == days[2]]
    assert [f.buy_mean for f in lab.folds if f.tested == days[2]] != [
        f.buy_mean for f in moved.folds if f.tested == days[2]
    ]


# ------------------------------------------------------------------------------------------- hypotheses
def test_promising_negative_indistinct_and_impossible_each_with_their_reasons() -> None:
    days = sessions(6)
    rows = []
    for r in with_context(market(days, effect=30.0, bars=80), 80):
        minute = (r.facts.bar_start_ns // 60_000_000_000) % 1440
        events = set(r.facts.events)
        cell = next(iter(r.futures.values()))
        if minute % 5 == 0:
            events.add("orderflow/ECHEC_CONTINUATION/ASK")
            assert cell.net_buy_usd is not None
            cell = replace(cell, net_buy_usd=cell.net_buy_usd - Decimal(40))
        if r.facts.day == days[0] and minute % 40 == 1:
            events.add("orderflow/RETRAIT_LIQUIDITE/BID")
        out = FusionRow(replace(r.facts, events=frozenset(events)), dict.fromkeys(HORIZONS, cell))
        rows.append(out)
    lab = lab_of(rows)
    obs = lab.description.described
    status = {(h.literal, h.side, h.horizon): h for h in lab.hypotheses}
    hot = status[(literal_index(obs, HOT), 0, 0)]
    assert hot.status == laboratory.PROMISING and hot.beyond_chance is not None
    assert any("score" in reason for reason in hot.reasons)
    failing = status[(literal_index(obs, EventCondition("orderflow", "ECHEC_CONTINUATION", "ASK")), 0, 0)]
    assert failing.status == laboratory.NEGATIVE
    rare = status[(literal_index(obs, EventCondition("orderflow", "RETRAIT_LIQUIDITE", "BID")), 0, 0)]
    assert rare.status == laboratory.IMPOSSIBLE and any("barre(s) avec" in r for r in rare.reasons)
    noise = status[(literal_index(obs, StateCondition("structure", "HAUSSIERE")), 0, 0)]
    assert noise.status == laboratory.NEUTRAL and noise.reasons
    # the period itself is never compared within itself
    morning = status[(literal_index(obs, StateCondition("periode", "MATINEE")), 0, 0)]
    assert not any("écart dans la même période" in reason for reason in morning.reasons)


def test_promising_needs_the_same_period_except_for_the_period_itself_and_is_marked_against_chance() -> None:
    effect = Effect(0, 0, 0, 50, 4, 5.0, 50, 1.0, 4.0, 3.0, 4, 4, True)
    assert laboratory.classify([effect], {}, SETTINGS)[0].status == laboratory.NEUTRAL
    period = laboratory.classify([effect], {}, SETTINGS, None, frozenset({0}))[0]
    assert period.status == laboratory.PROMISING and period.beyond_chance is None
    assert "même période : sans objet (la période elle-même)" in period.reasons
    marked = laboratory.classify([effect], {(0, 0, 0): 2.0}, SETTINGS, 3.5)[0]
    assert marked.status == laboratory.PROMISING and marked.beyond_chance is False
    assert (
        marked.reasons[-1] == "score pas au-dessus du meilleur score du hasard (3,50, 95e centile du placebo)"
    )
    unstable = replace(effect, better_days=2)
    assert laboratory.classify([unstable], {(0, 0, 0): 2.0}, SETTINGS)[0].status == laboratory.NEUTRAL


def test_negative_needs_to_be_worse_within_the_same_period_too_like_its_mirror() -> None:
    effect = Effect(0, 0, 0, 50, 4, -5.0, 50, -1.0, -4.0, -3.0, 0, 4, True)
    worse = laboratory.classify([effect], {(0, 0, 0): -2.0}, SETTINGS)[0]
    assert worse.status == laboratory.NEGATIVE and "écart dans la même période -2,00 $" in worse.reasons
    # worse overall, not within its period: the hour of the day explains it, never NEGATIVE
    hour = laboratory.classify([effect], {(0, 0, 0): 1.0}, SETTINGS)[0]
    assert hour.status == laboratory.NEUTRAL and hour.reasons[-1] == (
        "négative en apparence, mais pas pire dans la même période (+1,00 $) : l'heure de la journée "
        "explique l'écart"
    )
    unknown = laboratory.classify([effect], {}, SETTINGS)[0]
    assert unknown.status == laboratory.NEUTRAL and "n'est pas mesurable" in unknown.reasons[-1]
    period = laboratory.classify([effect], {}, SETTINGS, None, frozenset({0}))[0]
    assert period.status == laboratory.NEGATIVE
    assert "même période : sans objet (la période elle-même)" in period.reasons


def test_the_reference_says_what_any_bar_gave_without_condition() -> None:
    lab = configured_lab(with_context(market(sessions(6), effect=30.0, bars=80), 80))
    obs = lab.studied
    assert [r.horizon for r in lab.references] == list(range(len(obs.horizons)))
    for r in lab.references:
        eligible = obs.eligible[:, r.horizon]
        assert r.n == int(eligible.sum())
        assert r.buy == pytest.approx(float(obs.net[eligible, r.horizon, 0].mean()))
        assert r.sell == pytest.approx(float(obs.net[eligible, r.horizon, 1].mean()))
        assert r.move_ticks == pytest.approx(float(obs.move[eligible, r.horizon].mean()))
        means = [obs.move[eligible & (obs.day_of_row == d), r.horizon].mean() for d in range(len(obs.days))]
        assert (r.falling_days, r.days) == (sum(1 for m in means if m < 0), len(obs.days))
    lines = lab_render.console_lines(lab, SETTINGS, provenance())
    reference = next(line for line in lines if line.startswith("   Référence, toutes les barres"))
    first = lab.references[0]
    usd = lab_render.usd
    assert f"{obs.horizons[0]} ACHAT {usd(first.buy)}, VENTE {usd(first.sell)}" in reference
    report = "\n".join(lab_render.studies_lines(lab, SETTINGS, provenance()))
    assert (
        "## Référence : toutes les barres, sans condition" in report and lab_render.REFERENCE_NOTE in report
    )


# ------------------------------------------------------------------------------------------- configurations
def bar_keys(obs: Observations) -> list[tuple[str, int]]:
    return [(r.facts.symbol, r.facts.bar_start_ns) for r in obs.rows]


def planted(obs: Observations) -> list[laboratory.ConfigurationMarks]:
    """H-v1, bought: triggered by the absorption at the bid, met in strong volatility (the planted effect);
    read on every bar."""
    keys = bar_keys(obs)
    absorbed = obs.true[:, literal_index(obs, ABSORBED)]
    hot = obs.true[:, literal_index(obs, HOT)]

    def where(mask: np.ndarray) -> frozenset[tuple[str, int]]:
        return frozenset(k for k, m in zip(keys, mask.tolist(), strict=True) if m)

    none: frozenset[tuple[str, int]] = frozenset()
    return [
        laboratory.ConfigurationMarks(
            "H-v1", "ACHAT", frozenset(keys), where(absorbed), none, where(absorbed & hot), none, none
        )
    ]


def configured_lab(rows: Sequence[FusionRow], stop_ticks: int | None = 5) -> laboratory.Laboratory:
    obs = observations(rows)
    split = split_days(obs.days, 0.6, 1, 10, 10)
    return laboratory.run(obs, split, SETTINGS, planted(obs), stop_ticks)


def test_a_configuration_is_known_only_where_its_engine_could_decide_and_each_bar_counts_once() -> None:
    obs = observations(market(sessions(3), effect=0.0, bars=20))
    keys = bar_keys(obs)
    read, none = frozenset(keys[:50]), frozenset[tuple[str, int]]()
    marks = [
        laboratory.ConfigurationMarks(
            "X-v1",
            "ACHAT",
            read,
            triggered=frozenset(keys[:10]),
            unseen=frozenset(keys[10:12]),
            met=frozenset(keys[:6]),
            unknown=frozenset(keys[6:8]),
            blocked=frozenset(keys[:2]),
        ),
        laboratory.ConfigurationMarks(
            "Y-v1", "ACHAT", read, frozenset(keys[4:9:2]), none, frozenset(keys[4:9:2]), none, none
        ),
        laboratory.ConfigurationMarks(
            "Y-v1", "VENTE", read, frozenset(keys[5:6]), none, frozenset(keys[5:6]), none, none
        ),
    ]
    extended, added = laboratory.with_configurations(obs, marks)
    assert len(added) == 3 * 3 + 2 and len(extended.literals) == len(obs.literals) + 11

    def column(source: str, kind: str, side: str) -> tuple[np.ndarray, np.ndarray]:
        j = literal_index(extended, EventCondition(source, kind, side))
        assert extended.literals[j].family == laboratory.CONFIGURATIONS
        return extended.true[:, j], extended.known[:, j]

    true, known = column("configuration X-v1", laboratory.TRIGGER, "ACHAT")
    assert true.sum() == 10 and known.sum() == 48  # a trigger that could not be seen: unknown, never absent
    assert not known[50:].any() and not known[10:12].any()
    true, known = column("configuration X-v1", laboratory.MET, "ACHAT")
    assert true.sum() == 6 and known.sum() == 46 and not known[6:8].any()  # undecided: neither met nor absent
    true, known = column("configuration X-v1", laboratory.FREE, "ACHAT")
    assert true.sum() == 4 and known.sum() == 46  # the blocked ones taken out
    true, known = column(laboratory.CONFIGURATIONS, laboratory.ANY, "ACHAT")
    assert true.sum() == 8 and known.sum() == 47  # each bar once; known absent only when all are decided
    assert true[6] and known[6] and not known[7]
    together = {t.side: t for t in laboratory.together(extended)}
    assert (together["ACHAT"].bars, together["ACHAT"].shared, together["ACHAT"].opposite) == (8, 1, 1)
    assert together["ACHAT"].pairs == (("X-v1", "Y-v1", 1),)
    assert (together["VENTE"].bars, together["VENTE"].shared, together["VENTE"].opposite) == (1, 0, 1)
    assert laboratory.with_configurations(obs, []) == (obs, frozenset())


def test_report_six_judges_each_configuration_with_the_checks_of_every_event() -> None:
    lab = configured_lab(with_context(market(sessions(6), effect=30.0, bars=80), 80))
    obs = lab.studied
    met = literal_index(obs, EventCondition("configuration H-v1", laboratory.MET, "ACHAT"))
    trigger = literal_index(obs, EventCondition("configuration H-v1", laboratory.TRIGGER, "ACHAT"))
    assert met in lab.configurations and met in lab.outside and lab.stop_ticks == 5
    studies = {(s.literal, s.side, s.horizon): s for s in lab.studies}
    bought, sold = studies[(met, 0, 0)], studies[(met, 1, 0)]
    assert bought.stopped == 0 and sold.stopped == sold.n > 0  # worst excursions 3 ticks bought, 6 sold
    assert bought.mean is not None and studies[(trigger, 0, 0)].mean is not None
    assert bought.mean > studies[(trigger, 0, 0)].mean  # the strong volatility filters the absorption
    statuses = {(h.literal, h.side, h.horizon): h.status for h in lab.hypotheses}
    assert statuses[(met, 0, 0)] == laboratory.PROMISING
    readings = {(r.name, r.side, r.horizon): r for r in lab_render.readings(lab, SETTINGS)}
    first = readings[("H-v1", "ACHAT", "5 min")]
    assert first.status == laboratory.PROMISING and "positive après coûts (exploratoire)" in first.facts
    assert "le filtre (contexte, confirmations, invalidations) améliore le déclencheur seul" in first.facts
    assert readings[("toutes (A à F)", "ACHAT", "5 min")].met is not None
    report = "\n".join(lab_render.configuration_lines(lab, SETTINGS, provenance("F-v1 : non lue")))
    for part in (
        "## Ce que mesurent « net_seule » et ce rapport",
        "- Non lue : F-v1 : non lue",
        "| H-v1 | ACHAT |",
        "### H-v1 ACHAT",
        "Aucune occurrence bloquée",
        "## Signaux donnés ensemble (doublons)",
        "## Par régime : où une configuration aide, où elle nuit",
        "## Lecture : mauvaise en général, dans certains contextes, ou mal évaluée ?",
        "- Mal évaluée : trop rare pour juger",
    ):
        assert part in report, part
    table = list(csv.reader(io.StringIO(lab_render.configurations_csv(lab)), delimiter=";"))
    assert {line[0] for line in table[1:]} == {"H-v1", "toutes (A à F)"}
    assert {line[2] for line in table[1:]} == {
        laboratory.MET,
        laboratory.FREE,
        laboratory.TRIGGER,
        laboratory.ANY,
    }
    console = "\n".join(lab_render.console_lines(lab, SETTINGS, provenance()))
    assert "6. Configurations A à F" in console and re.search(r"H-v1 ACHAT : vu \d+, déclenchée \d+", console)
    assert "Ensemble ACHAT" in console


# ------------------------------------------------------------------------------------------- reports
def provenance(*notes: str) -> lab_render.Provenance:
    return lab_render.Provenance(
        "uv run fluxes laboratoire", "table de test", 999, 960, "2027-01-11T00:00:00Z", "t", notes
    )


def test_the_summary_shows_each_event_once_by_its_best_side_and_ranks_the_hypotheses() -> None:
    lab = configured_lab(with_context(market(sessions(6), effect=30.0, bars=80), 80))
    obs = lab.studied
    absorbed = literal_index(obs, ABSORBED)
    trigger = literal_index(obs, EventCondition("configuration H-v1", laboratory.TRIGGER, "ACHAT"))
    assert lab_render.twin_literals(obs)[trigger] == absorbed  # triggered by the absorption alone
    lines = lab_render.console_lines(lab, SETTINGS, provenance())
    start = next(i for i, line in enumerate(lines) if line.startswith("2. "))
    end = next(i for i, line in enumerate(lines) if line.startswith("3. "))
    for name in HORIZONS:
        mine = [
            line[len(f"   {name} ") :] for line in lines[start + 1 : end] if line.startswith(f"   {name} ")
        ]
        events = [line.split(" : ")[0].split(" ", 1)[1] for line in mine]
        assert len(events) == len(set(events)) <= 6  # one side per event
        twin = [e for e in events if obs.literals[absorbed].label in e]
        assert twin == [f"{obs.literals[absorbed].label} (= {obs.literals[trigger].label})"]
    shown, mirrors, doubles = lab_render.console_hypotheses(lab)
    statuses = [h.status for h in shown]
    cut = statuses.index(laboratory.NEGATIVE) if laboratory.NEGATIVE in statuses else len(statuses)
    assert set(statuses[:cut]) == {laboratory.PROMISING} and set(statuses[cut:]) <= {laboratory.NEGATIVE}
    scores = [h.score or 0.0 for h in shown]
    assert scores[:cut] == sorted(scores[:cut], reverse=True) and scores[cut:] == sorted(scores[cut:])
    promising = {(h.literal, h.side, h.horizon) for h in shown[:cut]}
    assert not any((h.literal, 1 - h.side, h.horizon) in promising for h in shown[cut:])
    assert mirrors > 0 and doubles > 0  # counted in the summary, every one in 4_validation.md
    assert not set(lab_render.twin_literals(lab.description.described)) & {h.literal for h in shown}
    assert any(f"{mirrors} négative(s) miroir(s)" in line for line in lines)


def test_every_report_is_exploratory_traced_and_every_table_is_complete() -> None:
    lab = configured_lab(with_context(market(sessions(6), effect=30.0, bars=80), 80))
    prov = provenance()
    for name, render in lab_render.REPORTS:
        text = "\n".join(render(lab, SETTINGS, prov))
        assert text.startswith("# FLUXES - laboratoire") and NON_VALIDATED in text, name
        assert lab_render.NOT_PROOF in text and "Reproduire : `uv run fluxes laboratoire`" in text, name
        assert lab.description.obs.digest in text and lab_render.PRIVATE in text, name
    for name, table in lab_render.TABLES:
        lines = list(csv.reader(io.StringIO(table(lab)), delimiter=";"))
        assert len(lines) > 1 and all(len(line) == len(lines[0]) for line in lines), name
        if "statut" in lines[0] and name != "hypotheses.csv":
            column = lines[0].index("statut")
            assert {line[column] for line in lines[1:]} == {NON_VALIDATED}, name
    coverage = "\n".join(lab_render.coverage_lines(lab, SETTINGS, prov))
    assert "min_present_days = 5 > 3 séance(s) d'exploration" in coverage
    assert "exploration validée à partir de 17 séances enregistrées, validation à partir de 26" in coverage
    assert "Événements options (2 littéraux)" in coverage
    record = lab_render.provenance_record(lab, SETTINGS, prov, ["1_couverture.md"])
    assert json.loads(json.dumps(record))["lignes_retenues"] == len(lab.description.obs.rows)
    assert record["statut"] == NON_VALIDATED and len(record["seances"]) == 6  # type: ignore[arg-type]
    console = "\n".join(lab_render.console_lines(lab, SETTINGS, prov))
    for part in (
        "1. Couverture",
        "2. Event studies",
        "3. Confluences",
        "4. Walk-forward",
        "5. Modèles",
        "6. ",
        "7. Changements de signe",
        "   options SPX DEX : vers négatif 0, vers positif ",
    ):
        assert part in console
    assert record["evenements_options"] == 2 and record["litteraux_configurations"] == 3 + 1
    assert lab_render.sessions_needed(SETTINGS) == (17, 26)


# ------------------------------------------------------------------------------------------- CLI
@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def test_cli_writes_every_report_its_tables_and_the_provenance(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["laboratoire"]) == 1
    assert "Aucune table de fusion" in capsys.readouterr().out
    table = project / "reports" / "resultats" / "fusion_rejeu_tout.csv"
    write_table(table, with_context(market(sessions(6), effect=30.0, bars=60), 60), DIMENSIONS)
    assert cli.main(["laboratoire", "--sans-fichier"]) == 0
    out = capsys.readouterr().out
    assert f"--- FLUXES laboratoire : {NON_VALIDATED} ---" in out
    assert "Position : position MES : commission" in out and "5. Modèles" in out
    assert not (project / "reports" / "laboratoire").exists()
    assert cli.main(["laboratoire"]) == 0
    out = capsys.readouterr().out
    folders = list((project / "reports" / "laboratoire").iterdir())
    assert len(folders) == 1 and re.fullmatch(r"\d{4}-\d{2}-\d{2}_\d{6}", folders[0].name)
    names = {path.name for path in folders[0].iterdir()}
    expected = {name for name, _ in lab_render.REPORTS} | {name for name, _ in lab_render.TABLES}
    assert names == expected | {"provenance.json", lab_render.FREEZE_FILE}
    record = json.loads((folders[0] / "provenance.json").read_text(encoding="utf-8"))
    assert record["commande"] == "uv run fluxes laboratoire" and record["statut"] == NON_VALIDATED
    assert record["lignes_retenues"] == 360 and len(record["seances"]) == 6
    assert record["horizons_absents"] and record["code"]
    assert f"Rapports (sur votre PC, exclus de Git ; usage personnel) : {folders[0]}" in out
    # the PROMETTEUSE hypotheses, in the format of the freeze (confluences_v2): frozen as they are, once
    freeze = folders[0] / lab_render.FREEZE_FILE
    assert f"  uv run fluxes confluences geler --fichier {freeze.relative_to(project)}" in out
    items = yaml.safe_load(freeze.read_text(encoding="utf-8"))["confluences"]
    assert items and all(i["position"] == "MES" and len(i["conditions"]) == 1 for i in items)
    assert len({i["id"] for i in items}) == len(items)
    assert cli.main(["confluences", "geler", "--fichier", str(freeze)]) == 0
    out = capsys.readouterr().out
    assert "Confluence(s) gelée(s) le " in out and "(confluences_v2) :" in out
    assert out.count(" : ES, ") == len(items)
    assert out.count("    Position jugée : 1 MES : commission 1,02 $ aller-retour") == len(items)
    assert cli.main(["confluences", "geler", "--fichier", str(freeze)]) == 0
    assert "Rien de nouveau à geler." in capsys.readouterr().out


REVERSAL = "orderflow/CASSURE_REJETEE/BAISSE"


def with_reversals(rows: Sequence[FusionRow]) -> list[FusionRow]:
    """``rows`` with a rejected breakdown on one absorption at the bid in two: the trigger of A and D1 bought,
    confirmed on its own bar."""
    out: list[FusionRow] = []
    seen = 0
    for r in rows:
        if ABSORPTION in r.facts.events:
            seen += 1
            if seen % 2:
                r = FusionRow(replace(r.facts, events=r.facts.events | {REVERSAL}), r.futures)
        out.append(r)
    return out


def test_cli_reads_the_research_configurations_with_their_own_engine(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    specs = project / "research" / "specs"
    shutil.copytree(ROOT / "research" / "specs", specs)
    for path in specs.glob("*/v1.yaml"):
        if path.parent.name != "F":  # F keeps the fingerprint it was written for: not read
            text = path.read_text(encoding="utf-8")
            path.write_text(
                re.sub(r"empreinte_moteurs: \S+", f"empreinte_moteurs: {FP}", text), encoding="utf-8"
            )
    table = project / "reports" / "resultats" / "fusion_rejeu_tout.csv"
    rows = with_reversals(with_context(market(sessions(6), effect=30.0, bars=60), 60))
    write_table(table, rows, DIMENSIONS)
    assert cli.main(["laboratoire", "--sans-fichier"]) == 0
    out = capsys.readouterr().out
    assert "Non lue : F-v1 : aucune barre ES écrite avec l'empreinte des moteurs de la fiche" in out
    counts = r" ACHAT : vu (\d+), déclenchée (\d+) \((\d+) s\.\), indéterminée (\d+), bloquée (\d+)"
    d1, a = re.search("D1-v1" + counts, out), re.search("A-v1" + counts, out)
    reversals = sum(1 for r in rows if REVERSAL in r.facts.events)
    assert d1 is not None and a is not None and reversals > 0
    assert int(d1[1]) == int(d1[2]) == reversals and int(d1[3]) == 6  # confirmed on its bar, nothing against
    assert int(a[1]) == reversals and int(a[2]) == 0 and int(a[4]) == reversals  # its zones unknown here
    assert re.search(r"D1-v1 ACHAT : .* ; 5 min [+-]", out)
