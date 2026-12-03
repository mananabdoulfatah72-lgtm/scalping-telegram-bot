"""Async HTTP client for the FederGEX API: read-only, paced, fail-closed.

Nothing about the provider's API is assumed. Base URL, path template, authentication and the
documented rate limit come from ``config/sources/federgex.yaml``, which stays null until it is
filled from the user's own FederGEX documentation; until then the client refuses to start.

Key handling (spec 3.1):

* ``client`` injection (default, user's PC): the key comes from FLUXES_FEDERGEX_API_KEY
  (git-ignored .env) and is added to each request as configured;
* ``proxy`` injection: an egress proxy overwrites the auth header of requests to the FederGEX
  host with the real key, so the key never enters this process (header authentication only).
  The client sends the placeholder ``proxy-injected`` in that header.

The key is never logged, archived, or written into an exception message. Redirects are not
followed (a redirect could carry the key to another host). Every HTTP response received -
success or error - is handed to ``on_response`` BEFORE any decision, so it can be archived.
"""

from __future__ import annotations

import asyncio
import random
import re
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType, TracebackType
from typing import Final, Literal
from urllib.parse import quote

import httpx

from fluxes import __version__
from fluxes.config.models import FederGexSettings
from fluxes.core.errors import (
    AuthenticationError,
    ConfigurationError,
    RateLimitedError,
    SecretMissingError,
    SourceError,
    SourceNotConfiguredError,
    SourceUnavailableError,
)
from fluxes.core.time import NS_PER_S
from fluxes.ingestion.federgex.throttle import (
    BURST_MARGIN_NS,
    WINDOW_NS,
    RateLimiter,
    RetryPolicy,
    parse_retry_after,
)

KeyInjection = Literal["client", "proxy"]
KEY_INJECTION_ENV: Final = "FLUXES_FEDERGEX_KEY_INJECTION"
USER_AGENT: Final = f"FLUXES/{__version__}"
PROXY_PLACEHOLDER: Final = "proxy-injected"
_TICKER_RE: Final = re.compile(r"^[A-Z0-9][A-Z0-9._-]{0,15}$")
SAFE_RESPONSE_HEADERS: Final = frozenset(
    {
        "age",
        "cache-control",
        "content-length",
        "content-type",
        "date",
        "etag",
        "last-modified",
        "ratelimit",
        "ratelimit-limit",
        "ratelimit-policy",
        "ratelimit-remaining",
        "ratelimit-reset",
        "retry-after",
        "x-ratelimit-limit",
        "x-ratelimit-remaining",
        "x-ratelimit-reset",
    }
)
"""Only these response headers are kept with the archived body (no cookies, no echoed tokens)."""


def limiter_windows(settings: FederGexSettings) -> list[tuple[int, int]]:
    """(max requests, window ns) pairs: the per-minute cap, plus the documented burst limit
    widened by BURST_MARGIN_NS."""
    windows = [(settings.effective_max_requests_per_minute, WINDOW_NS)]
    limits = settings.api.documented_rate_limit
    if limits.burst_max_requests is not None and limits.burst_window_seconds is not None:
        windows.append(
            (limits.burst_max_requests, int(limits.burst_window_seconds * NS_PER_S) + BURST_MARGIN_NS)
        )
    return windows


def key_injection_from_env(environ: Mapping[str, str]) -> KeyInjection:
    value = environ.get(KEY_INJECTION_ENV, "").strip().lower() or "client"
    if value == "client":
        return "client"
    if value == "proxy":
        return "proxy"
    raise ConfigurationError(f"{KEY_INJECTION_ENV} must be 'client' or 'proxy', not {value!r}")


@dataclass(frozen=True, slots=True)
class FetchResult:
    """One HTTP response, exactly as received, with its transport timestamps."""

    ticker: str
    attempt: int
    status_code: int
    body: bytes
    content_type: str | None
    ts_sent_ns: int
    """Wall clock (UTC ns) just before the request left."""
    ts_recv_ns: int
    """Wall clock (UTC ns) once the whole body was received: the knowledge time."""
    ts_recv_mono_ns: int
    elapsed_ns: int
    headers: Mapping[str, str]

    @property
    def ok(self) -> bool:
        return self.status_code == 200


class FederGexClient:
    def __init__(
        self,
        settings: FederGexSettings,
        *,
        api_key: str | None,
        key_injection: KeyInjection = "client",
        http: httpx.AsyncClient | None = None,
        on_response: Callable[[FetchResult], object] | None = None,
        wall_ns: Callable[[], int] = time.time_ns,
        mono_ns: Callable[[], int] = time.monotonic_ns,
        sleep: Callable[[float], Awaitable[object]] = asyncio.sleep,
        rng: random.Random | None = None,
    ) -> None:
        missing = settings.missing_api_fields()
        if missing:
            raise SourceNotConfiguredError(
                "FederGEX API not configured: "
                + ", ".join(missing)
                + " still null in config/sources/federgex.yaml (fill them from your FederGEX documentation)"
            )
        if key_injection == "client":
            if not api_key:
                raise SecretMissingError("FLUXES_FEDERGEX_API_KEY is empty: put the key in the .env file")
        else:
            if api_key is not None:
                raise ConfigurationError("proxy key injection: the key must not be loaded into the process")
            if settings.api.auth.method != "header":
                raise ConfigurationError("proxy key injection only works with header authentication")
        self._settings = settings
        self._key = api_key
        self._injection: KeyInjection = key_injection
        self._own_http = http is None
        self._http = http or httpx.AsyncClient(
            timeout=httpx.Timeout(settings.polling.timeout_seconds),
            follow_redirects=False,
            trust_env=True,
        )
        self._policy = RetryPolicy.from_settings(settings.retry)
        self._limiter = RateLimiter(
            min_interval_ns=int(settings.polling.min_interval_seconds * NS_PER_S),
            windows=limiter_windows(settings),
        )
        self._on_response = on_response
        self._wall = wall_ns
        self._mono = mono_ns
        self._sleep = sleep
        self._rng = rng or random.Random()  # noqa: S311 - jitter only
        self._channels = frozenset(settings.channels.priority) | frozenset(settings.channels.context)

    async def __aenter__(self) -> FederGexClient:
        return self

    async def __aexit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._own_http:
            await self._http.aclose()

    @property
    def limiter(self) -> RateLimiter:
        return self._limiter

    # ------------------------------------------------------------------------- request building
    def _check_ticker(self, ticker: str) -> None:
        if not _TICKER_RE.match(ticker) or ticker not in self._channels:
            raise ConfigurationError(f"channel {ticker!r} is not declared in config/sources/federgex.yaml")

    def url_for(self, ticker: str) -> str:
        """Full URL WITHOUT credentials (safe to log)."""
        self._check_ticker(ticker)
        api = self._settings.api
        if api.base_url is None or api.snapshot_path_template is None:  # guarded in __init__
            raise SourceNotConfiguredError("FederGEX API not configured")
        path = api.snapshot_path_template.replace("{ticker}", quote(ticker, safe=""))
        if "{" in path or "}" in path:
            raise ConfigurationError("snapshot_path_template contains a placeholder other than {ticker}")
        return f"{api.base_url}{path}"

    def _build_request(self, ticker: str) -> httpx.Request:
        headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
        params: dict[str, str] = {}
        auth = self._settings.api.auth
        if auth.name is not None:
            if self._injection == "proxy":
                headers[auth.name] = PROXY_PLACEHOLDER  # overwritten by the egress proxy
            elif self._key is not None:
                if auth.method == "header":
                    headers[auth.name] = f"{auth.scheme} {self._key}" if auth.scheme else self._key
                else:
                    params[auth.name] = self._key
        return self._http.build_request("GET", self.url_for(ticker), headers=headers, params=params or None)

    # ------------------------------------------------------------------------------- fetching
    async def _sleep_ns(self, ns: int) -> None:
        if ns > 0:
            await self._sleep(ns / NS_PER_S)

    async def _wait_turn(self, ticker: str) -> None:
        while (delay := self._limiter.delay_ns(ticker, self._mono())) > 0:
            await self._sleep_ns(delay)

    async def fetch(self, ticker: str) -> FetchResult:
        """One snapshot for ``ticker``, retried per policy. Raises a SourceError subclass otherwise."""
        policy = self._policy
        attempt = 0
        while True:
            attempt += 1
            request = self._build_request(ticker)
            await self._wait_turn(ticker)
            ts_sent = self._wall()
            mono_sent = self._mono()
            self._limiter.record(ticker, mono_sent)
            try:
                response = await self._http.send(request)
            except httpx.HTTPError as exc:
                if attempt >= policy.max_attempts:
                    raise SourceUnavailableError(
                        f"FederGEX {ticker}: {type(exc).__name__} after {attempt} attempt(s)"
                    ) from exc
                await self._sleep_ns(policy.backoff_ns(attempt, self._rng))
                continue

            mono_recv = self._mono()
            result = FetchResult(
                ticker=ticker,
                attempt=attempt,
                status_code=response.status_code,
                body=response.content,
                content_type=response.headers.get("content-type"),
                ts_sent_ns=ts_sent,
                ts_recv_ns=self._wall(),
                ts_recv_mono_ns=mono_recv,
                elapsed_ns=mono_recv - mono_sent,
                headers=MappingProxyType(
                    {k.lower(): v for k, v in response.headers.items() if k.lower() in SAFE_RESPONSE_HEADERS}
                ),
            )
            if self._on_response is not None:
                self._on_response(result)

            status = response.status_code
            if status == 200:
                return result
            if status in (401, 403):
                raise AuthenticationError(
                    f"FederGEX {ticker}: HTTP {status} - key refused or channel not included in the plan. "
                    "Check the key in .env (never paste it into a chat)."
                )
            if status == 429 or status in policy.retry_on_status:
                header = response.headers.get("retry-after")
                retry_after = parse_retry_after(header, result.ts_recv_ns)
                if header is not None and retry_after is None:
                    retry_after = policy.max_delay_ns  # unreadable Retry-After: most conservative wait
                delay = max(policy.backoff_ns(attempt, self._rng), retry_after or 0)
                if status == 429:
                    self._limiter.block_until(mono_recv + max(delay, policy.cap_ns(attempt)))
                if retry_after is not None and retry_after > policy.max_delay_ns:
                    raise RateLimitedError(
                        f"FederGEX {ticker}: HTTP {status}, server asks to wait "
                        f"{retry_after / NS_PER_S:.0f} s (> {policy.max_delay_ns / NS_PER_S:.0f} s): "
                        "not retrying now",
                        retry_after / NS_PER_S,
                    )
                if attempt >= policy.max_attempts:
                    message = f"FederGEX {ticker}: HTTP {status} after {attempt} attempt(s)"
                    if status == 429:
                        raise RateLimitedError(
                            message, None if retry_after is None else retry_after / NS_PER_S
                        )
                    raise SourceUnavailableError(message)
                if status != 429:
                    await self._sleep_ns(delay)  # 429 waits through the limiter cooldown instead
                continue
            if 300 <= status < 400:
                raise SourceError(f"FederGEX {ticker}: HTTP {status} redirect not followed (check base_url)")
            raise SourceError(f"FederGEX {ticker}: HTTP {status} (client error, not retried)")
