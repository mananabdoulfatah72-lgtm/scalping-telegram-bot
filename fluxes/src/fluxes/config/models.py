"""Validated configuration models (one per YAML file, ``extra="forbid"`` catches typos).

Provider-specific facts (endpoints, authentication, limits, Rithmic system names) default to
``None``: they must come from official documentation and are never guessed.
"""

from __future__ import annotations

import itertools
import re
from decimal import Decimal
from typing import Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from fluxes.core.enums import DataMode
from fluxes.core.safety import FORBIDDEN_RITHMIC_PLANTS, PERMITTED_RITHMIC_PLANTS

_HHMM = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")


def check_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(
            f"unknown IANA time zone {value!r} (on Windows the tzdata package is required)"
        ) from exc
    return value


def check_hhmm(value: str | None) -> str | None:
    if value is not None and not _HHMM.match(value):
        raise ValueError(f"expected HH:MM (24h), got {value!r}")
    return value


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# =============================================================================== fluxes.yaml
class RuntimeSettings(Strict):
    data_mode: DataMode
    display_timezone: str

    @field_validator("display_timezone")
    @classmethod
    def _valid_tz(cls, value: str) -> str:
        return check_timezone(value)


class PathSettings(Strict):
    data_dir: str
    log_dir: str
    report_dir: str


class RawStorageSettings(Strict):
    rotation: Literal["hourly", "daily"]
    max_segment_mb: int = Field(gt=0, le=4096)
    fsync_every_records: int = Field(ge=1)
    fsync_every_seconds: float = Field(gt=0)
    compression_on_seal: Literal["zstd", "gzip", "none"]


class StorageSettings(Strict):
    raw: RawStorageSettings


class LoggingSettings(Strict):
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"]
    json_file: str
    max_bytes: int = Field(gt=0)
    backup_count: int = Field(ge=1)


class SessionCollectionSettings(Strict):
    """``fluxes seance``: one command for a whole session collection."""

    clock_reference_server: str | None = Field(default=None, pattern=r"^[A-Za-z0-9][A-Za-z0-9.-]{0,252}$")
    """Time server asked once (SNTP) before and after the session to MEASURE the PC clock offset;
    null = not measured. Nothing is ever corrected automatically."""
    grace_seconds: float = Field(default=300.0, ge=30.0, le=3600.0)
    """After the planned end (or Ctrl+C), how long a collection may take to seal its archive and
    print its report before it is stopped by force."""


class GeneralSettings(Strict):
    schema_version: Literal[1]
    runtime: RuntimeSettings
    paths: PathSettings
    storage: StorageSettings
    logging: LoggingSettings
    session_collection: SessionCollectionSettings = Field(default_factory=SessionCollectionSettings)


# =============================================================================== sources/federgex.yaml
class FederGexAuth(Strict):
    method: Literal["header", "query"] | None = None
    name: str | None = None
    scheme: str | None = None


class DocumentedRateLimit(Strict):
    """Limits published by the provider (null = unknown). Every documented value needs a source."""

    max_requests_per_minute: int | None = Field(default=None, gt=0)
    max_requests_per_minute_per_ip: int | None = Field(default=None, gt=0)
    burst_max_requests: int | None = Field(default=None, gt=0)
    burst_window_seconds: float | None = Field(default=None, gt=0)
    source: str | None = None

    @model_validator(mode="after")
    def _coherent(self) -> Self:
        if (self.burst_max_requests is None) != (self.burst_window_seconds is None):
            raise ValueError("burst_max_requests and burst_window_seconds go together")
        documented = (
            self.max_requests_per_minute,
            self.max_requests_per_minute_per_ip,
            self.burst_max_requests,
        )
        if any(value is not None for value in documented) and not self.source:
            raise ValueError("a documented rate limit must state its source")
        return self


class FederGexApi(Strict):
    base_url: str | None = None
    snapshot_path_template: str | None = None
    auth: FederGexAuth
    documented_rate_limit: DocumentedRateLimit

    @field_validator("base_url")
    @classmethod
    def _https_only(cls, value: str | None) -> str | None:
        if value is not None and not value.startswith("https://"):
            raise ValueError("base_url must use https:// (an API key never travels in clear text)")
        return value.rstrip("/") if value else value

    @field_validator("snapshot_path_template")
    @classmethod
    def _template(cls, value: str | None) -> str | None:
        if value is not None and ("{ticker}" not in value or not value.startswith("/")):
            raise ValueError("snapshot_path_template must start with '/' and contain {ticker}")
        return value


class FederGexChannels(Strict):
    priority: list[str]
    context: list[str]
    enabled: list[str]

    @model_validator(mode="after")
    def _enabled_known(self) -> Self:
        known = set(self.priority) | set(self.context)
        unknown = [c for c in self.enabled if c not in known]
        if unknown:
            raise ValueError(f"enabled channels {unknown} are not declared in priority/context")
        if not self.enabled or len(set(self.enabled)) != len(self.enabled):
            raise ValueError("enabled must be a non-empty list without duplicates")
        return self


class FederGexPolling(Strict):
    interval_seconds: float = Field(gt=0)
    min_interval_seconds: float = Field(ge=1.0)
    local_max_requests_per_minute: int = Field(gt=0)
    timeout_seconds: float = Field(gt=0)

    @model_validator(mode="after")
    def _interval_floor(self) -> Self:
        if self.interval_seconds < self.min_interval_seconds:
            raise ValueError("interval_seconds is below min_interval_seconds")
        return self


class RetrySettings(Strict):
    max_attempts: int = Field(ge=1, le=20)
    base_delay_seconds: float = Field(gt=0)
    max_delay_seconds: float = Field(gt=0)
    retry_on_status: list[int]

    @model_validator(mode="after")
    def _coherent(self) -> Self:
        if self.max_delay_seconds < self.base_delay_seconds:
            raise ValueError("max_delay_seconds < base_delay_seconds")
        bad = [s for s in self.retry_on_status if not 400 <= s <= 599 or s in (401, 403)]
        if bad:
            raise ValueError(f"cannot retry on {bad}: only 4xx/5xx, and never 401/403 (credentials)")
        return self


class FederGexFreshness(Strict):
    max_snapshot_age_seconds: float = Field(gt=0)
    frozen_after_seconds: float = Field(gt=0)
    """Content unchanged for longer than this, during the regular session, is FROZEN."""


class FederGexSettings(Strict):
    schema_version: Literal[1]
    api: FederGexApi
    channels: FederGexChannels
    polling: FederGexPolling
    retry: RetrySettings
    freshness: FederGexFreshness
    mapping_file: str = Field(pattern=r"^mappings/[A-Za-z0-9_.-]+\.yaml$")
    """Versioned raw -> canonical mapping, relative to the config directory."""

    def missing_api_fields(self) -> list[str]:
        fields = {
            "api.base_url": self.api.base_url,
            "api.snapshot_path_template": self.api.snapshot_path_template,
            "api.auth.method": self.api.auth.method,
            "api.auth.name": self.api.auth.name,
        }
        return [name for name, value in fields.items() if value is None]

    @property
    def api_configured(self) -> bool:
        return not self.missing_api_fields()

    @property
    def effective_max_requests_per_minute(self) -> int:
        """The tightest of the local cap and the documented per-key / per-IP limits."""
        limits = self.api.documented_rate_limit
        candidates = [self.polling.local_max_requests_per_minute]
        candidates += [
            value
            for value in (limits.max_requests_per_minute, limits.max_requests_per_minute_per_ip)
            if value is not None
        ]
        return min(candidates)


# =============================================================================== sources/rithmic.yaml
class RithmicIntegration(Strict):
    status: Literal["BLOCKED_PENDING_AUTHORIZATION", "AUTHORIZED_TEST_ONLY", "AUTHORIZED"]
    method: Literal["R_PROTOCOL_API", "R_API_PLUS", "APPROVED_PLATFORM_BRIDGE"] | None = None
    authorization_reference: str | None = None


class RithmicConnection(Strict):
    system_name: str | None = None
    gateway: str | None = None
    uri: str | None = None
    app_name: str | None = None
    app_version: str | None = None


class RithmicDepth(Strict):
    requested_levels: int = Field(ge=1, le=50)


class RithmicStorage(Strict):
    store_raw_events: bool
    storage_rights_reference: str | None = None

    @model_validator(mode="after")
    def _rights(self) -> Self:
        if self.store_raw_events and not self.storage_rights_reference:
            raise ValueError("store_raw_events requires storage_rights_reference (confirmed storage rights)")
        return self


class RithmicSettings(Strict):
    schema_version: Literal[1]
    integration: RithmicIntegration
    connection: RithmicConnection
    allowed_plants: list[str]
    instruments: list[str]
    streams: list[Literal["LAST_TRADE", "BEST_BID_OFFER", "DEPTH_BY_PRICE"]]
    depth: RithmicDepth
    storage: RithmicStorage

    @field_validator("allowed_plants")
    @classmethod
    def _market_data_only(cls, plants: list[str]) -> list[str]:
        forbidden = sorted(set(plants) & FORBIDDEN_RITHMIC_PLANTS)
        if forbidden:
            raise ValueError(f"{forbidden} forbidden: FLUXES has no order or account capability")
        unknown = sorted(set(plants) - PERMITTED_RITHMIC_PLANTS)
        if unknown:
            raise ValueError(f"unknown plants {unknown}; permitted: {sorted(PERMITTED_RITHMIC_PLANTS)}")
        return plants

    def connection_blockers(self) -> list[str]:
        """Every reason why FLUXES must not open a Rithmic connection now (empty = allowed)."""
        blockers: list[str] = []
        if self.integration.status == "BLOCKED_PENDING_AUTHORIZATION":
            blockers.append("integration.status is BLOCKED_PENDING_AUTHORIZATION")
        if self.integration.method is None:
            blockers.append("integration.method is not chosen")
        if not self.integration.authorization_reference:
            blockers.append("no written authorization reference (Apex + Rithmic)")
        for name in ("system_name", "gateway", "uri", "app_name", "app_version"):
            if getattr(self.connection, name) is None:
                blockers.append(f"connection.{name} is not configured")
        return blockers


# =============================================================================== sources/quantower.yaml
class QuantowerBridgeEndpoint(Strict):
    host: Literal["127.0.0.1"]
    """Loopback only: market data never leaves the PC through the bridge."""
    port: int = Field(ge=1024, le=65535)
    max_clients: int = Field(ge=1, le=16)
    max_line_bytes: int = Field(ge=64 * 1024, le=64 * 1024 * 1024)


class QuantowerDepth(Strict):
    requested_levels: int = Field(ge=1, le=50)


class QuantowerLiveness(Strict):
    heartbeat_timeout_seconds: float = Field(gt=1.0, le=60.0)


class QuantowerRecording(Strict):
    default_enabled: bool
    rights_reference: str | None = None
    batch_max_seconds: float = Field(gt=0, le=10)
    batch_max_bytes: int = Field(ge=4096, le=64 * 1024 * 1024)

    @model_validator(mode="after")
    def _rights_are_cited(self) -> Self:
        if self.default_enabled and not (self.rights_reference or "").strip():
            raise ValueError("default_enabled: true requires rights_reference (the storage rights decision)")
        return self


class QuantowerAcceptance(Strict):
    min_duration_seconds: float = Field(ge=10)
    max_market_data_gap_seconds: float = Field(gt=0)
    max_abs_clock_offset_ms: float = Field(gt=0)
    min_source_time_coverage: float = Field(gt=0, le=1)


class QuantowerSettings(Strict):
    schema_version: Literal[1]
    bridge: QuantowerBridgeEndpoint
    instruments: list[Literal["ES", "MES"]] = Field(min_length=1)
    depth: QuantowerDepth
    liveness: QuantowerLiveness
    recording: QuantowerRecording
    acceptance: QuantowerAcceptance


# =============================================================================== orderflow.yaml
class PerRoot(Strict):
    """One threshold per futures root, in contracts (an ES and an MES contract differ in size)."""

    ES: int = Field(ge=1)
    MES: int = Field(ge=1)

    def get(self, root: str) -> int:
        if root == "ES":
            return self.ES
        if root == "MES":
            return self.MES
        raise ValueError(f"no order-flow threshold for the root {root!r} (ES or MES)")


class BookFlowAnalysis(Strict):
    near_best_ticks: int = Field(ge=1, le=100)


class ImbalanceAnalysis(Strict):
    ratio: float = Field(gt=1)
    min_volume: PerRoot
    stacked_min_levels: int = Field(ge=2, le=50)


class UnfinishedAuctionAnalysis(Strict):
    min_volume_each_side: int = Field(ge=1)


class AbsorptionAnalysis(Strict):
    zone_ticks: int = Field(ge=1, le=20)
    volume_multiple: float = Field(gt=1)
    min_trades: int = Field(ge=1)
    min_rebound_ticks: int = Field(ge=1)
    continuation_bars: int = Field(ge=1, le=60)


class LiquidityAnalysis(Strict):
    withdrawal_multiple: float = Field(gt=1)
    withdrawal_min: PerRoot
    reconstitution_multiple: float = Field(ge=1)
    reconstitution_min: PerRoot
    reconstitution_reference_multiple: float = Field(gt=1)
    """An observed reconstitution becomes an event only when it is this multiple of the median of the
    previous complete book flows: in ES it is observed almost every bar."""


class DomAnalysis(Strict):
    """Displayed book: concentration, pressure, instability, exhaustion, fast changes, imbalance changes."""

    min_snapshots: int = Field(ge=2, le=100_000)
    concentration_multiple: float = Field(gt=1)
    concentration_min: PerRoot
    pressure_multiple: float = Field(gt=1)
    instability_multiple: float = Field(gt=1)
    exhaustion_fraction: float = Field(gt=0, lt=1)
    rapid_multiple: float = Field(gt=1)
    imbalance_change_multiple: float = Field(gt=1)


class MovesAnalysis(Strict):
    """Aggressive crossings of price levels, breakouts followed by a rejection, potential sweeps."""

    run_gap_ms: int = Field(ge=1, le=60_000)
    crossing_max_ms: int = Field(ge=1, le=60_000)
    crossing_min_ticks: int = Field(ge=2, le=500)
    range_bars: int = Field(ge=2, le=500)
    rejection_bars: int = Field(ge=1, le=60)
    sweep_return_bars: int = Field(ge=0, le=10)


class AccelerationAnalysis(Strict):
    window_seconds: int = Field(ge=1, le=59)
    multiple: float = Field(gt=1)
    dominance_ratio: float = Field(ge=1)


class DivergenceAnalysis(Strict):
    delta_multiple: float = Field(gt=0)


class ReactionAnalysis(Strict):
    """Delta without price progress (section 29 of the method); the depth imbalance of the displayed book
    without price reaction (section 30) reuses the threshold of the book pressure (dom.pressure_multiple)."""

    delta_multiple: float = Field(gt=0)


class ProfileAnalysis(Strict):
    min_bars: int = Field(ge=1, le=5_000)
    high_multiple: float = Field(gt=1)
    low_fraction: float = Field(gt=0, lt=1)
    min_width_ticks: int = Field(ge=1, le=200)


class OrderFlowAnalysisSettings(Strict):
    """Parameters of the order-flow analysis v1 (docs/formulas/orderflow_v1.md). Starting values,
    never statistically validated: only PROVISIONAL is accepted until a documented calibration."""

    schema_version: Literal[1]
    status: Literal["PROVISIONAL"]
    baseline_bars: int = Field(ge=5, le=500)
    book_flow: BookFlowAnalysis
    imbalance: ImbalanceAnalysis
    unfinished_auction: UnfinishedAuctionAnalysis
    absorption: AbsorptionAnalysis
    liquidity: LiquidityAnalysis
    dom: DomAnalysis
    moves: MovesAnalysis
    acceleration: AccelerationAnalysis
    divergence: DivergenceAnalysis
    reaction: ReactionAnalysis
    profile: ProfileAnalysis


# ======================================================================== market_structure.yaml
class VwapParameters(Strict):
    bands_sigma: tuple[float, ...] = Field(min_length=1, max_length=4)

    @field_validator("bands_sigma")
    @classmethod
    def _positive_increasing(cls, value: tuple[float, ...]) -> tuple[float, ...]:
        if any(v <= 0 for v in value) or list(value) != sorted(set(value)):
            raise ValueError("bands_sigma: positive values, increasing, without repetition")
        return value


class SwingParameters(Strict):
    pivot_bars: int = Field(ge=1, le=20)


class BreakoutParameters(Strict):
    confirm_bars: int = Field(ge=1, le=60)


class ConsolidationParameters(Strict):
    bars: int = Field(ge=3, le=240)
    max_range_ref: float = Field(gt=0, le=50)


class RangeExpansionParameters(Strict):
    bar_multiple: float = Field(gt=1, le=50)
    day_multiple: float = Field(gt=0, le=10)
    day_history: int = Field(ge=2, le=250)
    day_min_history: int = Field(ge=2, le=250)

    @model_validator(mode="after")
    def _history(self) -> RangeExpansionParameters:
        if self.day_min_history > self.day_history:
            raise ValueError("day_min_history must not exceed day_history")
        return self


class RegimeParameters(Strict):
    window_bars: int = Field(ge=5, le=500)
    directional_min_er: float = Field(gt=0, lt=1)
    rotational_max_er: float = Field(gt=0, lt=1)

    @model_validator(mode="after")
    def _ordered(self) -> RegimeParameters:
        if self.rotational_max_er >= self.directional_min_er:
            raise ValueError("rotational_max_er must stay below directional_min_er")
        return self


class MarketStructureSettings(Strict):
    """Parameters of the market-structure engine v1 (docs/formulas/market_structure_v1.md). Starting
    values, never statistically validated: only PROVISIONAL is accepted until a documented calibration."""

    schema_version: Literal[1]
    status: Literal["PROVISIONAL"]
    reference_bars: int = Field(ge=5, le=500)
    opening_range_minutes: tuple[int, ...] = Field(min_length=1, max_length=6)
    vwap: VwapParameters
    swings: SwingParameters
    breakout: BreakoutParameters
    consolidation: ConsolidationParameters
    range_expansion: RangeExpansionParameters
    regime: RegimeParameters

    @field_validator("opening_range_minutes")
    @classmethod
    def _windows(cls, value: tuple[int, ...]) -> tuple[int, ...]:
        if any(m <= 0 or m > 390 for m in value) or list(value) != sorted(set(value)):
            raise ValueError("opening_range_minutes: increasing minutes in 1..390, without repetition")
        return value


# ============================================================================== volatility.yaml
class VolatilityReference(Strict):
    """Where the features of a bar are ranked: the same time of day in previous sessions."""

    sessions: int = Field(ge=1, le=250)
    """Previous sessions of the same instrument (root) kept in the reference."""
    minutes: int = Field(ge=0, le=120)
    """Same time of day, +/- this many minutes, never across a boundary of a period of the day."""
    min_values: int = Field(ge=10, le=100_000)
    """Below this many reference values, the regime is UNDETERMINED."""
    min_sessions: int = Field(ge=1, le=250)
    """Periods of the day: below this many previous complete periods, no rank."""

    @model_validator(mode="after")
    def _sessions(self) -> Self:
        if self.min_sessions > self.sessions:
            raise ValueError("reference.min_sessions must not exceed reference.sessions")
        return self


class VolatilityQuantiles(Strict):
    """Cut points of the percentile rank of a feature among its reference values."""

    low: float = Field(gt=0, lt=1)
    high: float = Field(gt=0, lt=1)
    unusual_low: float = Field(gt=0, lt=1)
    unusual_high: float = Field(gt=0, lt=1)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if not self.unusual_low < self.low < self.high < self.unusual_high:
            raise ValueError("quantiles: unusual_low < low < high < unusual_high")
        return self


class DayPeriod(Strict):
    """An analytic period of the CME trading day (a convention, not an exchange rule)."""

    name: str = Field(pattern=r"^[A-Z][A-Z_]{1,29}$")
    start: str
    """HH:MM, in ``VolatilitySettings.timezone``."""
    end: str

    @field_validator("start", "end")
    @classmethod
    def _clock(cls, value: str) -> str:
        checked = check_hhmm(value)
        assert checked is not None  # noqa: S101 - a str in, a str out
        return checked


class VolatilitySettings(Strict):
    """Parameters of the volatility and market-regime engine v1 (docs/formulas/volatility_v1.md).
    Starting values, never statistically validated: only PROVISIONAL is accepted."""

    schema_version: Literal[1]
    status: Literal["PROVISIONAL"]
    short_bars: int = Field(ge=3, le=240)
    long_bars: int = Field(ge=5, le=1_000)
    reference: VolatilityReference
    quantiles: VolatilityQuantiles
    confirm_bars: int = Field(ge=1, le=60)
    timezone: str = Field(min_length=3)
    """Time zone of the period limits (America/New_York)."""
    periods: tuple[DayPeriod, ...] = Field(min_length=1, max_length=24)

    @field_validator("timezone")
    @classmethod
    def _zone(cls, value: str) -> str:
        return check_timezone(value)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.long_bars <= self.short_bars:
            raise ValueError("long_bars must exceed short_bars")
        names = [p.name for p in self.periods]
        if len(set(names)) != len(names):
            raise ValueError("periods: each name once")
        for before, after in itertools.pairwise(self.periods):
            if before.end != after.start:
                raise ValueError(f"periods: {before.name} must end where {after.name} starts")
        if any(p.start == p.end for p in self.periods):
            raise ValueError("periods: a period cannot be empty")
        return self


# ================================================================================= options.yaml
class OptionsReference(Strict):
    """Previous sessions of a channel used to rank a measure (same minutes of the regular session)."""

    sessions: int = Field(ge=1, le=250)
    minutes: int = Field(ge=0, le=120)
    """Same minute of the regular session, +/- this many minutes."""
    min_values: int = Field(ge=10, le=100_000)
    """Below this many reference values, the label is UNDETERMINED."""


class OptionsQuantiles(Strict):
    """Cut points of the percentile rank of a measure among its reference values."""

    significant: float = Field(gt=0.5, lt=1)
    """A change is significant when the rank of its size reaches this value."""
    unusual_low: float = Field(gt=0, lt=0.5)
    unusual_high: float = Field(gt=0.5, lt=1)


class OptionsSettings(Strict):
    """Parameters of the options engines v1 (spec 4.1 to 4.3, docs/formulas/options_v1.md). Starting
    values, never statistically validated: only PROVISIONAL is accepted."""

    schema_version: Literal[1]
    status: Literal["PROVISIONAL"]
    context_channel: str = Field(pattern=r"^[A-Z]{2,6}$")
    """Channel whose context goes with every ES observation of the joint replay."""
    horizons_minutes: tuple[int, ...] = Field(min_length=1, max_length=6)
    since_open: bool
    reference: OptionsReference
    quantiles: OptionsQuantiles
    confirm_snapshots: int = Field(ge=1, le=60)
    concentration_strikes: int = Field(ge=1, le=20)
    near_level_strikes: int = Field(ge=1, le=20)
    add_share_minutes: int = Field(ge=1, le=60)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        horizons = list(self.horizons_minutes)
        if horizons != sorted(set(horizons)) or any(not 1 <= h <= 120 for h in horizons):
            raise ValueError("horizons_minutes: increasing values in 1..120, without repetition")
        return self


# =========================================================================== cross_market.yaml
class CrossMarketSettings(Strict):
    """Parameters of the cross-market engine v1 (spec 4.7, docs/formulas/cross_market_v1.md). Starting
    values, never statistically validated: only PROVISIONAL is accepted."""

    schema_version: Literal[1]
    status: Literal["PROVISIONAL"]
    context_channel: str = Field(pattern=r"^[A-Z]{2,6}$")
    """Channel whose levels, mapped onto ES, go with every ES observation of the joint replay."""
    lag_seconds: float = Field(ge=-10.0, le=10.0)
    """The ES price is taken at (provider snapshot time - lag); never adjusted by FLUXES itself."""
    es_max_age_seconds: float = Field(gt=0.0, le=30.0)
    window_minutes: int = Field(ge=1, le=60)
    quantile: float = Field(gt=0.0, lt=0.5)
    """The ratio interval keeps the central 1 - 2q of the window's pairs; at least 1/q pairs needed."""
    lag_candidates_seconds: tuple[float, ...] = Field(min_length=1, max_length=41)
    """Lags whose basis dispersion is reported (diagnostic only, never applied)."""
    spy_spx_max_gap_seconds: float = Field(gt=0.0, le=10.0)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        lags = list(self.lag_candidates_seconds)
        if lags != sorted(set(lags)) or any(abs(lag) > 10.0 for lag in lags):
            raise ValueError("lag_candidates_seconds: increasing values in -10..10, without repetition")
        if self.lag_seconds not in lags:
            raise ValueError("lag_candidates_seconds must contain lag_seconds (the diagnostic compares them)")
        return self


# ========================================================================= contradictions.yaml
class ContradictionSettings(Strict):
    """Rules of the contradictions engine v1 (docs/formulas/contradictions_v1.md): written in advance,
    without weights, never statistically validated; only PROVISIONAL is accepted. The engine checks the
    dimensions and kinds against the engines' vocabularies."""

    schema_version: Literal[1]
    status: Literal["PROVISIONAL"]
    gamma_positif: dict[str, str] = Field(min_length=1)
    """Conditions of the fusion table that together make a positive gamma context (example 1 of chapter 6)."""
    expansion_directionnelle: dict[str, str] = Field(min_length=1)
    """Conditions that together make a strong directional expansion."""
    alignement: dict[str, dict[str, Literal["HAUSSE", "BAISSE"]]] = Field(min_length=1)
    """Per kind of event (``source/GENRE``) or per condition: the price move each sens or value is supposed
    to go with. A research hypothesis per kind, never a universal relation; absent kinds point nowhere."""

    @model_validator(mode="after")
    def _filled(self) -> Self:
        empty = sorted(key for key, sens in self.alignement.items() if not sens)
        if empty:
            raise ValueError(f"alignement : aucun sens pour {', '.join(empty)}")
        return self


# ========================================================================== configurations.yaml
class ConfigurationSettings(Strict):
    """Evaluation of the configurations A to F (docs/formulas/configurations_v1.md): statistical conventions
    fixed before any evaluation, never adjusted on results; only PROVISIONAL is accepted."""

    schema_version: Literal[1]
    status: Literal["PROVISIONAL"]
    specs_dir: str = Field(min_length=1)
    """Folder of the research specs, ``<ID>/v<N>.yaml`` (versioned in Git: they hold rules, no data)."""
    alpha: float = Field(gt=0.0, le=0.1)
    """Level of the one-sided test, after Holm's correction over every judged horizon of every spec."""
    replicates: int = Field(ge=999, le=100_000)
    seed: int = Field(ge=0)
    confidence: float = Field(ge=0.8, lt=1.0)
    min_evaluation_days: int = Field(ge=5)
    max_evaluation_days: int = Field(le=250)
    min_trades: int = Field(ge=10)
    """Positions taken in the judged sessions, at least."""
    min_trade_days: int = Field(ge=3)
    """Distinct sessions with a position, at least: the bootstrap resamples days."""
    min_compared: int = Field(ge=10)
    """Positions of each comparison group (without context, control), at least."""
    max_judged_horizons: int = Field(ge=1, le=4)
    """Horizons judged per spec: each one is a test, all of them corrected together."""
    max_window_bars: int = Field(ge=1, le=30)
    ok_bars_only: bool
    """Only bars of quality OK give a position (their data on time and complete)."""

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.min_evaluation_days > self.max_evaluation_days:
            raise ValueError("min_evaluation_days ne peut dépasser max_evaluation_days")
        if self.min_trade_days > self.min_evaluation_days:
            raise ValueError("min_trade_days ne peut dépasser min_evaluation_days")
        return self


# ============================================================================ confluences.yaml
class ConfluenceSettings(Strict):
    """Protocol of comparison of the frozen confluences (docs/formulas/confluences_v1.md). Statistical
    conventions fixed before any evaluation, never adjusted on results: only PROVISIONAL is accepted."""

    schema_version: Literal[1]
    status: Literal["PROVISIONAL"]
    alpha: float = Field(gt=0.0, le=0.1)
    """Level of the one-sided test, after Holm's correction over every frozen confluence."""
    replicates: int = Field(ge=999, le=100_000)
    """Bootstrap draws (by day)."""
    seed: int = Field(ge=0)
    confidence: float = Field(ge=0.8, lt=1.0)
    """Of the interval of the mean net result of the confluence."""
    default_evaluation_days: int
    """Sessions after the freeze on which a confluence is judged, when its file does not say."""
    min_evaluation_days: int = Field(ge=5)
    max_evaluation_days: int = Field(le=250)
    min_present: int = Field(ge=10)
    """Bars where the confluence holds, at least, in its sessions of evaluation."""
    min_present_days: int = Field(ge=3)
    """Distinct sessions where it holds, at least: the bootstrap resamples days."""
    min_compared: int = Field(ge=10)
    """Bars of each comparison group, at least."""
    ok_bars_only: bool
    """Only bars of quality OK (their data on time and complete) are evaluated."""
    candidates_file: str = Field(min_length=1)
    register_file: str = Field(min_length=1)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if not self.min_evaluation_days <= self.default_evaluation_days <= self.max_evaluation_days:
            raise ValueError("default_evaluation_days entre min_evaluation_days et max_evaluation_days")
        if self.min_present_days > self.min_evaluation_days:
            raise ValueError("min_present_days ne peut dépasser min_evaluation_days")
        return self


# ============================================================================== decouverte.yaml
class DescriptiveSettings(Strict):
    """Descriptive exploration (fluxes decouverte decrire, docs/formulas/decouverte_v1.md §10): every
    session read, NOTHING validated, nothing written to the library. Its thresholds only say what is large
    enough to be described; they never validate anything and never replace the search's."""

    horizons: tuple[str, ...] = Field(min_length=1)
    """Horizons of the search, the regimes, the walk-forward and the models (fewer comparisons)."""
    event_horizons: tuple[str, ...] = Field(min_length=1)
    """Horizons of the event studies (every one the tables have, the end of the session included)."""
    regimes: tuple[str, ...] = Field(min_length=1)
    """Dimensions of state in which each event is described (the regimes of the laboratory)."""
    promising_score: float = Field(ge=1.0, le=10.0)
    """A hypothesis is called promising (exploratory) only with at least this score (difference over its
    error clustered by session), with the other conditions of docs/formulas/laboratoire_v1.md."""
    stable_share: float = Field(ge=0.5, le=1.0)
    """...and better than without it on at least this share of the sessions compared."""
    min_present: int = Field(ge=5)
    min_present_days: int = Field(ge=1)
    min_compared: int = Field(ge=5)
    max_candidates: int = Field(ge=1, le=100)
    """Combinations shown, at most (the best scores, near duplicates left out)."""
    placebo_draws: int = Field(ge=0, le=200)
    """Draws of the placebo: the results shifted in time within each session, the conditions kept."""
    min_dependency_bars: int = Field(ge=10)
    """Bars where two literals are both known, at least, to give their correlation."""
    top: int = Field(ge=1, le=100)
    """Lines of each ranking in the report (the CSV files hold every line)."""


class DiscoverySettings(Strict):
    """Discovery engine v1 (docs/formulas/decouverte_v1.md): search of new confluences on the fusion tables,
    the sessions of exploration and of validation kept apart, the test on the sessions after a freeze.
    Conventions fixed before any run, never adjusted on results: only PROVISIONAL is accepted."""

    schema_version: Literal[1]
    status: Literal["PROVISIONAL"]
    instrument: str = Field(min_length=1)
    """Root whose rows give the literals and the moves (ES: its order flow is the deepest)."""
    position: str = Field(min_length=1)
    """Root of the position whose results are judged (MES: the contract traded), on the same grid of ticks:
    its commission, slippage and the risk stop of the risk policy (docs/formulas/decouverte_v1.md §4)."""
    max_conditions: int = Field(ge=1, le=2)
    """Literals of a rule, at most (v1: 1 or 2; the number of hypotheses explodes beyond)."""
    exploration_share: float = Field(gt=0.2, lt=0.9)
    """Share of the sessions, the oldest, searched; the most recent ones validate."""
    embargo_days: int = Field(ge=0, le=10)
    """Sessions left out between exploration and validation."""
    min_exploration_days: int = Field(ge=3)
    min_validation_days: int = Field(ge=5)
    min_present: int = Field(ge=10)
    """Bars where a rule holds, at least, in a block (exploration or validation)."""
    min_present_days: int = Field(ge=3)
    min_compared: int = Field(ge=10)
    """Bars of each comparison group (absent, each literal left out), at least."""
    max_candidates: int = Field(ge=1, le=100)
    """Rules sent from the exploration to the validation (Holm's correction over this number)."""
    max_overlap: float = Field(gt=0.0, le=1.0)
    """Two rules kept for one side and horizon share at most this part of their bars (Jaccard)."""
    alpha: float = Field(gt=0.0, le=0.1)
    replicates: int = Field(ge=999, le=100_000)
    seed: int = Field(ge=0)
    confidence: float = Field(ge=0.8, lt=1.0)
    prospective_days: int = Field(ge=5, le=250)
    """Sessions after its freeze on which a validated candidate is judged again (fluxes confluences)."""
    ok_bars_only: bool
    library_dir: str = Field(min_length=1)
    descriptive: DescriptiveSettings

    def search_conventions(self) -> dict[str, object]:
        """What a run of the search depends on (the descriptive section, which never validates, left out)."""
        return self.model_dump(mode="json", exclude={"descriptive"})

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.min_present_days > min(self.min_exploration_days, self.min_validation_days):
            raise ValueError("min_present_days ne peut dépasser min_exploration_days ni min_validation_days")
        return self


# =============================================================================== horizons.yaml
class HorizonFamily(Strict):
    """One family of holding horizons (spec 5.1 to 5.3)."""

    label: str = Field(min_length=1, max_length=40)
    seconds: tuple[int, ...] = ()
    """Fixed holding times, in seconds from the entry."""
    to_session_end: bool = False
    """Also held until the end of the regular session (never overnight)."""

    @model_validator(mode="after")
    def _some_horizon(self) -> Self:
        if not self.seconds and not self.to_session_end:
            raise ValueError("a family needs seconds, to_session_end, or both")
        if any(s <= 0 or s > 23_400 for s in self.seconds) or list(self.seconds) != sorted(set(self.seconds)):
            raise ValueError(
                "seconds: increasing values in 1..23400 (one regular session), without repetition"
            )
        return self


class HorizonSettings(Strict):
    """Measurement grid of the future results (docs/formulas/resultats_futurs_v1.md): never a decision
    threshold. The same cost model applies to every horizon (spec 5.4)."""

    schema_version: Literal[1]
    status: Literal["PROVISIONAL"]
    reaction_seconds: float = Field(ge=0.0, le=600.0)
    """Assumed time between the moment the information is known and the entry (manual execution)."""
    order_type: Literal["market", "stop"]
    """A limit order would need a fill-probability model: refused."""
    families: dict[Literal["A", "B", "C"], HorizonFamily] = Field(min_length=1)


# =============================================================================== quality.yaml
class FederGexSnapshotQuality(Strict):
    max_age_seconds: float = Field(gt=0)
    max_receive_gap_seconds: float = Field(gt=0)


class RithmicConnectionQuality(Strict):
    max_heartbeat_silence_seconds: float = Field(gt=0)


class RithmicMarketDataQuality(Strict):
    max_silence_seconds_rth: float = Field(gt=0)
    max_silence_seconds_overnight: float = Field(gt=0)
    max_excess_delay_ms: float = Field(gt=0)
    delay_window_seconds: float = Field(gt=0)


class QualityFeeds(Strict):
    federgex_snapshot: FederGexSnapshotQuality
    rithmic_connection: RithmicConnectionQuality
    rithmic_market_data: RithmicMarketDataQuality


class ClockQuality(Strict):
    max_abs_skew_ms: float = Field(gt=0)
    max_latency_p95_ms: float = Field(gt=0)


class CrossMarketQuality(Strict):
    max_basis_uncertainty_ticks: float = Field(gt=0)


class QualitySettings(Strict):
    schema_version: Literal[1]
    status: Literal["PROVISIONAL", "CALIBRATED"]
    feeds: QualityFeeds
    clock: ClockQuality
    cross_market: CrossMarketQuality


# =============================================================================== costs.yaml
class CostModelSettings(Strict):
    status: Literal["INCOMPLETE", "COMPLETE"]
    commission_round_turn_usd: dict[str, Decimal | None]
    slippage_ticks_per_side: dict[Literal["market", "stop", "limit"], Decimal]
    slippage_status: Literal["ASSUMPTION_TO_CALIBRATE", "CALIBRATED"]

    def missing(self) -> list[str]:
        return [
            f"commission_round_turn_usd.{k}" for k, v in self.commission_round_turn_usd.items() if v is None
        ]

    @model_validator(mode="after")
    def _status_matches(self) -> Self:
        if self.status == "COMPLETE" and self.missing():
            raise ValueError(f"status COMPLETE but {self.missing()} are null")
        if any(v < 0 for v in self.slippage_ticks_per_side.values()):
            raise ValueError("slippage cannot be negative")
        return self


class CostSettings(Strict):
    schema_version: Literal[1]
    reference_model: str
    models: dict[str, CostModelSettings]

    @model_validator(mode="after")
    def _reference_exists(self) -> Self:
        if self.reference_model not in self.models:
            raise ValueError(f"reference_model {self.reference_model!r} is not defined in models")
        return self


# =============================================================================== sessions.yaml
class WeekPoint(Strict):
    day: Literal["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"]
    time: str

    @field_validator("time")
    @classmethod
    def _valid_time(cls, value: str) -> str | None:
        return check_hhmm(value)


class TimeRange(Strict):
    start: str
    end: str

    @field_validator("start", "end")
    @classmethod
    def _valid_times(cls, value: str) -> str | None:
        return check_hhmm(value)


class CmeSessions(Strict):
    timezone: str
    week_open: WeekPoint
    week_close: WeekPoint
    daily_maintenance: TimeRange
    segments: dict[str, TimeRange]

    @field_validator("timezone")
    @classmethod
    def _valid_tz(cls, value: str) -> str:
        return check_timezone(value)


class UsCashSessions(Strict):
    timezone: str
    regular_session: TimeRange

    @field_validator("timezone")
    @classmethod
    def _valid_tz(cls, value: str) -> str:
        return check_timezone(value)


class HolidayCalendar(Strict):
    source: str | None = None


class SessionsSettings(Strict):
    schema_version: Literal[1]
    verified: bool
    reference: str
    cme_equity_index_futures: CmeSessions
    us_cash_equities: UsCashSessions
    holiday_calendar: HolidayCalendar
