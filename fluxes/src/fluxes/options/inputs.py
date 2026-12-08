"""What the options engines v1 read from a normalised FederGEX snapshot, and the confirmation of a change.

Only the canonical metrics of the versioned mapping (config/mappings/federgex_snapshot_v1.yaml) are read:
no field is ever guessed. A metric that is UNAVAILABLE or INVALID gives no value, with its reason.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from fluxes.contracts.options import OptionsExposureSnapshot
from fluxes.core.enums import Provenance
from fluxes.core.metrics import MetricValue
from fluxes.core.units import Unit
from fluxes.options.series import Reading


@dataclass(frozen=True, slots=True)
class SnapshotInput:
    """A usable snapshot (freshness verdict FRAIS or INCHANGE) of one channel, in receipt order."""

    channel: str
    snapshot: OptionsExposureSnapshot
    at_ns: int
    """Receipt time (PC clock): the information is known from then."""
    ref: str
    """Raw reference of the response in the archive (or the snapshot's id without archive)."""
    minute: int
    """Minute of the regular session it was received in."""
    previous: SnapshotInput | None
    """The previous usable snapshot of the same session, when it is not older than the maximum age."""
    underlying: Unit
    """Unit of the channel's price levels (index points for SPX, dollars for SPY)."""

    @property
    def source_ns(self) -> int | None:
        return self.snapshot.header.ts_source_ns


def number(metrics: Mapping[str, MetricValue], name: str) -> tuple[float | None, str | None]:
    """The numeric value of ``name``, or why there is none."""
    metric = metrics.get(name)
    if metric is None:
        return None, f"{name} absent de la correspondance"
    if metric.provenance in (Provenance.UNAVAILABLE, Provenance.INVALID):
        return None, f"{name} : {metric.note}"
    value = metric.value
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None, f"{name} : valeur non numérique"
    return float(value), None


def reading(metrics: Mapping[str, MetricValue], name: str, ref: str) -> Reading:
    value, why = number(metrics, name)
    return Reading(value, why, ref) if value is not None else Reading(None, why)


def side(value: float | None, level: float | None) -> int | None:
    """+1 above the level, -1 below, None when equal or unknown."""
    if value is None or level is None or value == level:
        return None
    return 1 if value > level else -1


def sign(value: float | None) -> int | None:
    """+1 or -1; None for zero or an unknown value."""
    if not value:
        return None
    return 1 if value > 0 else -1


def level_text(value: float | None) -> str:
    return "n/d" if value is None else f"{value:.2f}"


@dataclass(slots=True)
class Confirmed[T]:
    """A state that is announced as changed only once the new state held ``needed`` usable snapshots in a
    row (config ``confirm_snapshots``). The first known state is never a change: what came before it
    was not observed. An unknown state breaks the run."""

    needed: int
    value: T | None = None
    candidate: T | None = None
    count: int = 0
    first_at_ns: int | None = None
    before: tuple[float | None, ...] = ()
    """What the caller recorded while the confirmed state held (the last time it was seen)."""

    def reset(self) -> None:
        self.value = self.candidate = None
        self.count = 0
        self.first_at_ns = None
        self.before = ()

    def update(self, new: T | None, at_ns: int) -> tuple[T, T] | None:
        """(old, new) when a change gets confirmed by this snapshot."""
        if new is None:
            self.candidate, self.count = None, 0
            return None
        if self.value is None:
            self.value = new
            return None
        if new == self.value:
            self.candidate, self.count = None, 0
            return None
        if new == self.candidate:
            self.count += 1
        else:
            self.candidate, self.count, self.first_at_ns = new, 1, at_ns
        if self.count < self.needed:
            return None
        old = self.value
        self.value, self.candidate, self.count = new, None, 0
        return old, new
