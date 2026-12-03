"""Data-quality monitors and fail-closed gate (synthetic inputs only)."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from fluxes.contracts.market_data import BookLevel, BookSnapshot
from fluxes.contracts.quality import QualityAssessment
from fluxes.core.enums import QualityStatus
from fluxes.core.errors import ContractViolationError, LookAheadError
from fluxes.core.time import NS_PER_MS
from fluxes.data_quality.book import assess_book
from fluxes.data_quality.clock import ClockSkewMonitor
from fluxes.data_quality.freshness import FreshnessRule, assess_freshness
from fluxes.data_quality.gate import QualityBoard, evaluate_gate
from fluxes.data_quality.sequence import SequenceEvent, SequenceMonitor, TimestampOrderMonitor
from fluxes_testkit import NS, T0, header

pytestmark = pytest.mark.unit

# ---------------------------------------------------------------- freshness

SOURCE_RULE = FreshnessRule("federgex:SPX", max_age_ns=30 * NS, reference="source", max_future_ns=NS)
RECEIPT_RULE = FreshnessRule("rithmic:ESZ6:trades", max_age_ns=5 * NS, reference="receipt")


def test_nothing_received_is_unknown_not_ok() -> None:
    a = assess_freshness(SOURCE_RULE, now_ns=T0, last_source_ts_ns=None, last_recv_ts_ns=None)
    assert a.status is QualityStatus.UNKNOWN
    assert not a.status.usable


def test_missing_source_timestamp_cannot_be_called_fresh() -> None:
    a = assess_freshness(SOURCE_RULE, now_ns=T0, last_source_ts_ns=None, last_recv_ts_ns=T0)
    assert a.status is QualityStatus.UNKNOWN
    assert "source timestamp unavailable" in a.reasons[0]


def test_fresh_stale_and_boundary() -> None:
    ok = assess_freshness(SOURCE_RULE, now_ns=T0 + 30 * NS, last_source_ts_ns=T0, last_recv_ts_ns=T0)
    assert ok.status is QualityStatus.OK
    assert ok.age_ns == 30 * NS
    stale = assess_freshness(SOURCE_RULE, now_ns=T0 + 30 * NS + 1, last_source_ts_ns=T0, last_recv_ts_ns=T0)
    assert stale.status is QualityStatus.STALE
    assert stale.age_ns == 30 * NS + 1


def test_source_age_not_hidden_by_recent_receipt() -> None:
    """A snapshot received now but timestamped 2 minutes ago by the source is stale."""
    a = assess_freshness(SOURCE_RULE, now_ns=T0, last_source_ts_ns=T0 - 120 * NS, last_recv_ts_ns=T0)
    assert a.status is QualityStatus.STALE


def test_future_timestamp_tolerance() -> None:
    within = assess_freshness(SOURCE_RULE, now_ns=T0, last_source_ts_ns=T0 + NS, last_recv_ts_ns=T0)
    assert within.status is QualityStatus.OK
    beyond = assess_freshness(SOURCE_RULE, now_ns=T0, last_source_ts_ns=T0 + NS + 1, last_recv_ts_ns=T0)
    assert beyond.status is QualityStatus.INVALID
    assert "future" in beyond.reasons[0]


def test_receipt_reference_detects_silent_feed() -> None:
    silent = assess_freshness(RECEIPT_RULE, now_ns=T0 + 6 * NS, last_source_ts_ns=None, last_recv_ts_ns=T0)
    assert silent.status is QualityStatus.STALE


@pytest.mark.parametrize(("max_age", "max_future"), [(0, 0), (-1, 0), (NS, -1)])
def test_invalid_freshness_rule(max_age: int, max_future: int) -> None:
    with pytest.raises(ContractViolationError):
        FreshnessRule("x", max_age_ns=max_age, reference="source", max_future_ns=max_future)


# ---------------------------------------------------------------- sequences


def test_sequence_events() -> None:
    m = SequenceMonitor("rithmic:ESZ6:depth")
    assert m.observe(10).event is SequenceEvent.FIRST
    assert m.observe(11).event is SequenceEvent.IN_ORDER
    gap = m.observe(15)
    assert (gap.event, gap.missing) == (SequenceEvent.GAP, 3)
    assert m.observe(15).event is SequenceEvent.DUPLICATE
    assert m.observe(13).event is SequenceEvent.OUT_OF_ORDER
    assert (m.gaps, m.missing_total, m.duplicates, m.out_of_order) == (1, 3, 1, 1)


def test_sequence_assessment_statuses() -> None:
    m = SequenceMonitor("s")
    assert m.assessment(T0).status is QualityStatus.UNKNOWN
    for seq in range(5):
        m.observe(seq)
    assert m.assessment(T0).status is QualityStatus.OK
    m.observe(4)
    dup = m.assessment(T0)
    assert dup.status is QualityStatus.DEGRADED
    assert "duplicate" in dup.reasons[0]
    m.observe(9)
    assert m.assessment(T0).status is QualityStatus.INVALID
    assert m.assessment(T0, gap_status=QualityStatus.DEGRADED).status is QualityStatus.DEGRADED


def test_sequence_reset_after_resubscription() -> None:
    m = SequenceMonitor("s")
    m.observe(100)
    m.observe(200)
    m.reset()
    assert m.observe(1).event is SequenceEvent.FIRST
    assert m.assessment(T0).status is QualityStatus.OK


def test_negative_sequence_rejected() -> None:
    with pytest.raises(ContractViolationError):
        SequenceMonitor("s").observe(-1)


def test_sequence_memory_is_bounded() -> None:
    m = SequenceMonitor("s")
    for seq in range(20_000):
        m.observe(seq)
    assert len(m._seen_recent) <= 4097
    assert m.assessment(T0).status is QualityStatus.OK


@given(st.sets(st.integers(min_value=0, max_value=10_000), min_size=1, max_size=200))
def test_missing_count_matches_holes(seqs: set[int]) -> None:
    ordered = sorted(seqs)
    m = SequenceMonitor("s")
    for seq in ordered:
        m.observe(seq)
    assert m.missing_total == ordered[-1] - ordered[0] + 1 - len(ordered)
    assert m.duplicates == 0
    assert m.out_of_order == 0


def test_timestamp_regression_monitor() -> None:
    m = TimestampOrderMonitor("clock:local", tolerance_ns=NS_PER_MS)
    assert m.observe(T0)
    assert m.observe(T0 - NS_PER_MS)  # within tolerance
    assert not m.observe(T0 - 2 * NS_PER_MS)
    assert m.regressions == 1
    assert m.worst_regression_ns == 2 * NS_PER_MS
    assert m.assessment(T0).status is QualityStatus.DEGRADED
    assert TimestampOrderMonitor("x").assessment(T0).status is QualityStatus.OK


# ---------------------------------------------------------------- order book


def _book(bids: list[tuple[int, int]], asks: list[tuple[int, int]]) -> BookSnapshot:
    return BookSnapshot(
        header=header(),
        bids=tuple(BookLevel(p, s) for p, s in bids),
        asks=tuple(BookLevel(p, s) for p, s in asks),
        max_depth_available=10,
    )


@pytest.mark.parametrize(
    ("bids", "asks", "expected", "fragment"),
    [
        ([(100, 5), (99, 3)], [(101, 4), (102, 2)], QualityStatus.OK, None),
        ([(101, 5)], [(100, 4)], QualityStatus.INVALID, "crossed"),
        ([(100, 5)], [(100, 4)], QualityStatus.DEGRADED, "locked"),
        ([(100, 5)], [], QualityStatus.DEGRADED, "one-sided"),
        ([], [], QualityStatus.INVALID, "empty"),
        ([(99, 5), (100, 3)], [(101, 4)], QualityStatus.INVALID, "bid levels"),
        ([(100, 5)], [(101, 4), (101, 2)], QualityStatus.INVALID, "ask levels"),
    ],
)
def test_book_validation(
    bids: list[tuple[int, int]], asks: list[tuple[int, int]], expected: QualityStatus, fragment: str | None
) -> None:
    a = assess_book("rithmic:ESZ6:depth", _book(bids, asks), T0)
    assert a.status is expected
    if fragment is not None:
        assert any(fragment in reason for reason in a.reasons)


# ---------------------------------------------------------------- clock skew


def test_clock_skew_needs_samples() -> None:
    m = ClockSkewMonitor("clock:rithmic", window=100, min_samples=20)
    for i in range(19):
        m.observe(T0 + i, T0 + i + NS_PER_MS)
    assert m.stats() is None
    a = m.assessment(T0, max_abs_skew_ns=250 * NS_PER_MS, max_latency_p95_ns=500 * NS_PER_MS)
    assert a.status is QualityStatus.UNKNOWN


def _skew_status(delta_ns: int) -> QualityStatus:
    m = ClockSkewMonitor("clock:rithmic", window=100, min_samples=20)
    for i in range(50):
        m.observe(T0 + i * NS, T0 + i * NS + delta_ns)
    return m.assessment(T0, max_abs_skew_ns=250 * NS_PER_MS, max_latency_p95_ns=500 * NS_PER_MS).status


def test_clock_skew_statuses() -> None:
    assert _skew_status(2 * NS_PER_MS) is QualityStatus.OK
    assert _skew_status(-300 * NS_PER_MS) is QualityStatus.INVALID  # local clock behind
    assert _skew_status(-100 * NS_PER_MS) is QualityStatus.OK  # within tolerance
    assert _skew_status(800 * NS_PER_MS) is QualityStatus.DEGRADED  # slow delivery


def test_clock_skew_window_validation() -> None:
    with pytest.raises(ContractViolationError):
        ClockSkewMonitor("x", window=5, min_samples=10)


# ---------------------------------------------------------------- gate

MAX_AGE = 10 * NS


def _ok(feed: str, ts: int = T0) -> QualityAssessment:
    return QualityAssessment(feed, QualityStatus.OK, ts)


def test_gate_fails_closed_on_missing_feed() -> None:
    d = evaluate_gate(["federgex:SPX"], {}, now_ns=T0, max_assessment_age_ns=MAX_AGE)
    assert not d.allowed
    assert d.blocking[0].status is QualityStatus.UNKNOWN


def test_gate_opens_when_all_ok() -> None:
    board = {"a": _ok("a"), "b": _ok("b")}
    d = evaluate_gate(["a", "b", "a"], board, now_ns=T0 + NS, max_assessment_age_ns=MAX_AGE)
    assert d.allowed
    assert d.required == ("a", "b")
    assert d.reasons == ()


def test_gate_discloses_degraded_or_blocks_it() -> None:
    deg = QualityAssessment("a", QualityStatus.DEGRADED, T0, ("one-sided book",))
    d = evaluate_gate(["a"], {"a": deg}, now_ns=T0, max_assessment_age_ns=MAX_AGE)
    assert d.allowed
    assert d.degraded == (deg,)
    assert "one-sided book" in d.reasons[0]
    strict = evaluate_gate(["a"], {"a": deg}, now_ns=T0, max_assessment_age_ns=MAX_AGE, allow_degraded=False)
    assert not strict.allowed


@pytest.mark.parametrize(
    "status",
    [QualityStatus.STALE, QualityStatus.INVALID, QualityStatus.DISCONNECTED, QualityStatus.UNKNOWN],
)
def test_gate_blocks_unusable_status(status: QualityStatus) -> None:
    bad = QualityAssessment("a", status, T0, ("reason",))
    d = evaluate_gate(["a", "b"], {"a": bad, "b": _ok("b")}, now_ns=T0, max_assessment_age_ns=MAX_AGE)
    assert not d.allowed
    assert d.blocking == (bad,)


def test_gate_blocks_outdated_assessment() -> None:
    d = evaluate_gate(["a"], {"a": _ok("a")}, now_ns=T0 + MAX_AGE + 1, max_assessment_age_ns=MAX_AGE)
    assert not d.allowed
    assert "monitor silent" in d.blocking[0].reasons[0]


def test_gate_refuses_future_assessment() -> None:
    with pytest.raises(LookAheadError):
        evaluate_gate(["a"], {"a": _ok("a", T0 + 1)}, now_ns=T0, max_assessment_age_ns=MAX_AGE)


def test_gate_without_dependencies_is_closed() -> None:
    d = evaluate_gate([], {}, now_ns=T0, max_assessment_age_ns=MAX_AGE)
    assert not d.allowed


def test_gate_rejects_nonpositive_age_limit() -> None:
    with pytest.raises(ContractViolationError):
        evaluate_gate(["a"], {}, now_ns=T0, max_assessment_age_ns=0)


def test_board_keeps_newest_assessment() -> None:
    board = QualityBoard()
    newer = QualityAssessment("a", QualityStatus.STALE, T0 + 2, ("late",))
    board.publish(newer)
    board.publish(_ok("a", T0 + 1))
    assert board.get("a") is newer
    assert not board.gate(["a"], now_ns=T0 + 3, max_assessment_age_ns=MAX_AGE).allowed
    assert board.snapshot() == {"a": newer}
