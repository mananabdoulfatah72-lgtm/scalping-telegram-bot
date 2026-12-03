from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from fluxes.core.errors import ContractViolationError
from fluxes.core.time import (
    NS_PER_S,
    EpochUnit,
    datetime_to_ns,
    epoch_to_ns,
    format_ns_iso,
    ns_to_datetime,
    ns_to_zone,
    parse_iso8601_to_ns,
    suggest_epoch_unit,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("value", "unit", "expected"),
    [
        (1_764_772_200, EpochUnit.SECONDS, 1_764_772_200 * NS_PER_S),
        (1_764_772_200_123, EpochUnit.MILLISECONDS, 1_764_772_200_123_000_000),
        (1_764_772_200_123_456, EpochUnit.MICROSECONDS, 1_764_772_200_123_456_000),
        (1_764_772_200_123_456_789, EpochUnit.NANOSECONDS, 1_764_772_200_123_456_789),
        ("1764772200.5", EpochUnit.SECONDS, 1_764_772_200_500_000_000),
        (Decimal("1764772200123.25"), EpochUnit.MILLISECONDS, 1_764_772_200_123_250_000),
    ],
)
def test_epoch_to_ns_is_exact(value: object, unit: EpochUnit, expected: int) -> None:
    assert epoch_to_ns(value, unit) == expected  # type: ignore[arg-type]


def test_epoch_float_uses_shortest_repr_not_binary_noise() -> None:
    assert epoch_to_ns(1764772200.123, EpochUnit.SECONDS) == 1_764_772_200_123_000_000


@pytest.mark.parametrize("bad", [True, float("nan"), float("inf"), "abc", "NaN", None, [1]])
def test_epoch_to_ns_rejects_non_timestamps(bad: object) -> None:
    with pytest.raises(ContractViolationError):
        epoch_to_ns(bad, EpochUnit.SECONDS)  # type: ignore[arg-type]


def test_naive_datetime_is_refused() -> None:
    with pytest.raises(ContractViolationError):
        datetime_to_ns(datetime(2026, 12, 3, 14, 30))  # noqa: DTZ001 - deliberately naive


def test_aware_datetime_with_offset() -> None:
    paris = timezone(timedelta(hours=1))
    assert datetime_to_ns(datetime(2026, 12, 3, 15, 30, tzinfo=paris)) == datetime_to_ns(
        datetime(2026, 12, 3, 14, 30, tzinfo=UTC)
    )


# Hypothesis requires naive bounds; the generated values are UTC-aware via `timezones`.
_BOUNDS = {"min_value": datetime(2000, 1, 1), "max_value": datetime(2099, 12, 31)}  # noqa: DTZ001


@given(st.datetimes(**_BOUNDS, timezones=st.just(UTC)))
def test_datetime_roundtrip(dt: datetime) -> None:
    assert ns_to_datetime(datetime_to_ns(dt)) == dt


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2026-12-03T14:30:00Z", 1_796_308_200 * NS_PER_S),
        ("2026-12-03T14:30:00.123456789Z", 1_796_308_200_123_456_789),
        ("2026-12-03T14:30:00,5Z", 1_796_308_200_500_000_000),
        ("2026-12-03T09:30:00-05:00", 1_796_308_200 * NS_PER_S),
        ("2026-12-03T15:30:00+0100", 1_796_308_200 * NS_PER_S),
    ],
)
def test_parse_iso8601(text: str, expected: int) -> None:
    assert parse_iso8601_to_ns(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "2026-12-03T14:30:00",
        "2026-02-30T14:30:00Z",
        "03/12/2026 14:30",
        "2026-12-03T14:30:00.1234567890Z",
        "",
    ],
)
def test_parse_iso8601_rejects_ambiguous_or_invalid(text: str) -> None:
    with pytest.raises(ContractViolationError):
        parse_iso8601_to_ns(text)


@given(st.integers(min_value=946_684_800 * NS_PER_S, max_value=4_102_444_799 * NS_PER_S))
def test_format_parse_roundtrip_keeps_nanoseconds(ns: int) -> None:
    assert parse_iso8601_to_ns(format_ns_iso(ns)) == ns


@pytest.mark.parametrize(
    ("value", "unit"),
    [
        (1_764_772_200, EpochUnit.SECONDS),
        (1_764_772_200_123, EpochUnit.MILLISECONDS),
        (1_764_772_200_123_456, EpochUnit.MICROSECONDS),
        (1_764_772_200_123_456_789, EpochUnit.NANOSECONDS),
        (12, None),
        (-5, None),
        (True, None),
    ],
)
def test_suggest_epoch_unit_is_only_a_heuristic(value: int, unit: EpochUnit | None) -> None:
    assert suggest_epoch_unit(value) == unit


def test_zone_conversion_follows_dst() -> None:
    summer = datetime_to_ns(datetime(2026, 7, 1, 14, 30, tzinfo=UTC))
    winter = datetime_to_ns(datetime(2026, 12, 3, 14, 30, tzinfo=UTC))
    assert ns_to_zone(summer, "America/Chicago").utcoffset() == timedelta(hours=-5)
    assert ns_to_zone(winter, "America/Chicago").utcoffset() == timedelta(hours=-6)
    assert ns_to_zone(winter, "America/New_York").hour == 9
