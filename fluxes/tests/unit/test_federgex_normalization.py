"""FederGEX normalisation, freshness verdicts, successive comparison and replay.

Every response built here is SYNTHETIC_TEST: it reuses the field NAMES observed in real FederGEX
responses (docs/02, mapping federgex_snapshot_v1) with fictitious values. Nothing here
represents, imitates or replaces real FederGEX data.
"""

from __future__ import annotations

import asyncio
import copy
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

from fluxes import cli
from fluxes.contracts.options import OptionsExposureSnapshot
from fluxes.contracts.quality import QualityAssessment
from fluxes.core.enums import DataMode, Provenance, QualityStatus, Source
from fluxes.core.errors import AuthenticationError, ConfigurationError, SourceError
from fluxes.core.ids import IdSequence
from fluxes.core.time import EpochUnit, datetime_to_ns, epoch_to_ns
from fluxes.core.units import Unit
from fluxes.ingestion.federgex.field_registry import (
    KNOWN_LIMITATIONS,
    SOURCE_LIMITATIONS,
    SUPPORT_LIMITATIONS,
)
from fluxes.ingestion.federgex.follow import (
    CalmDisplay,
    VerdictLog,
    archived_records,
    build_monitors,
    compact,
    follow,
    format_observation,
    replay,
)
from fluxes.normalization.federgex import (
    SENTINEL_NO_IV,
    SENTINEL_NO_PULSE,
    ParsedSnapshot,
    build_snapshot,
    content_fingerprint,
    leaf_paths,
    parse_snapshot,
)
from fluxes.normalization.federgex_mapping import FederGexMapping, load_mapping
from fluxes.normalization.federgex_monitor import (
    QUALITY_OF,
    ChannelMonitor,
    FieldAudit,
    Freshness,
    MonitorSettings,
    SnapshotObservation,
    compare,
    settings_from_hhmm,
)
from fluxes.storage.compression import zstd_available
from fluxes.storage.raw_archive import RawArchiveWriter, RawRecord

NS = 1_000_000_000
MS = 1_000_000
# Thursday 2026-12-03, 15:00 New York (UTC-5 in December): inside the regular session.
T_SESSION = datetime_to_ns(datetime(2026, 12, 3, 20, 0, tzinfo=UTC))
T_SESSION_MS = T_SESSION // MS
MAPPING_REL = Path("config/mappings/federgex_snapshot_v1.yaml")


# ================================================================================== fixtures
@pytest.fixture(scope="module")
def mapping() -> FederGexMapping:
    return load_mapping(Path(__file__).resolve().parents[2] / MAPPING_REL)


@pytest.fixture
def settings() -> MonitorSettings:
    return settings_from_hhmm(30.0, 30.0, "America/New_York", "09:30", "16:00")


def _pulse(price: float, *, last_ms: int = 0, net: float = 1.0, is_add: bool = True) -> dict[str, Any]:
    return {
        "price": price,
        "net": net,
        "maxPos": 2.0,
        "maxNeg": -1.0,
        "lastPulseTime": last_ms,
        "lastPulseIsAdd": is_add,
        "lastPulseAmt": 0.5,
        "addCount": 3,
        "removeCount": 1,
    }


def _greek_block(ticker: str, name: str, source_ms: int, spot: float) -> dict[str, Any]:
    return {
        "schemaVersion": 1,
        "ticker": ticker,
        "greek": name,
        "label": f"synthetic {name}",
        "category": "synthetic",
        "sourceTimestamp": source_ms,
        "receivedAt": source_ms + 150,
        "sessionId": "2026-12-03",
        "minDte": 0,
        "nextMinDte": 1,
        "spot": spot,
        "strikes": [
            {"strike": spot + 5, "value": 2.5, "callIv": 0.0, "putIv": 0.18, "priors": [1.0, 2.0, 3.0]},
            {"strike": spot - 5, "value": -1.5, "callIv": 0.21, "putIv": 0.0, "priors": [1.0, 2.0, 3.0]},
        ],
        "summary": {
            "positive": 10.0,
            "negative": -4.0,
            "net": 6.0,
            "maxPositive": {"strike": spot + 5, "value": 2.5},
            "maxNegative": {"strike": spot - 5, "value": -1.5},
        },
        "providerLevels": {
            "majorPositive": spot + 10,
            "majorNegative": spot - 10,
            "majorLongGamma": spot + 20,
            "majorShortGamma": spot - 20,
        },
        "units": "provider_native_unverified",
    }


def payload(
    ticker: str = "SPX",
    *,
    ts_ms: int = T_SESSION_MS,
    spot: float = 6000.0,
    status: str = "live",
    age_ms: int | None = 400,
    greeks: bool = True,
    greek_source_ms: int | None = None,
    step: float = 5.0,
) -> dict[str, Any]:
    """A SYNTHETIC_TEST response with the observed structure (fictitious values)."""
    data: dict[str, Any] = {
        "ticker": ticker,
        "session_id": "2026-12-03",
        "timestamp": ts_ms,
        "spot": spot,
        "zeroGamma": spot - 15,
        "majorPosVol": spot + 25,
        "majorNegVol": spot - 30,
        "netGexVol": 1.234e9,
        "netGexOi": -5.6e8,
        # deliberately unsorted: the normaliser sorts strikes
        "strikes": [
            {"spx": spot + step, "gammaVol": 3.0, "gammaOi": 30.0},
            {"spx": spot - step, "gammaVol": -2.0, "gammaOi": 20.0},
            {"spx": spot, "gammaVol": 1.0, "gammaOi": 10.0},
        ],
        "flow": [_pulse(spot, last_ms=ts_ms - 2_000), _pulse(0)],
        "build": [_pulse(spot + step, last_ms=ts_ms - 60_000, is_add=False)],
        "fetchedAt": ts_ms + 300,
        "status": status,
    }
    if age_ms is not None:
        data["age_ms"] = age_ms
    if greeks:
        source = greek_source_ms if greek_source_ms is not None else ts_ms - 1_000
        data["state"] = {
            name: _greek_block(ticker, name, source, spot) for name in ("charm", "delta", "vanna")
        }
    return data


def refreshed(data: dict[str, Any], seconds: int, *, age_ms: int = 700) -> dict[str, Any]:
    """The same content sent again later: only the volatile fields move (as observed when frozen)."""
    out = copy.deepcopy(data)
    out["timestamp"] += seconds * 1_000
    out["fetchedAt"] += seconds * 1_000
    out["age_ms"] = age_ms
    for block in out.get("state", {}).values():
        block["receivedAt"] += seconds * 1_000
    return out


def body(data: dict[str, Any]) -> bytes:
    return json.dumps(data).encode("utf-8")


def snapshot_of(
    data: dict[str, Any], mapping: FederGexMapping
) -> tuple[ParsedSnapshot, OptionsExposureSnapshot, tuple[str, ...]]:
    parsed = parse_snapshot(body(data), data["ticker"], mapping)
    assert parsed.data is not None, parsed.error
    snap, issues = build_snapshot(
        parsed,
        mapping,
        quality=QualityStatus.OK,
        event_id="fgxn-test-0000000001",
        data_mode=DataMode.SYNTHETIC_TEST,
        ts_recv_ns=T_SESSION + 500 * MS,
        ts_recv_mono_ns=1,
    )
    return parsed, snap, issues


def monitor(channel: str, mapping: FederGexMapping, settings: MonitorSettings) -> ChannelMonitor:
    return ChannelMonitor(
        channel, mapping, settings, ids=IdSequence("fgxn", "test"), data_mode=DataMode.SYNTHETIC_TEST
    )


def observe(mon: ChannelMonitor, data: dict[str, Any], at_ns: int) -> SnapshotObservation:
    return mon.observe(body(data), ts_recv_ns=at_ns, ts_recv_mono_ns=at_ns)


# =================================================================================== mapping
def test_mapping_file_is_valid(mapping: FederGexMapping) -> None:
    assert mapping.mapping_version == "federgex_snapshot_v1"
    assert mapping.underlying_unit("SPX") is Unit.INDEX_POINTS
    assert mapping.underlying_unit("NDX") is Unit.INDEX_POINTS
    assert mapping.underlying_unit("SPY") is Unit.PRICE_USD
    assert mapping.underlying_unit("XYZ") is None
    assert mapping.resolve_unit("UNDERLYING", "XYZ") is Unit.UNKNOWN
    assert mapping.resolve_unit("PROVIDER_DEFINED", "SPX") is Unit.PROVIDER_DEFINED
    assert set(mapping.greeks.expected_channels) == {"SPX", "SPY"}


def test_mapping_covers_every_observed_field(mapping: FederGexMapping) -> None:
    present = set(leaf_paths(payload(), mapping.greeks.path))
    assert present - mapping.mapped_paths() == set(mapping.known_unused)
    assert mapping.mapped_paths() <= present  # every mapped path exists in the observed structure


def _write_mapping(tmp_path: Path, mutate: Any, project_root: Path) -> Path:
    data = yaml.safe_load((project_root / MAPPING_REL).read_text(encoding="utf-8"))
    mutate(data)
    path = tmp_path / "mapping.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d["metrics"].append(dict(d["metrics"][0])),  # duplicate canonical name
        lambda d: d["pulses"]["values"].append(dict(d["pulses"]["values"][0])),
        lambda d: d["volatile_paths"].append("bad path!"),
        lambda d: d["metrics"][0].update(unit="FURLONG"),
        lambda d: d.update(invented_section={}),
        lambda d: d.update(schema_version=2),
        lambda d: d["underlying_units"].update(SPX="EUR"),
    ],
)
def test_mapping_refuses_incoherent_files(tmp_path: Path, project_root: Path, mutate: Any) -> None:
    with pytest.raises(ConfigurationError):
        load_mapping(_write_mapping(tmp_path, mutate, project_root))


# ================================================================================ normaliser
def test_spx_snapshot_is_typed_with_units_and_limitations(mapping: FederGexMapping) -> None:
    parsed, snap, issues = snapshot_of(payload(), mapping)
    assert issues == ()
    assert parsed.issues == () and parsed.missing_paths == () and parsed.unknown_paths == ()
    source_ns = epoch_to_ns(T_SESSION_MS, EpochUnit.MILLISECONDS)
    assert snap.header.source is Source.FEDERGEX
    assert snap.header.data_mode is DataMode.SYNTHETIC_TEST
    assert snap.header.instrument == "SPX" and snap.underlying == "SPX"
    assert snap.header.ts_source_ns == source_ns
    assert snap.mapping_version == "federgex_snapshot_v1"
    assert snap.limitations == SOURCE_LIMITATIONS  # the specification's limits, then the provider's
    assert set(KNOWN_LIMITATIONS) | set(SUPPORT_LIMITATIONS) == set(snap.limitations)
    assert snap.provider_status == "live" and snap.session_id == "2026-12-03"
    assert snap.provider_age_ms == 400
    assert snap.fetched_at_ns == source_ns + 300 * MS

    spot = snap.metrics["underlying.spot"]
    assert spot.value == 6000.0 and spot.unit is Unit.INDEX_POINTS
    assert spot.provenance is Provenance.SOURCE_PROVIDED and spot.source is Source.FEDERGEX
    assert spot.ts_event_ns == source_ns and spot.quality is QualityStatus.OK and spot.usable
    assert snap.metrics["gamma.zero_gamma"].unit is Unit.INDEX_POINTS
    assert snap.metrics["gamma.net_gex_vol"].unit is Unit.PROVIDER_DEFINED
    assert snap.metrics["gamma.net_gex_oi"].value == -5.6e8
    assert snap.unavailable_metrics == ()

    assert [s.strike for s in snap.strikes] == [5995.0, 6000.0, 6005.0]
    assert snap.strikes[0].metrics["gamma_vol"].value == -2.0
    assert snap.strikes[0].metrics["gamma_oi"].unit is Unit.PROVIDER_DEFINED


def test_spy_price_levels_are_in_dollars(mapping: FederGexMapping) -> None:
    _, snap, issues = snapshot_of(payload("SPY", spot=600.0, step=1.0), mapping)
    assert issues == ()
    assert snap.metrics["underlying.spot"].unit is Unit.PRICE_USD
    assert snap.metrics["gamma.major_positive_vol"].unit is Unit.PRICE_USD
    assert snap.greeks["delta"].provider_levels["major_positive"].unit is Unit.PRICE_USD
    assert snap.greeks["delta"].summary["max_positive.strike"].unit is Unit.PRICE_USD
    assert [s.strike for s in snap.strikes] == [599.0, 600.0, 601.0]


def test_pulse_levels_keep_price_zero_and_sentinel_times(mapping: FederGexMapping) -> None:
    _, snap, _ = snapshot_of(payload(), mapping)
    assert snap.flow is not None and snap.build is not None
    assert [level.price for level in snap.flow.levels] == [0.0, 6000.0]  # sorted, price 0 kept
    zero, real = snap.flow.levels
    assert not zero.has_price and real.has_price
    no_pulse = zero.metrics["last_pulse_time"]
    assert no_pulse.provenance is Provenance.UNAVAILABLE and no_pulse.note == SENTINEL_NO_PULSE
    assert no_pulse.value is None and not no_pulse.usable
    last = real.metrics["last_pulse_time"]
    assert last.unit is Unit.TIMESTAMP_NS
    assert last.value == epoch_to_ns(T_SESSION_MS - 2_000, EpochUnit.MILLISECONDS)
    assert real.metrics["add_count"].unit is Unit.COUNT and real.metrics["add_count"].value == 3
    assert real.metrics["last_pulse_is_add"].value is True
    assert real.metrics["last_pulse_is_add"].unit is Unit.BOOLEAN
    assert snap.build.levels[0].metrics["last_pulse_is_add"].value is False


def test_greek_blocks_are_parsed_with_iv_sentinels(mapping: FederGexMapping) -> None:
    parsed, snap, _ = snapshot_of(payload(), mapping)
    assert set(snap.greeks) == {"delta", "vanna", "charm"}
    delta = snap.greeks["delta"]
    assert delta.ts_source_ns == epoch_to_ns(T_SESSION_MS - 1_000, EpochUnit.MILLISECONDS)
    assert delta.ts_provider_recv_ns == epoch_to_ns(T_SESSION_MS - 850, EpochUnit.MILLISECONDS)
    assert parsed.greeks_oldest_source_ns == delta.ts_source_ns
    # each block's values carry the block's own source time, not the snapshot timestamp
    assert delta.summary["net"].ts_event_ns == delta.ts_source_ns
    assert delta.strikes[0].metrics["value"].ts_event_ns == delta.ts_source_ns
    assert snap.metrics["underlying.spot"].ts_event_ns == snap.header.ts_source_ns != delta.ts_source_ns
    assert (delta.min_dte, delta.next_min_dte) == (0, 1)
    assert delta.declared_units == "provider_native_unverified"
    assert delta.summary["net"].value == 6.0
    assert delta.summary["max_positive.strike"].value == 6005.0
    assert delta.summary["max_negative.value"].value == -1.5
    assert delta.provider_levels["major_short_gamma"].value == 5980.0
    low, high = delta.strikes
    assert (low.strike, high.strike) == (5995.0, 6005.0)
    assert high.metrics["call_iv"].provenance is Provenance.UNAVAILABLE
    assert high.metrics["call_iv"].note == SENTINEL_NO_IV
    assert high.metrics["put_iv"].value == 0.18
    assert low.metrics["put_iv"].note == SENTINEL_NO_IV
    assert low.metrics["value"].value == -1.5


def test_absent_null_and_wrong_types_are_never_filled_in(mapping: FederGexMapping) -> None:
    data = payload()
    del data["spot"]
    data["zeroGamma"] = None
    data["majorPosVol"] = "6025"
    data["majorNegVol"] = True
    parsed, snap, _ = snapshot_of(data, mapping)
    assert "spot" in parsed.missing_paths
    expected = {
        "underlying.spot": (Provenance.UNAVAILABLE, "absent de la réponse"),
        "gamma.zero_gamma": (Provenance.UNAVAILABLE, "null dans la réponse"),
        "gamma.major_positive_vol": (Provenance.INVALID, "str au lieu d'un nombre"),
        "gamma.major_negative_vol": (Provenance.INVALID, "bool au lieu d'un nombre"),
    }
    for name, (provenance, note) in expected.items():
        metric = snap.metrics[name]
        assert (metric.provenance, metric.note, metric.value) == (provenance, note, None), name
        assert not metric.usable
    assert set(snap.unavailable_metrics) == set(expected)
    assert snap.metrics["gamma.net_gex_vol"].usable


def test_non_finite_token_is_invalid_and_reported(mapping: FederGexMapping) -> None:
    raw = body(payload()).replace(b'"netGexVol": 1234000000.0', b'"netGexVol": NaN')
    assert b"NaN" in raw
    parsed = parse_snapshot(raw, "SPX", mapping)
    assert any("NaN/Infinity" in issue for issue in parsed.issues)
    snap, _ = build_snapshot(
        parsed,
        mapping,
        quality=QualityStatus.OK,
        event_id="e1",
        data_mode=DataMode.SYNTHETIC_TEST,
        ts_recv_ns=T_SESSION,
        ts_recv_mono_ns=1,
    )
    metric = snap.metrics["gamma.net_gex_vol"]
    assert metric.provenance is Provenance.INVALID and "NaN" in (metric.note or "")


def test_unknown_fields_are_reported_never_dropped(mapping: FederGexMapping) -> None:
    data = payload()
    data["newTopField"] = 1
    data["strikes"][0]["callGamma"] = 2.0
    data["state"]["delta"]["extra"] = {"x": 1}
    parsed, _, _ = snapshot_of(data, mapping)
    assert parsed.unknown_paths == ("newTopField", "state.*.extra.x", "strikes[].callGamma")


def test_greeks_expected_for_spx_and_spy_only(mapping: FederGexMapping) -> None:
    parsed, snap, issues = snapshot_of(payload(greeks=False), mapping)
    assert parsed.issues == ("groupe state (Greeks) absent, attendu pour SPX",)
    assert snap.greeks == {} and issues == ()
    assert not any(p.startswith("state.") for p in parsed.missing_paths)
    parsed, snap, issues = snapshot_of(payload("NDX", spot=21000.0, greeks=False), mapping)
    assert parsed.issues == () and parsed.missing_paths == () and issues == ()
    assert snap.metrics["underlying.spot"].unit is Unit.INDEX_POINTS


def test_pre_market_shape(mapping: FederGexMapping, settings: MonitorSettings) -> None:
    """Shape observed live on 2026-12-04 at 08:33 New York (values here are fictitious):
    empty state, null gamma levels, empty Build, only the price-0 Flow entry, status still live."""
    at = datetime_to_ns(datetime(2026, 12, 4, 13, 33, tzinfo=UTC))
    data = payload(ts_ms=at // MS, greeks=False)
    data.update(zeroGamma=None, majorPosVol=None, majorNegVol=None, netGexVol=None, build=[], state={})
    data["flow"] = [_pulse(0)]
    obs = observe(monitor("SPX", mapping, settings), data, at)
    assert obs.freshness is Freshness.HORS_SEANCE and obs.assessment.status is QualityStatus.STALE
    assert obs.issues == ("groupe state (Greeks) vide, attendu pour SPX",)  # once, not per block
    assert obs.missing_paths == () and obs.unknown_paths == ()  # an empty list is a state, not a gap
    snap = obs.snapshot
    assert snap is not None and snap.greeks == {} and snap.build is not None and snap.build.levels == ()
    for name in ("gamma.zero_gamma", "gamma.major_positive_vol", "gamma.net_gex_vol"):
        assert snap.metrics[name].note == "null dans la réponse" and snap.metrics[name].value is None
    assert snap.metrics["gamma.net_gex_oi"].provenance is Provenance.SOURCE_PROVIDED
    assert not snap.metrics["gamma.net_gex_oi"].usable  # outside the session: STALE
    line = format_observation(obs)
    assert "zéro γ n/d" in line and line.endswith("!! groupe state (Greeks) vide, attendu pour SPX")


def test_missing_greek_block_is_reported(mapping: FederGexMapping) -> None:
    data = payload()
    del data["state"]["vanna"]
    _, snap, issues = snapshot_of(data, mapping)
    assert set(snap.greeks) == {"delta", "charm"}
    assert issues == ("bloc state.vanna absent",)


def test_unlisted_channel_has_unknown_price_unit(mapping: FederGexMapping) -> None:
    _, snap, issues = snapshot_of(payload("IWM", spot=220.0, greeks=False), mapping)
    assert issues == ("unité des niveaux de prix inconnue pour IWM (absente de la correspondance)",)
    assert snap.metrics["underlying.spot"].unit is Unit.UNKNOWN
    assert not snap.metrics["underlying.spot"].usable  # unknown unit: never used
    assert snap.metrics["gamma.net_gex_vol"].usable


@pytest.mark.parametrize(
    ("raw", "fragment"),
    [
        (b"<html>maintenance</html>", "invalid JSON"),
        (b"", "empty body"),
        (b"[1, 2]", "pas un objet JSON"),
        (json.dumps(payload("SPY")).encode(), "ticker 'SPY' reçu pour le canal SPX"),
    ],
)
def test_not_a_snapshot_is_invalid(
    mapping: FederGexMapping, settings: MonitorSettings, raw: bytes, fragment: str
) -> None:
    parsed = parse_snapshot(raw, "SPX", mapping)
    assert parsed.data is None and fragment in (parsed.error or "")
    with pytest.raises(ValueError, match="invalid response"):
        build_snapshot(
            parsed,
            mapping,
            quality=QualityStatus.OK,
            event_id="e",
            data_mode=DataMode.SYNTHETIC_TEST,
            ts_recv_ns=T_SESSION,
            ts_recv_mono_ns=1,
        )
    mon = monitor("SPX", mapping, settings)
    obs = mon.observe(raw, ts_recv_ns=T_SESSION, ts_recv_mono_ns=1)
    assert obs.freshness is Freshness.INVALIDE and obs.snapshot is None
    assert obs.assessment.status is QualityStatus.INVALID and fragment in (obs.error or "")
    assert fragment in format_observation(obs)


def test_duplicate_and_unreadable_strikes_are_reported(mapping: FederGexMapping) -> None:
    data = payload()
    data["strikes"].append({"spx": 6000.0, "gammaVol": 99.0, "gammaOi": 99.0})
    data["strikes"].append({"spx": "6010", "gammaVol": 1.0, "gammaOi": 1.0})
    _, snap, issues = snapshot_of(data, mapping)
    assert "1 entrée(s) de strikes sans strike lisible ignorée(s)" in issues
    assert "1 strike(s) en double ignoré(s) (premier conservé)" in issues
    assert [s.strike for s in snap.strikes] == [5995.0, 6000.0, 6005.0]
    assert snap.strikes[1].metrics["gamma_vol"].value == 1.0  # the first one


def test_absent_lists_are_reported(mapping: FederGexMapping) -> None:
    data = payload()
    del data["build"]
    data["flow"] = {"not": "a list"}
    _, snap, issues = snapshot_of(data, mapping)
    assert "build absent de la réponse" in issues
    assert "flow n'est pas une liste (dict)" in issues
    assert snap.build is not None and snap.build.levels == ()


def test_quality_is_stamped_on_every_metric(mapping: FederGexMapping) -> None:
    parsed = parse_snapshot(body(payload()), "SPX", mapping)
    snap, _ = build_snapshot(
        parsed,
        mapping,
        quality=QualityStatus.STALE,
        event_id="e",
        data_mode=DataMode.SYNTHETIC_TEST,
        ts_recv_ns=T_SESSION,
        ts_recv_mono_ns=1,
    )
    assert snap.metrics["underlying.spot"].quality is QualityStatus.STALE
    assert not snap.metrics["underlying.spot"].usable
    assert snap.strikes[0].metrics["gamma_vol"].quality is QualityStatus.STALE
    assert snap.greeks["delta"].strikes[0].metrics["value"].quality is QualityStatus.STALE


# =============================================================================== fingerprint
def test_fingerprint_ignores_only_the_volatile_fields(mapping: FederGexMapping) -> None:
    base = payload()
    same = copy.deepcopy(base)
    same.update(timestamp=base["timestamp"] + 5_000, fetchedAt=base["fetchedAt"] + 5_000, age_ms=900)
    same["status"] = "stale"
    for block in same["state"].values():
        block["receivedAt"] += 5_000
    assert content_fingerprint(same, mapping) == content_fingerprint(base, mapping)

    moved = copy.deepcopy(base)
    moved["spot"] += 0.25
    assert content_fingerprint(moved, mapping) != content_fingerprint(base, mapping)
    advanced = copy.deepcopy(base)
    advanced["state"]["delta"]["sourceTimestamp"] += 5_000  # the provider's time is information
    assert content_fingerprint(advanced, mapping) != content_fingerprint(base, mapping)
    pulse = copy.deepcopy(base)
    pulse["flow"][0]["lastPulseTime"] += 1
    assert content_fingerprint(pulse, mapping) != content_fingerprint(base, mapping)


# ================================================================================ freshness
def test_session_hours(settings: MonitorSettings) -> None:
    def ny(day: int, hour: int, minute: int, second: int = 0) -> int:
        return datetime_to_ns(datetime(2026, 12, day, hour + 5, minute, second, tzinfo=UTC))

    assert settings.in_session(ny(3, 9, 30))
    assert settings.in_session(ny(3, 15, 59, 59))
    assert not settings.in_session(ny(3, 9, 29, 59))
    assert not settings.in_session(ny(3, 16, 0))
    assert not settings.in_session(ny(5, 12, 0))  # Saturday
    assert not settings.in_session(ny(6, 12, 0))  # Sunday


def test_quality_of_each_verdict() -> None:
    assert {v for v, q in QUALITY_OF.items() if q.usable} == {
        Freshness.FRAIS,
        Freshness.INCHANGE,
        Freshness.A_CONFIRMER,
    }
    assert QUALITY_OF[Freshness.A_CONFIRMER] is QualityStatus.DEGRADED
    assert set(QUALITY_OF) == set(Freshness)


def test_fresh_then_unchanged_then_fresh_again(mapping: FederGexMapping, settings: MonitorSettings) -> None:
    mon = monitor("SPX", mapping, settings)
    base = payload()
    first = observe(mon, base, T_SESSION)
    assert first.freshness is Freshness.FRAIS and first.delta is None and first.unchanged_for_ns is None
    assert first.assessment.status is QualityStatus.OK
    assert first.snapshot is not None and first.snapshot.metrics["underlying.spot"].usable

    same = observe(mon, refreshed(base, 5), T_SESSION + 5 * NS)
    assert same.freshness is Freshness.INCHANGE and same.unchanged_for_ns == 5 * NS
    assert same.assessment.status is QualityStatus.OK
    assert same.delta is not None and not same.delta.content_changed

    moved = payload(ts_ms=T_SESSION_MS + 10_000, spot=6001.5, greek_source_ms=T_SESSION_MS + 9_000)
    fresh = observe(mon, moved, T_SESSION + 10 * NS)
    assert fresh.freshness is Freshness.FRAIS and fresh.unchanged_for_ns == 0
    assert fresh.delta is not None and fresh.delta.content_changed
    assert fresh.delta.metric_changes["underlying.spot"] == pytest.approx(1.5)
    assert fresh.delta.greek_time_advance_ns["delta"] == 10 * NS
    ids = [o.snapshot.header.event_id for o in (first, same, fresh) if o.snapshot is not None]
    assert ids == sorted(ids) and len(set(ids)) == 3


def test_frozen_content_without_greeks(mapping: FederGexMapping, settings: MonitorSettings) -> None:
    mon = monitor("QQQ", mapping, settings)
    data = payload("QQQ", spot=500.0, step=1.0, greeks=False)
    first = observe(mon, data, T_SESSION)
    assert first.freshness is Freshness.A_CONFIRMER
    assert first.assessment.status is QualityStatus.DEGRADED
    assert observe(mon, data, T_SESSION + 20 * NS).freshness is Freshness.INCHANGE
    frozen = observe(mon, data, T_SESSION + 31 * NS)
    assert frozen.freshness is Freshness.FIGE and frozen.unchanged_for_ns == 31 * NS
    assert frozen.assessment.status is QualityStatus.STALE
    assert "contenu identique depuis 31.0 s (limite 30 s)" in frozen.assessment.reasons
    assert frozen.snapshot is not None and not frozen.snapshot.metrics["underlying.spot"].usable
    assert "FIGE" in format_observation(frozen) and "contenu identique" in format_observation(frozen)
    thawed = observe(mon, payload("QQQ", spot=500.5, step=1.0, greeks=False), T_SESSION + 36 * NS)
    assert thawed.freshness is Freshness.FRAIS and thawed.unchanged_for_ns == 0


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"status": "stale"}, "statut annoncé par FederGEX : 'stale'"),
        ({"age_ms": 45_000}, "âge annoncé 45.0 s > limite 30 s"),
        ({"age_ms": None}, "âge annoncé (age_ms) absent"),
        ({"greek_source_ms": T_SESSION_MS - 40_000}, "heure source des Greeks vieille de 40 s"),
    ],
)
def test_stale_whatever_the_status_says(
    mapping: FederGexMapping, settings: MonitorSettings, overrides: dict[str, Any], reason: str
) -> None:
    obs = observe(monitor("SPX", mapping, settings), payload(**overrides), T_SESSION)
    assert obs.freshness is Freshness.PERIME
    assert obs.assessment.status is QualityStatus.STALE
    assert any(r.startswith(reason) for r in obs.assessment.reasons), obs.assessment.reasons
    assert obs.snapshot is not None and obs.snapshot.unavailable_metrics == tuple(obs.snapshot.metrics)


def test_old_greek_time_beats_frozen_check(mapping: FederGexMapping, settings: MonitorSettings) -> None:
    """Real case (2026-12-03 close): status stayed 'live' while the Greek time stopped."""
    mon = monitor("SPX", mapping, settings)
    data = payload()
    assert observe(mon, data, T_SESSION).freshness is Freshness.FRAIS
    obs = observe(mon, refreshed(data, 35), T_SESSION + 35 * NS)
    assert obs.freshness is Freshness.PERIME and obs.unchanged_for_ns == 35 * NS


@pytest.mark.parametrize(
    "when",
    [
        datetime(2026, 12, 3, 21, 0, tzinfo=UTC),  # 16:00 New York
        datetime(2026, 12, 3, 14, 0, tzinfo=UTC),  # 09:00 New York
        datetime(2026, 12, 5, 17, 0, tzinfo=UTC),  # Saturday noon
    ],
)
def test_outside_session(mapping: FederGexMapping, settings: MonitorSettings, when: datetime) -> None:
    at = datetime_to_ns(when)
    obs = observe(monitor("SPX", mapping, settings), payload(ts_ms=at // MS), at)
    assert obs.freshness is Freshness.HORS_SEANCE
    assert obs.assessment.status is QualityStatus.STALE
    assert obs.snapshot is not None and not obs.snapshot.metrics["underlying.spot"].usable


# =============================================================================== comparison
def test_compare_reports_what_moved(mapping: FederGexMapping) -> None:
    _, old, _ = snapshot_of(payload(), mapping)
    data = refreshed(payload(), 5)
    for block in data["state"].values():
        block["sourceTimestamp"] += 5_000
    data["spot"] = 6002.0
    data["strikes"] = [
        {"spx": 5995.0, "gammaVol": -2.5, "gammaOi": 20.0},  # -0.5
        {"spx": 6000.0, "gammaVol": 4.0, "gammaOi": 10.0},  # +3.0
        {"spx": 6010.0, "gammaVol": 0.1, "gammaOi": 1.0},  # added; 6005 removed
    ]
    data["flow"] = [
        _pulse(6000.0, last_ms=T_SESSION_MS + 4_000),
        _pulse(0),
        _pulse(6010.0, last_ms=T_SESSION_MS),
    ]
    parsed = parse_snapshot(body(data), "SPX", mapping)
    new, _ = build_snapshot(
        parsed,
        mapping,
        quality=QualityStatus.OK,
        event_id="e2",
        data_mode=DataMode.SYNTHETIC_TEST,
        ts_recv_ns=T_SESSION + 5_500 * MS,
        ts_recv_mono_ns=2,
    )
    delta = compare(old, new)
    assert delta.elapsed_ns == 5 * NS and delta.content_changed
    assert delta.metric_changes["underlying.spot"] == pytest.approx(2.0)
    assert delta.metric_changes["gamma.net_gex_vol"] == 0
    assert delta.strikes_added == (6010.0,) and delta.strikes_removed == (6005.0,)
    assert [(m.strike, m.metric, m.change) for m in delta.strike_moves] == [
        (6000.0, "gamma_vol", 3.0),
        (5995.0, "gamma_vol", -0.5),
    ]
    assert delta.new_pulses["flow"] == (6000.0, 6010.0)  # advanced, or new with a pulse time
    assert delta.new_pulses["build"] == ()
    assert delta.greek_time_advance_ns == {"charm": 5 * NS, "delta": 5 * NS, "vanna": 5 * NS}


def test_compare_skips_unavailable_values(mapping: FederGexMapping) -> None:
    _, old, _ = snapshot_of(payload(), mapping)
    data = payload()
    data["spot"] = None
    _, new, _ = snapshot_of(data, mapping)
    delta = compare(old, new)
    assert "underlying.spot" not in delta.metric_changes  # no invented 0 or difference


# ============================================================================ display, replay
def test_compact_magnitudes() -> None:
    assert compact(1.234e9) == "1.23 G"
    assert compact(-45.6e6) == "-45.60 M"
    assert compact(7_800) == "7.80 k"
    assert compact(12.3) == "12.30"


def test_observation_line(mapping: FederGexMapping, settings: MonitorSettings) -> None:
    mon = monitor("SPX", mapping, settings)
    line = format_observation(observe(mon, payload(), T_SESSION))
    assert line.startswith("15:00:00 SPX  FRAIS")
    for part in ("âge 0.4 s", "spot 6000.00", "zéro γ 5985.00", "GEX vol 1.23 G", "GEX OI -560.00 M"):
        assert part in line
    assert "3 strikes" in line and "Flow 2 niv." in line and "Build 1 niv." in line
    moved = payload(ts_ms=T_SESSION_MS + 5_000, spot=6001.0, greek_source_ms=T_SESSION_MS + 4_000)
    moved["flow"][0]["lastPulseTime"] = T_SESSION_MS + 4_000
    line = format_observation(observe(mon, moved, T_SESSION + 5 * NS))
    assert "spot 6001.00 (+1.00)" in line and "GEX vol 1.23 G (=)" in line
    assert "Flow 2 niv. (1 impulsion(s))" in line and "Greeks +5 s" in line


def _record(channel: str, data: dict[str, Any], at_ns: int, n: int) -> RawRecord:
    return RawRecord(
        record_id=f"fgx-test-{n:010d}",
        source=Source.FEDERGEX,
        stream=channel,
        data_mode=DataMode.SYNTHETIC_TEST,
        ts_recv_ns=at_ns,
        ts_recv_mono_ns=at_ns,
        body=body(data),
    )


def test_replay_merges_channels_in_receipt_order(mapping: FederGexMapping, settings: MonitorSettings) -> None:
    spx = [_record("SPX", payload(), T_SESSION, 1), _record("SPX", payload(), T_SESSION + 10 * NS, 3)]
    spy = [_record("SPY", payload("SPY", spot=600.0, step=1.0), T_SESSION + 5 * NS, 2)]
    monitors = build_monitors(
        ["SPX", "SPY"], mapping, settings, run_id="t", data_mode=DataMode.SYNTHETIC_TEST
    )
    lines: list[str] = []
    audit = replay({"SPX": list(reversed(spx)), "SPY": spy}, monitors, out=lines.append)
    assert [line.split()[1] for line in lines] == ["SPX", "SPY", "SPX"]
    assert [line.split()[0] for line in lines] == ["15:00:00", "15:00:05", "15:00:10"]
    assert audit.channels["SPX"].snapshots == 2
    assert dict(audit.channels["SPX"].verdicts) == {"FRAIS": 1, "INCHANGE": 1}
    text = audit.render(mapping.mapping_version)
    assert text.startswith("Audit des champs (correspondance federgex_snapshot_v1)")
    assert "SPX : 2 réponse(s) ; fraîcheur : FRAIS 1, INCHANGE 1" in text
    assert "blocs Greeks : charm 2, delta 2, vanna 2" in text
    assert "champs de la correspondance absents : aucun" in text
    assert "champs reçus inconnus de la correspondance : aucun" in text
    assert f"valeur non disponible : flow[].last_pulse_time (UNAVAILABLE : {SENTINEL_NO_PULSE}) : 2" in text
    quiet: list[str] = []
    quiet_monitors = build_monitors(["SPX"], mapping, settings, run_id="q", data_mode=DataMode.REPLAY)
    replay({"SPX": spx}, quiet_monitors, out=quiet.append, quiet=True)
    assert quiet == []


def test_field_audit_counts_problems(mapping: FederGexMapping, settings: MonitorSettings) -> None:
    mon = monitor("SPX", mapping, settings)
    audit = FieldAudit()
    data = payload()
    del data["netGexOi"]
    data["surprise"] = 1
    audit.add(observe(mon, data, T_SESSION))
    audit.add(mon.observe(b"not json", ts_recv_ns=T_SESSION + NS, ts_recv_mono_ns=2))
    text = audit.render("federgex_snapshot_v1")
    assert "fraîcheur : FRAIS 1, INVALIDE 1" in text
    assert "champs de la correspondance absents : netGexOi (1)" in text
    assert "champs reçus inconnus de la correspondance : surprise (1)" in text
    assert "anomalie : invalid JSON" in text
    assert "valeur non disponible : gamma.net_gex_oi (UNAVAILABLE : absent de la réponse) : 1" in text


def test_schema_change_is_flagged_on_the_line(mapping: FederGexMapping, settings: MonitorSettings) -> None:
    data = payload()
    del data["netGexOi"]
    data["surprise"] = 1
    del data["state"]["charm"]
    line = format_observation(observe(monitor("SPX", mapping, settings), data, T_SESSION))
    assert line.startswith("15:00:00 SPX  FRAIS")
    assert line.endswith(
        " !! bloc state.charm absent; 1 champ(s) de la correspondance absent(s); "
        "1 champ(s) inconnu(s) : schéma changé ?"
    )
    clean = format_observation(observe(monitor("SPX", mapping, settings), payload(), T_SESSION))
    assert "!!" not in clean


def test_archived_records_reads_the_archive(tmp_path: Path) -> None:
    codec = "zstd" if zstd_available() else "gzip"  # zstd needs Python 3.14
    with RawArchiveWriter(
        tmp_path, data_mode=DataMode.SYNTHETIC_TEST, run_id="t", compression=codec
    ) as writer:
        writer.append(_record("SPX", payload(), T_SESSION, 1))
        writer.append(_record("SPX", payload(), T_SESSION + NS, 2))
        writer.append(
            RawRecord(
                record_id="fgx-test-0000000003",
                source=Source.FEDERGEX,
                stream="SPX.http-error",
                data_mode=DataMode.SYNTHETIC_TEST,
                ts_recv_ns=T_SESSION + 2 * NS,
                ts_recv_mono_ns=3,
                body=b"{}",
            )
        )
    found = list(archived_records(tmp_path, "SPX", mode=DataMode.SYNTHETIC_TEST))
    assert [r.record_id for r in found] == ["fgx-test-0000000001", "fgx-test-0000000002"]
    assert list(archived_records(tmp_path, "SPX", "2026-12-03", mode=DataMode.SYNTHETIC_TEST)) == found
    assert list(archived_records(tmp_path, "SPX", "2026-12-04", mode=DataMode.SYNTHETIC_TEST)) == []
    assert list(archived_records(tmp_path, "SPX")) == []  # LIVE is never mixed with SYNTHETIC_TEST
    assert list(archived_records(tmp_path, "SPY", mode=DataMode.SYNTHETIC_TEST)) == []


# ==================================================================================== follow
class _FakeResult:
    def __init__(self, data: bytes, at_ns: int) -> None:
        self.body = data
        self.ts_recv_ns = at_ns
        self.ts_recv_mono_ns = at_ns


class _FakeCaptured:
    def __init__(self, ref: str) -> None:
        self.record_ref = ref


class _FakeCapture:
    def __init__(self) -> None:
        self.captured: list[_FakeCaptured] = []


class _FakeClient:
    """Answers from a script of synthetic bodies (or exceptions) per channel."""

    def __init__(
        self, script: dict[str, list[bytes | Exception]], clock: list[int], capture: _FakeCapture
    ) -> None:
        self.script = script
        self.clock = clock
        self.capture = capture
        self.calls: list[str] = []

    async def fetch(self, channel: str) -> _FakeResult:
        self.calls.append(channel)
        item = self.script[channel].pop(0)
        if isinstance(item, Exception):
            raise item
        self.capture.captured.append(_FakeCaptured(f"seg#{len(self.calls)}"))
        return _FakeResult(item, T_SESSION + self.clock[0])


def _run_follow(
    script: dict[str, list[bytes | Exception]],
    mapping: FederGexMapping,
    settings: MonitorSettings,
    rounds: int,
) -> tuple[list[str], FieldAudit, _FakeClient]:
    clock = [0]
    capture = _FakeCapture()
    client = _FakeClient(script, clock, capture)

    async def sleep(seconds: float) -> None:
        clock[0] += int(seconds * NS)

    monitors = build_monitors(list(script), mapping, settings, run_id="f", data_mode=DataMode.SYNTHETIC_TEST)
    lines: list[str] = []
    audit = asyncio.run(
        follow(
            client,  # type: ignore[arg-type]
            capture,  # type: ignore[arg-type]
            monitors,
            duration_s=5.0 * rounds - 0.5,
            interval_s=5.0,
            out=lines.append,
            mono_ns=lambda: clock[0],
            sleep=sleep,
        )
    )
    return lines, audit, client


def test_follow_polls_every_channel_each_interval(
    mapping: FederGexMapping, settings: MonitorSettings
) -> None:
    script: dict[str, list[bytes | Exception]] = {
        "SPX": [body(payload()), body(refreshed(payload(), 5)), SourceError("HTTP 503")],
        "SPY": [body(payload("SPY", spot=600.0, step=1.0))] * 3,
    }
    lines, audit, client = _run_follow(script, mapping, settings, rounds=3)
    assert client.calls == ["SPX", "SPY"] * 3
    assert audit.channels["SPX"].snapshots == 2 and audit.channels["SPY"].snapshots == 3
    assert "SPX  ERREUR : HTTP 503" in lines
    assert lines[0].startswith("15:00:00 SPX  FRAIS") and lines[2].startswith("15:00:05 SPX  INCHANGE")


def test_follow_stops_on_authentication_error(mapping: FederGexMapping, settings: MonitorSettings) -> None:
    script: dict[str, list[bytes | Exception]] = {"SPX": [AuthenticationError("401")]}
    with pytest.raises(AuthenticationError):
        _run_follow(script, mapping, settings, rounds=1)


def test_follow_keeps_a_given_audit(mapping: FederGexMapping, settings: MonitorSettings) -> None:
    audit = FieldAudit()
    clock = [0]
    capture = _FakeCapture()
    client = _FakeClient({"SPX": [body(payload())]}, clock, capture)
    monitors = build_monitors(["SPX"], mapping, settings, run_id="k", data_mode=DataMode.SYNTHETIC_TEST)
    returned = asyncio.run(
        follow(
            client,  # type: ignore[arg-type]
            capture,  # type: ignore[arg-type]
            monitors,
            duration_s=1.0,
            interval_s=5.0,
            out=lambda _line: None,
            mono_ns=lambda: clock[0],
            audit=audit,
        )
    )
    assert returned is audit and audit.channels["SPX"].snapshots == 1


def test_follow_hands_each_observation_to_show(mapping: FederGexMapping, settings: MonitorSettings) -> None:
    clock = [0]
    capture = _FakeCapture()
    client = _FakeClient({"SPX": [body(payload()), SourceError("HTTP 503")]}, clock, capture)

    async def sleep(seconds: float) -> None:
        clock[0] += int(seconds * NS)

    monitors = build_monitors(["SPX"], mapping, settings, run_id="s", data_mode=DataMode.SYNTHETIC_TEST)
    shown: list[SnapshotObservation] = []
    lines: list[str] = []
    asyncio.run(
        follow(
            client,  # type: ignore[arg-type]
            capture,  # type: ignore[arg-type]
            monitors,
            duration_s=9.5,
            interval_s=5.0,
            out=lines.append,
            mono_ns=lambda: clock[0],
            sleep=sleep,
            show=shown.append,
        )
    )
    assert [o.freshness for o in shown] == [Freshness.FRAIS]
    assert lines == ["SPX  ERREUR : HTTP 503"]  # errors are always printed


def _obs(seconds: int, verdict: Freshness, *, issues: tuple[str, ...] = ()) -> SnapshotObservation:
    t = T_SESSION + seconds * NS
    return SnapshotObservation(
        "SPX",
        t,
        verdict,
        QualityAssessment("federgex:SPX", QualityStatus.OK, t),
        None,
        None,
        None,
        issues,
        (),
        (),
    )


def test_calm_display_prints_state_changes_and_summaries() -> None:
    lines: list[str] = []
    calm = CalmDisplay(lines.append, summary_every_s=60)
    sequence = [
        _obs(0, Freshness.FRAIS),
        _obs(5, Freshness.INCHANGE),
        _obs(10, Freshness.FRAIS),
        _obs(15, Freshness.FIGE),
        _obs(20, Freshness.FIGE),
        _obs(25, Freshness.FIGE),
        _obs(30, Freshness.FRAIS),
        _obs(35, Freshness.FRAIS, issues=("anomalie de test",)),
        _obs(40, Freshness.FRAIS, issues=("anomalie de test",)),
        _obs(45, Freshness.FRAIS),
        _obs(60, Freshness.FRAIS),
        _obs(65, Freshness.FRAIS),
    ]
    for obs in sequence:
        calm(obs)
    assert [line[:21] for line in lines] == [
        "15:00:00 SPX  FRAIS  ",
        "15:00:15 SPX  FIGE   ",
        "15:00:30 SPX  FRAIS  ",
        "15:00:35 SPX  FRAIS  ",
        "15:00:45 SPX  FRAIS  ",
        "15:01:00 SPX  résumé ",
    ]
    assert lines[-1] == (
        "15:01:00 SPX  résumé des 1 dernières minutes : 11 réponse(s) (FIGE 3, FRAIS 7, INCHANGE 1)"
    )


def test_verdict_log_holds_time_channel_and_verdict_only(tmp_path: Path) -> None:
    log = VerdictLog(tmp_path / "federgex" / "fraicheur_direct_r.jsonl")
    log(_obs(0, Freshness.FRAIS))
    log(_obs(5, Freshness.PERIME))
    log.close()
    log(_obs(10, Freshness.FRAIS))  # closed: ignored
    rows = [json.loads(x) for x in log.path.read_text(encoding="utf-8").splitlines()]
    assert rows == [
        {"t_recv_ns": T_SESSION, "canal": "SPX", "fraicheur": "FRAIS"},
        {"t_recv_ns": T_SESSION + 5 * NS, "canal": "SPX", "fraicheur": "PERIME"},
    ]


def test_calm_option_of_the_follow_command() -> None:
    parser = cli.build_parser()
    assert parser.parse_args(["federgex", "suivre", "--calme"]).calme is True
    assert parser.parse_args(["federgex", "suivre"]).calme is False


# ======================================================================================= CLI
def test_cli_replay_without_archive(
    tmp_path: Path, project_root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    shutil.copytree(project_root / "config", tmp_path / "config")
    shutil.copy(project_root / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    assert cli.main(["federgex", "rejouer"]) == 1
    out = capsys.readouterr().out
    assert "Rejeu FederGEX : SPX 0 réponse(s), SPY 0 réponse(s)" in out
    assert "Aucune réponse archivée" in out


# ================================================================== real archive (local only)
@pytest.mark.live
def test_real_archive_is_fully_mapped(
    project_root: Path, mapping: FederGexMapping, settings: MonitorSettings
) -> None:
    """Runs only with --run-live, over the user's own local archive. Asserts structure only:
    no FederGEX value is written in this file."""
    data_dir = project_root / "data"
    records = {ch: list(archived_records(data_dir, ch)) for ch in ("SPX", "SPY")}
    if not any(records.values()):
        pytest.skip("aucune réponse FederGEX réelle archivée sur cette machine")
    monitors = build_monitors(list(records), mapping, settings, run_id="real", data_mode=DataMode.REPLAY)
    audit = replay(records, monitors, out=lambda _line: None)
    for channel, recs in records.items():
        if not recs:
            continue
        a = audit.channels[channel]
        assert a.snapshots == len(recs)
        assert not a.missing, f"{channel}: champs absents {dict(a.missing)}"
        assert not a.unknown, f"{channel}: champs inconnus {dict(a.unknown)}"
        assert "INVALIDE" not in a.verdicts
        assert set(a.greeks_seen) == {"delta", "vanna", "charm"}
