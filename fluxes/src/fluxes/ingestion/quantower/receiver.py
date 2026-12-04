"""Local TCP receiver of the Quantower data bridge (asyncio).

Listens on 127.0.0.1 ONLY (the configuration refuses any other address), accepts at most
``max_clients`` bridge links (one strategy instance per symbol), splits the stream into lines and
hands every line, untouched, to a sink with its receive time. A line that is too long or a peer
that is not local closes the link: nothing is silently skipped.
"""

from __future__ import annotations

import asyncio
import contextlib
import itertools
import time
from collections.abc import Callable
from typing import Protocol

from fluxes.config.models import QuantowerBridgeEndpoint

_LOCAL_PEERS = frozenset({"127.0.0.1", "::1"})


class BridgeSink(Protocol):
    def open_link(self, link_id: int, t_ns: int, peer: str) -> None: ...

    def refuse_link(self, t_ns: int, peer: str, reason: str) -> None: ...

    def line(self, link_id: int, raw: bytes, t_recv_ns: int) -> object: ...

    def close_link(self, link_id: int, t_ns: int, reason: str, *, by_receiver: bool) -> None: ...

    def tick(self, t_ns: int) -> None: ...


async def run_bridge_server(
    endpoint: QuantowerBridgeEndpoint,
    sink: BridgeSink,
    *,
    stop: asyncio.Event,
    on_listening: Callable[[int], None] | None = None,
    port: int | None = None,
    clock_ns: Callable[[], int] = time.time_ns,
    tick_seconds: float = 0.5,
) -> int:
    """Serve until ``stop`` is set, then close the links (reported as closed BY the receiver).
    ``on_listening`` receives the bound port (``port=0`` picks a free one, for tests).
    Returns the number of links accepted."""
    counter = itertools.count(1)
    accepted = 0
    active: dict[int, asyncio.StreamWriter] = {}
    handlers: set[asyncio.Task[None]] = set()
    stopping = False

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        task = asyncio.current_task()
        if task is not None:
            handlers.add(task)
        peer = writer.get_extra_info("peername")
        host = str(peer[0]) if peer else "?"
        label = f"{peer[0]}:{peer[1]}" if peer else "?"
        now = clock_ns()
        if host not in _LOCAL_PEERS:
            sink.refuse_link(now, label, "adresse non locale refusée")
            writer.close()
            return
        if len(active) >= endpoint.max_clients:
            sink.refuse_link(now, label, f"déjà {endpoint.max_clients} passerelle(s) connectée(s)")
            writer.close()
            return
        nonlocal accepted
        link_id = next(counter)
        accepted += 1
        active[link_id] = writer
        sink.open_link(link_id, now, label)
        reason = ""
        try:
            while True:
                try:
                    raw = await reader.readuntil(b"\n")
                except asyncio.IncompleteReadError as exc:
                    if exc.partial:
                        sink.line(link_id, exc.partial, clock_ns())
                        reason = "dernière ligne tronquée"
                    break
                except asyncio.LimitOverrunError:
                    reason = f"ligne de plus de {endpoint.max_line_bytes} octets : liaison fermée"
                    break
                except (ConnectionError, OSError) as exc:
                    reason = f"erreur réseau locale {type(exc).__name__}"
                    break
                sink.line(link_id, raw, clock_ns())
        finally:
            active.pop(link_id, None)
            sink.close_link(link_id, clock_ns(), reason, by_receiver=stopping)
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()

    server = await asyncio.start_server(
        handle,
        host=endpoint.host,
        port=endpoint.port if port is None else port,
        limit=endpoint.max_line_bytes,
    )
    if on_listening is not None:
        on_listening(int(server.sockets[0].getsockname()[1]))
    async with server:
        while not stop.is_set():
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), tick_seconds)
            sink.tick(clock_ns())
        stopping = True
        server.close()
        for writer in list(active.values()):
            writer.close()
        if handlers:
            await asyncio.wait(handlers, timeout=5)
    return accepted
