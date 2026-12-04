"""Quantower data bridge, Python side: protocol, acceptance criteria, recording/replay, receiver.

All inputs are SYNTHETIC_TEST lines (tests/quantower_synthetic.py). The live behaviour of the
real feed is established only by ``fluxes quantower recette`` on the user's PC.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from fluxes.config.loader import load_config
from fluxes.config.models import QuantowerSettings
from fluxes.core.enums import DataMode, Source
from fluxes.core.errors import IntegrityError, SchemaError
from fluxes.ingestion.quantower.acceptance import (
    AcceptanceTracker,
    EventKind,
    RecordingOutcome,
    Verdict,
    instrument_root,
)
from fluxes.ingestion.quantower.protocol import MessageType, TimeKind, parse_message, ticks_to_ns
from fluxes.ingestion.quantower.recette import run_recette
from fluxes.ingestion.quantower.recorder import BridgeRecorder, replay_lines
from fluxes.storage.compression import zstd_available
from fluxes.storage.raw_archive import RawArchiveWriter
from quantower_synthetic import NS, T0_NS, SyntheticBridge, ticks

pytestmark = pytest.mark.unit
CODEC = "zstd" if zstd_available() else "gzip"
NOT_RECORDED = RecordingOutcome(False, "désactivé (test)")


@pytest.fixture
def settings(project_root: Path) -> QuantowerSettings:
    qt = load_config(project_root, environ={}).quantower
    return qt.model_copy(update={"acceptance": qt.acceptance.model_copy(update={"min_duration_seconds": 10})})


def feed(tracker: AcceptanceTracker, lines: list[tuple[int, bytes]], link: int = 1) -> None:
    for t_ns, raw in lines:
        tracker.line(link, raw, t_ns + 200_000)  # received 0.2 ms after the bridge stamped it


def active_session(bridge: SyntheticBridge, seconds: int = 70) -> list[tuple[int, bytes]]:
    """A synthetic active session: trades, quotes, L2 and MBP-10 every 100 ms, heartbeats every second."""
    out = [(T0_NS, bridge.hello(T0_NS))]
    for i in range(seconds * 10):
        t = T0_NS + i * NS // 10
        out.append((t, bridge.trade(t, aggr="Buy" if i % 2 else "Sell")))
        out.append((t, bridge.quote(t)))
        out.append((t, bridge.l2(t, "Bid", 6000.0, 10 + i % 5, "B6000")))
        out.append((t, bridge.mbp(t)))
        if i % 10 == 0:
            out.append((t, bridge.heartbeat(t)))
    return out


# ------------------------------------------------------------------ protocol
def test_ticks_conversion_is_exact() -> None:
    assert ticks_to_ns(621_355_968_000_000_000) == 0
    assert ticks_to_ns(ticks(T0_NS + 123_456_700)) == T0_NS + 123_456_700


def test_every_message_type_parses() -> None:
    b = SyntheticBridge()
    lines = [
        b.hello(T0_NS),
        b.trade(T0_NS),
        b.quote(T0_NS),
        b.l2(T0_NS, "Ask", 6000.25, 5, "A1"),
        b.mbp(T0_NS),
        b.heartbeat(T0_NS),
        b.connection(T0_NS, "Disconnected"),
        b.bye(T0_NS),
    ]
    parsed = [parse_message(line) for line in lines]
    assert [m.type for m in parsed] == [
        MessageType.HELLO,
        MessageType.TRADE,
        MessageType.QUOTE,
        MessageType.LEVEL2,
        MessageType.MBP,
        MessageType.HEARTBEAT,
        MessageType.CONNECTION,
        MessageType.BYE,
    ]
    assert parsed[0].seq is None and [m.seq for m in parsed[1:]] == list(range(1, 8))
    trade = parsed[1]
    assert trade.t_source_ns == T0_NS and trade.source_time_kind is TimeKind.UTC
    assert len(parsed[4].bids) == 10 and parsed[4].asks[0].price == 6000.25


def _mutate(line: bytes, **changes: object) -> bytes:
    data = json.loads(line)
    for key, value in changes.items():
        if value is ...:
            data.pop(key)
        else:
            data[key] = value
    return json.dumps(data).encode()


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"v": 2}, "protocol version"),
        ({"v": True}, "protocol version"),
        ({"type": "order"}, "unknown message type"),
        ({"side": "Bid"}, "unexpected field"),
        ({"seq": ...}, "'seq'"),
        ({"seq": 0}, "'seq' must be >= 1"),
        ({"px": "6000"}, "'px' must be a finite number"),
        ({"sz": -1}, "'sz' must be >= 0"),
        ({"sz": True}, "'sz' must be a finite number"),
        ({"ts": None}, "'ts' must be positive"),
        ({"tk": "absent"}, "must be null when tk='absent'"),
        ({"tk": "Z"}, "unknown time kind"),
        ({"sid": ""}, "'sid'"),
    ],
)
def test_invalid_lines_are_rejected_with_their_reason(changes: dict[str, object], message: str) -> None:
    line = _mutate(SyntheticBridge().trade(T0_NS), **changes)
    with pytest.raises(SchemaError, match=message):
        parse_message(line)


def test_absent_source_time_is_kept_absent() -> None:
    line = _mutate(SyntheticBridge().trade(T0_NS), ts=None, tk="absent")
    message = parse_message(line)
    assert message.t_source_ns is None and message.source_time_kind is TimeKind.ABSENT


def test_not_json_and_hello_with_seq_are_rejected() -> None:
    with pytest.raises(SchemaError, match="not valid JSON"):
        parse_message(b"{not json")
    with pytest.raises(SchemaError, match="no sequence"):
        parse_message(_mutate(SyntheticBridge().hello(T0_NS), seq=1))


@pytest.mark.parametrize(
    ("symbol", "root", "expected"),
    [
        ("ESZ6", None, "ES"),
        ("MESZ6", None, "MES"),
        ("ESZ26", None, "ES"),
        ("/MESH7", None, "MES"),
        ("ES-Z6", None, "ES"),
        ("XYZ", "ES", "ES"),
        ("ESTX50", None, None),
        ("NQZ6", None, None),
        (None, None, None),
    ],
)
def test_instrument_root(symbol: str | None, root: str | None, expected: str | None) -> None:
    assert instrument_root(symbol, root) == expected


# ------------------------------------------------------------------ acceptance criteria
def test_active_synthetic_session_meets_criteria_2_to_6_but_not_1(settings: QuantowerSettings) -> None:
    tracker = AcceptanceTracker(settings)
    tracker.open_link(1, T0_NS)
    lines = active_session(SyntheticBridge())
    feed(tracker, lines)
    report = tracker.report(T0_NS, lines[-1][0] + NS, NOT_RECORDED)
    verdicts = {c.number: c.verdict for c in report.criteria}
    assert verdicts[1] is Verdict.ECHEC  # vendor SYNTHETIC_TEST is not Rithmic
    assert all(verdicts[n] is Verdict.OK for n in (2, 3, 4, 5, 6))
    assert verdicts[7] is Verdict.NON_TESTE and verdicts[8] is Verdict.NON_TESTE
    assert report.overall is Verdict.ECHEC
    depth = next(c for c in report.criteria if c.number == 4)
    assert any("; 100 % des instantanés ont 10 niveaux" in d for d in depth.details)
    assert any("PAR PRIX (MBP)" in d for d in depth.details)
    assert "RECETTE EN ÉCHEC" in report.render()


def test_rithmic_vendor_meets_criterion_1(settings: QuantowerSettings) -> None:
    tracker = AcceptanceTracker(settings)
    feed(tracker, [(T0_NS, SyntheticBridge(vendor="Rithmic").hello(T0_NS))])
    report = tracker.report(T0_NS, T0_NS + NS, NOT_RECORDED)
    assert report.criteria[0].verdict is Verdict.OK


def test_depth_is_measured_not_assumed(settings: QuantowerSettings) -> None:
    b = SyntheticBridge()
    tracker = AcceptanceTracker(settings)
    feed(tracker, [(T0_NS, b.hello(T0_NS)), (T0_NS, b.mbp(T0_NS, bid_levels=5, ask_levels=1))])
    details = tracker.report(T0_NS, T0_NS + NS, NOT_RECORDED).criteria[3].details
    assert any("bids reçus {5: 1} (max 5)" in d and "asks reçus {1: 1} (max 1)" in d for d in details)
    assert any("; 0 % des instantanés ont 10 niveaux" in d for d in details)


def test_single_level_book_is_flagged_as_probably_l1(settings: QuantowerSettings) -> None:
    b = SyntheticBridge()
    tracker = AcceptanceTracker(settings)
    feed(tracker, [(T0_NS, b.hello(T0_NS)), (T0_NS, b.mbp(T0_NS, bid_levels=1, ask_levels=1))])
    details = tracker.report(T0_NS, T0_NS + NS, NOT_RECORDED).criteria[3].details
    assert any("dérivé du meilleur bid/ask (L1)" in d for d in details)


def test_mbo_behaviour_is_detected_from_live_order_ids(settings: QuantowerSettings) -> None:
    b = SyntheticBridge()
    tracker = AcceptanceTracker(settings)
    lines = [
        (T0_NS, b.hello(T0_NS)),
        (T0_NS, b.l2(T0_NS, "Bid", 6000.0, 3, "order-1")),
        (T0_NS, b.l2(T0_NS, "Bid", 6000.0, 5, "order-2")),
        (T0_NS, b.mbp(T0_NS)),
    ]
    feed(tracker, lines)
    details = tracker.report(T0_NS, T0_NS + NS, NOT_RECORDED).criteria[3].details
    assert any("ORDRE PAR ORDRE (MBO)" in d and "2 identifiants" in d for d in details)


def test_book_anomalies_and_off_grid_prices_are_reported(settings: QuantowerSettings) -> None:
    b = SyntheticBridge()
    tracker = AcceptanceTracker(settings)
    crossed = json.loads(b.mbp(T0_NS, bid_levels=2, ask_levels=2))
    crossed["asks"][0][0] = 5999.0  # ask below the best bid
    feed(
        tracker,
        [
            (T0_NS, b.hello(T0_NS)),
            (T0_NS, (json.dumps(crossed) + "\n").encode()),
            (T0_NS, b.trade(T0_NS, price=6000.1)),
        ],
    )
    report = tracker.report(T0_NS, T0_NS + NS, NOT_RECORDED)
    assert any("carnet croisé" in d for d in report.criteria[3].details)
    assert any("prix hors grille de cotation : 1" in d for d in report.criteria[1].details)


@pytest.mark.parametrize(
    ("announced", "expected_text"),
    [
        (0.25, "pas de cotation 0.25 conforme à la spécification de la bourse"),
        (
            0.5,
            "ANOMALIE : pas de cotation annoncé par Quantower 0.5 différent "
            "de la spécification de la bourse 0.25",
        ),
    ],
)
def test_announced_tick_size_is_checked_against_the_exchange_specification(
    settings: QuantowerSettings, announced: float, expected_text: str
) -> None:
    b = SyntheticBridge(tick_size=announced)
    tracker = AcceptanceTracker(settings, expected_tick_sizes={"ES": 0.25, "MES": 0.25})
    feed(tracker, [(T0_NS, b.hello(T0_NS)), (T0_NS, b.trade(T0_NS, price=6000.25))])
    details = tracker.report(T0_NS, T0_NS + NS, NOT_RECORDED).criteria[1].details
    assert any(expected_text in d for d in details), details
    # the grid check always uses the exchange specification, never the announced value
    assert any("prix hors grille de cotation : 0" in d for d in details)


def test_local_time_read_as_utc_fails_criterion_5_with_a_hint(settings: QuantowerSettings) -> None:
    b = SyntheticBridge()
    tracker = AcceptanceTracker(settings)
    five_hours = 5 * 3600 * NS
    feed(
        tracker,
        [(T0_NS, b.hello(T0_NS))]
        + [(T0_NS + i, b.trade(T0_NS + i, src_ns=T0_NS + i - five_hours)) for i in range(10)],
    )
    criterion = tracker.report(T0_NS, T0_NS + NS, NOT_RECORDED).criteria[4]
    assert criterion.verdict is Verdict.ECHEC
    assert any("heure locale lue comme UTC" in d for d in criterion.details)


def test_missing_source_time_fails_coverage(settings: QuantowerSettings) -> None:
    b = SyntheticBridge()
    tracker = AcceptanceTracker(settings)
    absent = _mutate(b.trade(T0_NS), ts=None, tk="absent")
    feed(tracker, [(T0_NS, b.hello(T0_NS)), (T0_NS, absent)])
    criterion = tracker.report(T0_NS, T0_NS + NS, NOT_RECORDED).criteria[4]
    assert criterion.verdict is Verdict.ECHEC
    assert any("heure source présente sur 0 % " in d for d in criterion.details)


def test_silence_during_active_session_fails_continuity(settings: QuantowerSettings) -> None:
    b = SyntheticBridge()
    tracker = AcceptanceTracker(settings)
    lines = active_session(b, seconds=12)
    t_late = lines[-1][0] + 8 * NS  # 8 s without any market data > 5 s allowed
    lines.append((t_late, b.trade(t_late)))
    feed(tracker, lines)
    criterion = tracker.report(T0_NS, t_late + NS, NOT_RECORDED).criteria[5]
    assert criterion.verdict is Verdict.ECHEC and any("silence supérieur" in d for d in criterion.details)


def test_quantower_outage_is_detected_and_not_counted_as_a_continuity_failure(
    settings: QuantowerSettings,
) -> None:
    b = SyntheticBridge(vendor="Rithmic")
    tracker = AcceptanceTracker(settings)
    lines = active_session(b, seconds=12)
    t = lines[-1][0]
    lines.append((t + NS, b.connection(t + NS, "Disconnected")))
    lines.append((t + 20 * NS, b.connection(t + 20 * NS, "Connected")))
    lines.append((t + 20 * NS, b.trade(t + 20 * NS)))
    feed(tracker, lines)
    report = tracker.report(T0_NS, t + 21 * NS, NOT_RECORDED)
    kinds = [e.kind for e in report.events]
    assert EventKind.QT_DISCONNECTED in kinds and EventKind.QT_RECONNECTED in kinds
    assert report.criteria[7].verdict is Verdict.OK
    assert report.criteria[5].verdict is Verdict.OK


def test_link_events_clean_stop_lost_link_silence_and_receiver_close(settings: QuantowerSettings) -> None:
    b = SyntheticBridge()
    tracker = AcceptanceTracker(settings)
    tracker.open_link(1, T0_NS)
    feed(tracker, [(T0_NS, b.hello(T0_NS)), (T0_NS, b.bye(T0_NS))])
    tracker.close_link(1, T0_NS + NS, "")
    tracker.open_link(2, T0_NS + 2 * NS)
    feed(tracker, [(T0_NS + 2 * NS, b.hello(T0_NS + 2 * NS))], link=2)
    tracker.tick(T0_NS + 6 * NS)  # 4 s of silence > 3 s timeout
    tracker.tick(T0_NS + 7 * NS)  # reported once only
    feed(tracker, [(T0_NS + 8 * NS, b.heartbeat(T0_NS + 8 * NS))], link=2)
    tracker.close_link(2, T0_NS + 9 * NS, "")
    tracker.open_link(3, T0_NS + 10 * NS)
    tracker.close_link(3, T0_NS + 11 * NS, "", by_receiver=True)
    kinds = [e.kind for e in tracker.events]
    assert kinds.count(EventKind.CLEAN_STOP) == 1
    assert kinds.count(EventKind.SILENT) == 1 and kinds.count(EventKind.RESUMED) == 1
    assert kinds.count(EventKind.LINK_LOST) == 1  # link 3, closed by FLUXES itself, is not a loss


def test_sequence_losses_are_classified(settings: QuantowerSettings) -> None:
    b = SyntheticBridge()
    tracker = AcceptanceTracker(settings)
    lines = [(T0_NS, b.hello(T0_NS)), (T0_NS, b.trade(T0_NS))]
    b.seq += 3  # 3 messages lost while the link is up
    lines.append((T0_NS, b.trade(T0_NS)))
    lines.append((T0_NS, b.bye(T0_NS)))
    feed(tracker, lines)
    b.seq += 10  # produced while no receiver was connected (dropped by design)
    feed(tracker, [(T0_NS, b.hello(T0_NS))], link=2)
    b.seq += 2  # lost between the hello and the first message
    feed(tracker, [(T0_NS, b.trade(T0_NS))], link=2)
    session = tracker.sessions[b.sid]
    assert (session.lost_in_link, session.not_sent_without_receiver, session.lost_at_open) == (3, 10, 2)


# ------------------------------------------------------------------ recording and replay
def test_recording_keeps_exact_bytes_and_receive_times(tmp_path: Path) -> None:
    b = SyntheticBridge()
    lines = [b.hello(T0_NS), b.trade(T0_NS), b"{partial line without newline", b.bye(T0_NS)]
    writer = RawArchiveWriter(tmp_path, data_mode=DataMode.SYNTHETIC_TEST, run_id="t", compression=CODEC)
    recorder = BridgeRecorder(
        writer, data_mode=DataMode.SYNTHETIC_TEST, run_id="t", batch_max_seconds=0.25, batch_max_bytes=4096
    )
    times = [T0_NS + i * 100_000_000 + 1_234 for i in range(len(lines))]  # 100 ms apart -> 2 records
    for raw, t in zip(lines, times, strict=True):
        recorder.add(7, raw, t)
    manifests = recorder.close()
    assert len(manifests) == 1 and recorder.records == 2
    replayed = list(replay_lines(manifests))
    assert [line.rstrip(b"\n") for _, line, _ in replayed] == [line.rstrip(b"\n") for line in lines]
    assert all(link == 7 for link, _, _ in replayed)
    assert all(abs(t_replay - t) < 1_000 for (_, _, t_replay), t in zip(replayed, times, strict=True))
    assert "QUANTOWER" in str(manifests[0]) and Source.QUANTOWER.value == "QUANTOWER"


def test_replay_detects_a_modified_archive(tmp_path: Path) -> None:
    writer = RawArchiveWriter(tmp_path, data_mode=DataMode.SYNTHETIC_TEST, run_id="t", compression="none")
    recorder = BridgeRecorder(
        writer, data_mode=DataMode.SYNTHETIC_TEST, run_id="t", batch_max_seconds=1, batch_max_bytes=4096
    )
    recorder.add(1, SyntheticBridge().trade(T0_NS, price=6000.25), T0_NS)
    (manifest,) = recorder.close()
    segment = manifest.with_name(json.loads(manifest.read_text())["segment"])
    segment.write_bytes(segment.read_bytes().replace(b"6000.25", b"6000.50"))
    with pytest.raises(IntegrityError):
        list(replay_lines([manifest]))


# ------------------------------------------------------------------ receiver and recette (local sockets)
async def _send(
    port: int, lines: list[bytes], *, pause: float = 0.0, close: bool = True
) -> asyncio.StreamWriter:
    _, writer = await asyncio.open_connection("127.0.0.1", port)
    for line in lines:
        writer.write(line)
        await writer.drain()
        if pause:
            await asyncio.sleep(pause)
    if close:
        writer.close()
        await writer.wait_closed()
    return writer


def _recette(
    settings: QuantowerSettings, tmp_path: Path, mode: DataMode, record: bool, duration: float, client
):  # type: ignore[no-untyped-def]
    cfg_raw = load_config(Path(__file__).resolve().parents[2], environ={}).general.storage.raw

    async def main():  # type: ignore[no-untyped-def]
        loop = asyncio.get_running_loop()
        port: asyncio.Future[int] = loop.create_future()
        task = asyncio.create_task(
            run_recette(
                settings,
                duration_s=duration,
                record=record,
                data_dir=tmp_path,
                raw_storage=cfg_raw,
                data_mode=mode,
                port=0,
                on_listening=port.set_result,
            )
        )
        await client(await port)
        return await task

    return asyncio.run(main())


def test_recette_end_to_end_with_recording_and_replay(settings: QuantowerSettings, tmp_path: Path) -> None:
    b = SyntheticBridge()

    async def client(port: int) -> None:
        now = T0_NS
        lines = [b.hello(now)] + [b.trade(now + i) for i in range(50)] + [b.mbp(now), b.bye(now)]
        await _send(port, lines)

    result = _recette(settings, tmp_path, DataMode.SYNTHETIC_TEST, True, 1.0, client)
    verdicts = {c.number: c.verdict for c in result.report.criteria}
    assert verdicts[7] is Verdict.OK and verdicts[8] is Verdict.OK  # replay identical; clean stop seen
    assert result.links == 1 and result.segments
    assert "synthetic_test" in result.segments[0].as_posix()


def test_live_mode_never_records_a_non_rithmic_connection(
    settings: QuantowerSettings, tmp_path: Path
) -> None:
    b = SyntheticBridge(vendor="SYNTHETIC_TEST")

    async def client(port: int) -> None:
        await _send(port, [b.hello(T0_NS), b.trade(T0_NS), b.bye(T0_NS)])

    result = _recette(settings, tmp_path, DataMode.LIVE, True, 0.8, client)
    c7 = result.report.criteria[6]
    assert c7.verdict is Verdict.NON_TESTE and any("SYNTHETIC_TEST" in d for d in c7.details)
    assert not result.segments and not any(tmp_path.rglob("*.jsonl*"))


def test_nothing_is_stored_when_recording_is_off(settings: QuantowerSettings, tmp_path: Path) -> None:
    b = SyntheticBridge()

    async def client(port: int) -> None:
        await _send(port, [b.hello(T0_NS), b.trade(T0_NS)])

    result = _recette(settings, tmp_path, DataMode.SYNTHETIC_TEST, False, 0.8, client)
    c7 = result.report.criteria[6]
    assert c7.verdict is Verdict.NON_TESTE and "enregistrement désactivé" in c7.details[0]
    assert not any(tmp_path.rglob("*.jsonl*"))
    # The bridge was cut without 'bye': reported as a lost link (criterion 8 detects it).
    assert any(e.kind is EventKind.LINK_LOST for e in result.report.events)


def test_receiver_limits_clients_and_line_length(settings: QuantowerSettings, tmp_path: Path) -> None:
    small = settings.model_copy(
        update={"bridge": settings.bridge.model_copy(update={"max_clients": 1, "max_line_bytes": 65536})}
    )
    b = SyntheticBridge()

    async def client(port: int) -> None:
        first = await _send(port, [b.hello(T0_NS)], close=False)
        await asyncio.sleep(0.1)
        _, second = await asyncio.open_connection("127.0.0.1", port)  # refused: one client max
        await asyncio.sleep(0.1)
        second.close()
        await second.wait_closed()
        first.write(b"{" + b"x" * 70000 + b"}\n")  # longer than max_line_bytes: link closed
        await first.drain()
        await asyncio.sleep(0.2)
        first.close()
        await first.wait_closed()

    result = _recette(small, tmp_path, DataMode.SYNTHETIC_TEST, False, 1.0, client)
    events = result.report.events
    assert any(e.kind is EventKind.REFUSED for e in events)
    assert any(e.kind is EventKind.LINK_LOST and "octets" in e.detail for e in events)
