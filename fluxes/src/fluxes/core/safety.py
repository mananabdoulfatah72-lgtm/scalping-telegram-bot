"""Non-negotiable safety invariants shared by configuration validation and adapters.

FLUXES never routes orders. These constants define the only Rithmic infrastructure FLUXES
may ever talk to (market data and history) and the names that must never appear in an
outbound message. tests/safety scans the code base against them.
"""

from __future__ import annotations

from typing import Final

PERMITTED_RITHMIC_PLANTS: Final = frozenset({"TICKER_PLANT", "HISTORY_PLANT"})
"""Market data and historical data only."""

FORBIDDEN_RITHMIC_PLANTS: Final = frozenset({"ORDER_PLANT", "PNL_PLANT"})
"""Order routing and account PnL. Never connected (PnL is excluded too: account access)."""

FORBIDDEN_OUTBOUND_TERMS: Final = (
    "RequestNewOrder",
    "RequestModifyOrder",
    "RequestCancelOrder",
    "RequestCancelAllOrders",
    "RequestBracketOrder",
    "RequestOCOOrder",
    "RequestExitPosition",
    "RequestLinkOrders",
)
"""Order-related request names (R|Protocol vocabulary). The outbound guard is an ALLOWLIST,
so this list is a second, redundant line of defence used by static scans."""

FORBIDDEN_FUNCTION_NAMES: Final = (
    "place_order",
    "submit_order",
    "send_order",
    "new_order",
    "cancel_order",
    "modify_order",
    "flatten_position",
    "exit_position",
)
