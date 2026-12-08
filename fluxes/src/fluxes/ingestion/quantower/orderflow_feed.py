"""Feeding the order-flow engine from the Quantower bridge: the recorded archive (replay) or the
live local link. Every line is parsed strictly; a line that does not match is counted with its
reason, never repaired. The engine gets the same messages and receive times either way.

Live, in LIVE mode, a link is used only if its Quantower connection is a Rithmic one (said by its
hello): bars are never computed from another feed (simulation, another broker) as if it were the
Apex/Rithmic one. The recording, when on, keeps the exact bytes of those links, and receive times
are taken to the microsecond (the archive's precision): replaying a recorded follow gives the bars
that were shown live.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from fluxes.config.models import QuantowerBridgeEndpoint
from fluxes.core.enums import DataMode, Source
from fluxes.core.errors import ContractViolationError, SchemaError, SourceUnavailableError
from fluxes.core.time import NS_PER_US
from fluxes.ingestion.quantower.protocol import BridgeMessage, MessageType, is_rithmic_vendor, parse_message
from fluxes.ingestion.quantower.receiver import run_bridge_server
from fluxes.ingestion.quantower.recorder import STREAM, BridgeRecording, replay_lines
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
    ignored: Counter[str] = field(default_factory=Counter)
    """Lines of links set aside (live, not a Rithmic connection), by reason."""


@dataclass(frozen=True, slots=True)
class BridgeArchive:
    manifests: tuple[Path, ...]
    """Sealed segments, oldest first."""
    unsealed: tuple[Path, ...]
    """Segments left open (interrupted recording): not verifiable, so not replayed."""


def bridge_archive(
    data_dir: Path, *, mode: DataMode = DataMode.LIVE, day: str | None = None, run_id: str | None = None
) -> BridgeArchive:
    """Recorded bridge segments, oldest first: every day (UTC folders) or one, every run or one
    (``run_id``, printed by the recording command)."""
    stream_dir = raw_stream_dir(data_dir, mode, Source.QUANTOWER, STREAM)
    if not stream_dir.is_dir():
        return BridgeArchive((), ())
    days = [stream_dir / day] if day else sorted(p for p in stream_dir.iterdir() if p.is_dir())
    tag = f"_{run_id}_p" if run_id else ""
    manifests: list[Path] = []
    unsealed: list[Path] = []
    for folder in days:
        if not folder.is_dir():
            continue
        names = sorted(p for p in folder.iterdir() if tag in p.name)
        manifests.extend(p for p in names if p.name.endswith(MANIFEST_SUFFIX))
        unsealed.extend(
            p for p in names if p.name.endswith(".jsonl") and not Path(str(p) + MANIFEST_SUFFIX).exists()
        )
    return BridgeArchive(tuple(manifests), tuple(unsealed))


def seal_intervals(manifests: Iterable[Path]) -> list[tuple[int, int]]:
    """When FLUXES sealed each segment (PC clock), from the start to the end of its seal: the seal
    compresses in the background, and a delay episode during one may come from the PC's load.
    Manifests written before ``seal_started_ns`` existed start at their last record instead (for a
    segment sealed during the follow, when it was closed). A segment sealed after an interruption
    (``fluxes sceller``) was sealed when no recording ran: it never explains an episode."""
    out: list[tuple[int, int]] = []
    for path in manifests:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if manifest.get("recovered_after_interruption") is True:
            continue
        start = manifest.get("seal_started_ns", manifest.get("last_ts_recv_ns"))
        end = manifest.get("sealed_at_ns")
        if isinstance(start, int) and isinstance(end, int) and end >= start:
            out.append((start, end))
    return out


def _parse(raw: bytes, stats: FeedStats) -> BridgeMessage | None:
    stats.lines += 1
    try:
        return parse_message(raw)
    except SchemaError as exc:
        stats.rejected[str(exc).split(", got")[0][:160]] += 1
        return None


def _feed(engine: OrderFlowEngine, message: BridgeMessage, t_recv_ns: int, on_bar: BarCallback) -> None:
    for bar in engine.feed(message, t_recv_ns):
        on_bar(bar)


def replay_orderflow(manifests: Iterable[Path], engine: OrderFlowEngine, on_bar: BarCallback) -> FeedStats:
    """Replay sealed bridge segments (each verified against its manifest) through the engine."""
    stats = FeedStats()
    for _link, line, t_recv_ns in replay_lines(manifests):
        message = _parse(line, stats)
        if message is not None:
            _feed(engine, message, t_recv_ns, on_bar)
    for bar in engine.flush():
        on_bar(bar)
    return stats


class OrderFlowSink:
    """Live bridge sink: the lines of the accepted links go to the engine (and to the recording when
    there is one), closed bars to ``on_bar``."""

    def __init__(
        self,
        engine: OrderFlowEngine,
        on_bar: BarCallback,
        on_event: EventCallback,
        stats: FeedStats | None = None,
        recording: BridgeRecording | None = None,
    ) -> None:
        if recording is not None and recording.data_mode is not engine.data_mode:
            raise ContractViolationError(
                f"a {engine.data_mode} engine cannot record {recording.data_mode} data (modes never mix)"
            )
        self.engine = engine
        self.stats = stats if stats is not None else FeedStats()
        self.recording = recording
        self._on_bar = on_bar
        self._on_event = on_event
        self._accepted: dict[int, str | None] = {}
        """Link id -> None when its lines go to the engine, else why they are set aside."""

    def open_link(self, link_id: int, t_ns: int, peer: str) -> None:
        self._on_event(f"liaison {link_id} ouverte ({peer})")

    def refuse_link(self, t_ns: int, peer: str, reason: str) -> None:
        self._on_event(f"liaison refusée ({peer}) : {reason}")

    def _decide(self, link_id: int, hello: BridgeMessage) -> str | None:
        f = hello.fields
        vendor = f.get("conn_vendor")
        described = (
            f"liaison {link_id} : {hello.symbol}, connexion {f.get('conn_name')!r}, fournisseur {vendor!r}, "
            f"état {f.get('conn_state')!r}"
        )
        if self.engine.data_mode is DataMode.LIVE and not is_rithmic_vendor(vendor):
            self._on_event(f"{described} : PAS une connexion Rithmic, ignorée (ni barres ni enregistrement)")
            return f"{hello.symbol} : fournisseur {vendor!r}, pas une connexion Rithmic"
        recorded = self.recording is not None and self.recording.is_recorded(link_id)
        self._on_event(described + (" ; enregistrée" if recorded else " ; non enregistrée"))
        return None

    def line(self, link_id: int, raw: bytes, t_recv_ns: int) -> object:
        message = _parse(raw, self.stats)
        if self.recording is not None:  # first: the exact bytes are kept even if the engine fails on them
            self.recording.line(link_id, raw, t_recv_ns, message)
        if message is None:
            return None
        if link_id not in self._accepted and message.type is MessageType.HELLO:
            self._accepted[link_id] = self._decide(link_id, message)
        reason = self._accepted.get(link_id)
        if reason is not None:
            self.stats.ignored[reason] += 1
            return None
        _feed(self.engine, message, t_recv_ns, self._on_bar)
        return None

    def close_link(self, link_id: int, t_ns: int, reason: str, *, by_receiver: bool) -> None:
        if self.recording is not None:
            self.recording.flush_link(link_id)
        self._on_event(f"liaison {link_id} fermée{' par FLUXES' if by_receiver else ''} : {reason}")

    def tick(self, t_ns: int) -> None:
        if self.recording is not None:
            self.recording.flush_due(t_ns)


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
    recording: BridgeRecording | None = None,
) -> FeedStats:
    """Listen to the bridge for ``duration_s`` seconds; bars are handed over as they close, the open
    ones at the end. ``stats`` (optional) is filled as lines arrive, so that an interrupted run still
    has its counts. ``recording`` (optional) keeps the lines of the recorded links; the caller closes
    (seals) it, interrupted or not."""
    sink = OrderFlowSink(engine, on_bar, on_event, stats, recording)

    def clock_us() -> int:  # the archive keeps receive times to the microsecond
        return clock_ns() // NS_PER_US * NS_PER_US

    stop = asyncio.Event()
    server = asyncio.create_task(
        run_bridge_server(endpoint, sink, stop=stop, on_listening=on_listening, port=port, clock_ns=clock_us)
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
