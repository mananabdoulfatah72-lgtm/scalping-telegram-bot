"""Rithmic market-data gateway contract and deny-by-default outbound guard.

The gateway interface below has NO order method, by design: FLUXES needs only live market
data (TICKER_PLANT) and history (HISTORY_PLANT). Any future implementation must pass every
outbound message through :class:`OutboundGuard`, whose allowlist stays EMPTY until the exact
message names are recorded from Rithmic's official definitions (the dev kit is not public;
no name is guessed here). Order-related names are refused even if someone allowlists them.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from enum import StrEnum
from typing import Final, Protocol

from fluxes.contracts.market_data import MarketDataEvent
from fluxes.core.errors import ContractViolationError, ForbiddenOperationError
from fluxes.core.safety import FORBIDDEN_OUTBOUND_TERMS, FORBIDDEN_RITHMIC_PLANTS, PERMITTED_RITHMIC_PLANTS


class MarketDataStream(StrEnum):
    LAST_TRADE = "LAST_TRADE"
    BEST_BID_OFFER = "BEST_BID_OFFER"
    DEPTH_BY_PRICE = "DEPTH_BY_PRICE"


@dataclass(frozen=True, slots=True)
class GatewayCapabilities:
    """What a connected gateway REALLY delivers; unknowns stay None until observed."""

    plants: frozenset[str]
    streams: frozenset[MarketDataStream]
    max_depth_levels: int
    aggressor_side_provided: bool | None = None
    exchange_timestamps_provided: bool | None = None

    def __post_init__(self) -> None:
        if self.plants & FORBIDDEN_RITHMIC_PLANTS:
            raise ForbiddenOperationError(
                f"forbidden Rithmic plants {sorted(self.plants & FORBIDDEN_RITHMIC_PLANTS)}"
            )
        if not self.plants or not self.plants <= PERMITTED_RITHMIC_PLANTS:
            raise ContractViolationError(
                f"plants must be a non-empty subset of {sorted(PERMITTED_RITHMIC_PLANTS)}"
            )
        if self.max_depth_levels < 1:
            raise ContractViolationError("max_depth_levels must be >= 1")


class MarketDataGateway(Protocol):
    """Read-only market-data source. Implementations: Phase 3, after authorisation."""

    @property
    def capabilities(self) -> GatewayCapabilities: ...

    async def connect(self) -> None: ...

    async def subscribe(self, instrument: str, streams: frozenset[MarketDataStream]) -> None: ...

    def events(self) -> AsyncIterator[MarketDataEvent]: ...

    async def close(self) -> None: ...


_ORDER_TOKENS: Final = (*(term.lower() for term in FORBIDDEN_OUTBOUND_TERMS), "flatten")


def is_order_related(message_name: str) -> bool:
    lowered = message_name.lower()
    return any(token in lowered for token in _ORDER_TOKENS)


class OutboundGuard:
    """Every message FLUXES would send to Rithmic is checked here, BEFORE serialisation."""

    def __init__(self, allowed_messages: frozenset[str] = frozenset()) -> None:
        order_related = sorted(name for name in allowed_messages if is_order_related(name))
        if order_related:
            raise ForbiddenOperationError(f"order-related messages can never be allowlisted: {order_related}")
        self._allowed = allowed_messages

    def check(self, message_name: str, plant: str) -> None:
        if plant not in PERMITTED_RITHMIC_PLANTS:
            raise ForbiddenOperationError(f"plant {plant!r} is not permitted (market data and history only)")
        if is_order_related(message_name):
            raise ForbiddenOperationError(f"{message_name!r} is order-related: FLUXES never sends orders")
        if message_name not in self._allowed:
            raise ForbiddenOperationError(
                f"{message_name!r} is not in the outbound allowlist (filled only from Rithmic's official "
                "definitions, after written authorisation)"
            )
