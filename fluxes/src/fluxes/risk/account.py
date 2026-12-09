"""Account state and trailing liquidation threshold (spec 11: trailing drawdown tracker).

Every rule comes from the risk policy (config/risk/<policy>.yaml, ``AccountRules``): no provider rule is
written here. The threshold follows the highest balance reached, ``trailing_drawdown_usd`` below it, and
stops rising at ``trailing_threshold_cap_usd`` when the product has one (it is the THRESHOLD that stops,
not the balance). With ``INTRADAY_UNREALIZED`` the highest balance includes the unrealized gains reached
while in position; with ``END_OF_DAY`` only the balances at the end of each trading day count.

FLUXES knows nothing of a real account unless you type it: an :class:`AccountSnapshot` holds what you
gave, None where you gave nothing, and the checks that need a missing value say so instead of guessing
(spec 8). The :class:`AccountTracker` is a VIRTUAL account (shadow mode): it starts at the policy's
starting balance and follows only the virtual positions it is told about. Pure: no clock is read.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from types import MappingProxyType
from typing import Final

from fluxes.config.risk_policy import AccountRules
from fluxes.core.errors import ConfigurationError, ContractViolationError

ZERO: Final = Decimal(0)


def liquidation_threshold(rules: AccountRules, peak_balance_usd: Decimal) -> Decimal | None:
    """The liquidation threshold for the highest balance reached so far (see the module docstring for
    what that balance includes). None when the policy lacks the starting balance or the drawdown."""
    start, drawdown = rules.starting_balance_usd, rules.trailing_drawdown_usd
    if start is None or drawdown is None:
        return None
    threshold = max(start, peak_balance_usd) - drawdown
    cap = rules.trailing_threshold_cap_usd
    if cap is not None and threshold > cap:
        threshold = cap
    return threshold


@dataclass(frozen=True, slots=True)
class AccountSnapshot:
    """What is known of the account when a plan is assessed. None: unknown (never filled in)."""

    balance_usd: Decimal | None
    """Balance of the closed positions."""
    peak_balance_usd: Decimal | None
    """Highest balance reached, unrealized gains in position included (INTRADAY_UNREALIZED), or the
    highest end-of-day balance (END_OF_DAY)."""
    day_pnl_usd: Decimal | None
    """Net result of the positions closed during the current trading day, all costs included."""
    consecutive_losses: int | None
    """Losing positions in a row during the current trading day."""
    open_contracts: Mapping[str, int] = field(default_factory=lambda: MappingProxyType({}))
    """Contracts held now, per root (ES, MES); empty: no position."""
    source: str = "saisie"
    """Where these values come from: ``saisie`` (typed by you) or the virtual account of a shadow run."""

    def __post_init__(self) -> None:
        if self.consecutive_losses is not None and self.consecutive_losses < 0:
            raise ContractViolationError("le nombre de pertes consécutives ne peut pas être négatif")
        if any(n < 0 for n in self.open_contracts.values()):
            raise ContractViolationError("un nombre de contrats détenus ne peut pas être négatif")
        object.__setattr__(self, "open_contracts", MappingProxyType(dict(self.open_contracts)))

    @property
    def effective_peak_usd(self) -> Decimal | None:
        """The highest balance, never below the current one (a peak is at least the balance)."""
        if self.peak_balance_usd is None:
            return self.balance_usd
        if self.balance_usd is None:
            return self.peak_balance_usd
        return max(self.peak_balance_usd, self.balance_usd)


class AccountTracker:
    """A virtual account for the shadow mode: the policy's starting balance, then the virtual positions
    it is told about. Day counters (result, losses in a row) restart with each trading day."""

    def __init__(self, rules: AccountRules, *, source: str) -> None:
        if rules.starting_balance_usd is None:
            raise ConfigurationError("politique de risque : solde de départ inconnu, aucun compte virtuel")
        self.rules = rules
        self.source = source
        self.balance: Decimal = rules.starting_balance_usd
        self.peak: Decimal = self.balance
        self.day: date | None = None
        self.day_pnl: Decimal = ZERO
        self.consecutive_losses = 0
        self.positions = 0

    def _roll(self, day: date) -> None:
        if self.day is not None and day < self.day:
            raise ContractViolationError(f"compte virtuel : journée {day} antérieure à {self.day}")
        if self.day != day:
            if self.rules.trailing_mode == "END_OF_DAY":
                self.peak = max(self.peak, self.balance)
            self.day, self.day_pnl, self.consecutive_losses = day, ZERO, 0

    def snapshot(self, day: date) -> AccountSnapshot:
        """The account as it stands at the start of a new position on ``day``."""
        self._roll(day)
        return AccountSnapshot(
            balance_usd=self.balance,
            peak_balance_usd=self.peak,
            day_pnl_usd=self.day_pnl,
            consecutive_losses=self.consecutive_losses,
            source=self.source,
        )

    def record(self, day: date, net_usd: Decimal, best_unrealized_usd: Decimal) -> None:
        """A closed virtual position: its net result (all costs included) and the best unrealized gain
        reached while it was open (>= 0, before costs), which may have raised the threshold."""
        if best_unrealized_usd < 0:
            raise ContractViolationError("le meilleur gain latent d'une position est positif ou nul")
        self._roll(day)
        if self.rules.trailing_mode != "END_OF_DAY":
            self.peak = max(self.peak, self.balance + best_unrealized_usd)
        self.balance += net_usd
        if self.rules.trailing_mode != "END_OF_DAY":
            self.peak = max(self.peak, self.balance)
        self.day_pnl += net_usd
        self.consecutive_losses = self.consecutive_losses + 1 if net_usd < 0 else 0
        self.positions += 1

    @property
    def threshold(self) -> Decimal | None:
        return liquidation_threshold(self.rules, self.peak)

    @property
    def breached(self) -> bool:
        """The balance reached the liquidation threshold: the evaluation would have failed."""
        threshold = self.threshold
        return threshold is not None and self.balance <= threshold
