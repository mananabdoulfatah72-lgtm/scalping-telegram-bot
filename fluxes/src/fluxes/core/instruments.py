"""Instrument metadata and exact price <-> tick <-> dollar conversions.

Futures prices are represented internally as integer ticks (no floating-point price keys).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from typing import Any

from fluxes.core.enums import InstrumentKind
from fluxes.core.errors import ConfigurationError, OffTickPriceError, UnitError

_FLOAT_TICK_TOLERANCE = 1e-6  # in ticks; float prices farther than this from the grid are refused
_REQUIRED_FIELDS = (
    "kind",
    "exchange",
    "description",
    "currency",
    "exchange_timezone",
    "reference",
    "verification",
)


class SpecVerification(StrEnum):
    REFERENCE_CONFIG = "REFERENCE_CONFIG"
    """Reference value typed in config/instruments.yaml (published exchange specification)."""
    SOURCE_CONFIRMED = "SOURCE_CONFIRMED"
    """Cross-checked automatically against the data source's reference data."""


def _decimal(value: Any, field: str, root: str) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, float):
        raise ConfigurationError(
            f'{root}.{field}: write decimal values as strings in YAML (e.g. "0.25"), not floats'
        )
    try:
        dec = Decimal(str(value))
    except InvalidOperation as exc:
        raise ConfigurationError(f"{root}.{field}: not a decimal number: {value!r}") from exc
    if not dec.is_finite() or dec <= 0:
        raise ConfigurationError(f"{root}.{field}: must be a positive finite number, got {value!r}")
    return dec


@dataclass(frozen=True, slots=True)
class InstrumentSpec:
    root: str
    kind: InstrumentKind
    exchange: str
    description: str
    currency: str
    exchange_timezone: str
    reference: str
    verification: SpecVerification
    tick_size: Decimal | None = None
    tick_value_usd: Decimal | None = None
    point_value_usd: Decimal | None = None
    price_decimals: int | None = None
    contract_months: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.kind is InstrumentKind.FUTURE:
            if self.tick_size is None or self.tick_value_usd is None or self.point_value_usd is None:
                raise ConfigurationError(
                    f"{self.root}: a future needs tick_size, tick_value_usd and point_value_usd"
                )
            if self.tick_size * self.point_value_usd != self.tick_value_usd:
                raise ConfigurationError(
                    f"{self.root}: inconsistent spec, tick_size x point_value_usd "
                    f"({self.tick_size} x {self.point_value_usd}) != tick_value_usd ({self.tick_value_usd})"
                )
        else:
            if self.tick_size is not None or self.tick_value_usd is not None:
                raise ConfigurationError(f"{self.root}: tick fields are reserved for futures")
            if self.price_decimals is None or self.price_decimals < 0:
                raise ConfigurationError(f"{self.root}: price_decimals is required for {self.kind}")

    @classmethod
    def from_mapping(cls, root: str, data: Mapping[str, Any]) -> InstrumentSpec:
        missing = [name for name in _REQUIRED_FIELDS if data.get(name) in (None, "")]
        if missing:
            raise ConfigurationError(f"instrument {root}: missing fields {missing}")
        try:
            kind = InstrumentKind(data["kind"])
            verification = SpecVerification(data["verification"])
            return cls(
                root=root,
                kind=kind,
                exchange=str(data["exchange"]),
                description=str(data["description"]),
                currency=str(data["currency"]),
                exchange_timezone=str(data["exchange_timezone"]),
                reference=str(data["reference"]),
                verification=verification,
                tick_size=_decimal(data.get("tick_size"), "tick_size", root),
                tick_value_usd=_decimal(data.get("tick_value_usd"), "tick_value_usd", root),
                point_value_usd=_decimal(data.get("point_value_usd"), "point_value_usd", root),
                price_decimals=data.get("price_decimals"),
                contract_months=tuple(str(m) for m in data.get("contract_months", ())),
            )
        except KeyError as exc:
            raise ConfigurationError(f"instrument {root}: missing field {exc.args[0]!r}") from exc
        except ValueError as exc:
            raise ConfigurationError(f"instrument {root}: {exc}") from exc

    # ------------------------------------------------------------------ conversions
    def _require_tick_size(self) -> Decimal:
        if self.tick_size is None:
            raise UnitError(f"{self.root} has no tick grid ({self.kind})")
        return self.tick_size

    def price_to_ticks(self, price: float | int | str | Decimal) -> int:
        """Exact conversion of a price to an integer number of ticks; off-grid prices are refused."""
        tick = self._require_tick_size()
        if isinstance(price, bool):
            raise UnitError("a boolean is not a price")
        if isinstance(price, float):
            if not math.isfinite(price):
                raise UnitError(f"{self.root}: non-finite price {price!r}")
            quotient = price / float(tick)
            ticks = round(quotient)
            if abs(quotient - ticks) > _FLOAT_TICK_TOLERANCE:
                raise OffTickPriceError(f"{self.root}: price {price!r} is not a multiple of {tick}")
            return ticks
        try:
            dec = price if isinstance(price, Decimal) else Decimal(str(price))
        except InvalidOperation as exc:
            raise UnitError(f"{self.root}: not a price: {price!r}") from exc
        if not dec.is_finite():
            raise UnitError(f"{self.root}: non-finite price {price!r}")
        quotient_dec = dec / tick
        if quotient_dec != quotient_dec.to_integral_value():
            raise OffTickPriceError(f"{self.root}: price {price} is not a multiple of {tick}")
        return int(quotient_dec)

    def ticks_to_price(self, ticks: int) -> Decimal:
        return self._require_tick_size() * ticks

    def ticks_to_usd(self, ticks: int, contracts: int = 1) -> Decimal:
        """Dollar value of ``ticks`` for ``contracts`` contracts (gross, before costs)."""
        if self.tick_value_usd is None:
            raise UnitError(f"{self.root} has no tick value ({self.kind})")
        return self.tick_value_usd * ticks * contracts


def load_instruments(data: Mapping[str, Any]) -> dict[str, InstrumentSpec]:
    """Build the instrument registry from the parsed content of config/instruments.yaml."""
    instruments = data.get("instruments")
    if not isinstance(instruments, Mapping) or not instruments:
        raise ConfigurationError("instruments.yaml: 'instruments' mapping is missing or empty")
    return {str(root): InstrumentSpec.from_mapping(str(root), spec) for root, spec in instruments.items()}
