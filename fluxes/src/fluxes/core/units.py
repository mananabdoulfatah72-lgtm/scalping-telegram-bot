"""Units attached to every metric value. A value without a declared unit is not usable."""

from __future__ import annotations

from enum import StrEnum


class Unit(StrEnum):
    INDEX_POINTS = "INDEX_POINTS"
    """Level of an index or of an index future, in index points."""
    PRICE_USD = "PRICE_USD"
    """Price of an ETF or a stock, in US dollars per share."""
    TICKS = "TICKS"
    USD = "USD"
    CONTRACTS = "CONTRACTS"
    SHARES = "SHARES"
    COUNT = "COUNT"
    PERCENT = "PERCENT"
    RATIO = "RATIO"
    SECONDS = "SECONDS"
    MILLISECONDS = "MILLISECONDS"
    NANOSECONDS = "NANOSECONDS"
    TIMESTAMP_NS = "TIMESTAMP_NS"
    """UTC epoch nanoseconds (FLUXES internal convention)."""
    BOOLEAN = "BOOLEAN"
    TEXT = "TEXT"
    PROVIDER_DEFINED = "PROVIDER_DEFINED"
    """Magnitude defined by the provider's undisclosed methodology (e.g. a proprietary GEX
    scale). Comparable only within the same provider series; never converted to dollars. FederGEX
    stated in writing (2026-12-04) that its exposures use their native scale, carry no monetary
    unit, and are not directly comparable with one another without a normalisation."""
    UNKNOWN = "UNKNOWN"
    """Unit not determined yet. Metrics with this unit are excluded from any computation
    that combines units (and flagged in every report)."""

    @property
    def is_determined(self) -> bool:
        return self is not Unit.UNKNOWN
