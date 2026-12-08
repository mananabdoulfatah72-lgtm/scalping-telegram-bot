"""Cross-market mapping v1 (spec 4.7): the FederGEX underlyings against ES, measured, never assumed.

Every FederGEX response here is SYNTHETIC_TEST (tests/federgex_synthetic.py), every ES trade and index path
fictitious. Nothing here represents, imitates or replaces real market data, and no expected value comes from
a real session.
"""

from __future__ import annotations

import json
import math
import shutil
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pytest
from pydantic import ValidationError

from federgex_synthetic import MS, NS, body, payload, record
from fluxes import cli
from fluxes.config.loader import load_config
from fluxes.config.models import CrossMarketSettings
from fluxes.core.enums import DataMode, QualityStatus
from fluxes.core.ids import IdSequence
from fluxes.core.instruments import InstrumentSpec
from fluxes.core.time import datetime_to_ns
from fluxes.cross_market.engine import (
    ABOVE,
    BELOW,
    BROKEN_BAR,
    CONTEXT_NAMES,
    INSIDE,
    NO_TRADE,
    NOT_MEASURED,
    OK,
    OLD_TRADE,
    REJECTED,
    UNDETERMINED,
    CrossDay,
    CrossMarketEngine,
    CrossStep,
    Estimate,
    Level,
    absent_context,
    estimate,
    map_level,
    min_pairs,
    position,
    strike_spacing,
)
from fluxes.cross_market.render import day_lines, day_to_dict, minute_to_dict, spy_spx_lines, spy_spx_to_dict
from fluxes.ingestion.quantower.recorder import BridgeRecorder
from fluxes.normalization.federgex_mapping import FederGexMapping, load_mapping
from fluxes.normalization.federgex_monitor import ChannelMonitor, settings_from_hhmm
from fluxes.options.render import clock_label
from fluxes.orderflow.bars import BookView, FlowBar
from fluxes.storage.compression import zstd_available
from fluxes.storage.raw_archive import RawArchiveWriter, RawRecord
from fluxes.validation.cross_market_checks import (
    day_checks,
    lags_csv,
    minutes_csv,
    response_checks,
    spy_spx_checks,
)
from quantower_synthetic import SyntheticBridge

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
ZONE = "America/New_York"
MONITOR = settings_from_hhmm(30.0, 30.0, ZONE, "09:30", "16:00")
OPEN = datetime_to_ns(datetime(2026, 12, 3, 14, 30, tzinfo=UTC))  # Thursday 09:30 New York (UTC-5)
DAY = date(2026, 12, 3)
LABEL = clock_label(ZONE)
CODEC = "zstd" if zstd_available() else "gzip"
ES = "ESZ6"
TICK = 0.25
MINUTE = 60 * NS
QUARTER = 250 * MS
RATIO = 1.005
"""Fictitious ES / index ratio of these tests (a basis of about 30 points at 6000)."""
WIDE = tuple(5900.0 + 5 * i for i in range(41))
"""Strikes every 5 points from 5900 to 6100: every level of these tests lies among them."""


def at(minute: int, second: float = 0) -> int:
    """``minute`` min and ``second`` s after the open of 2026-12-03 (09:30 New York)."""
    return OPEN + minute * MINUTE + round(second * NS)


def wave(t_ns: int) -> float:
    """A fictitious index: 6000 +- 4 points, period 40 s (it must curve for the lag diagnostic)."""
    return 6000.0 + 4.0 * math.sin(2 * math.pi * (t_ns - OPEN) / (40 * NS))


def es_bar(
    start_ns: int, close_ticks: int | None, *, symbol: str = ES, partial: str | None = None
) -> FlowBar:
    """A closed 1-min bar: only its period, its close and its completeness matter here."""
    return FlowBar(
        symbol=symbol,
        data_mode=DataMode.SYNTHETIC_TEST,
        start_ns=start_ns,
        end_ns=start_ns + MINUTE,
        trading_day=DAY.isoformat(),
        open_ticks=close_ticks,
        high_ticks=close_ticks,
        low_ticks=close_ticks,
        close_ticks=close_ticks,
        trades=1,
        volume=1,
        buy_volume=1,
        sell_volume=0,
        unknown_volume=0,
        cvd=1,
        cvd_since_ns=start_ns,
        max_trades_per_second=1,
        footprint=(),
        book_end=BookView(False, "test"),
        snapshots=0,
        snapshots_compared=0,
        snapshots_agreed=0,
        first_difference=None,
        mean_imbalance=None,
        mean_spread_ticks=None,
        liquidity_added=MappingProxyType({}),
        liquidity_removed=MappingProxyType({}),
        lost_messages=0,
        late_trades=0,
        excluded_trades=MappingProxyType({}),
        trades_without_source_time=0,
        max_silence_ns=0,
        max_excess_delay_ns=None,
        min_clock_gap_ns=None,
        status=QualityStatus.OK,
        reasons=(),
        partial=partial,
    )


def response(
    provider_ns: int,
    spot: float,
    *,
    channel: str = "SPX",
    strikes: Sequence[float] | None = None,
    **fields: Any,
) -> dict[str, Any]:
    """A SYNTHETIC_TEST response whose snapshot time is ``provider_ns``; ``strikes`` replace the three
    default ones (spot - 5, spot, spot + 5)."""
    data = payload(channel, ts_ms=provider_ns // MS, spot=spot)
    if strikes is not None:
        data["strikes"] = [{"spx": k, "gammaVol": 1.0, "gammaOi": 1.0} for k in strikes]
    data.update(fields)
    return data


class Feed:
    """A monitor per channel and the cross-market engine, fed SYNTHETIC_TEST responses and ES trades."""

    def __init__(self, mapping: FederGexMapping, settings: CrossMarketSettings, spec: InstrumentSpec) -> None:
        self.monitors = {
            ch: ChannelMonitor(
                ch, mapping, MONITOR, ids=IdSequence("fgxo", "test"), data_mode=DataMode.SYNTHETIC_TEST
            )
            for ch in ("SPX", "SPY")
        }
        self.engine = CrossMarketEngine(settings, MONITOR)
        self.spec = spec
        self.sent = 0
        self.steps: list[CrossStep] = []

    def respond(self, recv_ns: int, data: dict[str, Any], *, channel: str = "SPX") -> CrossStep:
        """``data`` received at ``recv_ns``, archived as ``ref-<n>``."""
        self.sent += 1
        obs = self.monitors[channel].observe(
            body(data), ts_recv_ns=recv_ns, ts_recv_mono_ns=recv_ns, raw_ref=f"ref-{self.sent}"
        )
        step = self.engine.on_observation(obs)
        self.steps.append(step)
        return step

    def trade(self, ts_ns: int, price: float, symbol: str = ES) -> None:
        self.engine.on_trade(symbol, ts_ns, round(price / TICK))

    def bar(self, start_ns: int, close: float | None, *, partial: str | None = None) -> CrossStep:
        ticks = None if close is None else round(close / TICK)
        step = self.engine.on_bar(es_bar(start_ns, ticks, partial=partial), self.spec)
        self.steps.append(step)
        return step

    def finish(self) -> CrossStep:
        step = self.engine.finish()
        self.steps.append(step)
        return step

    def days(self) -> list[CrossDay]:
        return [day for step in self.steps for day in step.days]


def run(
    feed: Feed,
    start: int,
    end: int,
    index: Callable[[int], float] = wave,
    *,
    spot_age_ns: int = 0,
    noise: Callable[[int], float] = lambda t: 0.0,
    strikes: Sequence[float] | None = WIDE,
) -> list[CrossStep]:
    """From ``start`` to ``end``: an ES trade every 250 ms at RATIO x the index (+ ``noise``) on the tick
    grid; an SPX response every 5 s whose spot is the index ``spot_age_ns`` before its snapshot time,
    received 1 s after it; a 1-min bar closed at each minute end. Fed in the order they are known."""
    events: list[tuple[int, int, int]] = []  # (time, kind, value): 0 bar end, 1 response, 2 trade
    events += [(t, 2, round((RATIO * index(t) + noise(t)) / TICK)) for t in range(start, end, QUARTER)]
    events += [(t + NS, 1, t) for t in range(start, end, 5 * NS)]
    events += [(t, 0, 0) for t in range(start + MINUTE, end + 1, MINUTE)]
    steps: list[CrossStep] = []
    close: int | None = None
    for t, kind, value in sorted(events):
        if kind == 2:
            feed.engine.on_trade(ES, t, value)
            close = value
        elif kind == 1:
            data = response(value, round(index(value - spot_age_ns), 2), strikes=strikes)
            steps.append(feed.respond(t, data))
        else:
            steps.append(feed.engine.on_bar(es_bar(t - MINUTE, close), feed.spec))
    feed.steps.extend(steps)
    return steps


@pytest.fixture(scope="module")
def mapping() -> FederGexMapping:
    return load_mapping(ROOT / "config/mappings/federgex_snapshot_v1.yaml")


@pytest.fixture(scope="module")
def settings() -> CrossMarketSettings:
    return load_config(ROOT, environ={}).cross_market


@pytest.fixture(scope="module")
def spec() -> InstrumentSpec:
    return load_config(ROOT, environ={}).instruments["ES"]


@pytest.fixture
def feed(mapping: FederGexMapping, settings: CrossMarketSettings, spec: InstrumentSpec) -> Feed:
    return Feed(mapping, settings, spec)


# ================================================================================ pure rules
def test_strike_spacing_around_a_level() -> None:
    strikes = [5980.0, 5990.0, 6000.0, 6005.0]
    assert strike_spacing(strikes, 5995.0) == 10.0  # between two strikes: their gap
    assert strike_spacing(strikes, 6000.0) == 5.0  # on a strike: the smaller gap beside it
    assert strike_spacing(strikes, 5980.0) == 10.0  # on the first strike: the only gap beside it
    assert strike_spacing(strikes, 6005.0) == 5.0
    assert strike_spacing(strikes, 5979.0) is None  # outside the strikes: no grid there
    assert strike_spacing(strikes, 6005.5) is None
    assert strike_spacing([6000.0], 6000.0) is None


def test_the_window_sets_aside_k_pairs_at_each_end() -> None:
    assert (min_pairs(0.1), min_pairs(0.05), min_pairs(0.25)) == (10, 20, 4)
    ratios = [1.0 + i / 1000 for i in range(10)]
    bases = [float(i) for i in range(10)]
    est = estimate(ratios, bases, 0.1)
    assert est is not None
    assert (est.pairs, est.set_aside, est.low, est.high) == (10, 1, ratios[1], ratios[8])
    assert est.median == pytest.approx(1.0045) and est.basis == 4.5
    assert est.nominal == pytest.approx(7 / 11)  # (n - 2k - 1) / (n + 1)
    assert estimate(ratios[:9], bases[:9], 0.1) is None  # 9 < 1 / q: nothing set aside, no interval
    twenty = estimate(sorted(ratios * 2), bases * 2, 0.1)
    assert twenty is not None and twenty.set_aside == 2


def test_a_level_is_carried_onto_the_es_grid_never_copied() -> None:
    est = Estimate(10, 1, 1.0049, 1.005, 1.0051, 30.0)
    mapped = map_level(Level("zero_gamma", 6000.0, None, 5.0), est, TICK, "")
    # [6000 x 1.0049, 6000 x 1.0051] = [6029.4, 6030.6] widened outward to the tick grid
    assert (mapped.price(mapped.low_ticks), mapped.price(mapped.high_ticks)) == (6029.25, 6030.75)
    assert mapped.price(mapped.centre_ticks) == 6030.0 != mapped.value
    assert mapped.uncertainty == pytest.approx(0.6)
    assert mapped.limit == pytest.approx(5.0 * 1.005 / 2)
    assert (mapped.status, mapped.reason) == (OK, None)
    fine = map_level(Level("zero_gamma", 6000.0, None, 1.0), est, TICK, "")  # strikes 1 point apart
    assert fine.status == REJECTED
    assert fine.reason == (
        "incertitude 0,60 > 0,50 point(s) ES, moitié de l'écart de 1,00 entre les strikes autour de lui"
    )
    outside = map_level(Level("zero_gamma", 6000.0, None, None), est, TICK, "")
    assert outside.status == NOT_MEASURED and outside.reason is not None
    assert outside.reason.startswith("hors des strikes fournis")
    assert outside.centre_ticks is not None  # the zone is still given, never used for a position
    absent = map_level(Level("zero_gamma", None, "valeur nulle", None), est, TICK, "")
    assert (absent.status, absent.reason, absent.centre_ticks) == (NOT_MEASURED, "valeur nulle", None)
    early = map_level(Level("zero_gamma", 6000.0, None, 5.0), None, TICK, "3 paire(s) dans la fenêtre")
    assert (early.status, early.reason) == (NOT_MEASURED, "3 paire(s) dans la fenêtre")


def test_a_close_stands_above_inside_or_below_an_ok_zone_only() -> None:
    est = Estimate(10, 1, 1.0049, 1.005, 1.0051, 30.0)
    zone = map_level(Level("zero_gamma", 6000.0, None, 5.0), est, TICK, "")
    low, high = zone.low_ticks, zone.high_ticks
    assert low is not None and high is not None
    assert [position(t, zone) for t in (high + 1, high, low, low - 1)] == [ABOVE, INSIDE, INSIDE, BELOW]
    assert position(None, zone) == UNDETERMINED
    rejected = map_level(Level("zero_gamma", 6000.0, None, 1.0), est, TICK, "")
    assert position(high + 100, rejected) == UNDETERMINED
    assert absent_context() == (
        ("intermarche_correspondance", NOT_MEASURED),
        ("intermarche_es_zero_gamma", UNDETERMINED),
        ("intermarche_es_majeur_positif", UNDETERMINED),
        ("intermarche_es_majeur_negatif", UNDETERMINED),
    )


# ================================================================================ the engine
def test_a_steady_relation_is_mapped_and_covers_the_next_pair(feed: Feed) -> None:
    steps = run(feed, at(0), at(15))
    # the first bar (09:30): 12 responses (09:30:00 to 09:30:55) paired by its end, 10 needed
    first = next(step for step in steps if step.context)
    assert first.context == (
        ("intermarche_correspondance", OK),
        ("intermarche_es_zero_gamma", ABOVE),  # the index is 15 points above its zero gamma
        ("intermarche_es_majeur_positif", BELOW),  # 25 points below its major positive level
        ("intermarche_es_majeur_negatif", ABOVE),  # 30 points above its major negative level
    )
    # a minute is closed 34 s after its end (30 s maximum age, 3 s of ES after a snapshot, 1 s of offset)
    assert [len(step.minutes) for step in steps if step.context][:3] == [0, 1, 1]
    assert not feed.days()
    feed.finish()
    (day,) = feed.days()
    assert (day.channel, day.symbol, day.day, day.fresh, len(day.pairs), day.skipped) == (
        "SPX",
        ES,
        DAY,
        180,
        180,
        (),
    )
    assert len(day.minutes) == 15 and day.statuses() == {OK: 15}
    assert all(pair.es_age_ms == 0 for pair in day.pairs)  # a trade at each snapshot time
    assert all(abs(pair.ratio - RATIO) < 0.2 / 6000 for pair in day.pairs)  # the tick grid only
    inside, evaluated, nominal = day.coverage()
    assert (inside, evaluated) == (170, 170)  # every pair after the first 10, against the window before it
    # the zone is widened to the tick grid: wider than the central 80 % of the ratios, (n - 2k - 1) / (n + 1)
    assert nominal is not None and 0.6 < nominal < 0.8
    assert max(p.centre_error_ticks or 0 for p in day.pairs) <= 1
    best = day.best_lag
    assert best is not None and best.lag_s == 0.0 == day.lag_s
    minute = day.minutes[-1]
    assert minute.estimate is not None and minute.estimate.pairs == 60  # 5 min x 12 responses
    assert minute.estimate.basis == pytest.approx(30.0, abs=0.2)
    assert minute.response_ref == "ref-180"  # the response whose levels were mapped


def test_the_lag_diagnostic_finds_a_late_spot_but_never_applies_it(feed: Feed) -> None:
    run(feed, at(0), at(10), spot_age_ns=2 * NS)  # each spot is the index 2 s before its snapshot time
    feed.finish()
    (day,) = feed.days()
    best, configured = day.best_lag, day.configured
    assert best is not None and configured is not None
    assert best.lag_s == 2.0 and day.lag_s == 0.0  # found, reported, not applied
    assert best.dispersion is not None and configured.dispersion is not None
    assert best.dispersion < configured.dispersion / 2
    assert [d.lag_s for d in day.lags] == [-3.0, -2.0, -1.0, -0.5, 0.0, 0.5, 1.0, 2.0, 3.0]
    # 120 pairs 5 s apart; at a positive lag the first one has no ES trade before the open
    assert [d.steps for d in day.lags] == [119] * 5 + [118] * 4


def test_an_uncertain_mapping_is_rejected_and_says_nothing_of_the_levels(feed: Feed) -> None:
    def noise(t_ns: int) -> float:  # +-1 point, alternating from one response to the next
        return 1.0 if (t_ns - OPEN) // (5 * NS) % 2 else -1.0

    fine = tuple(5980.0 + i for i in range(41))  # strikes 1 point apart: limit about 0.5 point
    steps = run(feed, at(0), at(5), noise=noise, strikes=fine)
    contexts = [step.context for step in steps if step.context]
    assert contexts[0][0] == ("intermarche_correspondance", REJECTED)
    assert all(value == UNDETERMINED for _, value in contexts[0][1:])
    feed.finish()
    (day,) = feed.days()
    assert day.statuses() == {REJECTED: 5}
    minute = day.minutes[-1]
    assert minute.spot.reason is not None and minute.spot.reason.startswith("incertitude ")
    assert minute.spot.uncertainty is not None and minute.spot.limit is not None
    assert minute.spot.uncertainty > 0.8 > minute.spot.limit


def test_pairs_need_a_recent_trade_in_a_complete_bar(feed: Feed) -> None:
    feed.respond(at(0) - NS, response(at(0) - 2 * NS, 6000.0))  # received before the open
    feed.respond(at(0, 1), response(at(0), 6000.0))  # no ES trade received at all yet
    for second in (4, 5, 6, 7, 8, *range(12, 60)):  # no trade from 09:30:09 to 09:30:11
        feed.trade(at(0, second), 6030.0)
    feed.respond(at(0, 6), response(at(0, 3), 6000.5))  # before the first trade
    feed.respond(at(0, 13), response(at(0, 11.5), 6001.0))  # last trade 3.5 s before: too old
    feed.respond(at(0, 14), response(at(0, 13), 6001.5))  # paired
    assert feed.bar(at(0), 6030.0).context[0] == ("intermarche_correspondance", NOT_MEASURED)  # 1 pair
    for second in range(60):
        feed.trade(at(1, second), 6031.0)
    again = response(at(1, 18), 6002.0)
    feed.respond(at(1, 19), again)  # in an incomplete bar
    feed.respond(at(1, 21), again)  # the same content again: INCHANGE
    feed.respond(at(1, 22), response(at(1, 20), 6002.5, status="stale"))  # PERIME
    step = feed.bar(at(1), 6031.0, partial="flux arrêté avant la fin de la barre")
    assert step.context == absent_context()  # the last response is not usable
    feed.finish()
    (day,) = feed.days()
    assert (day.fresh, len(day.pairs), day.pairs[0].provider_ns) == (4, 1, at(0, 13))
    assert dict(day.skipped) == {NO_TRADE: 1, OLD_TRADE: 1, BROKEN_BAR: 1}
    assert dict(feed.engine.skipped) == {
        ("SPX", "réponse HORS_SEANCE"): 1,
        ("SPX", "aucune transaction ES reçue"): 1,
        ("SPX", "réponse INCHANGE : même contenu, son spot n'a pas d'heure nouvelle"): 1,
        ("SPX", "réponse PERIME"): 1,
    }
    assert feed.engine.fresh == {"SPX": 5}


def test_a_snapshot_time_before_the_open_makes_no_pair(feed: Feed) -> None:
    feed.trade(at(0) - 2 * NS, 6030.0)
    feed.respond(at(0, 1), response(at(0) - NS, 6000.0))  # received at 09:30:01, snapshot at 09:29:59
    assert dict(feed.engine.skipped) == {("SPX", "heure du snapshot hors séance"): 1}
    assert not feed.engine.fresh


def test_the_context_needs_a_usable_and_recent_response(feed: Feed) -> None:
    run(feed, at(0), at(2))
    assert feed.steps[-1].context[0] == ("intermarche_correspondance", OK)
    close = round(RATIO * wave(at(2)) / TICK) * TICK
    # 40 s without any response: the last one is older than the maximum age (30 s)
    for i in range(160):
        feed.trade(at(2) + i * QUARTER, close)
    assert feed.bar(at(2), close).context == absent_context()
    # a usable response again (the window still holds its pairs), then a stale one: no context
    feed.respond(at(3, 45), response(at(3, 44), 6000.0, strikes=WIDE))
    assert feed.bar(at(3), close).context[0] == ("intermarche_correspondance", OK)
    feed.respond(at(4, 45), response(at(4, 44), 6000.0, strikes=WIDE, status="stale"))
    assert feed.bar(at(4), close).context == absent_context()


def test_spy_and_spx_snapshots_close_in_time_give_their_ratio(feed: Feed) -> None:
    feed.trade(at(0), 6030.0)
    for i in range(6):  # SPX every 5 s; SPY 300 ms after it, except the last one, 2.5 s after it
        t = at(0, 5 * i)
        feed.respond(t + NS, response(t, 6000.0 + i))
        gap = 2500 * MS if i == 5 else 300 * MS
        feed.respond(t + gap + NS, response(t + gap, (6000.0 + i) / 10, channel="SPY"), channel="SPY")
    step = feed.finish()
    (ratio,) = step.spy_spx
    assert (ratio.day, ratio.spx_points, ratio.spy_points) == (DAY, 6, 6)
    assert len(ratio.ratios) == 5 and all(r == pytest.approx(0.1) for r in ratio.ratios)
    assert ratio.gaps_ms == (300.0,) * 5 and ratio.max_gap_ms == 1000.0
    assert spy_spx_lines(ratio) == [
        "SPY / SPX, 2026-12-03 : 5 paire(s) de snapshots à moins de 1,0 s ; rapport médian 0,100000 "
        "(de 0,100000 à 0,100000) ; écart médian 300 ms"
    ]
    record_ = spy_spx_to_dict(ratio)
    assert (record_["type"], record_["paires"], record_["formule"]) == ("spy_spx", 5, "cross_market_v1")
    checks = spy_spx_checks(ratio)
    assert [c.code for c in checks] == ["paires", "rapport", "ecart"]


def test_a_session_closes_once_its_responses_are_all_read(feed: Feed) -> None:
    def close_of(t_ns: int) -> float:
        return round(RATIO * wave(t_ns) / TICK) * TICK

    run(feed, at(380), at(390))  # 15:50 to 16:00
    assert not feed.days()
    for i in range(4 * 60):  # trades after the close (the futures go on)
        feed.trade(at(390) + i * QUARTER, close_of(at(390)))
    feed.bar(at(390), close_of(at(390)))  # ends at 16:01: 34 s after the end of the session
    (day,) = feed.days()
    assert (len(day.minutes), day.minutes[-1].start_ns) == (10, at(389))
    assert feed.bar(at(391), close_of(at(390))).context == absent_context()  # out of the session


# ================================================================================ records, checks
def test_records_lines_and_checks_of_a_session(feed: Feed) -> None:
    run(feed, at(0), at(6), spot_age_ns=NS)
    feed.respond(at(6, 1), response(at(6), 6000.0, strikes=WIDE, status="stale"))
    feed.finish()
    (day,) = feed.days()
    minute = minute_to_dict(day.minutes[-1], LABEL)
    assert (minute["type"], minute["canal"], minute["symbole"], minute["debut"]) == (
        "minute",
        "SPX",
        ES,
        "09:35:00 EST",
    )
    assert minute["statut"] == OK and minute["validation"] == "NON VALIDÉ STATISTIQUEMENT"
    spot, levels = minute["spot"], minute["niveaux"]
    assert isinstance(spot, dict) and spot["es_bas"] <= spot["es_centre"] <= spot["es_haut"]
    assert isinstance(levels, list)
    assert [level["niveau"] for level in levels] == ["zero_gamma", "majeur_positif", "majeur_negatif"]
    record_ = day_to_dict(day, LABEL)
    assert (record_["type"], record_["paires"], record_["reponses_nouvelles"]) == ("journee", 72, 72)
    assert record_["minutes"] == {OK: 6, REJECTED: 0, NOT_MEASURED: 0}
    assert record_["decalage_dispersion_minimale_s"] == 1.0 and record_["decalage_configure_s"] == 0.0
    json.dumps(record_)  # JSON as is
    lines = day_lines(day, LABEL)
    assert lines[0] == (
        "Inter-marchés SPX / ESZ6, 2026-12-03 : 72 paire(s) sur 72 réponse(s) nouvelle(s) de la séance ; "
        "minutes OK 6, REJETE 0, NON_MESURE 0"
    )
    assert "basis le moins dispersé au décalage 1,0 s (configuré : 0,0 s)" in lines[2]
    checks = day_checks(day, LABEL)
    assert [c.code for c in checks] == [
        "paires",
        "age_es",
        "decalage",
        "basis",
        "rapport",
        "minutes",
        "incertitude",
        "couverture_un_pas",
        "erreur_centre",
    ]
    assert {c.status.value for c in checks} == {"INFO"}
    assert checks[0].channel == "SPX -> ESZ6 2026-12-03"
    assert checks[0].value == "72 sur 72 réponse(s) nouvelle(s) (100,0 %) ; sans paire : aucune"
    assert checks[2].value.startswith("basis le moins dispersé au décalage 1,0 s")
    (responses,) = response_checks(feed.engine.skipped, feed.engine.fresh)
    assert (
        responses.value
        == "72 réponse(s) nouvelle(s) de la séance avec un spot ; sans paire : réponse PERIME 1"
    )
    table = minutes_csv(day.minutes, LABEL).splitlines()
    assert len(table) == 7 and table[0].startswith("canal;symbole;jour;minute;paires_minute;basis_minute;")
    assert table[1].startswith("SPX;ESZ6;2026-12-03;09:30:00 EST;12;")
    lags = lags_csv([day]).splitlines()
    assert len(lags) == 10 and lags[5].startswith("SPX;ESZ6;2026-12-03;0,0;") and lags[5].endswith(";oui")


# ================================================================================ configuration
def test_the_configuration_is_provisional_and_consistent(settings: CrossMarketSettings) -> None:
    assert settings.status == "PROVISIONAL" and settings.lag_seconds in settings.lag_candidates_seconds
    raw = settings.model_dump()
    for change, message in (
        ({"lag_candidates_seconds": (1.0, 0.0)}, "increasing values"),
        ({"lag_candidates_seconds": (0.0, 0.0)}, "increasing values"),
        ({"lag_seconds": 0.25}, "must contain lag_seconds"),
        ({"status": "VALIDATED"}, "PROVISIONAL"),
        ({"quantile": 0.5}, "less than 0.5"),
    ):
        with pytest.raises(ValidationError, match=message):
            CrossMarketSettings.model_validate({**raw, **change})


# ================================================================================ command line
@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def _bridge_session(data_dir: Path) -> None:
    """ES from 10:00:00 to 10:02:29 recorded from the bridge (SYNTHETIC_TEST): a trade every second at
    6000.25 or 6000.00, the book alongside; the bar of 10:02 is cut by the end of the stream."""
    b, start = SyntheticBridge(), at(30)
    lines = [(start, b.hello(start)), (start, b.quote(start)), (start, b.mbp(start))]
    for i in range(1, 150):
        t = start + i * NS
        lines.append(
            (t, b.trade(t, 6000.25 if i % 3 else 6000.0, 1 + i % 4, aggr="Buy" if i % 2 else "Sell"))
        )
        lines.append((t, b.l2(t, "Bid", 6000.0, 10 + i % 5, "B6000")))
        if i % 5 == 0:
            lines.append((t, b.mbp(t)))
    writer = RawArchiveWriter(data_dir, data_mode=DataMode.SYNTHETIC_TEST, run_id="test", compression=CODEC)
    recorder = BridgeRecorder(
        writer,
        data_mode=DataMode.SYNTHETIC_TEST,
        run_id="test",
        batch_max_seconds=1.0,
        batch_max_bytes=1 << 20,
    )
    for t_ns, raw in lines:
        recorder.add(1, raw, t_ns + 200_000)
    recorder.close()


def _federgex_archive(data_dir: Path, records: list[RawRecord]) -> None:
    with RawArchiveWriter(data_dir, data_mode=DataMode.SYNTHETIC_TEST, run_id="test", compression=CODEC) as w:
        for item in records:
            w.append(item)


def _spx_every_5_s(first: int, count: int) -> list[RawRecord]:
    """SPX responses: snapshot every 5 s from ``first``, received 1 s later; spot 5970 among strikes 5900 to
    6050, zero gamma 5955, major levels 5995 and 5940."""
    strikes = tuple(5900.0 + 5 * i for i in range(31))
    out = []
    for i in range(count):
        t = first + 5 * i * NS
        out.append(record("SPX", response(t, 5970.0, strikes=strikes), t + NS, i + 1))
    return out


def test_cli_replay_joins_the_cross_market_context_to_the_bars(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _bridge_session(project / "data")
    # 10:00:00 to 10:03:25: the responses received after the last bar (10:03:00) are read for the day
    # profiles of the options engines only, never given to the cross-market engine (no ES price then)
    _federgex_archive(project / "data", _spx_every_5_s(at(30), 42))
    assert cli.main(["orderflow", "rejouer", "--donnees-de-test", "--resume", "--resultats"]) == 0
    out = capsys.readouterr().out
    assert "Contexte inter-marchés (--resultats) : niveaux du canal SPX portés sur la grille" in out
    rows = [
        json.loads(line)
        for line in (project / "reports" / "resultats" / "resultats_rejeu_tout.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    first = {key: value for key, value in rows[0]["contexte"].items() if key.startswith("intermarche_")}
    # at 10:01:00: 11 pairs (10:00:05 to 10:00:55; at 10:00:00 no trade yet), ES 6000.00 / 6000.25 for 5970
    assert first == {
        "intermarche_correspondance": "OK",
        "intermarche_es_zero_gamma": "AU_DESSUS",
        "intermarche_es_majeur_positif": "AU_DESSOUS",
        "intermarche_es_majeur_negatif": "AU_DESSUS",
    }
    assert tuple(first) == CONTEXT_NAMES
    detail = project / "reports" / "intermarche" / "intermarche_rejeu_es_tout.jsonl"
    records = [json.loads(line) for line in detail.read_text(encoding="utf-8").splitlines()]
    assert [r["type"] for r in records].count("journee") == 1
    minutes = [r for r in records if r["type"] == "minute"]
    assert [m["debut"] for m in minutes] == ["10:00:00 EST", "10:01:00 EST", "10:02:00 EST"]
    assert minutes[0]["statut"] == "OK" and minutes[0]["reponse_brute"] == "fgx-test-0000000012"
    # 10:00:00 before the first trade; 10:02:00 to 10:02:30 in the bar cut by the end of the stream; from
    # 10:02:35, the last trade (10:02:29) is too old
    assert "Inter-marchés SPX / ESZ6, 2026-12-03 : 23 paire(s) sur 36 réponse(s) nouvelle(s)" in out
    assert (
        "  sans paire : aucune transaction ES avant l'heure visée 1, barre ES incomplète à l'heure visée 7, "
        "dernière transaction ES trop ancienne à l'heure visée 5"
    ) in out
    assert f"Inter-marchés v1 détaillé (minutes, journées, SPY / SPX) : {detail}" in out
    assert "intermarche_correspondance" in (
        project / "reports" / "resultats" / "regimes_rejeu_tout.csv"
    ).read_text(encoding="utf-8-sig")


def test_a_cross_market_error_stops_that_engine_only(
    project: Path, mapping: FederGexMapping, spec: InstrumentSpec, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = load_config(project, environ={})
    output = cli._CrossOutput(cfg, MONITOR, None, quiet=True)

    def broken(bar: FlowBar, spec: InstrumentSpec) -> CrossStep:
        raise ValueError("panne simulée")

    output.engine.on_bar = broken  # type: ignore[method-assign]
    output.on_trade(ES, at(0), 24120)
    monitor = ChannelMonitor(
        "SPX", mapping, MONITOR, ids=IdSequence("o", "t"), data_mode=DataMode.SYNTHETIC_TEST
    )
    output.on_observation(
        monitor.observe(body(response(at(0), 6000.0)), ts_recv_ns=at(0, 1), ts_recv_mono_ns=1)
    )
    assert output.on_bar(es_bar(at(0), 24120), spec) == absent_context()
    assert (
        "MOTEUR INTER-MARCHÉS v1 ARRÊTÉ (erreur interne ValueError : panne simulée)"
        in capsys.readouterr().out
    )
    output.on_trade(ES, at(1), 24121)  # ignored once stopped, never raised to the bars
    assert output.on_bar(es_bar(at(1), 24121), spec) == absent_context()
    output.finish()
    output.close()
    assert output.report_lines()[-1] == (
        "Moteur inter-marchés v1 arrêté en cours de flux par une erreur interne : ValueError : panne simulée"
    )


def test_cli_validates_the_mapping_on_the_recordings(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _bridge_session(project / "data")
    _federgex_archive(project / "data", _spx_every_5_s(at(30), 30))
    assert cli.main(["valider", "intermarche", "--donnees-de-test"]) == 0
    out = capsys.readouterr().out
    assert (
        "Validation du moteur inter-marchés v1 sur vos enregistrements : toutes les journées (2026-12-03)"
        in out
    )
    assert "SPX -> ESZ6 2026-12-03 - synchronisation" in out
    assert "  [INFO] paires : 23 sur 30 réponse(s) nouvelle(s) (76,7 %) ; sans paire : " in out
    assert "      Âge de la transaction ES utilisée" not in out  # compact on the console...
    assert out.rstrip().endswith(
        "Ces lignes décrivent vos données FederGEX et ES : usage personnel, ne pas les publier."
    )
    folder = project / "reports" / "validation"
    assert sorted(p.name for p in folder.iterdir()) == [
        "intermarche_tout.txt",
        "intermarche_tout_controles.csv",
        "intermarche_tout_decalages.csv",
        "intermarche_tout_minutes.csv",
    ]
    text = (folder / "intermarche_tout.txt").read_text(encoding="utf-8-sig")
    assert "      Âge de la transaction ES utilisée" in text  # ...detailed in the file
    assert "Inter-marchés SPX / ESZ6, 2026-12-03 : 23 paire(s)" in text
    # read-only: the replay through the bars stores nothing (no day profile, no summary)
    assert not (project / "data" / "analytics").exists()


def test_cli_validation_says_what_is_missing(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["valider", "intermarche", "--donnees-de-test", "--sans-fichier"]) == 1
    assert "Validation inter-marchés : aucun enregistrement ES scellé" in capsys.readouterr().out
    _bridge_session(project / "data")
    assert cli.main(["valider", "intermarche", "--donnees-de-test", "--jour", "2026-12-03"]) == 1
    out = capsys.readouterr().out
    assert "aucune réponse FederGEX archivée pour les jours de l'enregistrement ES (2026-12-03)" in out
    assert not (project / "reports" / "validation").exists()
