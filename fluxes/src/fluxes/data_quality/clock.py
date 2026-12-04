"""Clock skew and latency between a source's timestamps and local receipt.

For each event, d = ts_recv - ts_source = network/processing latency + local clock offset.
Over a rolling window, a NEGATIVE minimum means the local clock is behind the source (or the
source ahead) by at least that much; the p95 of d estimates latency only if clocks agree.
Neither quantity is "corrected" silently: they are reported, and they gate analyses.
"""

from __future__ import annotations

from collections import deque

from fluxes.contracts.quality import QualityAssessment
from fluxes.core.enums import QualityStatus
from fluxes.core.errors import ContractViolationError
from fluxes.core.time import NS_PER_MS


class ClockSkewMonitor:
    def __init__(self, feed_id: str, window: int = 1000, min_samples: int = 20) -> None:
        if window < min_samples or min_samples < 1:
            raise ContractViolationError("window must be >= min_samples >= 1")
        self.feed_id = feed_id
        self._deltas: deque[int] = deque(maxlen=window)
        self._min_samples = min_samples

    def observe(self, ts_source_ns: int, ts_recv_ns: int) -> None:
        self._deltas.append(ts_recv_ns - ts_source_ns)

    def stats(self) -> dict[str, int] | None:
        if len(self._deltas) < self._min_samples:
            return None
        ordered = sorted(self._deltas)
        p95 = ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))]
        return {
            "samples": len(ordered),
            "min_ns": ordered[0],
            "median_ns": ordered[len(ordered) // 2],
            "p95_ns": p95,
        }

    def assessment(self, now_ns: int, *, max_abs_skew_ns: int, max_latency_p95_ns: int) -> QualityAssessment:
        stats = self.stats()
        if stats is None:
            return QualityAssessment(
                self.feed_id,
                QualityStatus.UNKNOWN,
                now_ns,
                (f"fewer than {self._min_samples} timestamped events: skew not measurable yet",),
            )
        if stats["min_ns"] < -max_abs_skew_ns:
            return QualityAssessment(
                self.feed_id,
                QualityStatus.INVALID,
                now_ns,
                (
                    f"local clock behind source by >= {-stats['min_ns'] / NS_PER_MS:.1f} ms "
                    "(check Windows time synchronisation)",
                ),
            )
        if stats["p95_ns"] > max_latency_p95_ns:
            return QualityAssessment(
                self.feed_id,
                QualityStatus.DEGRADED,
                now_ns,
                (
                    f"p95 receipt delay {stats['p95_ns'] / NS_PER_MS:.1f} ms "
                    f"> {max_latency_p95_ns / NS_PER_MS:.0f} ms",
                ),
            )
        return QualityAssessment(self.feed_id, QualityStatus.OK, now_ns)


class RollingMinimum:
    """Minimum of the values added during the last ``window_ns`` (each value at its own time).

    Used as the floor of ``bridge clock - source time``: whatever the local clock offset, a value
    above the floor is delay in excess of the fastest delivery observed recently."""

    def __init__(self, window_ns: int) -> None:
        if window_ns <= 0:
            raise ContractViolationError("the window must be positive")
        self._window = window_ns
        self._queue: deque[tuple[int, int]] = deque()

    def add(self, t_ns: int, value: int) -> int:
        """Add ``value`` observed at ``t_ns``; return the minimum over the window ending at ``t_ns``."""
        queue = self._queue
        while queue and queue[-1][1] >= value:
            queue.pop()
        queue.append((t_ns, value))
        while queue[0][0] < t_ns - self._window:
            queue.popleft()
        return queue[0][1]
