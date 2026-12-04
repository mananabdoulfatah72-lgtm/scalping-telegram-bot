"""FederGEX snapshot normaliser: real response bytes -> :class:`OptionsExposureSnapshot`.

Driven by the versioned mapping (``config/mappings/federgex_snapshot_v1.yaml``). Rules:

* a mapped field absent or ``null`` becomes UNAVAILABLE, with the reason; a value of an
  unexpected type (text, boolean, NaN...) becomes INVALID. Nothing is ever filled in;
* documented-free sentinel zeros (``lastPulseTime`` = 0, ``callIv``/``putIv`` = 0) become
  UNAVAILABLE, never the date 1970-01-01 or a volatility of 0 %;
* every path present in the response but unknown to the mapping is reported (audit), never
  silently dropped: the raw response stays archived byte for byte;
* ``content_sha256`` fingerprints the content WITHOUT the fields that change at every response
  (``volatile_paths``): two equal fingerprints mean that no new information arrived.

Parsing (``parse_snapshot``) and building (``build_snapshot``) are separate so that the caller
(the channel monitor) can grade the snapshot's freshness before stamping its metrics' quality.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Any, Final

from fluxes.contracts.market_data import EventHeader
from fluxes.contracts.options import (
    GreekExposure,
    GreekStrike,
    OptionsExposureSnapshot,
    PulseLevel,
    PulseState,
    StrikeExposure,
)
from fluxes.core.canonical import sha256_hex
from fluxes.core.enums import DataMode, Provenance, QualityStatus, Source
from fluxes.core.metrics import MetricValue
from fluxes.core.time import EpochUnit, epoch_to_ns
from fluxes.core.units import Unit
from fluxes.ingestion.federgex.discovery import NonFinite, parse_payload
from fluxes.ingestion.federgex.field_registry import SOURCE_LIMITATIONS
from fluxes.normalization.federgex_mapping import FederGexMapping, ValueRule

_ABSENT: Final = object()
SENTINEL_NO_PULSE: Final = (
    "0 : aucune impulsion enregistrée (sentinelle supposée, sens à confirmer par FederGEX)"
)
SENTINEL_NO_IV: Final = "0 : IV absente pour ce strike (sentinelle supposée, sens à confirmer par FederGEX)"


# ====================================================================================== paths
def leaf_paths(value: Any, wildcard_parent: str, prefix: str = "") -> Iterator[str]:
    """Leaf paths in audit notation: ``a.b``, ``a[]`` for list items and ``<parent>.*`` for the
    keys of ``wildcard_parent`` (the Greek blocks: ``state.*.strikes[].value``)."""
    if isinstance(value, dict):
        for key, item in value.items():
            name = "*" if prefix == wildcard_parent else str(key)
            yield from leaf_paths(item, wildcard_parent, f"{prefix}.{name}" if prefix else name)
    elif isinstance(value, list):
        if not value:
            return
        seen: set[str] = set()
        for item in value:
            for path in leaf_paths(item, wildcard_parent, f"{prefix}[]"):
                if path not in seen:
                    seen.add(path)
                    yield path
    else:
        yield prefix


def _strip(value: Any, segments: list[str]) -> Any:
    """``value`` without the path ``segments`` (``*`` any key, ``name[]`` list items)."""
    if not segments or not isinstance(value, dict):
        return value
    head, rest = segments[0], segments[1:]
    is_list = head.endswith("[]")
    key = head[:-2] if is_list else head
    out = dict(value)
    for k in list(out):
        if key not in ("*", k):
            continue
        if not rest and not is_list:
            del out[k]
        elif is_list and isinstance(out[k], list):
            out[k] = [_strip(item, rest) for item in out[k]] if rest else []
        else:
            out[k] = _strip(out[k], rest)
    return out


def _jsonable(value: Any) -> Any:
    if isinstance(value, NonFinite):
        return f"NonFinite({value.token})"
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    return value


def content_fingerprint(data: Mapping[str, Any], mapping: FederGexMapping) -> str:
    stripped: Any = dict(data)
    for path in mapping.volatile_paths:
        stripped = _strip(stripped, path.split("."))
    text = json.dumps(_jsonable(stripped), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256_hex(text)


# ===================================================================================== values
def _get(obj: Any, key: str) -> Any:
    return obj.get(key, _ABSENT) if isinstance(obj, dict) else _ABSENT


def _get_path(obj: Any, path: str) -> Any:
    for part in path.split("."):
        obj = _get(obj, part)
        if obj is _ABSENT:
            return _ABSENT
    return obj


def _problem(raw: Any, expected: str) -> tuple[Provenance, str] | None:
    """None when ``raw`` is a usable value of the expected kind, else (provenance, reason)."""
    if raw is _ABSENT:
        return Provenance.UNAVAILABLE, "absent de la réponse"
    if raw is None:
        return Provenance.UNAVAILABLE, "null dans la réponse"
    if isinstance(raw, NonFinite):
        return Provenance.INVALID, f"jeton non numérique {raw.token}"
    if expected == "number":
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            return Provenance.INVALID, f"{type(raw).__name__} au lieu d'un nombre"
        if isinstance(raw, float) and not math.isfinite(raw):
            return Provenance.INVALID, "nombre non fini"
    elif expected == "bool" and not isinstance(raw, bool):
        return Provenance.INVALID, f"{type(raw).__name__} au lieu d'un booléen"
    elif expected == "text" and not isinstance(raw, str):
        return Provenance.INVALID, f"{type(raw).__name__} au lieu d'un texte"
    return None


def _int_or_none(raw: Any) -> int | None:
    if isinstance(raw, bool) or not isinstance(raw, int):
        return None
    return raw


def _epoch_ms_to_ns(raw: Any) -> int | None:
    value = _int_or_none(raw)
    return epoch_to_ns(value, EpochUnit.MILLISECONDS) if value is not None and value > 0 else None


@dataclass(frozen=True, slots=True)
class _Stamp:
    """What every metric of one snapshot shares."""

    ts_recv_ns: int
    ts_source_ns: int | None
    quality: QualityStatus


def _metric(
    name: str,
    raw: Any,
    unit: Unit,
    stamp: _Stamp,
    *,
    expected: str = "number",
    sentinel_zero: str | None = None,
) -> MetricValue:
    problem = _problem(raw, expected)
    if problem is None and sentinel_zero is not None and raw == 0:
        problem = (Provenance.UNAVAILABLE, sentinel_zero)
    if problem is not None:
        provenance, reason = problem
        factory = MetricValue.unavailable if provenance is Provenance.UNAVAILABLE else MetricValue.invalid
        return factory(name, unit, Source.FEDERGEX, stamp.ts_recv_ns, reason)
    return MetricValue(
        name=name,
        value=raw,
        unit=unit,
        provenance=Provenance.SOURCE_PROVIDED,
        source=Source.FEDERGEX,
        ts_computed_ns=stamp.ts_recv_ns,
        ts_event_ns=stamp.ts_source_ns,
        quality=stamp.quality,
    )


def _time_metric(name: str, raw: Any, stamp: _Stamp, sentinel_zero: str) -> MetricValue:
    """An epoch-ms provider time, stored as UTC epoch ns. 0 is a sentinel, not 1970."""
    problem = _problem(raw, "number")
    if problem is None and (isinstance(raw, float) or raw < 0):
        problem = (Provenance.INVALID, "heure qui n'est pas un entier positif de millisecondes")
    if problem is None and raw == 0:
        problem = (Provenance.UNAVAILABLE, sentinel_zero)
    if problem is not None:
        provenance, reason = problem
        factory = MetricValue.unavailable if provenance is Provenance.UNAVAILABLE else MetricValue.invalid
        return factory(name, Unit.TIMESTAMP_NS, Source.FEDERGEX, stamp.ts_recv_ns, reason)
    return MetricValue(
        name=name,
        value=epoch_to_ns(raw, EpochUnit.MILLISECONDS),
        unit=Unit.TIMESTAMP_NS,
        provenance=Provenance.SOURCE_PROVIDED,
        source=Source.FEDERGEX,
        ts_computed_ns=stamp.ts_recv_ns,
        ts_event_ns=stamp.ts_source_ns,
        quality=stamp.quality,
    )


def _values(
    obj: Any, rules: tuple[ValueRule, ...], mapping: FederGexMapping, channel: str, stamp: _Stamp
) -> dict[str, MetricValue]:
    return {
        rule.name: _metric(rule.name, _get(obj, rule.key), mapping.resolve_unit(rule.unit, channel), stamp)
        for rule in rules
    }


# ==================================================================================== parsing
@dataclass(frozen=True, slots=True)
class ParsedSnapshot:
    """A response read and audited, before any metric is built."""

    channel: str
    data: Mapping[str, Any] | None
    error: str | None
    """Why the response is not a snapshot (not JSON, not an object, another ticker)."""
    content_sha256: str | None = None
    provider_status: str | None = None
    session_id: str | None = None
    ts_source_ns: int | None = None
    fetched_at_ns: int | None = None
    provider_age_ms: int | None = None
    greeks_oldest_source_ns: int | None = None
    """Oldest ``sourceTimestamp`` of the Greek blocks: it stops advancing when content freezes."""
    issues: tuple[str, ...] = ()
    missing_paths: tuple[str, ...] = ()
    unknown_paths: tuple[str, ...] = ()


def _audit(
    data: Mapping[str, Any], mapping: FederGexMapping, channel: str
) -> tuple[list[str], list[str], list[str]]:
    present = set(leaf_paths(data, mapping.greeks.path))
    mapped = mapping.mapped_paths()
    issues: list[str] = []
    state_prefix = mapping.greeks.path + "."
    has_state = any(path.startswith(state_prefix) for path in present)
    if not has_state and channel in mapping.greeks.expected_channels:
        # Observed: absent after the close on some channels, empty object before the open.
        what = "absent" if _get(data, mapping.greeks.path) is _ABSENT else "vide"
        issues.append(f"groupe {mapping.greeks.path} (Greeks) {what}, attendu pour {channel}")
    missing = []
    for path in sorted(mapped - present):
        if path.startswith(state_prefix) and not has_state:
            continue
        if "[]" in path:
            container = path[: path.rindex("[]") + 2]
            if not any(p.startswith(container) for p in present):
                continue  # empty or absent list: reported by the builder
        missing.append(path)
    unknown = sorted(present - mapped - set(mapping.known_unused))
    return issues, missing, unknown


def parse_snapshot(body: bytes, channel: str, mapping: FederGexMapping) -> ParsedSnapshot:
    parsed = parse_payload(body)
    if not parsed.ok:
        return ParsedSnapshot(channel, None, parsed.error or "réponse illisible")
    data = parsed.value
    if not isinstance(data, dict):
        return ParsedSnapshot(channel, None, f"la réponse est un {type(data).__name__}, pas un objet JSON")
    ident = mapping.identity
    ticker = _get(data, ident.ticker)
    if ticker != channel:
        return ParsedSnapshot(channel, None, f"ticker {ticker!r} reçu pour le canal {channel}")
    issues, missing, unknown = _audit(data, mapping, channel)
    if parsed.duplicate_keys:
        issues.append(f"clés JSON en double : {', '.join(sorted(set(parsed.duplicate_keys)))}")
    if parsed.nonfinite_tokens:
        issues.append(f"{parsed.nonfinite_tokens} jeton(s) NaN/Infinity (JSON non standard)")
    status = _get(data, ident.status)
    session = _get(data, ident.session_id)
    age = _get(data, ident.age_ms)
    ts_source = _epoch_ms_to_ns(_get(data, ident.timestamp_ms))
    if ts_source is None:
        issues.append(f"heure du snapshot ({ident.timestamp_ms}) absente ou invalide")
    greek_times = (
        [
            t
            for block in (_get(data, mapping.greeks.path) or {}).values()
            if isinstance(block, dict)
            and (t := _epoch_ms_to_ns(_get(block, mapping.greeks.source_timestamp_ms))) is not None
        ]
        if isinstance(_get(data, mapping.greeks.path), dict)
        else []
    )
    return ParsedSnapshot(
        channel=channel,
        data=data,
        error=None,
        content_sha256=content_fingerprint(data, mapping),
        provider_status=status if isinstance(status, str) else None,
        session_id=session if isinstance(session, str) else None,
        ts_source_ns=ts_source,
        fetched_at_ns=_epoch_ms_to_ns(_get(data, ident.fetched_at_ms)),
        provider_age_ms=_int_or_none(age),
        greeks_oldest_source_ns=min(greek_times) if greek_times else None,
        issues=tuple(issues),
        missing_paths=tuple(missing),
        unknown_paths=tuple(unknown),
    )


# =================================================================================== building
def _sorted_unique[T](items: list[tuple[float, T]], what: str, issues: list[str]) -> list[tuple[float, T]]:
    out: dict[float, T] = {}
    duplicates = 0
    for key, item in items:
        if key in out:
            duplicates += 1
            continue
        out[key] = item
    if duplicates:
        issues.append(f"{duplicates} {what} en double ignoré(s) (premier conservé)")
    return sorted(out.items(), key=lambda pair: pair[0])


def _list(data: Mapping[str, Any], key: str, issues: list[str]) -> list[Any]:
    raw = _get(data, key)
    if raw is _ABSENT:
        issues.append(f"{key} absent de la réponse")
        return []
    if not isinstance(raw, list):
        issues.append(f"{key} n'est pas une liste ({type(raw).__name__})")
        return []
    return raw


def _number_key(entry: Any, key: str) -> float | None:
    raw = _get(entry, key)
    if _problem(raw, "number") is not None:
        return None
    return float(raw)


def _strikes(
    data: Mapping[str, Any], mapping: FederGexMapping, channel: str, stamp: _Stamp, issues: list[str]
) -> tuple[StrikeExposure, ...]:
    rules = mapping.strikes
    entries: list[tuple[float, dict[str, MetricValue]]] = []
    skipped = 0
    for entry in _list(data, rules.path, issues):
        strike = _number_key(entry, rules.strike_key)
        if strike is None:
            skipped += 1
            continue
        entries.append((strike, _values(entry, rules.values, mapping, channel, stamp)))
    if skipped:
        issues.append(f"{skipped} entrée(s) de {rules.path} sans strike lisible ignorée(s)")
    return tuple(StrikeExposure(k, m) for k, m in _sorted_unique(entries, "strike(s)", issues))


def _pulses(
    data: Mapping[str, Any],
    kind: str,
    path: str,
    mapping: FederGexMapping,
    channel: str,
    stamp: _Stamp,
    issues: list[str],
) -> PulseState:
    rules = mapping.pulses
    levels: list[tuple[float, PulseLevel]] = []
    skipped = 0
    for entry in _list(data, path, issues):
        price = _number_key(entry, rules.price_key)
        if price is None:
            skipped += 1
            continue
        metrics = _values(entry, rules.values, mapping, channel, stamp)
        metrics["last_pulse_time"] = _time_metric(
            "last_pulse_time", _get(entry, rules.last_pulse_time_ms), stamp, SENTINEL_NO_PULSE
        )
        metrics["last_pulse_is_add"] = _metric(
            "last_pulse_is_add", _get(entry, rules.last_pulse_is_add), Unit.BOOLEAN, stamp, expected="bool"
        )
        levels.append((price, PulseLevel(price, metrics)))
    if skipped:
        issues.append(f"{skipped} niveau(x) de {path} sans prix lisible ignoré(s)")
    ordered = sorted(levels, key=lambda pair: pair[0])
    return PulseState(kind, tuple(level for _, level in ordered))


def _greek(
    block: Mapping[str, Any],
    name: str,
    mapping: FederGexMapping,
    channel: str,
    stamp: _Stamp,
    issues: list[str],
) -> GreekExposure:
    g = mapping.greeks
    # Each Greek block has its own source time (charm is sometimes a second behind): its values
    # carry it as event time, not the snapshot's ``timestamp`` (which advances even when frozen).
    block_time = _epoch_ms_to_ns(_get(block, g.source_timestamp_ms))
    stamp = _Stamp(stamp.ts_recv_ns, block_time, stamp.quality)
    price_unit = mapping.resolve_unit("UNDERLYING", channel)
    summary_obj = _get(block, g.summary.path)
    summary = _values(summary_obj, g.summary.values, mapping, channel, stamp)
    for extreme in g.summary.extremes:
        point = _get(summary_obj, extreme.key)
        summary[f"{extreme.name}.strike"] = _metric(
            f"{extreme.name}.strike", _get(point, "strike"), price_unit, stamp
        )
        summary[f"{extreme.name}.value"] = _metric(
            f"{extreme.name}.value", _get(point, "value"), Unit.PROVIDER_DEFINED, stamp
        )
    levels = _values(_get(block, g.provider_levels.path), g.provider_levels.values, mapping, channel, stamp)
    rules = g.strikes
    entries: list[tuple[float, GreekStrike]] = []
    raw_strikes = _get(block, rules.path)
    for entry in raw_strikes if isinstance(raw_strikes, list) else []:
        strike = _number_key(entry, rules.strike_key)
        if strike is None:
            continue
        metrics = {
            "value": _metric(
                "value", _get(entry, rules.value.key), mapping.resolve_unit(rules.value.unit, channel), stamp
            ),
            "call_iv": _metric(
                "call_iv",
                _get(entry, rules.call_iv.key),
                mapping.resolve_unit(rules.call_iv.unit, channel),
                stamp,
                sentinel_zero=SENTINEL_NO_IV,
            ),
            "put_iv": _metric(
                "put_iv",
                _get(entry, rules.put_iv.key),
                mapping.resolve_unit(rules.put_iv.unit, channel),
                stamp,
                sentinel_zero=SENTINEL_NO_IV,
            ),
        }
        entries.append((strike, GreekStrike(strike, metrics)))
    units = _get(block, g.declared_units)
    return GreekExposure(
        greek=name,
        ts_source_ns=block_time,
        ts_provider_recv_ns=_epoch_ms_to_ns(_get(block, g.received_at_ms)),
        min_dte=_int_or_none(_get(block, g.min_dte)),
        next_min_dte=_int_or_none(_get(block, g.next_min_dte)),
        declared_units=units if isinstance(units, str) else None,
        summary=summary,
        provider_levels=levels,
        strikes=tuple(s for _, s in _sorted_unique(entries, f"strike(s) {name}", issues)),
    )


def build_snapshot(
    parsed: ParsedSnapshot,
    mapping: FederGexMapping,
    *,
    quality: QualityStatus,
    event_id: str,
    data_mode: DataMode,
    ts_recv_ns: int,
    ts_recv_mono_ns: int,
    raw_ref: str | None = None,
) -> tuple[OptionsExposureSnapshot, tuple[str, ...]]:
    """The typed snapshot, every metric stamped with ``quality``, and the value-level issues."""
    if parsed.data is None:
        raise ValueError(f"cannot build a snapshot from an invalid response: {parsed.error}")
    data, channel = parsed.data, parsed.channel
    issues: list[str] = []
    stamp = _Stamp(ts_recv_ns, parsed.ts_source_ns, quality)
    if mapping.underlying_unit(channel) is None:
        issues.append(f"unité des niveaux de prix inconnue pour {channel} (absente de la correspondance)")
    metrics = {
        rule.name: _metric(
            rule.name, _get_path(data, rule.path), mapping.resolve_unit(rule.unit, channel), stamp
        )
        for rule in mapping.metrics
    }
    greeks: dict[str, GreekExposure] = {}
    state = _get(data, mapping.greeks.path)
    blocks = {name: _get(state, name) for name in mapping.greeks.names}
    if any(isinstance(block, dict) for block in blocks.values()):
        # A wholly empty or absent group is reported once by the audit (parse_snapshot).
        for name, block in blocks.items():
            if isinstance(block, dict):
                greeks[name] = _greek(block, name, mapping, channel, stamp, issues)
            else:
                issues.append(f"bloc {mapping.greeks.path}.{name} absent")
    header = EventHeader(
        event_id=event_id,
        source=Source.FEDERGEX,
        data_mode=data_mode,
        instrument=channel,
        ts_recv_ns=ts_recv_ns,
        ts_recv_mono_ns=ts_recv_mono_ns,
        ts_source_ns=parsed.ts_source_ns,
        raw_ref=raw_ref,
    )
    snapshot = OptionsExposureSnapshot(
        header=header,
        underlying=channel,
        mapping_version=mapping.mapping_version,
        metrics=metrics,
        strikes=_strikes(data, mapping, channel, stamp, issues),
        flow=_pulses(data, "flow", mapping.pulses.flow, mapping, channel, stamp, issues),
        build=_pulses(data, "build", mapping.pulses.build, mapping, channel, stamp, issues),
        limitations=SOURCE_LIMITATIONS,
        greeks=greeks,
        provider_status=parsed.provider_status,
        session_id=parsed.session_id,
        fetched_at_ns=parsed.fetched_at_ns,
        provider_age_ms=parsed.provider_age_ms,
        content_sha256=parsed.content_sha256 or "",
    )
    return snapshot, tuple(issues)
