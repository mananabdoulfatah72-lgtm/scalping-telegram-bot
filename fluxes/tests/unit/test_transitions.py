"""Sign changes of the net exposures: two states, or the two sides of one transition of sign?
(src/fluxes/discovery/transitions.py, docs/formulas/laboratoire_v1.md section 12). SYNTHETIC_TEST only: every
change and every effect below is planted on purpose, never measured on a market."""

from __future__ import annotations

import csv
import io
import random
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import date

import numpy as np

from discovery_synthetic import HORIZONS, SETTINGS, row, sessions
from fluxes.discovery import lab_render, laboratory, transitions
from fluxes.discovery.dataset import Observations, build, split_days
from fluxes.discovery.transitions import (
    BACK,
    CHANGE,
    MINUTE_NEGATIVE,
    MINUTE_POSITIVE,
    NEGATIVE,
    NET,
    POSITIVE,
    STATE_NEGATIVE,
    STATE_POSITIVE,
    SignFamily,
)
from fluxes.intelligence.fusion import FusionRow
from fluxes.validation.confluences import (
    OPTIONS_ENGINE_STOPPED,
    EventCondition,
    StateCondition,
    options_event_test,
    row_view,
)

SPY_NEG = "greeks SPY/SIGNE_DEX_NEGATIF/-"
SPY_POS = "greeks SPY/SIGNE_DEX_POSITIF/-"
SPX_NEG = "greeks SPX/SIGNE_DEX_NEGATIF/-"
SPX_POS = "greeks SPX/SIGNE_DEX_POSITIF/-"
FRESH = ("options_fraicheur", "OK")
STALE = ("options_fraicheur", "PERIME")


def session(
    day: date,
    bars: int,
    marks: Mapping[int, Iterable[str]],
    *,
    stale: Iterable[int] = (),
    missing: Iterable[int] = (),
    stopped: Iterable[int] = (),
    extra: Mapping[int, Iterable[tuple[str, str]]] | None = None,
) -> list[FusionRow]:
    """One session of ``bars`` bars of one minute, the options context fresh except on ``stale``, the bars
    of ``missing`` absent from the table, the options engines stopped on ``stopped``."""
    stale, missing, stopped = set(stale), set(missing), set(stopped)
    out: list[FusionRow] = []
    for i in range(bars):
        if i in missing:
            continue
        conditions = (STALE if i in stale else FRESH, *(extra or {}).get(i, ()))
        r = row(day, i, conditions=conditions, options_events=marks.get(i, ()))
        if i in stopped:
            r = FusionRow(replace(r.facts, stopped=(OPTIONS_ENGINE_STOPPED,)), r.futures)
        out.append(r)
    return out


def derived(rows: Sequence[FusionRow], channel: str | None = None) -> tuple[Observations, list[SignFamily]]:
    sub, families = transitions.derive(build(rows, "ES", None, True), channel)
    return sub, list(families)


def column(sub: Observations, family: SignFamily, group: str) -> tuple[list[int], list[int]]:
    """The bars (session minute) where the group holds, and those where it is known."""
    j = family.literals[group]
    minutes = [round((r.facts.bar_start_ns - sub.rows[0].facts.bar_start_ns) / 60e9) % 1440 for r in sub.rows]
    true = [m for m, flag in zip(minutes, sub.true[:, j], strict=True) if flag]
    known = [m for m, flag in zip(minutes, sub.known[:, j], strict=True) if flag]
    return true, known


# ------------------------------------------------------------------------------------------- the two kinds
def test_the_two_kinds_of_one_exposure_alternate_and_two_of_one_side_mean_a_reset_between_them() -> None:
    first, second = sessions(2)
    rows = session(first, 60, {5: [SPY_NEG], 12: [SPY_POS], 30: [SPY_NEG], 45: [SPY_NEG]})
    rows += session(second, 60, {})
    _, families = derived(rows)
    (dex,) = families
    assert (dex.source, dex.code, dex.label) == ("greeks SPY", "DEX", "greeks SPY DEX")
    assert (dex.negative, dex.positive, dex.both, dex.degraded) == (3, 1, 0, 0)
    assert dex.sessions == 1 and dex.per_session == ((first, 3, 1), (second, 0, 0))
    assert (dex.alternating, dex.repeated, dex.last) == (2, 1, 1)
    # how long each new sign held, known only afterwards: described, never a condition
    assert dex.after_negative == (7.0, 15.0) and dex.after_positive == (18.0,)
    assert transitions.within(dex.after_negative, 5) == 0 and transitions.within(dex.after_negative, 15) == 2


def test_each_change_is_read_exactly_as_the_laboratory_and_a_frozen_confluence_read_it() -> None:
    (day,) = sessions(1)
    degraded = SPY_NEG + " (DEGRADE)"
    rows = session(
        day,
        12,
        {
            0: [SPY_NEG],
            1: [degraded],
            3: [SPY_POS],
            5: [SPY_NEG],
            6: [SPY_NEG, degraded],
            7: [SPY_POS + " (DEGRADE)"],
            8: [SPY_NEG, SPY_POS],
        },
        stale=(2, 5),
        stopped=(4,),
    )
    obs = build(rows, "ES", None, True)
    sub, families = transitions.derive(obs)
    (dex,) = families
    assert dex.degraded == 2  # bars 1 and 7; bar 6 has an OK change too: a change, never degraded
    assert dex.both == 1 and (dex.negative, dex.positive) == (4, 2)
    lab_obs, options = laboratory.with_options_events(obs)
    for group, kind in ((NEGATIVE, "SIGNE_DEX_NEGATIF"), (POSITIVE, "SIGNE_DEX_POSITIF")):
        condition = EventCondition("greeks SPY", kind, None)
        expected = [options_event_test(condition, row_view(r)) for r in sub.rows]
        j = dex.literals[group]
        seen = [bool(t) if k else None for t, k in zip(sub.true[:, j], sub.known[:, j], strict=True)]
        assert seen == expected, group
        same = next(k for k in options if lab_obs.literals[k].condition == condition)
        assert (lab_obs.true[:, same] == sub.true[:, j]).all()
        assert (lab_obs.known[:, same] == sub.known[:, j]).all()
    true, known = column(sub, dex, CHANGE)
    assert true == [0, 3, 5, 6, 8]
    # unknown: a degraded change (1, 7), the context not fresh (2), the options engines stopped (4)
    assert known == [0, 3, 5, 6, 8, 9, 10, 11]


# ------------------------------------------------------------------------------------------- derived groups
def test_a_net_change_needs_15_quiet_minutes_before_it_a_round_trip_a_change_back_in_them() -> None:
    a, b, c = sessions(3)
    rows = session(a, 60, {20: [SPY_NEG], 25: [SPY_POS], 50: [SPY_NEG]})
    rows += session(b, 60, {10: [SPY_NEG], 40: [SPY_POS]}, stale=(30,))
    rows += session(c, 60, {55: [SPY_NEG]}, missing=(45,))
    sub, (dex,) = derived(rows)
    by_day = {day: [i for i, r in enumerate(sub.rows) if r.facts.day == day] for day in (a, b, c)}

    def bars(group: str, day: date, known: bool = False) -> list[int]:
        j = dex.literals[group]
        flags = sub.known[:, j] if known else sub.true[:, j]
        start = sub.rows[by_day[day][0]].facts.bar_start_ns
        return [round((sub.rows[i].facts.bar_start_ns - start) / 60e9) for i in by_day[day] if flags[i]]

    assert bars(NET, a) == [20, 50] and bars(BACK, a) == [25]
    # compared with the bars known to have no change: the other changes are unknown, never counted
    assert 25 not in bars(NET, a, known=True) and {20, 50}.isdisjoint(bars(BACK, a, known=True))
    assert len(bars(NET, a, known=True)) == 60 - 1
    # the session began less than 15 minutes before; a bar of the window not known: neither
    assert bars(NET, b) == bars(BACK, b) == []
    assert {10, 40}.isdisjoint(bars(NET, b, known=True)) and 30 not in bars(NET, b, known=True)
    # a bar of the window missing from the table: neither
    assert bars(NET, c) == bars(BACK, c) == [] and 55 not in bars(NET, c, known=True)


def test_a_state_holds_after_its_change_until_the_next_and_is_forgotten_where_one_may_be_missed() -> None:
    a, b = sessions(2)
    rows = session(a, 40, {10: [SPY_NEG], 20: [SPY_POS], 35: [SPY_NEG]}, stale=(30,))
    rows += session(b, 40, {10: [SPY_NEG, SPY_POS], 20: [SPY_NEG], 35: [SPY_POS]}, missing=(30,))
    sub, (dex,) = derived(rows)
    half = len([r for r in sub.rows if r.facts.day == a])

    def minutes(group: str, known: bool, day_b: bool) -> list[int]:
        j = dex.literals[group]
        flags = sub.known[:, j] if known else sub.true[:, j]
        part = range(half, len(sub.rows)) if day_b else range(half)
        start = sub.rows[part[0]].facts.bar_start_ns
        return [round((sub.rows[i].facts.bar_start_ns - start) / 60e9) for i in part if flags[i]]

    assert minutes(STATE_NEGATIVE, False, False) == [*range(11, 20), *range(36, 40)]
    assert minutes(STATE_POSITIVE, False, False) == list(range(21, 30))
    # unknown before the first change, on the changes, from a bar not known (30) until the next change
    assert minutes(STATE_NEGATIVE, True, False) == [*range(11, 20), *range(21, 30), *range(36, 40)]
    # both signs in one bar: the sign it ended on is not known; a bar missing: a change may be missed there
    assert minutes(STATE_NEGATIVE, False, True) == list(range(21, 30))
    assert minutes(STATE_POSITIVE, False, True) == list(range(36, 40))
    assert minutes(STATE_POSITIVE, True, True) == [*range(21, 30), *range(36, 40)]
    assert dex.both == 1
    # a change with the other sign seen on degraded data in its bar: the sign the bar ended on is not known
    (c,) = sessions(1)
    late = session(c, 30, {10: [SPY_NEG, SPY_POS + " (DEGRADE)"], 20: [SPY_POS]})
    sub, (dex,) = derived(late)
    assert column(sub, dex, STATE_POSITIVE)[1] == list(range(21, 30))


def test_the_sign_of_the_minute_is_compared_for_the_context_channel_only() -> None:
    (day,) = sessions(1)
    signs = {
        i: (
            ("options_dex", ("NEGATIF", "POSITIF", "NUL")[i % 3]),
            ("periode", "MATINEE" if i < 15 else "MIDI"),
        )
        for i in range(30)
    }
    rows = session(day, 30, {5: [SPX_NEG], 9: [SPX_POS], 7: [SPY_POS]}, extra=signs)
    obs = build(rows, "ES", None, True)
    sub, families = transitions.derive(obs, "SPX")
    spx, spy = sorted(families, key=lambda f: f.source)
    assert (spx.source, spy.source) == ("greeks SPX", "greeks SPY")
    assert MINUTE_NEGATIVE in spx.literals and MINUTE_POSITIVE in spx.literals
    assert MINUTE_NEGATIVE not in spy.literals  # SPY has no context per bar
    for group, value in ((MINUTE_NEGATIVE, "NEGATIF"), (MINUTE_POSITIVE, "POSITIF")):
        condition = StateCondition("options_dex", value)
        state = next(k for k, lit in enumerate(obs.literals) if lit.condition == condition)
        j = spx.literals[group]
        assert (sub.true[:, j] == obs.true[:, state]).all()
        assert (sub.known[:, j] == obs.known[:, state]).all()
    _, without = transitions.derive(obs)
    assert all(MINUTE_NEGATIVE not in f.literals for f in without)
    # the period of the day comes first, untouched: the same period of the day is taken out as elsewhere
    periods = [k for k, lit in enumerate(obs.literals) if lit.dimension == "periode"]
    assert len(periods) == 2
    assert [lit.dimension for lit in sub.literals[:2]] == ["periode", "periode"]
    assert (sub.true[:, :2] == obs.true[:, periods]).all()
    assert (sub.known[:, :2] == obs.known[:, periods]).all()
    assert all(lit.family == transitions.FAMILY for lit in sub.literals[len(periods) :])
    assert transitions.derive(build(session(day, 5, {}), "ES", None, True))[1] == ()


# ------------------------------------------------------------------------------------------- laboratory
def planted(days: Sequence[date], bars: int = 80, seed: int = 3) -> list[FusionRow]:
    """greeks SPY DEX: both changes followed by a fall of 20 $ bought (the moment, whatever its sense);
    greeks SPX DEX: a change to negative followed by a fall, to positive by a rise (the sense counts)."""
    rng = random.Random(seed)
    out: list[FusionRow] = []
    for day in days:
        shift = rng.gauss(0.0, 3.0)
        spy = spx = 0
        for i in range(bars):
            events: list[str] = []
            value = shift + rng.gauss(0.0, 10.0)
            if i % 8 == 3:
                events.append((SPY_NEG, SPY_POS)[spy % 2])
                spy += 1
                value -= 20.0
            elif i % 9 == 5:
                events.append((SPX_NEG, SPX_POS)[spx % 2])
                value += -20.0 if spx % 2 == 0 else 20.0
                spx += 1
            out.append(
                row(
                    day,
                    i,
                    conditions=(FRESH, ("periode", "MATINEE" if i < bars // 2 else "MIDI")),
                    options_events=events,
                    buy=value,
                    sell=-value - 5.0,
                    move=round(value),
                )
            )
    return out


def lab_of(rows: Sequence[FusionRow]) -> laboratory.Laboratory:
    obs = build(rows, "ES", None, True)
    return laboratory.run(obs, split_days(obs.days, 0.6, 1, 10, 10), SETTINGS, context_channel="SPX")


def test_the_laboratory_describes_the_changes_without_searching_or_offering_them_to_a_freeze() -> None:
    lab = lab_of(planted(sessions(8)))
    assert [f.label for f in lab.sign_families] == ["greeks SPX DEX", "greeks SPY DEX"]
    assert lab.transition_obs is not None and lab.transition_obs.horizons == lab.studied.horizons
    assert {lab.transition_obs.literals[t.literal].family for t in lab.transitions} == {transitions.FAMILY}
    assert len(lab.transitions) == 2 * len(HORIZONS) * sum(len(f.literals) for f in lab.sign_families)
    # never searched, never counted in the placebo, never offered to a freeze
    assert all(lit.family != transitions.FAMILY for lit in lab.description.described.literals)
    assert all(lit.family != transitions.FAMILY for lit in lab.studied.literals)
    candidates = lab_render.freeze_candidates(lab, SETTINGS, provenance(), 20) or ""
    assert "transitions" not in candidates
    spy = lab.sign_families[1]
    assert spy.alternating == spy.negative + spy.positive - 8 and spy.repeated == 0  # 8 sessions, 1 base each


def provenance() -> lab_render.Provenance:
    return lab_render.Provenance(
        "uv run fluxes laboratoire", "table de test", 640, 640, "2027-01-11T00:00:00Z", "t", ()
    )


def test_report_seven_says_whether_the_two_senses_share_their_effect_and_every_table_is_complete() -> None:
    lab = lab_of(planted(sessions(8)))
    spx, spy = lab.sign_families
    five = lab.studied.horizons.index("5 min")
    score = SETTINGS.descriptive.promising_score
    shared = lab_render.transition_reading(lab, spy, 1, five, score) or ""
    assert shared.startswith(
        "greeks SPY DEX, VENTE 5 min : même signe d'écart dans les deux sens, score d'au moins 2 dans les "
        "deux."
    )
    opposite = lab_render.transition_reading(lab, spx, 1, five, score) or ""
    assert opposite.startswith("greeks SPX DEX, VENTE 5 min : signes d'écart opposés selon le sens.")
    # no score reaches the threshold: nothing to read, whatever the signs
    weak = lab_render.transition_reading(lab, spy, 1, five, 1000.0) or ""
    assert weak.startswith("greeks SPY DEX, VENTE 5 min : écarts faibles dans les deux sens (scores sous")
    assert "(scores sous 1000 en valeur absolue)." in weak
    short = lab_render.transition_reading(lab, spy, 1, five, score, short=True) or ""
    assert "Écart toutes barres / même période (score) : vers négatif +" in short
    assert "changement net" not in short and "aller-retour" not in short
    for group in (NEGATIVE, POSITIVE, CHANGE, NET, BACK, STATE_NEGATIVE, STATE_POSITIVE):
        assert transitions.GROUP_FR[group] + " : " in shared
    text = "\n".join(lab_render.transitions_lines(lab, SETTINGS, provenance()))
    for part in (
        "# FLUXES - laboratoire : changements de signe",
        lab_render.TRANSITIONS_NOTE,
        lab_render.TRANSITIONS_RULES,
        "## 1. Changements par famille",
        "| greeks SPY DEX | ",
        "## 2. Durée du nouveau signe",
        "## 3. Par séance",
        "### greeks SPX DEX, 5 min",
        "## 5. Lecture, groupe par groupe",
        f"- {shared}",
        "## 6. Limites",
    ):
        assert part in text, part
    tables = dict(lab_render.TABLES)
    studies = list(csv.reader(io.StringIO(tables["transitions.csv"](lab)), delimiter=";"))
    assert len(studies) == 1 + len(lab.transitions) and all(len(r) == len(studies[0]) for r in studies)
    assert {r[2] for r in studies[1:]} == set(transitions.GROUPS) - {transitions.MINUTE_NEGATIVE} - {
        transitions.MINUTE_POSITIVE
    }
    families = list(csv.reader(io.StringIO(tables["transitions_familles.csv"](lab)), delimiter=";"))
    assert len(families) == 1 + 2 * 2
    per_session = list(csv.reader(io.StringIO(tables["transitions_seances.csv"](lab)), delimiter=";"))
    assert len(per_session) == 1 + 2 * 8
    console = lab_render.console_lines(lab, SETTINGS, provenance())
    start = console.index(next(line for line in console if line.startswith("7. Changements de signe")))
    assert console[start + 1].startswith("   greeks SPX DEX : vers négatif ")
    readings = [line for line in console[start:] if line.startswith("   [")]
    statuses = {h.status for h in lab.hypotheses}
    assert readings and laboratory.PROMISING in statuses
    assert any("greeks SPY DEX, VENTE 5 min : même signe d'écart" in line for line in readings)
    # one reading per family and horizon: the NEGATIVE mirror of a PROMETTEUSE is not repeated
    keys = [line.split("] ", 1)[1].split(" : ", 1)[0] for line in readings]
    assert len({(k.split(",")[0], k.rsplit(" ", 2)[-2:][0]) for k in keys}) == len(keys)
    assert all(line.startswith(f"   [{laboratory.PROMISING}]") for line in readings[:2])


def test_without_any_sign_change_report_seven_says_so() -> None:
    rows = [r for r in planted(sessions(8)) if not r.facts.options_events]
    lab = lab_of(rows)
    assert lab.sign_families == () and lab.transitions == () and lab.transition_obs is None
    text = "\n".join(lab_render.transitions_lines(lab, SETTINGS, provenance()))
    assert "Aucun changement de signe dans ces tables" in text
    assert lab_render.transition_console(lab, SETTINGS)[-1] == "   Aucun événement SIGNE_ reçu."
    for name in ("transitions.csv", "transitions_familles.csv", "transitions_seances.csv"):
        assert dict(lab_render.TABLES)[name](lab).count("\n") == 1  # the header alone
    assert np.isfinite(len(lab.studies))
