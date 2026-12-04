"""FederGEX adapter: pacing, retries, key handling, raw capture and schema discovery.

Every HTTP exchange here goes through httpx.MockTransport with SYNTHETIC bodies. Those bodies
test FLUXES logic (name matching, path inventory, classification); they make no claim about
the structure of real FederGEX responses, which is unknown until real payloads are inspected.
"""

from __future__ import annotations

import asyncio
import json
import random
from collections.abc import Callable
from itertools import pairwise
from pathlib import Path
from typing import Any

import httpx
import pytest

from fluxes.config.models import FederGexSettings
from fluxes.core.enums import DataMode, FieldVerification
from fluxes.core.errors import (
    AuthenticationError,
    ConfigurationError,
    ContractViolationError,
    RateLimitedError,
    SecretMissingError,
    SourceError,
    SourceNotConfiguredError,
    SourceUnavailableError,
)
from fluxes.core.ids import IdSequence
from fluxes.core.time import NS_PER_S
from fluxes.ingestion.federgex.capture import Classification, SnapshotCapture, stream_name
from fluxes.ingestion.federgex.client import (
    KEY_INJECTION_ENV,
    PROXY_PLACEHOLDER,
    FederGexClient,
    FetchResult,
    key_injection_from_env,
)
from fluxes.ingestion.federgex.discovery import discover, parse_payload, render_markdown
from fluxes.ingestion.federgex.field_registry import (
    EXPECTED_FIELDS,
    KNOWN_LIMITATIONS,
    SOURCE_LIMITATIONS,
    SUPPORT_LIMITATIONS,
    normalize_name,
)
from fluxes.ingestion.federgex.probe import run_probe
from fluxes.ingestion.federgex.throttle import RateLimiter, RetryPolicy, parse_retry_after
from fluxes.storage.raw_archive import RawArchiveWriter, iter_records
from fluxes_testkit import NS, T0

pytestmark = pytest.mark.unit

SYNTHETIC_KEY = "synthetic-test-key-0000"  # not a real credential, not in the provider's key format
BASE = "https://api.invalid"  # reserved TLD (RFC 2606): never a real host


def settings(**api_overrides: Any) -> FederGexSettings:
    api: dict[str, Any] = {
        "base_url": BASE,
        "snapshot_path_template": "/v0/{ticker}",
        "auth": {"method": "header", "name": "X-Test-Key", "scheme": None},
        "documented_rate_limit": {"max_requests_per_minute": None, "source": None},
    }
    api.update(api_overrides)
    return FederGexSettings.model_validate(
        {
            "schema_version": 1,
            "api": api,
            "channels": {"priority": ["SPX", "SPY"], "context": ["QQQ"], "enabled": ["SPX", "SPY"]},
            "polling": {
                "interval_seconds": 5.0,
                "min_interval_seconds": 3.0,
                "local_max_requests_per_minute": 30,
                "timeout_seconds": 10.0,
            },
            "retry": {
                "max_attempts": 3,
                "base_delay_seconds": 1.0,
                "max_delay_seconds": 60.0,
                "retry_on_status": [429, 500, 502, 503, 504],
            },
            "freshness": {"max_snapshot_age_seconds": 30.0, "frozen_after_seconds": 30.0},
            "mapping_file": "mappings/federgex_snapshot_v1.yaml",
        }
    )


class FakeClock:
    """Deterministic wall + monotonic clocks; sleeping advances both."""

    def __init__(self) -> None:
        self.mono = 1_000 * NS
        self.wall = T0
        self.sleeps: list[float] = []

    def mono_ns(self) -> int:
        return self.mono

    def wall_ns(self) -> int:
        return self.wall

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        step = int(seconds * NS_PER_S)
        self.mono += step
        self.wall += step


Handler = Callable[[httpx.Request], httpx.Response]


def run_client(
    handler: Handler,
    action: Callable[[FederGexClient], Any],
    *,
    cfg: FederGexSettings | None = None,
    clock: FakeClock | None = None,
    on_response: Callable[[FetchResult], object] | None = None,
    api_key: str | None = SYNTHETIC_KEY,
    key_injection: Any = "client",
) -> Any:
    clock = clock or FakeClock()

    async def main() -> Any:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            client = FederGexClient(
                cfg or settings(),
                api_key=api_key,
                key_injection=key_injection,
                http=http,
                on_response=on_response,
                wall_ns=clock.wall_ns,
                mono_ns=clock.mono_ns,
                sleep=clock.sleep,
                rng=random.Random(7),
            )
            return await action(client)

    return asyncio.run(main())


def ok_json(payload: object) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    return handler


# ---------------------------------------------------------------- configuration & key handling


def test_unconfigured_api_refuses_to_start() -> None:
    cfg = settings(base_url=None, auth={"method": None, "name": None, "scheme": None})
    with pytest.raises(SourceNotConfiguredError) as info:
        FederGexClient(cfg, api_key=SYNTHETIC_KEY)
    assert "api.base_url" in str(info.value)
    assert "api.auth.name" in str(info.value)


def test_client_mode_requires_key() -> None:
    with pytest.raises(SecretMissingError):
        FederGexClient(settings(), api_key=None)


def test_proxy_mode_rules() -> None:
    with pytest.raises(ConfigurationError):
        FederGexClient(settings(), api_key=SYNTHETIC_KEY, key_injection="proxy")
    query_auth = settings(auth={"method": "query", "name": "k", "scheme": None})
    with pytest.raises(ConfigurationError):
        FederGexClient(query_auth, api_key=None, key_injection="proxy")


def test_key_injection_env() -> None:
    assert key_injection_from_env({}) == "client"
    assert key_injection_from_env({KEY_INJECTION_ENV: " Proxy "}) == "proxy"
    with pytest.raises(ConfigurationError):
        key_injection_from_env({KEY_INJECTION_ENV: "both"})


def test_header_auth_and_url() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"synthetic": True})

    run_client(handler, lambda c: c.fetch("SPX"))
    request = seen[0]
    assert str(request.url) == f"{BASE}/v0/SPX"
    assert request.headers["X-Test-Key"] == SYNTHETIC_KEY
    assert request.headers["Accept"] == "application/json"
    assert request.headers["User-Agent"].startswith("FLUXES/")


def test_scheme_prefix_and_query_auth() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={})

    bearer = settings(auth={"method": "header", "name": "Authorization", "scheme": "Bearer"})
    run_client(handler, lambda c: c.fetch("SPY"), cfg=bearer)
    assert seen[-1].headers["Authorization"] == f"Bearer {SYNTHETIC_KEY}"
    query = settings(auth={"method": "query", "name": "k", "scheme": None})
    run_client(handler, lambda c: c.fetch("SPY"), cfg=query)
    assert seen[-1].url.params["k"] == SYNTHETIC_KEY


def test_proxy_mode_sends_only_a_placeholder() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={})

    run_client(handler, lambda c: c.fetch("SPX"), api_key=None, key_injection="proxy")
    assert seen[0].headers["X-Test-Key"] == PROXY_PLACEHOLDER  # the egress proxy overwrites it
    assert SYNTHETIC_KEY not in str(seen[0].url)


def test_undeclared_channel_refused() -> None:
    with pytest.raises(ConfigurationError):
        run_client(ok_json({}), lambda c: c.fetch("AAPL"))
    with pytest.raises(ConfigurationError):
        run_client(ok_json({}), lambda c: c.fetch("../SPX"))


def test_extra_placeholder_in_template_refused() -> None:
    cfg = settings(snapshot_path_template="/v0/{ticker}/{date}")
    with pytest.raises(ConfigurationError):
        run_client(ok_json({}), lambda c: c.fetch("SPX"), cfg=cfg)


# ---------------------------------------------------------------- statuses, retries, pacing


def test_auth_failure_is_not_retried_and_hides_key() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(401, text="unauthorized")

    with pytest.raises(AuthenticationError) as info:
        run_client(handler, lambda c: c.fetch("SPX"))
    assert len(calls) == 1
    assert SYNTHETIC_KEY not in str(info.value)


def test_client_error_not_retried() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(404, text="not found")

    with pytest.raises(SourceError) as info:
        run_client(handler, lambda c: c.fetch("SPX"))
    assert len(calls) == 1
    assert "404" in str(info.value)


def test_redirect_not_followed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "https://elsewhere.invalid/x"})

    with pytest.raises(SourceError) as info:
        run_client(handler, lambda c: c.fetch("SPX"))
    assert "redirect" in str(info.value)


def test_server_error_retried_then_success() -> None:
    statuses = iter([503, 502, 200])

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(next(statuses), json={"synthetic": True})

    results: list[FetchResult] = []
    result = run_client(handler, lambda c: c.fetch("SPX"), on_response=results.append)
    assert result.ok
    assert result.attempt == 3
    assert [r.status_code for r in results] == [503, 502, 200]  # every response handed over


def test_server_error_exhausts_attempts() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    with pytest.raises(SourceUnavailableError):
        run_client(handler, lambda c: c.fetch("SPX"))


def test_network_error_retried_then_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("synthetic connection failure", request=request)

    with pytest.raises(SourceUnavailableError) as info:
        run_client(handler, lambda c: c.fetch("SPX"))
    assert "ConnectError after 3 attempt(s)" in str(info.value)


def test_429_with_retry_after_waits_then_succeeds() -> None:
    clock = FakeClock()
    statuses = iter([429, 200])

    def handler(request: httpx.Request) -> httpx.Response:
        status = next(statuses)
        return httpx.Response(status, headers={"Retry-After": "12"} if status == 429 else {}, json={})

    start = clock.mono
    result = run_client(handler, lambda c: c.fetch("SPX"), clock=clock)
    assert result.ok
    assert clock.mono - start >= 12 * NS  # honoured Retry-After


def test_429_beyond_max_delay_raises_with_retry_after() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "3600"})

    with pytest.raises(RateLimitedError) as info:
        run_client(handler, lambda c: c.fetch("SPX"))
    assert info.value.retry_after_s == 3600


def test_429_cooldown_blocks_other_channels() -> None:
    clock = FakeClock()
    responses = iter([httpx.Response(429, headers={"Retry-After": "3600"}), httpx.Response(200, json={})])

    def handler(request: httpx.Request) -> httpx.Response:
        return next(responses)

    async def action(client: FederGexClient) -> None:
        with pytest.raises(RateLimitedError):
            await client.fetch("SPX")
        before = clock.mono
        await client.fetch("SPY")  # different channel: must still respect the global cooldown
        assert clock.mono - before >= 3500 * NS

    run_client(handler, action, clock=clock)


def test_min_interval_between_requests_of_same_channel() -> None:
    clock = FakeClock()
    sent_at: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent_at.append(clock.mono)
        return httpx.Response(200, json={})

    async def action(client: FederGexClient) -> None:
        for _ in range(3):
            await client.fetch("SPX")

    run_client(handler, action, clock=clock)
    gaps = [b - a for a, b in pairwise(sent_at)]
    assert all(gap >= 3 * NS for gap in gaps)


def test_rate_limiter_global_window() -> None:
    limiter = RateLimiter(min_interval_ns=1, windows=[(2, 60 * NS)])
    limiter.record("A", 0)
    limiter.record("B", 1)
    assert limiter.delay_ns("C", 2) == 60 * NS - 2
    assert limiter.delay_ns("C", 60 * NS - 1) == 1
    assert limiter.delay_ns("C", 60 * NS) == 0  # the first request leaves the window at exactly 60 s
    limiter.block_until(100 * NS)
    assert limiter.delay_ns("C", 90 * NS) == 10 * NS
    limiter.block_until(50 * NS)  # a shorter cooldown never shortens the current one
    assert limiter.blocked_until_ns == 100 * NS


def test_retry_policy_and_jitter_bounds() -> None:
    policy = RetryPolicy(4, NS, 10 * NS, frozenset({429, 503}))
    assert [policy.cap_ns(a) for a in (1, 2, 3, 4, 5)] == [NS, 2 * NS, 4 * NS, 8 * NS, 10 * NS]
    rng = random.Random(1)
    assert all(0 <= policy.backoff_ns(3, rng) <= 4 * NS for _ in range(200))
    with pytest.raises(ContractViolationError):
        RetryPolicy(3, NS, 10 * NS, frozenset({401}))
    with pytest.raises(ContractViolationError):
        policy.cap_ns(0)


def test_parse_retry_after() -> None:
    assert parse_retry_after(None, T0) is None
    assert parse_retry_after("7", T0) == 7 * NS
    assert parse_retry_after("soon", T0) is None
    # 2026-12-03T14:30:30Z = T0 + 30 s, written as an HTTP-date
    assert parse_retry_after("Thu, 03 Dec 2026 14:30:30 GMT", T0) == 30 * NS
    assert parse_retry_after("Thu, 03 Dec 2026 14:29:00 GMT", T0) == 0
    assert parse_retry_after("Thu, 03 Dec 2026 14:30:30 +0100", T0) is None


def test_unreadable_retry_after_uses_most_conservative_delay() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, headers={"Retry-After": "later please"})

    cfg = settings()
    cfg = cfg.model_copy(update={"retry": cfg.retry.model_copy(update={"max_delay_seconds": 5.0})})
    clock = FakeClock()
    with pytest.raises(SourceUnavailableError):
        run_client(handler, lambda c: c.fetch("SPX"), cfg=cfg, clock=clock)
    assert clock.sleeps[:2] == [5.0, 5.0]


def test_only_safe_response_headers_kept() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={}, headers={"Set-Cookie": "session=abc", "ETag": "x1", "X-Debug": "k"}
        )

    result = run_client(handler, lambda c: c.fetch("SPX"))
    assert dict(result.headers).keys() == {"etag", "content-type", "content-length"}


# ---------------------------------------------------------------- capture & probe


def test_capture_classifies_and_archives(tmp_path: Path) -> None:
    bodies = iter(
        [
            httpx.Response(200, content=b'{"synthetic": 1}'),
            httpx.Response(200, content=b'{"synthetic": 1}'),  # identical => duplicate
            httpx.Response(200, content=b"<html>maintenance</html>"),
            httpx.Response(404, content=b'{"error": "synthetic"}'),
        ]
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return next(bodies)

    with RawArchiveWriter(
        tmp_path, data_mode=DataMode.SYNTHETIC_TEST, run_id="run1", compression="none"
    ) as w:
        capture = SnapshotCapture(
            w, ids=IdSequence("fgx", "run1"), data_mode=DataMode.SYNTHETIC_TEST, keep_bodies=True
        )

        async def action(client: FederGexClient) -> None:
            await client.fetch("SPX")
            await client.fetch("SPX")
            await client.fetch("SPX")
            with pytest.raises(SourceError):
                await client.fetch("SPX")

        run_client(handler, action, on_response=capture)
    kinds = [c.classification for c in capture.captured]
    assert kinds == [
        Classification.SNAPSHOT,
        Classification.SNAPSHOT,
        Classification.INVALID,
        Classification.HTTP_ERROR,
    ]
    assert [c.duplicate_of_previous for c in capture.captured] == [False, True, False, False]
    assert capture.bodies["SPX"] == [b'{"synthetic": 1}', b'{"synthetic": 1}']
    stored = {
        record.stream: record
        for segment in sorted(tmp_path.rglob("*.jsonl"))
        for record in iter_records(segment)
    }
    assert set(stored) == {"SPX", "SPX.invalid", "SPX.http-error"}
    assert stored["SPX.invalid"].body == b"<html>maintenance</html>"  # exact bytes kept
    assert stored["SPX.http-error"].meta["http_status"] == 404
    assert SYNTHETIC_KEY not in json.dumps([dict(r.meta) for r in stored.values()])


def test_stream_names_are_path_safe() -> None:
    assert stream_name("SPX", Classification.INVALID) == "SPX.invalid"
    assert stream_name("SPY", Classification.HTTP_ERROR) == "SPY.http-error"


def test_probe_rounds_interval_and_auth_stop() -> None:
    clock = FakeClock()
    sent: list[tuple[str, int]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, clock.mono))
        return httpx.Response(200, json={})

    async def action(client: FederGexClient) -> Any:
        return await run_probe(
            client,
            channels=["SPX", "SPY"],
            samples=3,
            interval_s=5.0,
            mono_ns=clock.mono_ns,
            sleep=clock.sleep,
        )

    outcomes = run_client(handler, action, clock=clock)
    assert {k: v.successes for k, v in outcomes.items()} == {"SPX": 3, "SPY": 3}
    spx_times = [t for path, t in sent if path.endswith("SPX")]
    assert all(b - a >= 5 * NS for a, b in pairwise(spx_times))

    def deny(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403)

    async def probe(client: FederGexClient) -> Any:
        return await run_probe(client, channels=["SPX"], samples=2, interval_s=5.0)

    with pytest.raises(AuthenticationError):
        run_client(deny, probe)


def test_probe_bounds() -> None:
    async def probe(client: FederGexClient) -> Any:
        return await run_probe(client, channels=["SPX"], samples=0, interval_s=5.0)

    with pytest.raises(ContractViolationError):
        run_client(ok_json({}), probe)


# ---------------------------------------------------------------- discovery


def test_parse_payload_reports_anomalies() -> None:
    assert parse_payload(b"").error == "empty body"
    assert "byte-order mark" in (parse_payload(b'\xef\xbb\xbf{"a":1}').error or "")
    assert "not UTF-8" in (parse_payload(b'{"a":"\xff"}').error or "")
    assert "invalid JSON" in (parse_payload(b"{oops").error or "")
    dup = parse_payload(b'{"a": 1, "a": 2}')
    assert dup.ok and dup.duplicate_keys == ("a",) and dup.value == {"a": 2}
    nan = parse_payload(b'{"a": NaN, "b": Infinity}')
    assert nan.ok and nan.nonfinite_tokens == 2


def test_registry_comes_from_the_specification() -> None:
    names = [f.name for f in EXPECTED_FIELDS]
    assert "zeroGamma" in names and "lastPulseIsAdd" in names and "IV Calls" in names
    # Evidence after the provider's written support reply (2026-12-04): confirmed meaning, unit
    # and timestamp, except the implied volatilities (unit, expiration and method not stated).
    evidence = {f.name: f.verification for f in EXPECTED_FIELDS}
    confirmed = ("DEX", "Vanna", "Charm", "zeroGamma", "netGexOi", "gammaVol", "lastPulseTime", "age_ms")
    assert {evidence[name] for name in confirmed} == {FieldVerification.CONFIRMED}
    assert evidence["IV Calls"] is evidence["IV Puts"] is FieldVerification.OBSERVED
    assert evidence["ticker"] is FieldVerification.OBSERVED
    assert len(KNOWN_LIMITATIONS) == 8 and len(SUPPORT_LIMITATIONS) == 4
    assert SOURCE_LIMITATIONS == KNOWN_LIMITATIONS + SUPPORT_LIMITATIONS
    assert normalize_name("IV Calls") == normalize_name("iv_calls") == normalize_name("ivCalls")


def _synthetic_bodies() -> list[bytes]:
    """Synthetic structure invented for the TEST ONLY (not FederGEX's format)."""
    strikes = {str(5000 + 5 * i): {"gammaVol": float(i), "unrelatedA": i} for i in range(10)}
    base: dict[str, Any] = {
        "zeroGamma": 1.5,
        "fetched_at": "2026-12-03T14:30:00Z",
        "emitted": 1_796_308_200_000,
        "byStrike": strikes,
        "rows": [{"name": "Vanna", "value": 1}, {"name": "other", "value": 2}],
        "IV calls": 0.2,
        "odd key.x": None,
    }
    second = dict(base, zeroGamma=1.75)
    return [json.dumps(base).encode(), json.dumps(second).encode(), json.dumps(second).encode(), b"not json"]


def test_discovery_inventory_and_matching() -> None:
    report = discover(_synthetic_bodies(), label="SYNTHETIC")
    assert (report.payloads_total, report.payloads_parsed, report.distinct_bodies) == (4, 3, 3)
    assert report.parse_errors == ("#4: invalid JSON: Expecting value (line 1, column 1)",)
    paths = {p.path: p for p in report.paths}
    assert "$.byStrike{*}.gammaVol" in paths  # numeric-keyed object collapsed
    assert paths["$.byStrike{*}.gammaVol"].occurrences == 30
    assert paths["$.zeroGamma"].changed_between_payloads == 1  # changed once over 2 comparisons
    assert paths["$.zeroGamma"].comparisons == 2
    assert paths["$.emitted"].epoch_unit_hint == "ms"
    assert paths["$.fetched_at"].iso_timestamp_values == 3
    assert '$["odd key.x"]' in paths
    matches = {m.name: m for m in report.matches}
    assert matches["zeroGamma"].key_paths_exact == ("$.zeroGamma",)
    assert matches["gammaVol"].key_paths_exact == ("$.byStrike{*}.gammaVol",)
    assert matches["IV Calls"].key_paths_normalized == ('$["IV calls"]',)
    assert matches["Vanna"].value_paths == ("$.rows[].name",)
    assert not matches["DEX"].found
    assert "$.byStrike{*}.unrelatedA" in report.unexpected
    assert "$.zeroGamma" not in report.unexpected


def test_discovery_markdown_is_explicit() -> None:
    text = render_markdown(discover(_synthetic_bodies(), label="SYNTHETIC"))
    assert "Découverte du schéma FederGEX - SYNTHETIC" in text
    assert "ne pas le publier" in text
    assert "DEX" in text and "UNAVAILABLE" in text
    assert "identiques octet pour octet" in text
    assert KNOWN_LIMITATIONS[0] in text
