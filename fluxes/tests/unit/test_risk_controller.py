"""Risk controller v1 (spec 11): Apex 50K Legacy policy read from config/risk/apex_50k.yaml, never coded."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from fluxes import cli
from fluxes.config.loader import FluxesConfig, load_config
from fluxes.config.risk_policy import RiskPolicy
from fluxes.contracts.risk import MANDATORY_CHECKS
from fluxes.core.enums import Direction, RiskVerdict
from fluxes.core.time import datetime_to_ns
from fluxes.risk.account import AccountSnapshot, AccountTracker, liquidation_threshold
from fluxes.risk.controller import (
    CheckStatus,
    RiskCheck,
    RiskController,
    TradePlan,
    to_contract,
    verdict_of,
)


@pytest.fixture(scope="module")
def cfg() -> FluxesConfig:
    return load_config()


def _ns(hh: int, mm: int) -> int:
    """2026-12-09 (a Wednesday), hh:mm New York (UTC-5 in December)."""
    return datetime_to_ns(datetime(2026, 12, 9, hh + 5, mm, tzinfo=UTC))


def _plan(
    instrument: str = "MES",
    direction: Direction = Direction.LONG,
    *,
    entry: int = 27401,
    stop: int = 27385,
    target: int | None = 27433,
    contracts: int = 1,
    at: tuple[int, int] = (10, 42),
    hold_minutes: int = 60,
    data_ok: bool = True,
) -> TradePlan:
    planned = _ns(*at)
    return TradePlan(
        instrument=instrument,
        direction=direction,
        contracts=contracts,
        entry_ticks=entry,
        stop_ticks=stop,
        target_ticks=target,
        planned_ns=planned,
        exit_by_ns=planned + hold_minutes * 60 * 1_000_000_000,
        horizon="test",
        stop_method="test",
        target_method="test",
        data_ok=data_ok,
        data_reasons=() if data_ok else ("snapshot options périmé",),
    )


def _account(
    balance: str | None = "50120",
    peak: str | None = "50300",
    day: str | None = "-120",
    losses: int | None = 1,
    held: dict[str, int] | None = None,
) -> AccountSnapshot:
    return AccountSnapshot(
        balance_usd=None if balance is None else Decimal(balance),
        peak_balance_usd=None if peak is None else Decimal(peak),
        day_pnl_usd=None if day is None else Decimal(day),
        consecutive_losses=losses,
        open_contracts=held or {},
    )


def _controller(cfg: FluxesConfig, policy: RiskPolicy | None = None) -> RiskController:
    return RiskController(policy or cfg.risk_policy, cfg.costs, cfg.instruments)


def _check(assessment: object, name: str) -> RiskCheck:
    return next(c for c in assessment.checks if c.name == name)  # type: ignore[attr-defined]


def _policy(cfg: FluxesConfig, **changes: dict[str, object]) -> RiskPolicy:
    raw = cfg.risk_policy.model_dump(mode="json")
    for section, values in changes.items():
        if isinstance(raw.get(section), dict):
            raw[section].update(values)
        else:
            raw[section] = values
    return RiskPolicy.model_validate(raw)


# ------------------------------------------------------------------------------------ threshold
def test_the_threshold_follows_the_highest_balance_then_stops_at_its_cap(cfg: FluxesConfig) -> None:
    rules = cfg.risk_policy.account
    assert liquidation_threshold(rules, Decimal(50875)) == Decimal(48375)  # official Apex example
    assert liquidation_threshold(rules, Decimal(49000)) == Decimal(47500)  # never below the start
    assert liquidation_threshold(rules, Decimal(56000)) == Decimal(53000)  # Rithmic evaluation cap


def test_a_virtual_account_follows_the_peak_reached_in_position(cfg: FluxesConfig) -> None:
    account = AccountTracker(cfg.risk_policy.account, source="shadow:test")
    day = date(2026, 12, 9)
    account.record(day, Decimal("-250"), best_unrealized_usd=Decimal(450))  # +450 latent, then the stop
    assert account.peak == Decimal(50450)
    assert account.balance == Decimal(49750)
    assert account.threshold == Decimal(47950)  # the threshold rose by 450 although the day lost 250
    snap = account.snapshot(day)
    assert (snap.day_pnl_usd, snap.consecutive_losses) == (Decimal(-250), 1)
    next_day = account.snapshot(date(2026, 12, 10))
    assert (next_day.day_pnl_usd, next_day.consecutive_losses) == (Decimal(0), 0)


# ------------------------------------------------------------------------------------ verdicts
def test_a_plan_within_every_limit_is_acceptable(cfg: FluxesConfig) -> None:
    a = _controller(cfg).assess(_plan(), _account())
    assert a.verdict is RiskVerdict.RISK_ACCEPTABLE
    assert a.risk_usd == Decimal("23.52")  # 16 ticks x 1.25 + 1.02 commission + 2 ticks of slippage
    assert a.reward_risk == Decimal("1.60")
    assert a.threshold_usd == Decimal(47800)
    assert a.to_dict()["verdict"] == "RISK ACCEPTABLE"
    signed = to_contract(a, "R-1", "S-1")
    assert {c.name for c in signed.checks} >= MANDATORY_CHECKS
    assert signed.verdict is RiskVerdict.RISK_ACCEPTABLE


def test_one_es_with_a_twenty_tick_stop_is_rejected_with_its_costs(cfg: FluxesConfig) -> None:
    plan = _plan("ES", Direction.SHORT, entry=27400, stop=27420, target=27360)
    a = _controller(cfg).assess(plan, _account())
    assert a.risk_usd == Decimal("278.98")  # 20 x 12.50 + 3.98 + 2 x 12.50
    assert _check(a, "risque_position").status is CheckStatus.REFUS
    assert a.verdict is RiskVerdict.RISK_REJECTED


def test_the_daily_limit_counts_the_stop_of_the_plan(cfg: FluxesConfig) -> None:
    plan = _plan("ES", entry=27400, stop=27385, target=27430)  # 15 ticks: 216.48 $ with its costs
    near = _controller(cfg).assess(plan, _account(day="-300"))
    assert _check(near, "limite_journaliere").status is CheckStatus.REFUS
    assert near.verdict is RiskVerdict.RISK_REJECTED
    reached = _controller(cfg).assess(_plan(), _account(day="-500"))
    assert "limite atteinte" in _check(reached, "limite_journaliere").detail
    fine = _controller(cfg).assess(plan, _account(day="-200"))
    assert _check(fine, "limite_journaliere").status is CheckStatus.OK


def test_two_losses_in_a_row_stop_new_positions(cfg: FluxesConfig) -> None:
    a = _controller(cfg).assess(_plan(), _account(losses=2))
    assert _check(a, "pertes_consecutives").status is CheckStatus.REFUS
    assert a.verdict is RiskVerdict.RISK_REJECTED


def test_the_size_counts_every_instrument_against_its_own_maximum(cfg: FluxesConfig) -> None:
    full = _controller(cfg).assess(_plan(contracts=1), _account(held={"ES": 9, "MES": 10}))
    assert _check(full, "taille").status is CheckStatus.REFUS
    exact = _controller(cfg).assess(_plan(contracts=10), _account(held={"ES": 9}))
    assert _check(exact, "taille").status is CheckStatus.OK  # 9/10 + 10/100 = 1


def test_no_new_position_at_the_flat_time_nor_held_beyond_it(cfg: FluxesConfig) -> None:
    at_flat = _controller(cfg).assess(_plan(at=(16, 59), hold_minutes=1), _account())
    assert _check(at_flat, "fermeture").status is CheckStatus.REFUS
    beyond = _controller(cfg).assess(_plan(at=(16, 50), hold_minutes=15), _account())
    assert "porterait la position" in _check(beyond, "fermeture").detail
    assert beyond.verdict is RiskVerdict.RISK_REJECTED
    inside = _controller(cfg).assess(_plan(at=(15, 0), hold_minutes=60), _account())
    assert _check(inside, "fermeture").status is CheckStatus.OK


def test_the_worst_case_raises_the_threshold_before_the_stop(cfg: FluxesConfig) -> None:
    plan = _plan("ES", entry=27400, stop=27385, target=27440)  # 40 ticks: 500 $ latent at the target
    a = _controller(cfg).assess(plan, _account(balance="52900", peak="52900", day="0", losses=0))
    assert a.threshold_usd == Decimal(50400)
    # the threshold may rise to 53 400 - 2 500 = 50 900 before the stop is hit
    assert a.worst_distance_usd == Decimal(52900) - a.risk_usd - Decimal(50900)  # type: ignore[operator]
    low = _controller(cfg).assess(_plan(), _account(balance="48200", peak="50000", day="0", losses=0))
    assert _check(low, "seuil_liquidation").status is CheckStatus.ALERTE  # 700 $ < 750 $ of margin
    assert low.verdict is RiskVerdict.RISK_WARNING
    assert to_contract(low, "R-2", "S-2").verdict is RiskVerdict.RISK_WARNING
    gone = _controller(cfg).assess(
        _plan("ES", entry=27400, stop=27390, target=27420),
        _account(balance="47600", peak="50000", day="0", losses=0),
    )
    assert _check(gone, "seuil_liquidation").status is CheckStatus.REFUS


def test_a_rejection_prevails_over_everything_else(cfg: FluxesConfig) -> None:
    a = _controller(cfg).assess(_plan(data_ok=False), _account())
    assert _check(a, "donnees").status is CheckStatus.REFUS
    assert "périmé" in _check(a, "donnees").detail
    assert a.verdict is RiskVerdict.RISK_REJECTED
    mixed = [
        RiskCheck("a", CheckStatus.OK, ""),
        RiskCheck("b", CheckStatus.ALERTE, ""),
        RiskCheck("c", CheckStatus.REFUS, ""),
    ]
    assert verdict_of(mixed) is RiskVerdict.RISK_REJECTED
    assert verdict_of(mixed[:2]) is RiskVerdict.RISK_WARNING


def test_a_stop_or_a_target_on_the_wrong_side_is_refused(cfg: FluxesConfig) -> None:
    a = _controller(cfg).assess(_plan(entry=27401, stop=27410, target=27390), _account())
    assert "stop du mauvais côté" in _check(a, "plan").detail
    assert "objectif du mauvais côté" in _check(a, "plan").detail
    assert a.verdict is RiskVerdict.RISK_REJECTED


def test_an_incomplete_policy_rejects_and_an_unverified_one_warns(cfg: FluxesConfig) -> None:
    unverified = _policy(cfg, verified=False)  # type: ignore[arg-type]
    warned = _controller(cfg, unverified).assess(_plan(), _account())
    assert _check(warned, "politique").status is CheckStatus.ALERTE
    assert warned.verdict is RiskVerdict.RISK_WARNING
    incomplete = _policy(
        cfg,
        verified=False,  # type: ignore[arg-type]
        internal_limits={"max_risk_per_trade_usd": None},
    )
    refused = _controller(cfg, incomplete).assess(_plan(), _account())
    assert _check(refused, "politique").status is CheckStatus.REFUS
    assert refused.verdict is RiskVerdict.RISK_REJECTED


def test_unknown_account_values_give_a_warning_never_a_guess(cfg: FluxesConfig) -> None:
    a = _controller(cfg).assess(_plan(), _account(balance=None, peak=None, day=None, losses=None))
    unknown = {c.name for c in a.checks if c.status is CheckStatus.INCONNU}
    assert unknown == {"limite_journaliere", "pertes_consecutives", "seuil_liquidation"}
    assert a.threshold_usd is None and a.distance_usd is None
    assert a.verdict is RiskVerdict.RISK_WARNING


def test_the_reward_risk_ideal_never_changes_the_verdict(cfg: FluxesConfig) -> None:
    a = _controller(cfg).assess(_plan(target=27405), _account())  # far below 1:2
    assert _check(a, "rendement_risque").status is CheckStatus.INFO
    assert a.verdict is RiskVerdict.RISK_ACCEPTABLE


# ------------------------------------------------------------------------------------ command
def test_cli_evaluates_a_typed_plan_and_journals_it_on_the_pc(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    journal = tmp_path / "journal_risque.jsonl"
    monkeypatch.setattr(cli, "_RISK_JOURNAL", journal)
    args = ["risque", "evaluer", "--instrument", "ES", "--sens", "vente", "--entree", "6850"]
    code = cli.main([*args, "--stop", "6855", "--heure", "10:00", "--horizon", "scalping"])
    out = capsys.readouterr().out
    assert code == 2
    assert "RISK REJECTED" in out and "278,98 $" in out
    record = json.loads(journal.read_text(encoding="utf-8").splitlines()[0])
    assert record["verdict"] == "RISK REJECTED"
    assert record["compte"]["solde_usd"] is None  # nothing invented for what you did not type
    assert cli.main([*args, "--stop", "6850,10", "--sans-journal"]) == 2
    assert "grille" in capsys.readouterr().out
