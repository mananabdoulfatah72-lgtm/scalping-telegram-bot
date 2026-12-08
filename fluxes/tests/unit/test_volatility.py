"""Volatility and market regime v1 (spec 4.6) on SYNTHETIC_TEST bars: features on contiguous complete
bars, ranks among the same hours of previous sessions, undetermined regimes, confirmed regime changes,
directional expansion, unusual volume, periods of the day, day profiles and their storage. Prices and
volumes are invented fixtures: they never represent real market data.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fluxes.config.loader import FluxesConfig, load_config
from fluxes.config.models import VolatilitySettings
from fluxes.contracts.events import NOT_VALIDATED, Nature, Sens
from fluxes.core.calendar import CmeCalendar
from fluxes.core.enums import DataMode, Provenance, QualityStatus
from fluxes.core.errors import ContractViolationError
from fluxes.core.instruments import InstrumentSpec
from fluxes.core.time import datetime_to_ns
from fluxes.core.units import Unit
from fluxes.volatility.engine import (
    FORMULA_ID,
    UNDETERMINED,
    BarFeatures,
    DayProfile,
    Dimension,
    PeriodSummary,
    SymbolVolatility,
    VolatilityEngine,
    VolatilityEvent,
    VolatilityKind,
    VolatilityStep,
)
from fluxes.volatility.render import (
    event_line,
    event_to_dict,
    profile_line,
    profile_to_dict,
    state_to_dict,
    volatility_summary_lines,
)
from fluxes.volatility.store import load_profiles, profile_path, profiles_dir, save_profile

pytestmark = pytest.mark.unit
NS = 1_000_000_000
MINUTE = 60 * NS
P = 24000  # 6000.00 in ticks of 0.25
K = VolatilityKind
DAY = date(2026, 12, 2)  # a Wednesday
DAY_START = datetime_to_ns(datetime(2026, 12, 1, 23, 0, tzinfo=UTC))  # 18:00 New York on the eve


def params(**changes: Any) -> VolatilitySettings:
    base: dict[str, Any] = {
        "schema_version": 1,
        "status": "PROVISIONAL",
        "short_bars": 3,
        "long_bars": 6,
        "reference": {"sessions": 20, "minutes": 2, "min_values": 10, "min_sessions": 2},
        "quantiles": {"low": 0.3333, "high": 0.6667, "unusual_low": 0.05, "unusual_high": 0.95},
        "confirm_bars": 2,
        "timezone": "America/New_York",
        "periods": [
            {"name": "NUIT", "start": "18:00", "end": "09:30"},
            {"name": "DEBUT", "start": "09:30", "end": "09:35"},
            {"name": "SUITE", "start": "09:35", "end": "16:00"},
            {"name": "FIN", "start": "16:00", "end": "17:00"},
        ],
    }
    for key, value in changes.items():
        base[key] = {**base[key], **value} if isinstance(value, dict) else value
    return VolatilitySettings.model_validate(base)


@dataclass(frozen=True)
class Bar:
    symbol: str
    start_ns: int
    end_ns: int
    open_ticks: int | None
    high_ticks: int | None
    low_ticks: int | None
    close_ticks: int | None
    volume: int
    gaps: tuple[str, ...] = ()

    def price_gaps(self) -> list[str]:
        return list(self.gaps)


def bar(
    minute: int,
    close: int | None,
    *,
    open_: int | None = None,
    volume: int = 200,
    gaps: Sequence[str] = (),
    start: int = DAY_START,
    symbol: str = "ESZ6",
) -> Bar:
    """A one-minute bar ``minute`` minutes after the start of the trading day; prices in ticks from ``P``
    (``close`` None: a minute without any trade)."""
    begin = start + minute * MINUTE
    if close is None:
        return Bar(symbol, begin, begin + MINUTE, None, None, None, None, 0, tuple(gaps))
    o = close if open_ is None else open_
    return Bar(
        symbol,
        begin,
        begin + MINUTE,
        P + o,
        P + max(o, close) + 1,
        P + min(o, close) - 1,
        P + close,
        volume,
        tuple(gaps),
    )


def history_day(
    day: date,
    *,
    rv: float,
    ratio: float,
    efficiency: float,
    volume: int,
    periods: Iterable[PeriodSummary] = (),
) -> DayProfile:
    """A previous session whose every minute has the same feature values."""
    bars = tuple(BarFeatures(m, rv, rv, ratio, efficiency, volume) for m in range(1380))
    return DayProfile("ES", "ESZ6", day, 60, bars, tuple(periods))


def debut(rv: float, volume: int) -> PeriodSummary:
    return PeriodSummary("DEBUT", 0, 1, 5, 5, rv, volume, 4, 1, 0.25)


HISTORY = (
    history_day(
        date(2026, 11, 30), rv=1.0, ratio=0.5, efficiency=0.2, volume=100, periods=[debut(1.0, 1000)]
    ),
    history_day(date(2026, 12, 1), rv=3.0, ratio=1.2, efficiency=0.8, volume=300, periods=[debut(2.0, 2000)]),
)
"""At each minute, five values of each feature per session within +/- 2 minutes: 10 reference values."""


@pytest.fixture(scope="module")
def cfg() -> FluxesConfig:
    return load_config(Path(__file__).resolve().parents[2], environ={})


@pytest.fixture(scope="module")
def calendar(cfg: FluxesConfig) -> CmeCalendar:
    return CmeCalendar.from_settings(cfg.sessions.cme_equity_index_futures)


@pytest.fixture(scope="module")
def es(cfg: FluxesConfig) -> InstrumentSpec:
    return cfg.instruments["ES"]


def engine(
    calendar: CmeCalendar, es: InstrumentSpec, history: Iterable[DayProfile] = HISTORY, **changes: Any
) -> SymbolVolatility:
    return SymbolVolatility(
        "ESZ6",
        es,
        calendar,
        params(**changes),
        display_timezone="America/New_York",
        close_grace_ns=2 * NS,
        history=history,
    )


def feed(volatility: SymbolVolatility, bars: Iterable[Bar]) -> dict[int, VolatilityStep]:
    """Steps by minute of the day."""
    return {(b.start_ns - DAY_START) // MINUTE: volatility.on_bar(b) for b in bars}


def kinds(steps: dict[int, VolatilityStep]) -> dict[int, list[VolatilityKind]]:
    return {minute: [e.kind for e in step.events] for minute, step in steps.items() if step.events}


def rms(values: Sequence[int]) -> float:
    return math.sqrt(sum(v * v for v in values) / len(values))


# ======================================================================== features and ranks
def test_features_are_measured_on_contiguous_complete_bars(calendar: CmeCalendar, es: InstrumentSpec) -> None:
    closes = [0, 2, 1, 3, 3, 7, 4]  # changes 2, -1, 2, 0, 4, -3
    steps = feed(engine(calendar, es), [bar(940 + i, c) for i, c in enumerate(closes)])
    early = steps[942].state  # 3 closes: 2 changes, the short window needs 3
    assert (early.rv_short, early.efficiency, early.net_ticks, early.chain) == (None, None, None, 3)
    first = steps[943].state  # 4 closes: changes 2, -1, 2
    assert first.rv_short == pytest.approx(math.sqrt(3))
    assert first.efficiency == pytest.approx(3 / 5)
    assert (first.net_ticks, first.rv_long, first.ratio) == (3, None, None)
    last = steps[946].state  # 7 closes: the long window is full
    assert last.rv_short == pytest.approx(rms([0, 4, -3]))
    assert last.rv_long == pytest.approx(rms([2, -1, 2, 0, 4, -3]))
    assert last.ratio == pytest.approx(rms([0, 4, -3]) / rms([2, -1, 2, 0, 4, -3]))
    assert last.efficiency == pytest.approx(1 / 7)  # |4 - 3| / (0 + 4 + 3)
    assert (last.net_ticks, last.volume, last.chain, last.period) == (1, 200, 7, "SUITE")


def test_a_hole_or_missing_trades_restart_the_windows(calendar: CmeCalendar, es: InstrumentSpec) -> None:
    volatility = engine(calendar, es)
    bars = [bar(940, 0), bar(941, 1), bar(942, 2), bar(943, 3)]
    bars += [bar(945, 4)]  # the bar of 944 is missing: a hole
    bars += [bar(946, 5, gaps=["2 transaction(s) manquante(s)"])]  # trades missing
    bars += [bar(947, 6), bar(948, None), bar(949, 7)]  # 948: a minute without any trade
    steps = feed(volatility, bars)
    assert steps[943].state.chain == 4 and steps[943].state.rv_short == pytest.approx(1.0)
    after_hole = steps[945].state
    assert (after_hole.chain, after_hole.rv_short, after_hole.complete) == (1, None, True)
    assert after_hole.ranks[0].reason == "1 barre(s) contiguë(s) et complète(s), il en faut 4"
    incomplete = steps[946].state
    assert (incomplete.complete, incomplete.chain, incomplete.volume) == (False, 0, None)
    volume = next(r for r in incomplete.ranks if r.dimension is Dimension.VOLUME)
    assert (volume.label, volume.reason) == (UNDETERMINED, "barre incomplète : volume inconnu")
    # a complete bar without any trade carries the close forward: a change of zero
    assert steps[948].state.chain == 2 and steps[949].state.chain == 3
    assert volatility.totals.breaks == 2 and volatility.totals.bars == 9


def test_features_are_ranked_among_the_same_hours_of_previous_sessions(
    calendar: CmeCalendar, es: InstrumentSpec
) -> None:
    steps = feed(engine(calendar, es), [bar(940 + i, 2 * (i % 2), volume=100) for i in range(4)])
    state = steps[943].state  # changes 2, -2, 2: realized volatility 2 ticks, efficiency 2 / 6
    ranks = {r.dimension: r for r in state.ranks}
    vol = ranks[Dimension.VOLATILITE]
    # 10 reference values (minutes 941 to 945 of two sessions): five 1.0 below, five 3.0 above
    assert (vol.value, vol.rank, vol.label) == (2.0, 0.5, "NORMALE")
    assert (vol.reference_values, vol.reference_sessions, vol.reason) == (10, 2, None)
    way = ranks[Dimension.DIRECTIONNALITE]
    assert way.value == pytest.approx(1 / 3) and (way.rank, way.label) == (0.5, "INTERMEDIAIRE")
    # equal values count for half: 100 among five 100 and five 300
    volume = ranks[Dimension.VOLUME]
    assert (volume.value, volume.rank, volume.label) == (100.0, 0.25, "HABITUEL")
    trend = ranks[Dimension.TENDANCE]
    assert (trend.label, trend.rank) == (UNDETERMINED, None)
    assert trend.reason == "4 barre(s) contiguë(s) et complète(s), il en faut 7"
    assert state.label(Dimension.VOLATILITE) == "NORMALE"


def test_the_reference_never_crosses_a_period_of_the_day(calendar: CmeCalendar, es: InstrumentSpec) -> None:
    steps = feed(engine(calendar, es), [bar(926 + i, i % 2) for i in range(6)])
    # 09:31: same hours +/- 2 min would reach 09:29, in the previous period: 4 minutes only, 8 values
    state = steps[931].state
    assert state.period == "DEBUT"
    vol = state.ranks[0]
    assert (vol.label, vol.reference_values, vol.reference_sessions) == (UNDETERMINED, 8, 2)
    assert vol.reason == (
        "référence insuffisante : 8 valeur(s) aux mêmes heures sur 2 séance(s) précédente(s), minimum 10"
    )
    # 09:29, last minute of the night: the window stops at its end too (09:27 to 09:29, 6 values)
    assert steps[929].state.period == "NUIT" and steps[929].state.ranks[0].reference_values == 6


def test_a_flat_market_leaves_the_volatility_trend_undefined(
    calendar: CmeCalendar, es: InstrumentSpec
) -> None:
    steps = feed(engine(calendar, es), [bar(940 + i, 0) for i in range(7)])
    state = steps[946].state
    assert (state.rv_short, state.rv_long, state.ratio, state.efficiency) == (0.0, 0.0, None, 0.0)
    trend = next(r for r in state.ranks if r.dimension is Dimension.TENDANCE)
    assert (
        trend.reason
        == "clôtures immobiles sur 6 barres : rapport des volatilités non défini (division par zéro)"
    )
    assert state.label(Dimension.VOLATILITE) == "FAIBLE" and state.label(Dimension.DIRECTIONNALITE) == "RANGE"


def test_without_enough_previous_sessions_every_regime_is_undetermined(
    calendar: CmeCalendar, es: InstrumentSpec
) -> None:
    volatility = engine(calendar, es, history=HISTORY[:1])
    steps = feed(volatility, [bar(940 + i, i) for i in range(8)])
    assert all(rank.label == UNDETERMINED for rank in steps[947].state.ranks)
    assert steps[947].state.ranks[0].reason == (
        "référence insuffisante : 5 valeur(s) aux mêmes heures sur 1 séance(s) précédente(s), minimum 10"
    )
    assert not any(step.events for step in steps.values())
    assert volatility.totals.history_sessions == 1 and not sum(volatility.totals.determined.values())


# ======================================================================== regime events
def test_a_regime_change_is_announced_once_it_held_its_confirmation_bars(
    calendar: CmeCalendar, es: InstrumentSpec
) -> None:
    closes = [0] * 7 + [4, 8, 12] + [12] * 4  # flat, a strong rise, flat again
    steps = feed(engine(calendar, es), [bar(940 + i, c) for i, c in enumerate(closes)])
    assert kinds(steps) == {
        944: [K.VOLATILITE_FAIBLE, K.MARCHE_EN_RANGE],  # 2 bars of each since 943
        948: [K.EXPANSION_VOLATILITE, K.MARCHE_DIRECTIONNEL, K.EXPANSION_DIRECTIONNELLE],
        949: [K.VOLATILITE_FORTE],  # 947 was normal, then 948 and 949 strong
        951: [K.VOLATILITE_STABLE],
        953: [K.VOLATILITE_FAIBLE, K.CONTRACTION_VOLATILITE, K.MARCHE_EN_RANGE],
    }
    low = steps[944].events[0]
    assert low.text == (
        "volatilité faible depuis 2 barre(s) : volatilité réalisée sur 3 barres 0.00 ticks, rang 0.00 parmi "
        "10 valeurs aux mêmes heures de 2 séance(s) précédente(s), mouvement net +0 ticks"
    )
    assert (low.at_ns, low.window) == (
        DAY_START + 945 * MINUTE,
        (DAY_START + 941 * MINUTE, DAY_START + 945 * MINUTE),
    )
    assert (low.sens, low.nature, low.validation, low.quality) == (
        None,
        Nature.FAIT_OBSERVE,
        NOT_VALIDATED,
        QualityStatus.OK,
    )
    assert low.event_id == "ESZ6-20261202T144500Z-VFA-1"
    expansion = steps[948].events[0]
    assert expansion.text.startswith(
        "expansion de la volatilité depuis 2 barre(s) : rapport des volatilités 3/6 barres 1.41, rang 1.00"
    )
    both = steps[948].events[2]
    assert both.text == (
        "expansion directionnelle : volatilité en expansion (rapport 1.41) et marché directionnel "
        "(efficacité 1.00), régimes confirmés, mouvement net +8 ticks"
    )
    assert both.sens is Sens.HAUSSE and both.window[0] == DAY_START + 942 * MINUTE  # the long window
    facts = {f.name: f for f in both.facts}
    assert facts["tendance_volatilite_rang"].value == 1.0 and facts["directionnalite_valeur"].value == 1.0
    fact = facts["tendance_volatilite_valeur"]
    assert (fact.unit, fact.provenance, fact.formula_id) == (
        Unit.RATIO,
        Provenance.INTERNALLY_CALCULATED,
        FORMULA_ID,
    )
    assert fact.ts_computed_ns == both.at_ns + 2 * NS
    assert both.parameters["barres_longues"] == 6 and both.parameters["barres_confirmation"] == 2


def test_unusual_volume_is_an_event_at_its_bar(calendar: CmeCalendar, es: InstrumentSpec) -> None:
    bars = [
        bar(940, 2, open_=0, volume=500),
        bar(941, 1, open_=2, volume=50),
        bar(942, 1, volume=200),
        bar(943, 1, volume=900, gaps=["transactions manquantes"]),
    ]
    steps = feed(engine(calendar, es), bars)
    assert kinds(steps) == {940: [K.VOLUME_ELEVE], 941: [K.VOLUME_FAIBLE]}
    high = steps[940].events[0]
    assert high.text == (
        "volume inhabituellement élevé : 500 contrats, rang 1.000 parmi 10 barres aux mêmes heures de 2 "
        "séance(s) précédente(s), barre +2 ticks de l'ouverture à la clôture"
    )
    assert high.sens is Sens.HAUSSE and high.window == (DAY_START + 940 * MINUTE, DAY_START + 941 * MINUTE)
    assert high.parameters["quantile_inhabituel_haut"] == 0.95
    assert steps[941].events[0].sens is Sens.BAISSE
    assert "volume inhabituellement faible : 50 contrats, rang 0.000" in steps[941].events[0].text


# ======================================================================== periods of the day
def _opening(volatility: SymbolVolatility, minutes: Iterable[int]) -> dict[int, VolatilityStep]:
    prices = {930: (0, 2), 931: (2, 3), 932: (3, 1), 933: (1, 4), 934: (4, 4)}
    return feed(volatility, [bar(m, prices[m][1], open_=prices[m][0], volume=100) for m in minutes])


def test_a_period_is_summarised_at_its_last_bar(calendar: CmeCalendar, es: InstrumentSpec) -> None:
    steps = _opening(engine(calendar, es), range(930, 935))
    assert kinds(steps) == {934: [K.PERIODE]}
    period = steps[934].events[0]
    assert period.at_ns == DAY_START + 935 * MINUTE  # 09:35:00, end of its last bar
    assert period.text == (
        "période DEBUT (09:30-09:35) ; complète (5 barres) ; volatilité réalisée 1.87 ticks par barre (rang "
        "0.50 parmi 2 séance(s) précédente(s)) ; volume 500 (rang 0.00 parmi 2 séance(s) précédente(s)) ; "
        "étendue 6 ticks ; mouvement net +4 ticks, efficacité 0.50"
    )
    facts = {f.name: f.value for f in period.facts}
    assert facts["volatilite_realisee_ticks"] == pytest.approx(rms([1, -2, 3, 0]))
    assert (facts["volume"], facts["etendue_ticks"], facts["mouvement_net_ticks"]) == (500, 6, 4)
    assert (facts["efficacite"], facts["rang_volatilite"], facts["periodes_de_reference"]) == (0.5, 0.5, 2)
    assert (period.sens, period.quality, period.reasons) == (Sens.HAUSSE, QualityStatus.OK, ())
    assert period.window == (DAY_START + 930 * MINUTE, DAY_START + 935 * MINUTE)


def test_an_incomplete_period_is_described_never_ranked(calendar: CmeCalendar, es: InstrumentSpec) -> None:
    steps = _opening(engine(calendar, es), [930, 931, 933, 934])  # 09:32 missing
    period = steps[934].events[0]
    assert period.quality is QualityStatus.DEGRADED and period.reasons == ("1 trou(s) de données",)
    assert period.text == (
        "période DEBUT (09:30-09:35) ; incomplète (4 barre(s) complète(s) sur 5 : 1 trou(s) de données) ; "
        "volatilité réalisée 0.71 ticks par barre ; volume des barres complètes 400 ; étendue 6 ticks ; "
        "mouvement net +4 ticks, efficacité non définie (chemin interrompu)"
    )
    assert "rang_volatilite" not in {f.name for f in period.facts}


def test_a_period_whose_last_bars_are_missing_ends_with_the_next_bar(
    calendar: CmeCalendar, es: InstrumentSpec
) -> None:
    volatility = engine(calendar, es)
    steps = _opening(volatility, [930, 931, 932])
    steps |= feed(volatility, [bar(936, 1)])
    period = steps[936].events[0]
    assert period.kind is K.PERIODE and period.at_ns == DAY_START + 937 * MINUTE  # known with that bar only
    assert period.reasons == ("dernière barre finie à 09:33:00, avant la fin de la période",)
    events, profile = volatility.finish()
    assert [e.kind for e in events] == [K.PERIODE]
    assert events[0].reasons == (
        "première barre à 09:36:00, après le début de la période",
        "fin du flux avant la fin de la période",
    )
    assert events[0].at_ns == DAY_START + 937 * MINUTE
    assert profile is not None and [p.name for p in profile.periods] == ["DEBUT", "SUITE"]
    assert not any(p.complete for p in profile.periods)


# ======================================================================== day profiles
def test_a_day_profile_is_the_reference_of_the_next_sessions_only(
    calendar: CmeCalendar, es: InstrumentSpec
) -> None:
    volatility = engine(calendar, es, history=())
    previous = DAY_START - 1440 * MINUTE  # trading day of 2026-12-01
    feed(volatility, [bar(930 + i, i % 3, start=previous) for i in range(11)])
    step = volatility.on_bar(bar(930, 0))
    profile = step.closed_day
    assert profile is not None and profile.trading_day == date(2026, 12, 1)
    assert (profile.instrument, profile.symbol, profile.bar_seconds, len(profile.bars)) == (
        "ES",
        "ESZ6",
        60,
        11,
    )
    assert [p.name for p in profile.periods] == ["DEBUT", "SUITE"]
    assert [e.kind for e in step.events] == [K.PERIODE]  # the end of SUITE, known with this bar
    steps = feed(volatility, [bar(931 + i, i % 3) for i in range(9)])
    vol = steps[939].state.ranks[0]
    assert (vol.reference_values, vol.reference_sessions) == (4, 1)  # minutes 937 to 940 of the day before
    # a stored profile of a LATER day never leaks into an earlier one
    later = history_day(date(2026, 12, 3), rv=1.0, ratio=1.0, efficiency=0.5, volume=100)
    blind = engine(calendar, es, history=[later])
    first = blind.on_bar(bar(940, 0)).state
    assert first.ranks[-1].reference_values == 0 and blind.totals.history_sessions == 0


def test_profiles_are_stored_and_read_back(tmp_path: Path, calendar: CmeCalendar, es: InstrumentSpec) -> None:
    folder = profiles_dir(tmp_path, DataMode.LIVE)
    assert (
        folder == profiles_dir(tmp_path, DataMode.REPLAY) != profiles_dir(tmp_path, DataMode.SYNTHETIC_TEST)
    )
    volatility = engine(calendar, es)
    _opening(volatility, range(930, 935))
    _, profile = volatility.finish()
    assert profile is not None
    path = profile_path(folder, "ES", DAY)
    assert save_profile(folder, profile) == (
        f"profil de volatilité ES 2026-12-02 (ESZ6) enregistré ({profile.values} valeurs, 1 périodes) : "
        f"{path}"
    )
    smaller = DayProfile("ES", "ESZ6", DAY, 60, profile.bars[:2], ())
    assert save_profile(folder, smaller) == (
        "profil de volatilité ES 2026-12-02 (ESZ6) conservé : celui déjà enregistré a plus de valeurs "
        f"connues ({profile.values} contre {smaller.values})"
    )
    (folder / "ES_2026-12-05.json").write_text("{", encoding="utf-8")
    (folder / "ES_2026-12-06.json").write_text(json.dumps(profile.to_dict()), encoding="utf-8")
    (folder / "MES_2026-12-02.json").write_text(json.dumps(profile.to_dict()), encoding="utf-8")
    profiles, problems = load_profiles(folder, "ES")
    assert profiles == [profile]  # floats read back exactly
    assert problems[0].startswith("ES_2026-12-05.json : JSONDecodeError")
    assert problems[1] == "ES_2026-12-06.json : contenu d'un autre instrument ou d'une autre journée"
    assert load_profiles(tmp_path / "absent", "ES") == ([], [])
    with pytest.raises(ContractViolationError, match="pas un profil de volatilité volatility_v1"):
        DayProfile.from_dict({**profile.to_dict(), "formule": "autre"})


# ======================================================================== contract and rendering
def test_the_engine_refuses_what_it_cannot_measure(
    cfg: FluxesConfig, calendar: CmeCalendar, es: InstrumentSpec
) -> None:
    with pytest.raises(ContractViolationError, match="se mesure sur un contrat à terme"):
        SymbolVolatility(
            "SPX", cfg.instruments["SPX"], calendar, params(), display_timezone="UTC", close_grace_ns=0
        )
    volatility = engine(calendar, es)
    volatility.on_bar(bar(940, 0))
    with pytest.raises(ContractViolationError, match="hors de l'ordre du temps source"):
        volatility.on_bar(bar(940, 0))
    with pytest.raises(ContractViolationError, match="barre MESZ6 donnée au moteur de volatilité de ESZ6"):
        volatility.on_bar(bar(941, 0, symbol="MESZ6"))
    longer = bar(941, 0)
    with pytest.raises(ContractViolationError, match="barres de durées différentes"):
        volatility.on_bar(Bar("ESZ6", longer.start_ns, longer.end_ns + MINUTE, 1, 1, 1, 1, 1))


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"short_bars": 6}, "long_bars must exceed short_bars"),
        ({"status": "VALIDATED"}, "PROVISIONAL"),
        ({"quantiles": {"low": 0.01}}, "unusual_low < low < high < unusual_high"),
        ({"reference": {"min_sessions": 30}}, "min_sessions must not exceed"),
        ({"timezone": "Mars/Olympus"}, "time zone"),
        (
            {
                "periods": [
                    {"name": "UN", "start": "18:00", "end": "09:30"},
                    {"name": "DEUX", "start": "10:00", "end": "17:00"},
                ]
            },
            "UN must end where DEUX starts",
        ),
        (
            {
                "periods": [
                    {"name": "UN", "start": "18:00", "end": "09:30"},
                    {"name": "UN", "start": "09:30", "end": "17:00"},
                ]
            },
            "each name once",
        ),
    ],
)
def test_the_settings_are_checked(changes: dict[str, Any], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        params(**changes)


def test_repository_settings_are_provisional_starting_values(cfg: FluxesConfig) -> None:
    settings = cfg.volatility
    assert (settings.status, settings.short_bars, settings.long_bars, settings.confirm_bars) == (
        "PROVISIONAL",
        15,
        60,
        3,
    )
    assert [p.name for p in settings.periods] == [
        "ASIE",
        "EUROPE",
        "OUVERTURE",
        "MATINEE",
        "MIDI",
        "APRES_MIDI",
        "CLOTURE",
        "APRES_SEANCE",
    ]
    assert settings.periods[0].start == settings.periods[-1].end.replace("17", "18")


def test_states_events_and_days_are_rendered_in_french(calendar: CmeCalendar, es: InstrumentSpec) -> None:
    volatility = engine(calendar, es)
    steps = feed(volatility, [bar(940 + i, 0) for i in range(5)])
    label = lambda ns: f"{(ns - DAY_START) // MINUTE}"  # noqa: E731 - a stand-in clock
    event: VolatilityEvent = steps[944].events[0]
    assert event_line(event, label).startswith(
        "  -> 945 ESZ6 VOLATILITÉ [fait observé ; NON VALIDÉ STATISTIQUEMENT] : volatilité faible depuis 2"
    )
    record = event_to_dict(event, label, {"donnees": "test"})
    assert (record["moteur"], record["genre"], record["sens"], record["source"]) == (
        "volatilite",
        "VOLATILITE_FAIBLE",
        None,
        {"donnees": "test"},
    )
    assert record["faits"][0] == {
        "nom": "volatilite_valeur",
        "valeur": 0.0,
        "unite": "TICKS",
        "provenance": "INTERNALLY_CALCULATED",
        "formule": FORMULA_ID,
        "qualite": "OK",
        "note": None,
    }
    state = state_to_dict(steps[944].state, label)
    assert (state["periode"], state["barres_contigues"], state["volatilite_courte_ticks"]) == (
        "SUITE",
        5,
        0.0,
    )
    assert state["regimes"]["volatilite"] == {
        "etiquette": "FAIBLE",
        "valeur": 0.0,
        "rang": 0.0,
        "valeurs_de_reference": 10,
        "seances_de_reference": 2,
        "raison": None,
    }
    assert state["regimes"]["tendance_volatilite"]["etiquette"] == UNDETERMINED
    _, profile = volatility.finish()
    assert profile is not None
    day = profile_to_dict(profile)
    assert (day["type"], day["barres"], day["periodes"][0]["nom"], day["periodes"][0]["complete"]) == (
        "journee",
        5,
        "SUITE",
        False,
    )
    assert profile_line(profile) == (
        f"Journée 2026-12-02 ESZ6 (volatilité, référence ES) : 5 barres ; {profile.values} valeurs de "
        "référence ; périodes complètes : aucune ; incomplètes : SUITE"
    )
    lines = volatility_summary_lines(volatility)
    assert lines[0] == (
        "--- Volatilité et régimes v1 ESZ6 : NON VALIDÉS STATISTIQUEMENT, paramètres de départ "
        "(config/volatility.yaml) ---"
    )
    assert "Référence : 2 séance(s) précédente(s) de ES disponible(s) au départ" in lines[2]
    assert "volatilité : faible 2, normale 0, forte 0, indéterminé 3" in lines[4]
    assert "volatilité faible 1" in lines[5] and "périodes résumées : 1" in lines[6]


def test_one_engine_per_symbol_with_its_instrument_history(
    cfg: FluxesConfig, calendar: CmeCalendar, es: InstrumentSpec
) -> None:
    asked: list[str] = []

    def history(root: str) -> list[DayProfile]:
        asked.append(root)
        return list(HISTORY) if root == "ES" else []

    engines = VolatilityEngine(
        calendar, params(), display_timezone="America/New_York", close_grace_ns=2 * NS, history=history
    )
    engines.on_bar(bar(940, 0), es)
    engines.on_bar(bar(940, 0, symbol="MESZ6"), cfg.instruments["MES"])
    engines.on_bar(bar(941, 0), es)
    assert asked == ["ES", "MES"] and sorted(engines.engines) == ["ESZ6", "MESZ6"]
    assert engines.engines["ESZ6"].totals.history_sessions == 2
    assert engines.engines["MESZ6"].totals.history_sessions == 0
    assert [profile.symbol for _, profile in engines.finish() if profile is not None] == ["ESZ6", "MESZ6"]
