from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest

from fluxes.contracts.evidence import Evidence
from fluxes.contracts.market_data import (
    BboUpdate,
    BookLevel,
    BookSnapshot,
    DepthLevelUpdate,
    FeedState,
    FeedStatusEvent,
    TradePrint,
)
from fluxes.contracts.options import OptionsExposureSnapshot, PulseState, StrikeExposure
from fluxes.contracts.quality import GateDecision, QualityAssessment
from fluxes.contracts.risk import (
    MANDATORY_CHECKS,
    RiskAssessment,
    RiskCheck,
    RiskCheckName,
    apply_risk_precedence,
    combine_verdicts,
)
from fluxes.contracts.scenario import CostAssumptions, Scenario, TradePlan
from fluxes.core.enums import (
    AggressorSide,
    AnalysisLayer,
    BookAction,
    BookSide,
    Direction,
    EvidenceClass,
    Horizon,
    Provenance,
    QualityStatus,
    RiskVerdict,
    ScenarioStatus,
    Source,
    ValidationStatus,
)
from fluxes.core.errors import ContractViolationError
from fluxes.core.units import Unit
from fluxes_testkit import T0, header, metric, quality

pytestmark = pytest.mark.unit


# ============================================================================ market data
def test_trade_aggressor_and_provenance_are_coupled() -> None:
    ok = TradePrint(header(), 24001, 3, AggressorSide.BUY, Provenance.SOURCE_PROVIDED)
    assert ok.size == 3
    TradePrint(header(), 24001, 3, AggressorSide.UNKNOWN, Provenance.UNAVAILABLE)
    TradePrint(header(), 24001, 3, AggressorSide.SELL, Provenance.MODEL_ESTIMATED)
    with pytest.raises(ContractViolationError):
        TradePrint(header(), 24001, 3, AggressorSide.UNKNOWN, Provenance.SOURCE_PROVIDED)
    with pytest.raises(ContractViolationError):
        TradePrint(header(), 24001, 3, AggressorSide.BUY, Provenance.UNAVAILABLE)
    with pytest.raises(ContractViolationError):
        TradePrint(header(), 24001, 3, AggressorSide.BUY, Provenance.INTERNALLY_CALCULATED)
    with pytest.raises(ContractViolationError):
        TradePrint(header(), 24001, 0, AggressorSide.BUY, Provenance.SOURCE_PROVIDED)


def test_header_rejects_bad_timestamps() -> None:
    with pytest.raises(ContractViolationError):
        header(ts_recv_ns=0)
    with pytest.raises(ContractViolationError):
        header(ts_source_ns=-1)
    with pytest.raises(ContractViolationError):
        header(seq=-1)
    assert header().ts_knowledge_ns == T0


def test_bbo_price_and_size_pairing() -> None:
    BboUpdate(header(), 24000, 5, None, None)  # empty ask side is representable
    with pytest.raises(ContractViolationError):
        BboUpdate(header(), 24000, None, 24001, 4)
    with pytest.raises(ContractViolationError):
        BboUpdate(header(), 24000, 0, 24001, 4)


def test_depth_update_actions() -> None:
    DepthLevelUpdate(header(), BookSide.BID, BookAction.NEW, 24000, 12, level_index=0)
    DepthLevelUpdate(header(), BookSide.ASK, BookAction.DELETE, 24004, 0)
    with pytest.raises(ContractViolationError):
        DepthLevelUpdate(header(), BookSide.ASK, BookAction.DELETE, 24004, 3)
    with pytest.raises(ContractViolationError):
        DepthLevelUpdate(header(), BookSide.ASK, BookAction.CHANGE, 24004, 0)


def test_book_snapshot_declares_real_depth() -> None:
    levels = tuple(BookLevel(24000 - i, 10) for i in range(3))
    BookSnapshot(header(), levels, (), max_depth_available=10)
    with pytest.raises(ContractViolationError):
        BookSnapshot(header(), levels, (), max_depth_available=1)  # L1 feed cannot show 3 levels
    with pytest.raises(ContractViolationError):
        BookLevel(24000, 0)


def test_feed_status_must_explain() -> None:
    FeedStatusEvent(header(), FeedState.DISCONNECTED, "socket closed by peer")
    with pytest.raises(ContractViolationError):
        FeedStatusEvent(header(), FeedState.DISCONNECTED, "")


# ============================================================================ options
def _snapshot(**overrides: object) -> OptionsExposureSnapshot:
    params: dict[str, object] = {
        "header": header(source=Source.FEDERGEX, instrument="SPX"),
        "underlying": "SPX",
        "mapping_version": "federgex-map-v1",
        "metrics": {"zeroGamma": metric("zeroGamma", 6000.0, unit=Unit.INDEX_POINTS)},
        "strikes": (StrikeExposure(5995.0), StrikeExposure(6000.0)),
        "flow": PulseState("flow"),
        "build": None,
        "limitations": ("GEX aggregated over provider-selected expirations",),
    }
    params.update(overrides)
    return OptionsExposureSnapshot(**params)  # type: ignore[arg-type]


def test_options_snapshot_valid_and_immutable() -> None:
    snap = _snapshot()
    with pytest.raises(TypeError):
        snap.metrics["x"] = metric("x")  # type: ignore[index]


@pytest.mark.parametrize(
    "overrides",
    [
        {"header": header(source=Source.RITHMIC)},
        {"mapping_version": ""},
        {"limitations": ()},
        {"strikes": (StrikeExposure(6000.0), StrikeExposure(5995.0))},
        {"strikes": (StrikeExposure(6000.0), StrikeExposure(6000.0))},
        {"metrics": {"other": metric("zeroGamma")}},
    ],
)
def test_options_snapshot_invariants(overrides: dict[str, object]) -> None:
    with pytest.raises(ContractViolationError):
        _snapshot(**overrides)


def test_unavailable_metrics_are_listed() -> None:
    snap = _snapshot(metrics={"zeroGamma": metric("zeroGamma", 6000.0, unit=Unit.UNKNOWN)})
    assert snap.unavailable_metrics == ("zeroGamma",)
    with pytest.raises(ContractViolationError):
        PulseState("unknown-kind")


# ============================================================================ quality
def test_quality_non_ok_needs_reason() -> None:
    with pytest.raises(ContractViolationError):
        QualityAssessment("federgex:SPX", QualityStatus.STALE, T0)
    with pytest.raises(ContractViolationError):
        GateDecision(True, ("a",), (quality("a", QualityStatus.STALE),), (), ())
    with pytest.raises(ContractViolationError):
        GateDecision(False, ("a",), (), (), ())


# ============================================================================ evidence
def test_directional_evidence_needs_usable_metrics() -> None:
    Evidence(
        "e1",
        AnalysisLayer.ORDER_FLOW,
        "CVD rising",
        EvidenceClass.SUPPORTING,
        "cvd slope > 0",
        T0,
        metrics=(metric("cvd", 10),),
    )
    with pytest.raises(ContractViolationError):
        Evidence("e2", AnalysisLayer.ORDER_FLOW, "CVD rising", EvidenceClass.SUPPORTING, "r", T0)
    with pytest.raises(ContractViolationError):
        Evidence(
            "e3",
            AnalysisLayer.OPTIONS,
            "zero gamma",
            EvidenceClass.CONTRADICTING,
            "r",
            T0,
            metrics=(metric("zeroGamma", 6000.0, unit=Unit.UNKNOWN),),
        )
    Evidence("e4", AnalysisLayer.OPTIONS, "vanna missing", EvidenceClass.INSUFFICIENT, "field absent", T0)


# ============================================================================ scenario
def _plan(direction: Direction = Direction.LONG) -> TradePlan:
    if direction is Direction.LONG:
        entry, stop, target = 24000, 23992, 24016
    else:
        entry, stop, target = 24000, 24008, 23984
    return TradePlan(
        direction,
        "break and hold above level",
        "close back below level",
        "stop order",
        "structure stop",
        "next liquidity zone",
        entry,
        stop,
        target,
        1,
    )


def _costs() -> CostAssumptions:
    return CostAssumptions("reference_v1", Decimal("4.00"), Decimal("1"), Decimal("1"))


def _supporting() -> Evidence:
    return Evidence(
        "e1",
        AnalysisLayer.ORDER_FLOW,
        "aggressive buying",
        EvidenceClass.SUPPORTING,
        "delta acceleration",
        T0,
        metrics=(metric("delta", 50),),
    )


def _contradicting() -> Evidence:
    return Evidence(
        "e2",
        AnalysisLayer.OPTIONS,
        "positive gamma context",
        EvidenceClass.CONTRADICTING,
        "mean-reversion context",
        T0,
        metrics=(metric("netGexVol", 1.0, unit=Unit.PROVIDER_DEFINED),),
    )


def _candidate(**overrides: object) -> Scenario:
    params: dict[str, object] = {
        "scenario_id": "sc-1",
        "ts_ns": T0,
        "instrument": "ESZ6",
        "status": ScenarioStatus.LONG_CANDIDATE,
        "direction": Direction.LONG,
        "decision_reason": "validated configuration triggered",
        "evidence": (_supporting(),),
        "data_quality": (quality("rithmic:ESZ6"),),
        "horizon": Horizon.INTRADAY,
        "regime": "low-vol-range",
        "configuration_id": "B-breakout@1.0.0",
        "confidence": ValidationStatus.VALIDATED,
        "validation_ref": "wf-report-001",
        "plan": _plan(),
        "costs": _costs(),
    }
    params.update(overrides)
    return Scenario(**params)  # type: ignore[arg-type]


def test_valid_candidate() -> None:
    sc = _candidate()
    assert sc.plan is not None and sc.plan.risk_ticks == 8 and sc.plan.reward_ticks == 16


@pytest.mark.parametrize(
    "overrides",
    [
        {"confidence": ValidationStatus.IN_SAMPLE_TESTED},  # not validated out of sample
        {"validation_ref": None},
        {"direction": Direction.SHORT},
        {"plan": _plan(Direction.SHORT)},
        {"horizon": None},
        {"costs": None},
        {"evidence": ()},
        {"data_quality": ()},
        {"data_quality": (quality("rithmic:ESZ6", QualityStatus.STALE),)},
    ],
)
def test_candidate_invariants(overrides: dict[str, object]) -> None:
    with pytest.raises(ContractViolationError):
        _candidate(**overrides)


def test_unvalidated_idea_is_research_only() -> None:
    sc = _candidate(
        status=ScenarioStatus.RESEARCH_ONLY, confidence=ValidationStatus.DRAFT, validation_ref=None
    )
    assert sc.status is ScenarioStatus.RESEARCH_ONLY


def test_plan_geometry() -> None:
    with pytest.raises(ContractViolationError):
        replace(_plan(), stop_ticks=24004)  # stop above entry for a long
    with pytest.raises(ContractViolationError):
        replace(_plan(), contracts=0)
    with pytest.raises(ContractViolationError):
        replace(_plan(), trigger="")


def test_contradictory_and_insufficient() -> None:
    _candidate(
        status=ScenarioStatus.CONTRADICTORY,
        direction=Direction.NONE,
        evidence=(_supporting(), _contradicting()),
    )
    with pytest.raises(ContractViolationError):
        _candidate(status=ScenarioStatus.CONTRADICTORY, direction=Direction.NONE, evidence=(_supporting(),))
    _candidate(
        status=ScenarioStatus.INSUFFICIENT_DATA,
        direction=Direction.NONE,
        data_quality=(quality("federgex:SPX", QualityStatus.STALE),),
    )
    with pytest.raises(ContractViolationError):
        _candidate(status=ScenarioStatus.INSUFFICIENT_DATA, direction=Direction.NONE)


def test_costs_are_non_negative() -> None:
    with pytest.raises(ContractViolationError):
        CostAssumptions("m", Decimal("-1"), Decimal("1"), Decimal("1"))
    with pytest.raises(ContractViolationError):
        CostAssumptions("", Decimal("1"), Decimal("1"), Decimal("1"))


# ============================================================================ risk
def _checks(**verdicts: RiskVerdict) -> tuple[RiskCheck, ...]:
    return tuple(
        RiskCheck(name, verdicts.get(name.value, RiskVerdict.RISK_ACCEPTABLE), "synthetic")
        for name in sorted(MANDATORY_CHECKS)
    )


def test_verdict_precedence() -> None:
    assert combine_verdicts([]) is RiskVerdict.RISK_REJECTED
    assert (
        combine_verdicts([RiskVerdict.RISK_ACCEPTABLE, RiskVerdict.RISK_WARNING]) is RiskVerdict.RISK_WARNING
    )
    assert (
        combine_verdicts([RiskVerdict.RISK_WARNING, RiskVerdict.RISK_REJECTED]) is RiskVerdict.RISK_REJECTED
    )


def test_assessment_requires_all_mandatory_checks() -> None:
    full = RiskAssessment("ra-1", "sc-1", T0, "apex_50k_evaluation", "hash", _checks())
    assert full.verdict is RiskVerdict.RISK_ACCEPTABLE
    with pytest.raises(ContractViolationError):
        RiskAssessment("ra-1", "sc-1", T0, "p", "h", _checks()[1:])
    with pytest.raises(ContractViolationError):
        RiskAssessment("ra-1", "sc-1", T0, "p", "h", (*_checks(), _checks()[0]))
    rejected = RiskAssessment("ra-2", "sc-1", T0, "p", "h", _checks(SESSION=RiskVerdict.RISK_REJECTED))
    assert rejected.verdict is RiskVerdict.RISK_REJECTED
    with pytest.raises(ContractViolationError):
        RiskCheck(RiskCheckName.SESSION, RiskVerdict.RISK_WARNING, "")


def test_risk_rejection_overrides_candidates() -> None:
    for status in (ScenarioStatus.LONG_CANDIDATE, ScenarioStatus.SHORT_CANDIDATE):
        assert apply_risk_precedence(status, RiskVerdict.RISK_REJECTED) is ScenarioStatus.NO_TRADE
        assert apply_risk_precedence(status, RiskVerdict.RISK_WARNING) is status
    assert apply_risk_precedence(ScenarioStatus.WATCH, RiskVerdict.RISK_REJECTED) is ScenarioStatus.WATCH
