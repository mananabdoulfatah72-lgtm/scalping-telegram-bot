"""``fluxes quantower recette``: listen to the bridge for a given duration, then report the 8 criteria.

Recording (criterion 7) is OFF unless explicitly requested: the specification stores Rithmic events
only "subject to storage rights". When requested, in LIVE mode only links whose Quantower
connection is a Rithmic one are recorded (data modes never mix), and the run is replayed from the
sealed archive to prove the recording is complete and readable.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from fluxes.config.models import QuantowerSettings, RawStorageSettings
from fluxes.core.enums import DataMode
from fluxes.core.errors import FluxesError, SourceUnavailableError
from fluxes.core.ids import new_run_id
from fluxes.core.time import NS_PER_S
from fluxes.ingestion.quantower.acceptance import AcceptanceReport, AcceptanceTracker, RecordingOutcome
from fluxes.ingestion.quantower.protocol import BridgeMessage, MessageType
from fluxes.ingestion.quantower.receiver import run_bridge_server
from fluxes.ingestion.quantower.recorder import BridgeRecorder, replay_lines
from fluxes.storage.compression import zstd_available
from fluxes.storage.raw_archive import RawArchiveWriter

StatusCallback = Callable[[int, AcceptanceTracker], None]


@dataclass(frozen=True, slots=True)
class RecetteResult:
    run_id: str
    report: AcceptanceReport
    segments: tuple[Path, ...]
    links: int


class _RecetteSink:
    def __init__(
        self,
        settings: QuantowerSettings,
        *,
        data_mode: DataMode,
        record: bool,
        open_writer: Callable[[], RawArchiveWriter],
        run_id: str,
        expected_tick_sizes: Mapping[str, float],
        on_status: StatusCallback | None,
        status_every_s: float,
    ) -> None:
        self.settings = settings
        self.data_mode = data_mode
        self.record = record
        self._open_writer = open_writer
        self._run_id = run_id
        self.tracker = AcceptanceTracker(settings, expected_tick_sizes=expected_tick_sizes)
        self.recorded = AcceptanceTracker(settings, expected_tick_sizes=expected_tick_sizes)
        self.recorder: BridgeRecorder | None = None
        self.recordable: dict[int, bool] = {}
        self.not_recorded_vendors: set[str] = set()
        self._on_status = on_status
        self._status_every_ns = int(status_every_s * NS_PER_S)
        self._next_status_ns: int | None = None

    def _decide(self, message: BridgeMessage) -> bool:
        if not self.record:
            return False
        if self.data_mode is DataMode.LIVE:
            vendor = str(message.fields.get("conn_vendor") or "")
            if "rithmic" not in vendor.lower():
                self.not_recorded_vendors.add(vendor or "inconnu")
                return False
        if self.recorder is None:
            raw = self.settings.recording
            self.recorder = BridgeRecorder(
                self._open_writer(),
                data_mode=self.data_mode,
                run_id=self._run_id,
                batch_max_seconds=raw.batch_max_seconds,
                batch_max_bytes=raw.batch_max_bytes,
            )
        return True

    def open_link(self, link_id: int, t_ns: int, peer: str) -> None:
        self.tracker.open_link(link_id, t_ns, peer)

    def refuse_link(self, t_ns: int, peer: str, reason: str) -> None:
        self.tracker.refuse_link(t_ns, peer, reason)

    def line(self, link_id: int, raw: bytes, t_recv_ns: int) -> object:
        message = self.tracker.line(link_id, raw, t_recv_ns)
        decision = self.recordable.get(link_id)
        if decision is None and message is not None and message.type is MessageType.HELLO:
            decision = self._decide(message)
            self.recordable[link_id] = decision
        if decision and self.recorder is not None:
            self.recorder.add(link_id, raw, t_recv_ns)
            self.recorded.line(link_id, raw, t_recv_ns)
        return message

    def close_link(self, link_id: int, t_ns: int, reason: str, *, by_receiver: bool) -> None:
        self.tracker.close_link(link_id, t_ns, reason, by_receiver=by_receiver)
        if self.recorder is not None:
            self.recorder.flush_link(link_id)

    def tick(self, t_ns: int) -> None:
        self.tracker.tick(t_ns)
        if self.recorder is not None:
            self.recorder.flush_due(t_ns)
        if self._on_status is not None:
            if self._next_status_ns is None:
                self._next_status_ns = t_ns + self._status_every_ns
            elif t_ns >= self._next_status_ns:
                self._next_status_ns = t_ns + self._status_every_ns
                self._on_status(t_ns, self.tracker)


def _verify_replay(
    settings: QuantowerSettings, segments: list[Path], recorded: AcceptanceTracker, reason: str
) -> RecordingOutcome:
    names = tuple(str(p) for p in segments)
    replayed = AcceptanceTracker(settings)
    count = 0
    try:
        for link_id, line, t_recv_ns in replay_lines(sorted(segments)):
            replayed.line(link_id, line, t_recv_ns)
            count += 1
    except FluxesError as exc:
        return RecordingOutcome(True, reason, names, count, False, f"archive illisible : {exc}")
    live, again = recorded.summary(), replayed.summary()
    if live == again:
        return RecordingOutcome(True, reason, names, count, True)
    differing = sorted(k for k in live if live[k] != again.get(k))
    return RecordingOutcome(
        True, reason, names, count, False, f"différences sur {differing} : live {live} / rejeu {again}"
    )


async def run_recette(
    settings: QuantowerSettings,
    *,
    duration_s: float,
    record: bool,
    data_dir: Path,
    raw_storage: RawStorageSettings,
    data_mode: DataMode = DataMode.LIVE,
    port: int | None = None,
    expected_tick_sizes: Mapping[str, float] | None = None,
    on_listening: Callable[[int], None] | None = None,
    on_status: StatusCallback | None = None,
    status_every_s: float = 10.0,
    clock_ns: Callable[[], int] = time.time_ns,
) -> RecetteResult:
    if data_mode not in (DataMode.LIVE, DataMode.SYNTHETIC_TEST):
        raise FluxesError(f"recette in {data_mode} mode is not supported")
    run_id = new_run_id(data_mode, clock_ns())
    compression = raw_storage.compression_on_seal
    if compression == "zstd" and not zstd_available():
        compression = "gzip"

    def open_writer() -> RawArchiveWriter:
        return RawArchiveWriter(
            data_dir,
            data_mode=data_mode,
            run_id=run_id,
            rotation=raw_storage.rotation,
            max_segment_bytes=raw_storage.max_segment_mb * 1024 * 1024,
            fsync_every_records=raw_storage.fsync_every_records,
            fsync_every_seconds=raw_storage.fsync_every_seconds,
            compression=compression,
        )

    sink = _RecetteSink(
        settings,
        data_mode=data_mode,
        record=record,
        open_writer=open_writer,
        run_id=run_id,
        expected_tick_sizes=expected_tick_sizes or {},
        on_status=on_status,
        status_every_s=status_every_s,
    )
    stop = asyncio.Event()
    server = asyncio.create_task(
        run_bridge_server(
            settings.bridge, sink, stop=stop, on_listening=on_listening, port=port, clock_ns=clock_ns
        )
    )
    started_ns = clock_ns()
    try:
        await asyncio.wait_for(asyncio.shield(server), timeout=duration_s)
    except TimeoutError:
        pass
    except OSError as exc:
        raise SourceUnavailableError(
            f"impossible d'écouter sur 127.0.0.1:{settings.bridge.port if port is None else port} "
            f"({exc}) : une autre recette est-elle déjà lancée ?"
        ) from exc
    stop.set()
    links = await server
    ended_ns = clock_ns()

    segments: list[Path] = sink.recorder.close() if sink.recorder is not None else []
    rights = settings.recording.rights_reference
    if not record:
        outcome = RecordingOutcome(
            False,
            "enregistrement désactivé : le cahier des charges ne stocke les événements Rithmic que sous "
            "réserve des droits de stockage ; relancez avec --enregistrer si vous le décidez",
        )
    else:
        reason = (
            "enregistrement activé par votre décision explicite (--enregistrer) ; droits de stockage : "
            + (rights or "non confirmés par écrit")
            + " ; usage personnel local, sans redistribution"
        )
        if not segments:
            skipped = ", ".join(sorted(sink.not_recorded_vendors))
            outcome = RecordingOutcome(
                True,
                reason,
                mismatch=(
                    f"aucune liaison Rithmic à enregistrer (fournisseur(s) : {skipped})"
                    if skipped
                    else "aucune donnée reçue"
                ),
            )
        else:
            outcome = _verify_replay(settings, segments, sink.recorded, reason)
    report = sink.tracker.report(started_ns, ended_ns, outcome)
    return RecetteResult(run_id, report, tuple(segments), links)
