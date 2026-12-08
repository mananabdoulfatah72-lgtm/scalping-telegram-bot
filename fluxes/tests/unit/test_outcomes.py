"""Future results per horizon (spec 5.1 to 5.4, 9 Replay) and the statistics of a sample (spec 10), on
SYNTHETIC_TEST trades and bars: entry after the reaction time, exit before the end of the horizon, the
highest and lowest prices in between, costs, holes and incomplete bars, the end of the regular session,
one trading day resolved at a time. Prices are invented fixtures: they never represent market data.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from fluxes import cli
from fluxes.config.loader import FluxesConfig, load_config
from fluxes.config.models import HorizonSettings
from fluxes.contracts.events import Nature, Sens
from fluxes.core.calendar import CmeCalendar
from fluxes.core.enums import QualityStatus
from fluxes.core.errors import ConfigurationError, ContractViolationError
from fluxes.core.time import datetime_to_ns
from fluxes.market_structure.engine import StructureEvent, StructureKind
from fluxes.multi_horizon.outcomes import (
    CostAssumption,
    Horizon,
    Observation,
    Outcome,
    OutcomeCollector,
    OutcomeStatus,
    OutcomeSummary,
    PricePath,
    cost_assumption,
    horizons_from,
)
from fluxes.multi_horizon.render import WARNING, outcome_to_dict, split_csv, summary_lines, summary_markdown
from fluxes.orderflow.engine import OrderFlowSettings
from fluxes.validation.metrics import describe, longest_losing_streak, max_drawdown, trade_stats

pytestmark = pytest.mark.unit
NS = 1_000_000_000
MINUTE = 60 * NS
P = 24000  # 6000.00 in ticks of 0.25
DAY = date(2026, 12, 2)  # a Wednesday
RTH = datetime_to_ns(datetime(2026, 12, 2, 14, 30, tzinfo=UTC))  # 09:30 New York
CLOSE = datetime_to_ns(datetime(2026, 12, 2, 21, 0, tzinfo=UTC))  # 16:00 New York
GRACE = 2 * NS
ONE_MIN = Horizon("A", "scalping", 60)
TO_CLOSE = Horizon("C", "day trading", None)


@pytest.fixture(scope="module")
def cfg() -> FluxesConfig:
    return load_config(Path(__file__).resolve().parents[2], environ={})


@pytest.fixture(scope="module")
def calendar(cfg: FluxesConfig) -> CmeCalendar:
    return CmeCalendar.from_settings(cfg.sessions.cme_equity_index_futures)


@pytest.fixture(scope="module")
def costs(cfg: FluxesConfig) -> CostAssumption:
    return cost_assumption(cfg.costs, cfg.horizons, cfg.instruments["ES"])


@dataclass
class Bar:
    symbol: str
    start_ns: int
    end_ns: int
    gaps: tuple[str, ...] = ()
    late_trades_by_bar: Mapping[int, int] = field(default_factory=dict)

    def price_gaps(self) -> list[str]:
        return list(self.gaps)


def clock(ns: int) -> str:
    return datetime.fromtimestamp(ns / NS, UTC).strftime("%H:%M:%S")


def collector(calendar: CmeCalendar, costs: CostAssumption, *horizons: Horizon) -> OutcomeCollector:
    return OutcomeCollector(calendar, horizons or (ONE_MIN,), lambda _symbol: costs, clock=clock)


def minutes(start: int, stop: int, *, base: int = RTH, **broken: tuple[str, ...]) -> list[Bar]:
    """Bars of ``base + m`` minutes for m in [start, stop); ``broken={"m12": ("...",)}`` gives gaps."""
    return [
        Bar("ESZ6", base + m * MINUTE, base + (m + 1) * MINUTE, broken.get(f"m{m}", ()))
        for m in range(start, stop)
    ]


def feed(c: OutcomeCollector, trades: Iterable[tuple[int, int]], bars: Iterable[Bar]) -> list[Outcome]:
    for ts, price in trades:
        c.on_trade("ESZ6", ts, price)
    out: list[Outcome] = []
    for bar in bars:
        out.extend(c.on_bar(bar))
    return out


def observation(known: int, kind: str = "BARRE", sens: str | None = None) -> Observation:
    return Observation(
        f"ESZ6-{known}-{kind}", "barre" if kind == "BARRE" else "structure", kind, sens, "ESZ6", known, "OK"
    )


def at(minute: int, second: float = 0) -> int:
    return RTH + minute * MINUTE + round(second * NS)


# ------------------------------------------------------------------------------------ horizons, costs
def test_horizons_and_costs_come_from_the_configuration(cfg: FluxesConfig, costs: CostAssumption) -> None:
    names = [(h.family, h.name) for h in horizons_from(cfg.horizons)]
    assert names == [
        ("A", "30 s"),
        ("A", "1 min"),
        ("A", "2 min"),
        ("A", "5 min"),
        ("B", "15 min"),
        ("B", "30 min"),
        ("B", "1 h"),
        ("B", "2 h"),
        ("C", "fin de séance"),
    ]
    assert (costs.commission_usd, costs.slippage_ticks, costs.tick_value_usd) == (
        Decimal("3.98"),
        Decimal(1),
        Decimal("12.50"),
    )
    assert costs.reaction_ns == 5 * NS and costs.order_type == "market"
    # 4 ticks gained before costs: 2 ticks of slippage, 25.00 $, then the commission
    assert costs.net_usd(4) == Decimal("21.02") and costs.net_usd(-4) == Decimal("-78.98")
    assert costs.net_usd(0) == Decimal("-28.98")  # the cost of a round trip that gained nothing


def test_horizon_settings_refuse_what_cannot_be_measured(cfg: FluxesConfig) -> None:
    base = cfg.horizons.model_dump()
    with pytest.raises(ValueError, match="needs seconds"):
        HorizonSettings.model_validate({**base, "families": {"A": {"label": "x"}}})
    with pytest.raises(ValueError, match="increasing values"):
        HorizonSettings.model_validate({**base, "families": {"A": {"label": "x", "seconds": [60, 30]}}})
    with pytest.raises(ValueError, match="order_type"):
        HorizonSettings.model_validate({**base, "order_type": "limit"})
    unknown = cfg.costs.model_copy(deep=True)
    unknown.models[unknown.reference_model].commission_round_turn_usd.pop("ES")
    with pytest.raises(ConfigurationError, match="commission aller-retour inconnue pour ES"):
        cost_assumption(unknown, cfg.horizons, cfg.instruments["ES"])


def test_price_path_orders_trades_and_finds_them() -> None:
    path = PricePath()
    for ts, price in ((10, 1), (30, 3), (20, 2), (30, 4)):
        path.add(ts, price)
    path.freeze()
    assert list(path.times) == [10, 20, 30, 30] and list(path.prices) == [1, 2, 3, 4]  # ties: arrival order
    assert (path.first_at_or_after(20), path.first_at_or_after(31), path.last_before(30)) == (1, None, 1)
    assert path.last_before(10) is None


# ---------------------------------------------------------------------------------------- results
def test_entry_exit_and_excursions_after_costs(calendar: CmeCalendar, costs: CostAssumption) -> None:
    c = collector(calendar, costs, ONE_MIN)
    c.observe(observation(at(10) + GRACE))  # known at 09:40:02: entry from 09:40:07
    trades = [
        (at(10, 6), P),  # before the reaction time: not the entry
        (at(10, 7), P + 2),  # entry
        (at(10, 30), P + 9),  # highest
        (at(10, 50), P - 3),  # lowest
        (at(11, 6), P + 4),  # last trade before 09:41:07: exit
        (at(11, 7), P + 20),  # at entry + 60 s exactly: after the horizon
    ]
    assert feed(c, trades, minutes(0, 20)) == []  # the day is not over yet
    (outcome,) = c.finish()
    assert outcome.status is OutcomeStatus.COMPLET and outcome.reason is None
    assert (outcome.entry_ns, outcome.entry_ticks, outcome.exit_ns, outcome.exit_ticks) == (
        at(10, 7),
        P + 2,
        at(11, 6),
        P + 4,
    )
    assert (outcome.move_ticks, outcome.up_ticks, outcome.down_ticks) == (2, 7, 5)
    assert outcome.net_buy_usd == Decimal("-3.98") and outcome.net_sell_usd == Decimal("-53.98")


def test_missing_data_gives_no_result_only_the_reason(calendar: CmeCalendar, costs: CostAssumption) -> None:
    trades = [(at(m, s), P) for m in range(0, 20) for s in (10, 40)]
    hole = collector(calendar, costs)
    hole.observe(observation(at(10) + GRACE))
    feed(hole, trades, [*minutes(0, 10), *minutes(11, 20)])
    (outcome,) = hole.finish()
    assert (
        outcome.status is OutcomeStatus.INCOMPLET
        and outcome.reason == "trou de données entre 14:40:00 et 14:41:00"
    )
    later = collector(calendar, costs)
    later.observe(observation(at(9) + GRACE))
    feed(later, trades, [*minutes(0, 10), *minutes(11, 20)])
    (outcome,) = later.finish()
    assert outcome.reason == "trou de données entre 14:40:00 et 14:41:00"
    broken = collector(calendar, costs)
    broken.observe(observation(at(9) + GRACE))
    feed(broken, trades, minutes(0, 20, m10=("2 message(s) perdu(s)",)))
    (outcome,) = broken.finish()
    assert outcome.reason == "barre de 14:40:00 incomplète (2 message(s) perdu(s))"
    late = collector(calendar, costs)
    late.observe(observation(at(9) + GRACE))
    bars = minutes(0, 20)
    bars[12].late_trades_by_bar = {at(10): 3}
    feed(late, trades, bars)
    (outcome,) = late.finish()
    assert (
        outcome.reason
        == "barre de 14:40:00 incomplète (3 transaction(s) arrivée(s) après la clôture de la barre)"
    )
    stopped = collector(calendar, costs)
    stopped.observe(observation(at(9) + GRACE))
    feed(stopped, trades, minutes(0, 10))
    (outcome,) = stopped.finish()
    assert outcome.reason == "aucune barre après 14:40:00"


def test_no_result_crosses_the_end_of_the_regular_session(
    calendar: CmeCalendar, costs: CostAssumption
) -> None:
    c = collector(calendar, costs, ONE_MIN, TO_CLOSE)
    c.observe(observation(at(389, 0)))  # 15:59:00: one minute is left, but not after the reaction time
    c.observe(observation(at(300) + GRACE))  # 14:30:02
    c.observe(observation(CLOSE + GRACE))  # known after the close
    c.observe(observation(RTH - MINUTE))  # known before the open
    trades = [(at(m, 30), P + m % 7) for m in range(290, 391)]  # the 16:00 trade is after the session
    feed(c, trades, minutes(290, 391))
    results = {(o.observation.known_ns, o.horizon.name): o for o in c.finish()}
    late = results[(at(389), "1 min")]
    assert late.status is OutcomeStatus.HORS_SEANCE
    assert late.reason == "l'horizon de 1 min dépasse la fin de la séance régulière"
    to_close = results[(at(389), "fin de séance")]
    assert to_close.status is OutcomeStatus.COMPLET and to_close.exit_ns == at(
        389, 30
    )  # last trade before 16:00
    day = results[(at(300) + GRACE, "fin de séance")]
    assert (day.entry_ns, day.exit_ns, day.move_ticks) == (at(300, 30), at(389, 30), (389 % 7) - (300 % 7))
    assert results[(CLOSE + GRACE, "1 min")].reason == "connue hors de la séance régulière"
    assert results[(RTH - MINUTE, "fin de séance")].status is OutcomeStatus.HORS_SEANCE


def test_each_trading_day_is_resolved_once_it_is_over(calendar: CmeCalendar, costs: CostAssumption) -> None:
    c = collector(calendar, costs)
    c.observe(observation(at(0) + GRACE))
    assert feed(c, [(at(0, s), P) for s in (5, 10, 40)] + [(at(1, 5), P + 1)], minutes(0, 3)) == []
    following = RTH + 24 * 60 * MINUTE  # 09:30 the next day
    (outcome,) = feed(c, [(following + NS, P)], minutes(0, 1, base=following))
    assert outcome.status is OutcomeStatus.COMPLET and outcome.move_ticks == 1
    assert c.finish() == [] and c.trades_kept == 5


def test_trades_outside_the_regular_session_are_not_kept(
    calendar: CmeCalendar, costs: CostAssumption
) -> None:
    c = collector(calendar, costs)
    for ts in (RTH - NS, RTH, CLOSE - NS, CLOSE):
        c.on_trade("ESZ6", ts, P)
    assert c.trades_kept == 2


# ---------------------------------------------------------------------------------- summary, files
def test_summary_and_files_describe_the_sample(
    calendar: CmeCalendar, costs: CostAssumption, cfg: FluxesConfig
) -> None:
    c = collector(calendar, costs, ONE_MIN)
    c.observe(observation(at(10) + GRACE))
    c.observe(observation(at(11) + GRACE, "CASSURE", "HAUSSE"))
    c.observe(observation(at(30) + GRACE))  # no bar after 10:00: not calculated
    feed(c, [(at(m, s), P + m) for m in range(0, 20) for s in (5, 35)], minutes(0, 20))
    outcomes = c.finish()
    summary = OutcomeSummary((ONE_MIN,))
    summary.extend(outcomes)
    assert summary.groups == [
        ("ES", "barre", "BARRE", "", ""),
        ("ES", "structure", "CASSURE", "HAUSSE", "OK"),
    ]
    bars = summary.cell(("ES", "barre", "BARRE", "", ""), ONE_MIN)
    assert bars is not None and (bars.total, bars.moves) == (2, [1])
    assert summary.reasons == {"aucune barre après": 1}
    record = outcome_to_dict(outcomes[0], cfg.instruments["ES"], clock)
    assert (record["statut"], record["prix_entree"], record["mouvement_ticks"], record["net_achat_usd"]) == (
        "COMPLET",
        6002.5,
        1,
        "-16.48",
    )
    assert (
        record["couts"]["modele"] == "reference_v1" and record["validation"] == "NON VALIDÉ STATISTIQUEMENT"
    )
    text = summary_markdown(summary, "rejeu test", "Observations suivies : 3.")
    assert WARNING in text and "## 1 min (famille A, scalping)" in text
    assert "| toutes les barres de la séance (référence) | 1 / 2 | +1.00 |" in text
    assert "| structure : cassure (hausse) | 1 / 1 |" in text
    lines = summary_lines(summary, {"barre": 2, "structure": 1})
    assert lines[1].startswith(
        "Observations : 3 (toutes les barres de la séance (référence) : 2 ; structure : 1)"
    )
    assert lines[2] == "Résultats complets : 2 sur 3"


def test_results_with_different_costs_are_never_mixed(cfg: FluxesConfig, costs: CostAssumption) -> None:
    """Spec 5.4: one cost assumption per instrument in a synthesis; ES and MES are rows of their own."""
    mes = cost_assumption(cfg.costs, cfg.horizons, cfg.instruments["MES"])
    assert (mes.instrument, mes.net_usd(4)) == ("MES", Decimal("1.48"))  # (4 - 2) x 1.25 - 1.02
    es_bar, mes_bar = observation(at(10) + GRACE), replace(observation(at(10) + GRACE), symbol="MESZ6")
    summary = OutcomeSummary((ONE_MIN,))
    net = (costs.net_usd(4), costs.net_usd(-4))
    summary.add(
        Outcome(es_bar, ONE_MIN, costs, OutcomeStatus.COMPLET, None, at(11), P, at(12), P + 4, 4, 0, *net)
    )
    summary.add(
        Outcome(mes_bar, ONE_MIN, mes, OutcomeStatus.INCOMPLET, "aucune barre enregistrée ce jour-là")
    )
    assert summary.groups == [("ES", "barre", "BARRE", "", ""), ("MES", "barre", "BARRE", "", "")]
    text = summary_markdown(summary, "test", "Observations suivies : 2.")
    row = (
        "| ES · toutes les barres de la séance (référence) | 1 / 1 | +4.00 | +4.0 | 100 % / 0 % | "
        "+21.02 $ (100 % ; +21.02 / - ; sans perte) | -78.98 $ (0 % ; - / -78.98 ; 0.00) | 4.0 / 0.0 |"
    )
    assert row in text
    assert "| MES · toutes les barres de la séance (référence) | 0 / 1 |" in text
    assert "- MES : modèle de coûts `reference_v1`, commission 1.02 $ aller-retour" in text
    with pytest.raises(ContractViolationError, match="aucune valeur, seulement sa raison"):
        Outcome(es_bar, ONE_MIN, costs, OutcomeStatus.INCOMPLET, "trou de données", at(11), P)
    with pytest.raises(ContractViolationError, match="toutes ses valeurs"):
        Outcome(es_bar, ONE_MIN, costs, OutcomeStatus.COMPLET, None, at(11), P)
    other = replace(costs, slippage_ticks=Decimal(2))
    with pytest.raises(ContractViolationError, match="deux hypothèses de coûts différentes"):
        summary.add(
            Outcome(es_bar, ONE_MIN, other, OutcomeStatus.INCOMPLET, "aucune barre enregistrée ce jour-là")
        )


@dataclass
class StatusBar(Bar):
    """A bar as the common replay gives it: its quality, and its data complete unless it has gaps."""

    status: QualityStatus = QualityStatus.OK

    def content_gaps(self) -> list[str]:
        return list(self.gaps)

    def book_flow_gaps(self) -> list[str]:
        return list(self.gaps)


def structure_event(
    minute: int, kind: StructureKind, sens: Sens | None, quality: QualityStatus
) -> StructureEvent:
    start = at(minute)
    return StructureEvent(
        event_id=f"ESZ6-{minute}-{kind.value}",
        kind=kind,
        nature=Nature.FAIT_OBSERVE,
        symbol="ESZ6",
        at_ns=start + MINUTE,
        window=(start, start + MINUTE),
        text="synthetic",
        facts=(),
        parameters={},
        quality=quality,
        reasons=() if quality is QualityStatus.OK else ("barre incomplète",),
        sens=sens,
    )


def test_the_replay_observes_each_event_apart_from_the_reference(cfg: FluxesConfig, tmp_path: Path) -> None:
    """In a replay, the events of an engine are groups of their own, split by sens and by the quality of
    their data, beside the reference (every bar); an announcement of levels is not a market fact."""
    settings = OrderFlowSettings.from_config(cfg.quality, cfg.sessions, "America/New_York")
    output = cli._OutcomeOutput(cfg, settings, tmp_path, "test")
    for m in range(5):
        for s in (5, 35):
            output.on_trade("ESZ6", at(m, s), P + m)
    output.on_events(
        "structure",
        [
            structure_event(0, StructureKind.NIVEAU, None, QualityStatus.OK),
            structure_event(0, StructureKind.CASSURE, Sens.HAUSSE, QualityStatus.OK),
            structure_event(1, StructureKind.CASSURE, Sens.HAUSSE, QualityStatus.DEGRADED),
        ],
    )
    for bar in minutes(0, 5):
        output.on_bar(StatusBar(bar.symbol, bar.start_ns, bar.end_ns), cfg.instruments["ES"])  # type: ignore[arg-type]
    lines = output.close()
    assert lines[1].startswith(
        "Observations : 7 (toutes les barres de la séance (référence) : 5 ; structure : 2)"
    )
    text = output.synthesis_path.read_text(encoding="utf-8")
    assert "| structure : cassure (hausse) | 1 / 1 | +1.00 |" in text
    assert "| structure : cassure (hausse), sur données dégradées | 1 / 1 | +1.00 |" in text
    assert "niveau" not in text


def test_each_observation_carries_the_conditions_at_the_end_of_its_bar(
    cfg: FluxesConfig, tmp_path: Path
) -> None:
    """The context of an event is the one of the bar it rests on, never of an earlier or a later one."""
    settings = OrderFlowSettings.from_config(cfg.quality, cfg.sessions, "America/New_York")
    output = cli._OutcomeOutput(cfg, settings, tmp_path, "test")
    for m in range(5):
        for s in (5, 35):
            output.on_trade("ESZ6", at(m, s), P + m)
    output.on_events("structure", [structure_event(1, StructureKind.CASSURE, Sens.HAUSSE, QualityStatus.OK)])
    for m, bar in enumerate(minutes(0, 5)):
        context = (("periode", "OUVERTURE"), ("volatilite", f"V{m}"))
        output.on_bar(StatusBar(bar.symbol, bar.start_ns, bar.end_ns), cfg.instruments["ES"], context)  # type: ignore[arg-type]
    output.close()
    rows = [json.loads(line) for line in output.path.read_text(encoding="utf-8").splitlines()]
    first = [row for row in rows if row["horizon"] == "30 s"]
    assert [(row["genre"], row["contexte"]["volatilite"]) for row in first] == [
        ("BARRE", "V0"),
        ("CASSURE", "V1"),  # rests on the bar of 09:31: known at its end, like that bar
        ("BARRE", "V1"),
        ("BARRE", "V2"),
        ("BARRE", "V3"),
        ("BARRE", "V4"),
    ]
    table = output.split_path.read_bytes()
    assert table.startswith(b"\xef\xbb\xbf")  # byte order mark: a French spreadsheet reads the accents
    text = table.decode("utf-8-sig")
    assert "\r\nES;structure;CASSURE;HAUSSE;OK;A;30 s;volatilite;V1;1;1;" in text
    assert "\r\nES;barre;BARRE;;;A;30 s;volatilite;V4;" in text
    synthesis = output.synthesis_path.read_text(encoding="utf-8")
    assert "Les mêmes résultats par condition de l'observation (periode, volatilite" in synthesis
    assert "comparaisons multiples" in synthesis


def test_results_are_also_split_by_the_conditions_of_their_observation(
    cfg: FluxesConfig, costs: CostAssumption
) -> None:
    """Spec 5.4 and 10: results per regime and per period of the day, beside the whole group."""
    calm = (("periode", "OUVERTURE"), ("volatilite", "FAIBLE"))
    busy = (("periode", "OUVERTURE"), ("volatilite", "FORTE"))
    summary = OutcomeSummary((ONE_MIN,))
    for i, (context, move) in enumerate([(calm, 4), (calm, -2), (busy, 8)]):
        obs = replace(observation(at(10 + i) + GRACE), context=context)
        net = (costs.net_usd(move), costs.net_usd(-move))
        up, down = max(move, 0), max(-move, 0)
        summary.add(
            Outcome(
                obs,
                ONE_MIN,
                costs,
                OutcomeStatus.COMPLET,
                None,
                at(11 + i),
                P,
                at(12 + i),
                P + move,
                up,
                down,
                *net,
            )
        )
    group = ("ES", "barre", "BARRE", "", "")
    assert summary.conditions == [("periode", "OUVERTURE"), ("volatilite", "FAIBLE"), ("volatilite", "FORTE")]
    low = summary.split_cell(group, ONE_MIN, "volatilite", "FAIBLE")
    assert low is not None and low.moves == [4, -2]
    assert summary.split_cell(group, ONE_MIN, "volatilite", "NORMALE") is None
    text = split_csv(summary)
    assert text.endswith("\r\n")
    lines = text.splitlines()
    assert lines[0].startswith(
        "instrument;source;genre;sens;qualite;famille;horizon;dimension;valeur;complets;"
    )
    assert [line.split(";")[7:11] for line in lines[1:]] == [
        ["toutes", "toutes", "3", "3"],
        ["periode", "OUVERTURE", "3", "3"],
        ["volatilite", "FAIBLE", "2", "2"],
        ["volatilite", "FORTE", "1", "1"],
    ]
    low_row = lines[3].split(";")
    # moves 4 and -2: mean 1, standard error 3, median 1, half up, half down
    assert low_row[11:16] == ["1,000", "3,000", "1,0", "0,5000", "0,5000"]
    # buying each time: +21.02 and -53.98 after costs
    assert low_row[16:21] == ["-16,48", "0,5000", "21,02", "-53,98", "0,389"]
    record = outcome_to_dict(
        Outcome(replace(observation(at(10)), context=calm), ONE_MIN, costs, OutcomeStatus.INCOMPLET, "x"),
        cfg.instruments["ES"],
        clock,
    )
    assert record["contexte"] == {"periode": "OUVERTURE", "volatilite": "FAIBLE"}


# ------------------------------------------------------------------------------------- statistics
def test_statistics_of_a_sample() -> None:
    d = describe([2, -1, 0, 3])
    assert (d.n, d.mean, d.median, d.positive, d.negative) == (4, 1.0, 1.0, 2, 1)
    assert d.std_error == pytest.approx(math.sqrt(10 / 3) / 2)
    assert describe([]).mean is None and describe([5]).std_error is None
    results = [Decimal(v) for v in ("10", "-4", "0", "6", "-2", "-3")]
    t = trade_stats(results)
    assert (t.n, t.wins, t.losses, t.total, t.win_rate) == (6, 2, 3, Decimal(7), 2 / 6)
    assert (t.avg_win, t.avg_loss, t.profit_factor) == (Decimal(8), Decimal(-3), Decimal(16) / Decimal(9))
    assert trade_stats([Decimal(1)]).profit_factor is None  # no loss: undefined, never infinite
    assert max_drawdown(results) == Decimal(5) and longest_losing_streak(results) == 2
