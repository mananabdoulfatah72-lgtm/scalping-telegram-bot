"""Time conventions (see docs/02_contrats_de_donnees.md, section "Temps").

* Every internal timestamp is an ``int`` number of nanoseconds since the Unix epoch, UTC.
* Naive datetimes (without time zone) are refused everywhere.
* Epoch numbers coming from a provider are converted ONLY with an explicit unit.
  :func:`suggest_epoch_unit` exists for discovery reports and is never used to normalise data.
* The wall clock is read only by the runtime clock and by ingestion (receipt timestamps).
  Analytical engines receive time from events; tests/safety enforces this.
"""

from __future__ import annotations

import math
import re
from datetime import UTC, datetime, timedelta, timezone
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from enum import StrEnum
from typing import Final
from zoneinfo import ZoneInfo

from fluxes.core.errors import ContractViolationError

NS_PER_US: Final = 1_000
NS_PER_MS: Final = 1_000_000
NS_PER_S: Final = 1_000_000_000

_EPOCH: Final = datetime(1970, 1, 1, tzinfo=UTC)


class EpochUnit(StrEnum):
    SECONDS = "s"
    MILLISECONDS = "ms"
    MICROSECONDS = "us"
    NANOSECONDS = "ns"


_FACTOR: Final[dict[EpochUnit, int]] = {
    EpochUnit.SECONDS: NS_PER_S,
    EpochUnit.MILLISECONDS: NS_PER_MS,
    EpochUnit.MICROSECONDS: NS_PER_US,
    EpochUnit.NANOSECONDS: 1,
}

# Plausibility window used only by suggest_epoch_unit(): 2000-01-01 .. 2100-01-01.
_PLAUSIBLE_MIN_S: Final = 946_684_800
_PLAUSIBLE_MAX_S: Final = 4_102_444_800


def epoch_to_ns(value: int | float | str | Decimal, unit: EpochUnit) -> int:
    """Convert an epoch number expressed in ``unit`` to integer nanoseconds.

    Integers and decimal strings are converted exactly. Floats are converted through their
    shortest round-trip representation, so ``1733250000.123`` gives ``...123000000`` and not
    a binary-rounding artefact. Sub-nanosecond remainders are rounded half-to-even.
    """
    factor = _FACTOR[EpochUnit(unit)]
    if isinstance(value, bool):
        raise ContractViolationError("a boolean is not an epoch timestamp")
    if isinstance(value, int):
        return value * factor
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ContractViolationError(f"non-finite epoch value: {value!r}")
        dec = Decimal(repr(value))
    elif isinstance(value, Decimal):
        dec = value
    elif isinstance(value, str):
        try:
            dec = Decimal(value.strip())
        except InvalidOperation as exc:
            raise ContractViolationError(f"not a decimal epoch value: {value!r}") from exc
    else:
        raise ContractViolationError(f"unsupported epoch type: {type(value).__name__}")
    if not dec.is_finite():
        raise ContractViolationError(f"non-finite epoch value: {value!r}")
    return int((dec * factor).to_integral_value(rounding=ROUND_HALF_EVEN))


def datetime_to_ns(dt: datetime) -> int:
    """Exact conversion of an AWARE datetime to UTC epoch nanoseconds (microsecond resolution)."""
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ContractViolationError("naive datetime refused: a time zone is mandatory")
    delta = dt - _EPOCH
    return (delta.days * 86_400 + delta.seconds) * NS_PER_S + delta.microseconds * NS_PER_US


def ns_to_datetime(ns: int) -> datetime:
    """UTC datetime for ``ns``. Python datetimes stop at microseconds: sub-us digits are floored."""
    return _EPOCH + timedelta(microseconds=ns // NS_PER_US)


def ns_to_zone(ns: int, tz_name: str) -> datetime:
    """Aware datetime in the IANA zone ``tz_name`` (e.g. America/Chicago)."""
    return ns_to_datetime(ns).astimezone(ZoneInfo(tz_name))


_ISO_RE: Final = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})[T ](?P<time>\d{2}:\d{2}:\d{2})"
    r"(?:[.,](?P<frac>\d{1,9}))?"
    r"(?P<tz>Z|z|[+-]\d{2}:?\d{2})$"
)


def parse_iso8601_to_ns(text: str) -> int:
    """Strict ISO-8601 parser keeping up to 9 fractional digits. A UTC offset is mandatory."""
    match = _ISO_RE.match(text.strip())
    if match is None:
        raise ContractViolationError(f"not a strict ISO-8601 timestamp with explicit offset: {text!r}")
    tz_text = match["tz"]
    if tz_text in ("Z", "z"):
        tz = UTC
    else:
        sign = 1 if tz_text[0] == "+" else -1
        digits = tz_text[1:].replace(":", "")
        offset = timedelta(hours=int(digits[:2]), minutes=int(digits[2:]))
        tz = timezone(sign * offset)
    try:
        base = datetime.fromisoformat(f"{match['date']}T{match['time']}").replace(tzinfo=tz)
    except ValueError as exc:
        raise ContractViolationError(f"invalid calendar date/time: {text!r}") from exc
    frac = match["frac"] or ""
    frac_ns = int(frac.ljust(9, "0")) if frac else 0
    return datetime_to_ns(base) + frac_ns


def format_ns_iso(ns: int) -> str:
    """ISO-8601 UTC representation with 9 fractional digits, e.g. 2026-12-03T14:30:00.000000001Z."""
    seconds, frac = divmod(ns, NS_PER_S)
    whole = (_EPOCH + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%S")
    return f"{whole}.{frac:09d}Z"


def suggest_epoch_unit(value: int | float) -> EpochUnit | None:
    """Heuristic guess of an epoch unit from its magnitude (2000-2100 window).

    FOR DISCOVERY REPORTS ONLY. The answer is a suggestion that a human must confirm
    against provider documentation; normalisation code never calls this function.
    """
    if isinstance(value, bool) or not math.isfinite(value) or value <= 0:
        return None
    for unit, factor in (
        (EpochUnit.SECONDS, 1),
        (EpochUnit.MILLISECONDS, 1_000),
        (EpochUnit.MICROSECONDS, 1_000_000),
        (EpochUnit.NANOSECONDS, 1_000_000_000),
    ):
        if _PLAUSIBLE_MIN_S * factor <= value <= _PLAUSIBLE_MAX_S * factor:
            return unit
    return None
