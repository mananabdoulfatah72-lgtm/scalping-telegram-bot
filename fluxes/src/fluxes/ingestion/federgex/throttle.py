"""Request pacing for FederGEX: a local rate limiter and a retry policy (spec 3.1).

Times are MONOTONIC nanoseconds (never the wall clock, which can jump). Both classes are
pure: the caller passes the current time and does the sleeping, so tests are deterministic.
"""

from __future__ import annotations

import random
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC
from email.utils import parsedate_to_datetime

from fluxes.config.models import RetrySettings
from fluxes.core.errors import ContractViolationError
from fluxes.core.time import NS_PER_S, datetime_to_ns

WINDOW_NS = 60 * NS_PER_S
BURST_MARGIN_NS = NS_PER_S
"""Added to a documented burst window: network jitter can bring requests closer together at the
server than they were when sent, so the local window is deliberately wider."""


class RateLimiter:
    """Independent brakes; a request may leave only when all of them allow it:

    * per channel: at least ``min_interval_ns`` between two requests for the same ticker;
    * sliding windows: at most ``max_requests`` per ``window_ns`` for each (max, window) pair,
      all channels together (e.g. 24 per 60 s AND 3 per 6 s);
    * cooldown: nothing at all before ``blocked_until`` (set after HTTP 429).
    """

    def __init__(self, *, min_interval_ns: int, windows: Sequence[tuple[int, int]]) -> None:
        if min_interval_ns <= 0 or not windows:
            raise ContractViolationError("rate limiter needs a positive interval and at least one window")
        if any(max_requests <= 0 or window_ns <= 0 for max_requests, window_ns in windows):
            raise ContractViolationError("rate limiter windows must be positive")
        self._min_interval = min_interval_ns
        self._windows = tuple(windows)
        self._horizon = max(window_ns for _, window_ns in windows)
        self._last: dict[str, int] = {}
        self._sent: deque[int] = deque()
        self._blocked_until: int | None = None

    def delay_ns(self, channel: str, now_ns: int) -> int:
        """Nanoseconds to wait before ``channel`` may send (0 = now)."""
        while self._sent and self._sent[0] <= now_ns - self._horizon:
            self._sent.popleft()
        delays = [0]
        last = self._last.get(channel)
        if last is not None:
            delays.append(last + self._min_interval - now_ns)
        for max_requests, window_ns in self._windows:
            recent = [t for t in self._sent if t > now_ns - window_ns]
            if len(recent) >= max_requests:
                delays.append(recent[len(recent) - max_requests] + window_ns - now_ns)
        if self._blocked_until is not None:
            delays.append(self._blocked_until - now_ns)
        return max(delays)

    def record(self, channel: str, now_ns: int) -> None:
        self._last[channel] = now_ns
        self._sent.append(now_ns)

    def block_until(self, until_ns: int) -> None:
        if self._blocked_until is None or until_ns > self._blocked_until:
            self._blocked_until = until_ns

    @property
    def blocked_until_ns(self) -> int | None:
        return self._blocked_until


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    max_attempts: int
    base_delay_ns: int
    max_delay_ns: int
    retry_on_status: frozenset[int]

    def __post_init__(self) -> None:
        if self.max_attempts < 1 or self.base_delay_ns <= 0 or self.max_delay_ns < self.base_delay_ns:
            raise ContractViolationError("incoherent retry policy")
        if self.retry_on_status & {401, 403}:
            raise ContractViolationError("401/403 are credential errors: never retried")

    @classmethod
    def from_settings(cls, settings: RetrySettings) -> RetryPolicy:
        return cls(
            max_attempts=settings.max_attempts,
            base_delay_ns=int(settings.base_delay_seconds * NS_PER_S),
            max_delay_ns=int(settings.max_delay_seconds * NS_PER_S),
            retry_on_status=frozenset(settings.retry_on_status),
        )

    def cap_ns(self, attempt: int) -> int:
        """Upper bound of the backoff after ``attempt`` failed attempts (exponential, capped)."""
        if attempt < 1:
            raise ContractViolationError("attempt numbers start at 1")
        return min(self.max_delay_ns, self.base_delay_ns << min(attempt - 1, 32))

    def backoff_ns(self, attempt: int, rng: random.Random) -> int:
        """'Full jitter' backoff: uniform in [0, cap]. Spreads retries instead of synchronising them."""
        return int(rng.uniform(0, self.cap_ns(attempt)))


def parse_retry_after(value: str | None, now_wall_ns: int) -> int | None:
    """``Retry-After`` (RFC 9110): delay-seconds or an HTTP-date. Returns ns to wait, or None
    if absent or unreadable (the caller then applies its most conservative delay)."""
    if value is None:
        return None
    text = value.strip()
    if text.isdigit():
        return int(text) * NS_PER_S
    try:
        when = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        return None
    if when.tzinfo is None or when.utcoffset() != UTC.utcoffset(None):
        return None  # an HTTP-date is always GMT; anything else is not trusted
    return max(0, datetime_to_ns(when) - now_wall_ns)
