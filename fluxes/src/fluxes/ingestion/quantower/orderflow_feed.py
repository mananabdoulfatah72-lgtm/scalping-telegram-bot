"""Feeding the order-flow engine from the Quantower bridge: the recorded archive (replay) or the
live local link. Every line is parsed strictly; a line that does not match is counted with its
reason, never repaired. The engine gets the same messages and receive times either way.
"""

from __future__ import annotations

import asyncio
import time
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from fluxes.config.models import QuantowerBridgeEndpoint
from fluxes.core.enums import DataMode, Source
from fluxes.core.errors import SchemaError, SourceUnavailableError
from fluxes.ingestion.quantower.protocol import parse_message
from fluxes.ingestion.quantower.receiver import run_bridge_server
from fluxes.ingestion.quantower.recorder import STREAM, replay_lines
from fluxes.orderflow.bars import FlowBar
from fluxes.orderflow.engine import OrderFlowEngine
from fluxes.storage.layout import raw_stream_dir
from fluxes.storage.raw_archive import MANIFEST_SUFFIX

BarCallback = Callable[[FlowBar], None]
EventCallback = Callable[[str], None]


@dataclass(slots=True)
class FeedStats:
    lines: int = 0
    rejected: Counter[str] = field(default_factory=Counter)
    links: int = 0


@dataclass(frozen=True, slots=True)
class BridgeArchive:
    manifests: tuple[Path, ...]
    """Sealed segments, oldest first."""
    unsealed: tuple[Path, ...]
    """Segments left open (interrupted recording): not verifiable, so not replayed."""


def bridge_archive(
    data_dir: Path, *, mode: DataMode = DataMode.LIVE, day: str | None = None
) -> BridgeArchive:
    stream_dir = raw_stream_dir(data_dir, mode, Source.QUANTOWER, STREAM)
    if not stream_dir.is_dir():
        return BridgeArchive((), ())
    days = [stream_dir / day] if day else sorted(p for p in stream_dir.iterdir() if p.is_dir())
    manifests: list[Path] = []
    unsealed: list[Path] = []
    for folder in days:
        if not folder.is_dir():
            continue
        names = sorted(folder.iterdir())
        manifests.extend(p for p in names if p.name.endswith(MANIFEST_SUFFIX))
        unsealed.extend(
            p for p in names if p.name.endswith(".jsonl") and not Path(str(p) + MANIFEST_SUFFIX).exists()
        )
    return BridgeArchive(tuple(manifests), tuple(unsealed))


def _feed_line(
    engine: OrderFlowEngine, raw: bytes, t_recv_ns: int, on_bar: BarCallback, stats: FeedStats
) -> None:
    stats.lines += 1
    try:
        message = parse_message(raw)
    except SchemaError as exc:
        stats.rejected[str(exc).split(", got")[0][:160]] += 1
        return
    for bar in engine.feed(message, t_recv_ns):
        on_bar(bar)


def replay_orderflow(manifests: Iterable[Path], engine: OrderFlowEngine, on_bar: BarCallback) -> FeedStats:
    """Replay sealed bridge segments (each verified against its manifest) through the engine."""
    stats = FeedStats()
    for _link, line, t_recv_ns in replay_lines(manifests):
        _feed_line(engine, line, t_recv_ns, on_bar, stats)
    for bar in engine.flush():
        on_bar(bar)
    return stats


class OrderFlowSink:
    """Live bridge sink: every received line goes to the engine, closed bars to ``on_bar``."""

    def __init__(
        self,
        engine: OrderFlowEngine,
        on_bar: BarCallback,
        on_event: EventCallback,
        stats: FeedStats | None = None,
    ) -> None:
        self.engine = engine
        self.stats = stats if stats is not None else FeedStats()
        self._on_bar = on_bar
        self._on_event = on_event

    def open_link(self, link_id: int, t_ns: int, peer: str) -> None:
        self._on_event(f"liaison {link_id} ouverte ({peer})")

    def refuse_link(self, t_ns: int, peer: str, reason: str) -> None:
        self._on_event(f"liaison refusée ({peer}) : {reason}")

    def line(self, link_id: int, raw: bytes, t_recv_ns: int) -> object:
        _feed_line(self.engine, raw, t_recv_ns, self._on_bar, self.stats)
        return None

    def close_link(self, link_id: int, t_ns: int, reason: str, *, by_receiver: bool) -> None:
        self._on_event(f"liaison {link_id} fermée{' par FLUXES' if by_receiver else ''} : {reason}")

    def tick(self, t_ns: int) -> None:
        return None


async def follow_orderflow(
    endpoint: QuantowerBridgeEndpoint,
    engine: OrderFlowEngine,
    *,
    duration_s: float,
    on_bar: BarCallback,
    on_event: EventCallback,
    port: int | None = None,
    on_listening: Callable[[int], None] | None = None,
    clock_ns: Callable[[], int] = time.time_ns,
    stats: FeedStats | None = None,
) -> FeedStats:
    """Listen to the bridge for ``duration_s`` seconds; bars are handed over as they close, the open
    ones at the end. Nothing is recorded here (the acceptance test records). ``stats`` (optional) is
    filled as lines arrive, so that an interrupted run still has its counts."""
    sink = OrderFlowSink(engine, on_bar, on_event, stats)
    stop = asyncio.Event()
    server = asyncio.create_task(
        run_bridge_server(endpoint, sink, stop=stop, on_listening=on_listening, port=port, clock_ns=clock_ns)
    )
    try:
        await asyncio.wait_for(asyncio.shield(server), timeout=duration_s)
    except TimeoutError:
        pass
    except OSError as exc:
        raise SourceUnavailableError(
            f"impossible d'écouter sur 127.0.0.1:{endpoint.port if port is None else port} ({exc}) : "
            "une recette ou un autre suivi est-il déjà lancé ?"
        ) from exc
    finally:
        stop.set()
    sink.stats.links = await server
    for bar in engine.flush():
        on_bar(bar)
    return sink.stats
