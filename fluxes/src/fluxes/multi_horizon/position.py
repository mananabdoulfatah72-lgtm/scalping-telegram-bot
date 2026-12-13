"""The result of ONE position on a cell of the fusion table: one contract, entered where the cell enters
(first trade at least the reaction time after the bar is known, market order), out at the horizon or at the
risk stop.

Shared by the configurations A to F, the discovery engine and the confluences frozen under ``confluences_v2``:
one way to count a position everywhere. The move and the excursions in ticks are the cell's (ES and MES quote
the same index on the same 0.25 point grid); the commission, the slippage and the tick value are those of the
contract of the position. The order of the highs and lows inside the window is not known: when the largest
adverse excursion reaches the stop, the position is out at the stop (the pessimistic reading).
Pure: no clock, no file.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from fluxes.core.enums import Direction
from fluxes.core.errors import ContractViolationError
from fluxes.intelligence.fusion import FutureCell
from fluxes.multi_horizon.outcomes import CostAssumption, OutcomeStatus


def risk_stop_ticks(costs: CostAssumption, max_risk_usd: Decimal) -> int:
    """The widest stop, in ticks from the entry, whose loss after costs stays within ``max_risk_usd``."""
    ticks = int((max_risk_usd + costs.net_usd(0)) / costs.tick_value_usd)
    while ticks > 0 and costs.net_usd(-ticks) < -max_risk_usd:
        ticks -= 1
    if ticks < 1:
        raise ContractViolationError(f"risque de {max_risk_usd} $ inférieur aux coûts d'une position")
    return ticks


@dataclass(frozen=True, slots=True)
class Outcome:
    net: Decimal
    stopped: bool
    favourable: int
    """Largest favourable excursion of the window, ticks (MFE)."""
    adverse: int
    """Largest adverse excursion of the window, ticks (MAE)."""


def outcome(
    cell: FutureCell, direction: Direction, costs: CostAssumption, stop_ticks: int | None
) -> Outcome | None:
    """The result of one position on the cell of its horizon; None when the cell has no value."""
    if cell.status != OutcomeStatus.COMPLET.value:
        return None
    if cell.move_ticks is None or cell.up_ticks is None or cell.down_ticks is None:
        return None
    if direction is Direction.LONG:
        gain, favourable, adverse = cell.move_ticks, cell.up_ticks, cell.down_ticks
    elif direction is Direction.SHORT:
        gain, favourable, adverse = -cell.move_ticks, cell.down_ticks, cell.up_ticks
    else:
        raise ContractViolationError("une position est un achat ou une vente")
    if stop_ticks is not None and adverse >= stop_ticks:
        return Outcome(costs.net_usd(-stop_ticks), True, favourable, adverse)
    return Outcome(costs.net_usd(gain), False, favourable, adverse)
