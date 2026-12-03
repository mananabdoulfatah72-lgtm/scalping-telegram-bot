"""Exception hierarchy.

Rule: an error is never swallowed to "keep going" with a fabricated value. Callers either
handle it explicitly (and record why) or let it propagate so dependent analyses stop.
"""

from __future__ import annotations


class FluxesError(Exception):
    """Base class of every FLUXES error."""


# ----------------------------------------------------------------- configuration
class ConfigurationError(FluxesError):
    """Configuration missing, invalid or not yet verified for the requested use."""


class SecretMissingError(ConfigurationError):
    """A required secret is not present in the environment."""


# ----------------------------------------------------------------- contracts
class ContractViolationError(FluxesError):
    """Data does not satisfy its declared contract."""


class SchemaError(ContractViolationError):
    """A payload does not match the expected (or confirmed) schema."""


class UnitError(ContractViolationError):
    """A value has an unexpected or undeclared unit."""


class OffTickPriceError(UnitError):
    """A futures price is not on the instrument tick grid."""


class DataModeError(ContractViolationError):
    """Attempt to mix data modes (e.g. SIMULATED data written to a LIVE store)."""


# ----------------------------------------------------------------- data quality
class DataQualityError(FluxesError):
    """Data is unusable for the requested computation."""


class StaleDataError(DataQualityError):
    """Data is older than the freshness rule allows."""


class SequenceError(DataQualityError):
    """Gap, duplicate or out-of-order event detected."""


# ----------------------------------------------------------------- ingestion
class SourceError(FluxesError):
    """Failure while talking to an external data source."""


class SourceNotConfiguredError(SourceError, ConfigurationError):
    """The source cannot be contacted because its official parameters are not configured."""


class AuthenticationError(SourceError):
    """Credentials rejected by the source (HTTP 401/403 or equivalent). Never retried."""


class RateLimitedError(SourceError):
    """The source asked us to slow down (HTTP 429)."""

    def __init__(self, message: str, retry_after_s: float | None) -> None:
        super().__init__(message)
        self.retry_after_s = retry_after_s


class SourceUnavailableError(SourceError):
    """Network failure, timeout or 5xx after all retries."""


# ----------------------------------------------------------------- storage
class StorageError(FluxesError):
    """Persistent storage failure."""


class IntegrityError(StorageError):
    """Stored data was modified or corrupted (hash mismatch, broken chain)."""


# ----------------------------------------------------------------- safety
class ForbiddenOperationError(FluxesError):
    """An operation that FLUXES must never perform was attempted (e.g. order routing)."""


class LookAheadError(FluxesError):
    """Replay code tried to read information from the future."""
