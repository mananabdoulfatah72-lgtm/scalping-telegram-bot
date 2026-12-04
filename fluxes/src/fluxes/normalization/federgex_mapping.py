"""Versioned raw -> canonical mapping of FederGEX snapshots (``config/mappings/*.yaml``).

The file is written by a human from real responses (docs/02). This module only validates it:
unique canonical names, known units, and paths in the dotted notation used by the audit
(``a.b``, ``a[]`` for list items, ``a.*.b`` for any key of an object).
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Final, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from fluxes.config.yaml_strict import load_yaml_file
from fluxes.core.errors import ConfigurationError
from fluxes.core.units import Unit

_NAME: Final = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$")
_PATH: Final = re.compile(r"^[A-Za-z_*][A-Za-z0-9_*]*(\[\])?(\.[A-Za-z_*][A-Za-z0-9_*]*(\[\])?)*$")

UNDERLYING: Final = "UNDERLYING"
"""Pseudo-unit of the mapping: price level of the underlying (resolved per channel)."""

MappingUnit = Literal["UNDERLYING", "PROVIDER_DEFINED", "COUNT", "BOOLEAN", "TEXT"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class MetricRule(_Model):
    path: str = Field(pattern=_PATH.pattern)
    name: str = Field(pattern=_NAME.pattern)
    unit: MappingUnit


class ValueRule(_Model):
    key: str = Field(min_length=1)
    name: str = Field(pattern=_NAME.pattern)
    unit: MappingUnit


class KeyRule(_Model):
    key: str = Field(min_length=1)
    unit: MappingUnit


class ExtremeRule(_Model):
    key: str = Field(min_length=1)
    name: str = Field(pattern=_NAME.pattern)


class Identity(_Model):
    ticker: str
    status: str
    session_id: str
    timestamp_ms: str
    fetched_at_ms: str
    age_ms: str


class StrikeRules(_Model):
    path: str
    strike_key: str
    values: tuple[ValueRule, ...] = Field(min_length=1)


class PulseRules(_Model):
    flow: str
    build: str
    price_key: str
    values: tuple[ValueRule, ...] = Field(min_length=1)
    last_pulse_time_ms: str
    last_pulse_is_add: str


class GreekStrikeRules(_Model):
    path: str
    strike_key: str
    value: KeyRule
    call_iv: KeyRule
    put_iv: KeyRule


class SummaryRules(_Model):
    path: str
    values: tuple[ValueRule, ...]
    extremes: tuple[ExtremeRule, ...]


class LevelRules(_Model):
    path: str
    values: tuple[ValueRule, ...]


class GreekRules(_Model):
    path: str
    names: tuple[str, ...] = Field(min_length=1)
    expected_channels: tuple[str, ...] = ()
    """Channels whose responses carried this group in every real response (SPX, SPY)."""
    source_timestamp_ms: str
    received_at_ms: str
    min_dte: str
    next_min_dte: str
    declared_units: str
    strikes: GreekStrikeRules
    summary: SummaryRules
    provider_levels: LevelRules


class FederGexMapping(_Model):
    schema_version: Literal[1]
    mapping_version: str = Field(min_length=1)
    written_on: date
    basis: str = Field(min_length=1)
    underlying_units: dict[str, Literal["INDEX_POINTS", "PRICE_USD"]]
    identity: Identity
    volatile_paths: tuple[str, ...]
    metrics: tuple[MetricRule, ...] = Field(min_length=1)
    strikes: StrikeRules
    pulses: PulseRules
    greeks: GreekRules
    known_unused: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _coherent(self) -> Self:
        names = [m.name for m in self.metrics]
        if len(set(names)) != len(names):
            raise ValueError("canonical metric names must be unique")
        for group, rules in (
            ("strikes", self.strikes.values),
            ("pulses", self.pulses.values),
            ("greeks.summary", self.greeks.summary.values),
            ("greeks.provider_levels", self.greeks.provider_levels.values),
        ):
            inner = [r.name for r in rules]
            if len(set(inner)) != len(inner):
                raise ValueError(f"{group}: duplicate canonical names")
        for path in (*self.volatile_paths, *self.known_unused):
            if not _PATH.match(path):
                raise ValueError(f"invalid path notation {path!r}")
        return self

    def underlying_unit(self, channel: str) -> Unit | None:
        unit = self.underlying_units.get(channel)
        return Unit(unit) if unit is not None else None

    def resolve_unit(self, unit: str, channel: str) -> Unit:
        """Concrete unit of a value for ``channel``. UNKNOWN for a price level of an unlisted channel."""
        if unit == UNDERLYING:
            return self.underlying_unit(channel) or Unit.UNKNOWN
        return Unit(unit)

    def mapped_paths(self) -> frozenset[str]:
        """Every leaf path this mapping reads, in audit notation."""
        ident = self.identity
        paths = {
            ident.ticker,
            ident.status,
            ident.session_id,
            ident.timestamp_ms,
            ident.fetched_at_ms,
            ident.age_ms,
            *(m.path for m in self.metrics),
        }
        s = self.strikes
        paths |= {f"{s.path}[].{s.strike_key}", *(f"{s.path}[].{v.key}" for v in s.values)}
        p = self.pulses
        for tracker in (p.flow, p.build):
            leaves = (p.price_key, p.last_pulse_time_ms, p.last_pulse_is_add, *(v.key for v in p.values))
            paths |= {f"{tracker}[].{leaf}" for leaf in leaves}
        g = self.greeks
        base = f"{g.path}.*"
        paths |= {
            f"{base}.{leaf}"
            for leaf in (g.source_timestamp_ms, g.received_at_ms, g.min_dte, g.next_min_dte, g.declared_units)
        }
        gs = g.strikes
        paths |= {
            f"{base}.{gs.path}[].{k}" for k in (gs.strike_key, gs.value.key, gs.call_iv.key, gs.put_iv.key)
        }
        sm = g.summary
        paths |= {f"{base}.{sm.path}.{v.key}" for v in sm.values}
        paths |= {f"{base}.{sm.path}.{x.key}.{leaf}" for x in sm.extremes for leaf in ("strike", "value")}
        paths |= {f"{base}.{g.provider_levels.path}.{v.key}" for v in g.provider_levels.values}
        return frozenset(paths)


def load_mapping(path: Path) -> FederGexMapping:
    try:
        return FederGexMapping.model_validate(load_yaml_file(path))
    except ValidationError as exc:
        raise ConfigurationError(f"invalid FederGEX mapping {path}: {exc}") from exc
