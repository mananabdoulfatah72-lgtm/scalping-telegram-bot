"""Bounded probe of the real FederGEX API: a few snapshots per channel, archived, then discovered.

This is the FIRST contact with the API. It sends at most ``samples`` successful requests per
channel at the configured interval (never faster than the rate limiter allows), stops at the
first authentication error, and never interprets a value: it only archives and inventories.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field

from fluxes.core.errors import AuthenticationError, ContractViolationError, SourceError
from fluxes.core.time import NS_PER_S
from fluxes.ingestion.federgex.client import FederGexClient


@dataclass
class ChannelOutcome:
    channel: str
    successes: int = 0
    errors: list[str] = field(default_factory=list)


async def run_probe(
    client: FederGexClient,
    *,
    channels: Sequence[str],
    samples: int,
    interval_s: float,
    mono_ns: Callable[[], int] = time.monotonic_ns,
    sleep: Callable[[float], Awaitable[object]] = asyncio.sleep,
) -> dict[str, ChannelOutcome]:
    if samples < 1 or samples > 50:
        raise ContractViolationError("a probe takes between 1 and 50 samples per channel")
    if not channels:
        raise ContractViolationError("no channel to probe")
    outcomes = {channel: ChannelOutcome(channel) for channel in channels}
    interval_ns = int(interval_s * NS_PER_S)
    for round_index in range(samples):
        started = mono_ns()
        for channel in channels:
            try:
                await client.fetch(channel)
            except AuthenticationError:
                raise  # wrong key or plan: hammering the API would not help
            except SourceError as exc:
                outcomes[channel].errors.append(str(exc))
            else:
                outcomes[channel].successes += 1
        if round_index < samples - 1:
            remaining = started + interval_ns - mono_ns()
            if remaining > 0:
                await sleep(remaining / NS_PER_S)
    return outcomes
