"""Closed vocabularies used across FLUXES.

Every value printed in a report, a log or a scenario comes from one of these enums, so
that the meaning of a label never drifts between modules.
"""

from __future__ import annotations

from enum import StrEnum


class Provenance(StrEnum):
    """Where a metric value comes from (specification section 2)."""

    SOURCE_PROVIDED = "SOURCE_PROVIDED"
    """Delivered as-is by the provider (FederGEX, Rithmic). FLUXES did not compute it."""
    INTERNALLY_CALCULATED = "INTERNALLY_CALCULATED"
    """Deterministic computation by FLUXES from identified inputs (documented formula)."""
    MODEL_ESTIMATED = "MODEL_ESTIMATED"
    """Estimate produced by a model (e.g. aggressor side inferred by a tick rule)."""
    UNAVAILABLE = "UNAVAILABLE"
    """The value does not exist in the inputs. It is never replaced by a guess."""
    INVALID = "INVALID"
    """A value existed but failed validation; it must not be used."""


class DataMode(StrEnum):
    """Nature of the data flowing through a process. Modes are never mixed."""

    LIVE = "LIVE"
    REPLAY = "REPLAY"
    SIMULATED = "SIMULATED"
    SYNTHETIC_TEST = "SYNTHETIC_TEST"
    """Hand-written unit-test fixtures. Refused by every production store."""


class Source(StrEnum):
    """Origin system of a record."""

    FEDERGEX = "FEDERGEX"
    RITHMIC = "RITHMIC"
    QUANTOWER = "QUANTOWER"
    """ES/MES market data from the Rithmic connection AS EXPOSED BY the Quantower platform API,
    serialized by the FLUXES data bridge. The bytes are produced by the bridge, not by Rithmic."""
    FLUXES = "FLUXES"
    """Values computed by FLUXES itself."""
    MANUAL = "MANUAL"
    """Values typed by the user (e.g. account state, fills)."""


class Horizon(StrEnum):
    """Holding-period families studied independently (specification section 5)."""

    SCALP = "SCALP"
    """Horizon A - seconds to a few minutes."""
    INTRADAY = "INTRADAY"
    """Horizon B - several minutes to several hours."""
    DAY = "DAY"
    """Horizon C - a large part of the US session, flat before the close (no overnight)."""


class EvidenceClass(StrEnum):
    """Classification of one piece of evidence relative to a hypothesis (section 6)."""

    SUPPORTING = "SUPPORTING"
    CONTRADICTING = "CONTRADICTING"
    NEUTRAL = "NEUTRAL"
    INSUFFICIENT = "INSUFFICIENT"
    INVALID = "INVALID"


class ScenarioStatus(StrEnum):
    """Possible outputs of the directional engine (section 7, plus RESEARCH_ONLY from 5.5)."""

    LONG_CANDIDATE = "LONG_CANDIDATE"
    SHORT_CANDIDATE = "SHORT_CANDIDATE"
    WATCH = "WATCH"
    WAIT = "WAIT"
    CONTRADICTORY = "CONTRADICTORY"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    NO_TRADE = "NO_TRADE"
    RESEARCH_ONLY = "RESEARCH_ONLY"


class Direction(StrEnum):
    LONG = "LONG"
    SHORT = "SHORT"
    NONE = "NONE"


class RiskVerdict(StrEnum):
    """Output of the independent risk controller (section 11). REJECTED always wins."""

    RISK_ACCEPTABLE = "RISK_ACCEPTABLE"
    RISK_WARNING = "RISK_WARNING"
    RISK_REJECTED = "RISK_REJECTED"


class QualityStatus(StrEnum):
    """Health of one feed or one derived feature (section 8)."""

    OK = "OK"
    DEGRADED = "DEGRADED"
    STALE = "STALE"
    INVALID = "INVALID"
    DISCONNECTED = "DISCONNECTED"
    UNKNOWN = "UNKNOWN"
    """No assessment yet. Treated as NOT usable (fail-closed)."""

    @property
    def usable(self) -> bool:
        """Only OK and DEGRADED data may feed an analysis; DEGRADED must be disclosed."""
        return self in (QualityStatus.OK, QualityStatus.DEGRADED)


class AggressorSide(StrEnum):
    """Side that crossed the spread on a trade. Its provenance is stored separately."""

    BUY = "BUY"
    SELL = "SELL"
    UNKNOWN = "UNKNOWN"


class BookSide(StrEnum):
    BID = "BID"
    ASK = "ASK"


class BookAction(StrEnum):
    NEW = "NEW"
    CHANGE = "CHANGE"
    DELETE = "DELETE"


class InstrumentKind(StrEnum):
    FUTURE = "FUTURE"
    INDEX = "INDEX"
    ETF = "ETF"


class AnalysisLayer(StrEnum):
    """The independent analytical engines (section 4) whose evidence is combined (section 6)."""

    OPTIONS = "OPTIONS"
    GAMMA_DYNAMICS = "GAMMA_DYNAMICS"
    GREEKS = "GREEKS"
    ORDER_FLOW = "ORDER_FLOW"
    DOM = "DOM"
    MARKET_STRUCTURE = "MARKET_STRUCTURE"
    VOLATILITY_REGIME = "VOLATILITY_REGIME"
    CROSS_MARKET = "CROSS_MARKET"
    DATA_QUALITY = "DATA_QUALITY"


class FieldVerification(StrEnum):
    """Verification state of an expected provider field (FederGEX field registry)."""

    DOCUMENTED_UNVERIFIED = "DOCUMENTED_UNVERIFIED"
    """Listed by documentation or by the specification, never observed in a real payload."""
    REPORTED_UNVERIFIED = "REPORTED_UNVERIFIED"
    """Announced by provider support but absent from the public documentation."""
    OBSERVED = "OBSERVED"
    """Seen in real payloads; meaning, unit or timestamp not (fully) stated by the provider."""
    CONFIRMED = "CONFIRMED"
    """Seen in real payloads AND meaning, unit and timestamp confirmed with a reference (for a
    provider-defined scale, the confirmation that it is one, never a monetary unit)."""
    ABSENT = "ABSENT"
    """Searched for in real payloads and not found."""


class ValidationStatus(StrEnum):
    """Life cycle of a versioned strategy configuration (sections 10 and 12)."""

    DRAFT = "DRAFT"
    IN_SAMPLE_TESTED = "IN_SAMPLE_TESTED"
    OUT_OF_SAMPLE_TESTED = "OUT_OF_SAMPLE_TESTED"
    VALIDATED = "VALIDATED"
    REJECTED = "REJECTED"
    RETIRED = "RETIRED"
