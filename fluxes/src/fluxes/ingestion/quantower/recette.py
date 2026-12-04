"""``fluxes quantower recette``: listen to the bridge for a given duration, then report the 8 criteria.

Recording (criterion 7) follows the command line and config/sources/quantower.yaml: the specification
stores Rithmic events only "subject to storage rights". When on, in LIVE mode only links whose
Quantower connection is a Rithmic one are recorded (``BridgeRecording``; data modes never mix), and
the run is replayed from the sealed archive to prove the recording is complete and readable.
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
from fluxes.ingestion.quantower.receiver import run_bridge_server
from fluxes.ingestion.quantower.recorder import BridgeRecording, open_bridge_recording, replay_lines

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
        recording: BridgeRecording | None,
        expected_tick_sizes: Mapping[str, float],
        on_status: StatusCallback | None,
        status_every_s: float,
    ) -> None:
        self.settings = settings
        self.recording = recording
        self.tracker = AcceptanceTracker(settings, expected_tick_sizes=expected_tick_sizes)
        self.recorded = AcceptanceTracker(settings, expected_tick_sizes=expected_tick_sizes)
        """The same criteria over the recorded lines only, compared with their replay."""
        self._on_status = on_status
        self._status_every_ns = int(status_every_s * NS_PER_S)
        self._next_status_ns: int | None = None

    def open_link(self, link_id: int, t_ns: int, peer: str) -> None:
        self.tracker.open_link(link_id, t_ns, peer)

    def refuse_link(self, t_ns: int, peer: str, reason: str) -> None:
        self.tracker.refuse_link(t_ns, peer, reason)

    def line(self, link_id: int, raw: bytes, t_recv_ns: int) -> object:
        message = self.tracker.line(link_id, raw, t_recv_ns)
        if self.recording is not None and self.recording.line(link_id, raw, t_recv_ns, message):
            self.recorded.line(link_id, raw, t_recv_ns)
        return message

    def close_link(self, link_id: int, t_ns: int, reason: str, *, by_receiver: bool) -> None:
        self.tracker.close_link(link_id, t_ns, reason, by_receiver=by_receiver)
        if self.recording is not None:
            self.recording.flush_link(link_id)

    def tick(self, t_ns: int) -> None:
        self.tracker.tick(t_ns)
        if self.recording is not None:
            self.recording.flush_due(t_ns)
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
    recording = (
        open_bridge_recording(data_dir, raw_storage, settings.recording, data_mode=data_mode, run_id=run_id)
        if record
        else None
    )
    sink = _RecetteSink(
        settings,
        recording=recording,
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

    segments: list[Path] = recording.close() if recording is not None else []
    rights = settings.recording.rights_reference
    if recording is None:
        outcome = RecordingOutcome(
            False,
            "enregistrement désactivé pour cette recette (--sans-enregistrement, ou aucun droit de "
            "stockage inscrit dans config/sources/quantower.yaml)",
        )
    else:
        reason = (
            "enregistrement activé ; droits de stockage : "
            + (rights or "aucune référence inscrite (activé par --enregistrer, votre décision explicite)")
            + " ; usage personnel local, sans redistribution"
        )
        if not segments:
            skipped = ", ".join(sorted(recording.not_recorded_vendors))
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
