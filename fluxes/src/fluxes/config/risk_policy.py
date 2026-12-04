"""Configurable account risk policy (e.g. an Apex 50K evaluation).

No Apex rule is written in code. Every number comes from config/risk/<policy>.yaml, filled
from the EXACT product rules and marked verified with its source and date. An incomplete
policy yields RISK_REJECTED; a complete but unverified one yields RISK_WARNING.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Final, Literal, Self

from pydantic import Field, field_validator, model_validator

from fluxes.config.models import Strict, check_hhmm, check_timezone
from fluxes.core.canonical import canonical_hash

TrailingMode = Literal["INTRADAY_UNREALIZED", "END_OF_DAY"]

NO_CUTOFF: Final = "NONE"
"""``session.no_new_trades_after`` value for an explicit decision: no internal cut-off time for new
positions, only ``flat_by`` (the provider's rule) applies. Different from null, which is undecided."""


class AccountRules(Strict):
    starting_balance_usd: Decimal | None = Field(default=None, gt=0)
    profit_target_usd: Decimal | None = Field(default=None, gt=0)
    min_trading_days: int | None = Field(default=None, ge=1)
    trailing_drawdown_usd: Decimal | None = Field(default=None, gt=0)
    trailing_mode: TrailingMode | None = None
    trailing_threshold_cap_usd: Decimal | None = Field(default=None, gt=0)
    """Level at which the trailing THRESHOLD (not the balance) stops rising, when the product has
    one (Apex Legacy, Rithmic evaluation: 53,000 on the 50K, reached after a 55,500 peak)."""
    provider_daily_loss_limit_usd: Decimal | None = Field(default=None, gt=0)
    max_contracts: dict[str, int | None]

    @field_validator("max_contracts")
    @classmethod
    def _positive(cls, value: dict[str, int | None]) -> dict[str, int | None]:
        bad = [k for k, v in value.items() if v is not None and v <= 0]
        if bad:
            raise ValueError(f"max_contracts must be positive for {bad}")
        return value

    @model_validator(mode="after")
    def _cap_above_start(self) -> Self:
        start, drawdown, cap = (
            self.starting_balance_usd,
            self.trailing_drawdown_usd,
            self.trailing_threshold_cap_usd,
        )
        if start is not None and drawdown is not None and cap is not None and cap <= start - drawdown:
            raise ValueError(
                "trailing_threshold_cap_usd must be above the starting threshold (balance - drawdown)"
            )
        return self


class InternalLimits(Strict):
    daily_loss_limit_usd: Decimal | None = Field(default=None, gt=0)
    max_risk_per_trade_usd: Decimal | None = Field(default=None, gt=0)
    max_consecutive_losses: int | None = Field(default=None, ge=1)
    """Losing positions in a row after which no new position is recommended, per trading day."""
    emergency_margin_usd: Decimal | None = Field(default=None, gt=0)
    """Alert when the distance between the balance and the liquidation threshold falls below it."""
    reward_risk_target: Decimal | None = Field(default=None, gt=0)
    """Target gain / risk of a position (2: aim at twice the risk). A target, not a filter."""
    daily_profit_target_usd: Decimal | None = Field(default=None, gt=0)
    """Daily gain reference. Informational: reaching it never blocks new positions."""
    losses_include_costs: bool | None = None
    """True: the loss limits are net of every cost. A plan's risk adds the round-turn commissions and
    the assumed slippage to the stop distance; a closed position counts its P&L net of commissions
    (its slippage is already in its fill prices). Null = undecided."""

    @model_validator(mode="after")
    def _one_loss_within_the_day(self) -> Self:
        risk, day = self.max_risk_per_trade_usd, self.daily_loss_limit_usd
        if risk is not None and day is not None and risk > day:
            raise ValueError("max_risk_per_trade_usd cannot exceed daily_loss_limit_usd")
        return self


class SessionLimits(Strict):
    timezone: str
    no_new_trades_after: str | None = None
    """Internal cut-off "HH:MM" for new positions, or NO_CUTOFF (decided: none); null = undecided."""
    flat_by: str | None = None

    @field_validator("timezone")
    @classmethod
    def _valid_tz(cls, value: str) -> str:
        return check_timezone(value)

    @field_validator("no_new_trades_after")
    @classmethod
    def _valid_cutoff(cls, value: str | None) -> str | None:
        return value if value == NO_CUTOFF else check_hhmm(value)

    @field_validator("flat_by")
    @classmethod
    def _valid_time(cls, value: str | None) -> str | None:
        return check_hhmm(value)

    @model_validator(mode="after")
    def _order(self) -> Self:
        cutoff = self.no_new_trades_after
        if cutoff is not None and cutoff != NO_CUTOFF and self.flat_by and cutoff >= self.flat_by:
            raise ValueError("no_new_trades_after must be earlier than flat_by")
        return self


class RiskPolicy(Strict):
    schema_version: Literal[1]
    policy_id: str = Field(min_length=1)
    product_reference: str | None = None
    verified: bool
    verified_on: date | None = None
    verified_source: str | None = None
    account: AccountRules
    internal_limits: InternalLimits
    session: SessionLimits

    def missing_fields(self) -> list[str]:
        """Required fields still null (undecided). An explicit NO_CUTOFF is a decision, not a gap.
        Product-dependent optional fields are not listed."""
        required: dict[str, object] = {
            "product_reference": self.product_reference,
            "account.starting_balance_usd": self.account.starting_balance_usd,
            "account.trailing_drawdown_usd": self.account.trailing_drawdown_usd,
            "account.trailing_mode": self.account.trailing_mode,
            "internal_limits.daily_loss_limit_usd": self.internal_limits.daily_loss_limit_usd,
            "internal_limits.max_risk_per_trade_usd": self.internal_limits.max_risk_per_trade_usd,
            "internal_limits.emergency_margin_usd": self.internal_limits.emergency_margin_usd,
            "internal_limits.losses_include_costs": self.internal_limits.losses_include_costs,
            "session.no_new_trades_after": self.session.no_new_trades_after,
            "session.flat_by": self.session.flat_by,
        }
        for instrument, limit in self.account.max_contracts.items():
            required[f"account.max_contracts.{instrument}"] = limit
        return [name for name, value in required.items() if value is None]

    @property
    def is_complete(self) -> bool:
        return not self.missing_fields()

    @model_validator(mode="after")
    def _verification_is_earned(self) -> Self:
        if self.verified:
            if not (self.verified_on and self.verified_source):
                raise ValueError("verified: true requires verified_on and verified_source")
            if self.missing_fields():
                raise ValueError(f"cannot be verified while fields are missing: {self.missing_fields()}")
        return self

    def policy_hash(self) -> str:
        """Stable hash recorded in every risk assessment (which rules were applied)."""
        return canonical_hash(self.model_dump(mode="json"))
