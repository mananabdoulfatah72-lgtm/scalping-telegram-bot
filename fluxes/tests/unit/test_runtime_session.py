"""``fluxes seance``: clock offset measurement, checks before the start, supervision of the two
collections as separate processes, and the command itself (synthetic bridge only)."""

from __future__ import annotations

import json
import shutil
import socket
import sys
import threading
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from fluxes import cli
from fluxes.config.loader import load_config
from fluxes.core.enums import DataMode, Source
from fluxes.core.errors import ContractViolationError
from fluxes.core.time import NS_PER_MS, NS_PER_S, datetime_to_ns
from fluxes.orderflow.engine import OrderFlowSettings
from fluxes.runtime import clock_check, preflight
from fluxes.runtime import session as session_module
from fluxes.runtime.clock_check import ClockVerdict, from_ntp, to_ntp
from fluxes.runtime.preflight import CheckStatus
from fluxes.runtime.session import ChildSpec, Supervisor
from fluxes.storage.layout import raw_stream_dir
from quantower_synthetic import SyntheticBridge

T1 = datetime_to_ns(datetime(2026, 12, 7, 14, 25, tzinfo=UTC))
MS = NS_PER_MS


# ================================================================================ SNTP clock
class FakeTimeServer:
    """Local UDP server answering like an SNTP server: its clock is ``offset`` ahead of the client,
    the network takes ``one_way`` each way, the server ``processing`` between receive and send."""

    def __init__(
        self, *, offset: int, one_way: int, processing: int, mode: int = 4, stratum: int = 2
    ) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.port = int(self.sock.getsockname()[1])
        self.offset, self.one_way, self.processing = offset, one_way, processing
        self.mode, self.stratum = mode, stratum
        self.echo: bytes | None = None
        self.silent = False
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self) -> None:
        data, peer = self.sock.recvfrom(512)
        if self.silent:
            return
        t1 = from_ntp(data[40:48])
        t2 = t1 + self.one_way + self.offset
        t3 = t2 + self.processing
        reply = bytearray(48)
        reply[0] = (0 << 6) | (4 << 3) | self.mode
        reply[1] = self.stratum
        reply[24:32] = self.echo if self.echo is not None else data[40:48]
        reply[32:40] = to_ntp(t2)
        reply[40:48] = to_ntp(t3)
        self.sock.sendto(bytes(reply), peer)

    def close(self) -> None:
        self.thread.join(timeout=2)
        self.sock.close()


def _client_clock(server: FakeTimeServer) -> Iterator[int]:
    """PC clock readings: start, request sent (T1), reply received (T4)."""
    t4 = T1 + server.one_way + server.processing + server.one_way
    return iter([T1, T1, t4])


def test_ntp_timestamps_round_trip() -> None:
    assert abs(from_ntp(to_ntp(T1 + 123_456_789)) - (T1 + 123_456_789)) <= 1
    assert to_ntp(0)[:4] == (2_208_988_800).to_bytes(4, "big")


def test_offset_and_uncertainty_are_measured() -> None:
    server = FakeTimeServer(offset=300 * MS, one_way=10 * MS, processing=1 * MS)
    clock = _client_clock(server)
    measure = clock_check.measure_clock_offset("127.0.0.1", port=server.port, clock_ns=lambda: next(clock))
    server.close()
    assert measure.error is None and measure.offset_ns is not None and measure.uncertainty_ns is not None
    assert abs(measure.offset_ns - 300 * MS) < 1_000  # within a microsecond
    assert abs(measure.uncertainty_ns - 10 * MS) < 1_000
    assert clock_check.describe(measure).startswith("horloge du PC en retard de 300.0 ms (± 10.0 ms)")
    assert clock_check.clock_verdict(measure, 250 * MS) is ClockVerdict.HORS_TOLERANCE
    assert clock_check.clock_verdict(measure, 315 * MS) is ClockVerdict.DANS_LA_TOLERANCE
    assert clock_check.clock_verdict(measure, 305 * MS) is ClockVerdict.INCERTAIN


def test_pc_ahead_of_the_server() -> None:
    server = FakeTimeServer(offset=-40 * MS, one_way=2 * MS, processing=0)
    clock = _client_clock(server)
    measure = clock_check.measure_clock_offset("127.0.0.1", port=server.port, clock_ns=lambda: next(clock))
    server.close()
    assert "en avance de 40.0 ms" in clock_check.describe(measure)


@pytest.mark.parametrize(
    ("settings", "expected"),
    [
        ({"mode": 3}, "pas celle d'un serveur"),
        ({"stratum": 0}, "kiss-o'-death"),
        ({"echo": bytes(8)}, "ne correspond pas à la requête"),
    ],
)
def test_suspicious_answers_measure_nothing(settings: dict[str, object], expected: str) -> None:
    server = FakeTimeServer(offset=0, one_way=MS, processing=0)
    for name, value in settings.items():
        setattr(server, name, value)
    clock = _client_clock(server)
    measure = clock_check.measure_clock_offset("127.0.0.1", port=server.port, clock_ns=lambda: next(clock))
    server.close()
    assert measure.offset_ns is None and measure.error is not None and expected in measure.error
    assert clock_check.clock_verdict(measure, 250 * MS) is ClockVerdict.NON_MESURE
    assert clock_check.describe(measure).startswith("non mesuré (127.0.0.1 : ")


def test_silent_server_and_unknown_name() -> None:
    server = FakeTimeServer(offset=0, one_way=MS, processing=0)
    server.silent = True
    measure = clock_check.measure_clock_offset("127.0.0.1", port=server.port, timeout_s=0.2)
    server.close()
    assert measure.error == "pas de réponse en 0.2 s"
    unknown = clock_check.measure_clock_offset("nom inexistant.invalid", timeout_s=0.2)
    assert unknown.error is not None and unknown.error.startswith("adresse introuvable")


# ================================================================================== preflight
def test_end_of_day_follows_new_york_daylight_saving_time() -> None:
    winter = datetime_to_ns(datetime(2026, 12, 7, 14, 25, tzinfo=UTC))  # 09:25 EST
    summer = datetime_to_ns(datetime(2026, 7, 7, 13, 25, tzinfo=UTC))  # 09:25 EDT
    tz = "America/New_York"
    assert preflight.end_of_day_ns(winter, "16:00", tz) == datetime_to_ns(
        datetime(2026, 12, 7, 21, 0, tzinfo=UTC)
    )
    assert preflight.end_of_day_ns(summer, "16:00", tz) == datetime_to_ns(
        datetime(2026, 7, 7, 20, 0, tzinfo=UTC)
    )
    for wrong in ("25:00", "1600", "16:xx"):
        with pytest.raises(ContractViolationError, match="HH:MM"):
            preflight.end_of_day_ns(winter, wrong, tz)


def test_port_check_sees_a_listener() -> None:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = int(listener.getsockname()[1])
        busy = preflight.check_port("127.0.0.1", port)
    assert busy.status is CheckStatus.BLOQUANT and "déjà occupé" in busy.detail
    assert preflight.check_port("127.0.0.1", port).status is CheckStatus.OK


def _fake_sealed_segment(folder: Path, name: str, size: int, span_ns: int) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.jsonl.zst").write_bytes(b"x" * size)
    manifest = {"segment": f"{name}.jsonl.zst", "first_ts_recv_ns": T1, "last_ts_recv_ns": T1 + span_ns}
    (folder / f"{name}.jsonl.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_disk_need_comes_from_your_own_archive_rate(tmp_path: Path) -> None:
    mode = DataMode.SYNTHETIC_TEST
    stream = raw_stream_dir(tmp_path, mode, Source.QUANTOWER, "bridge")
    _fake_sealed_segment(stream / "2026-12-04", "bridge_20261204T15_r_p0001", 1_000_000, 3600 * NS_PER_S)
    _fake_sealed_segment(stream / "2026-12-04", "bridge_20261204T16_r_p0001", 3_000_000, 3600 * NS_PER_S)
    rate = preflight.archive_rate(stream, "bridge")
    assert rate.segments == 2 and rate.bytes_per_hour == pytest.approx(2_000_000)
    streams = [(Source.QUANTOWER, "bridge")]
    ok = preflight.check_disk(tmp_path, streams, hours=6.5, max_segment_bytes=1_000_000, mode=mode)
    assert ok.status is CheckStatus.OK
    assert "besoin estimé 0.0 Go pour 6.5 h (débit de vos archives : bridge 2 Mo/h)" in ok.detail
    huge = preflight.check_disk(tmp_path, streams, hours=6.5, max_segment_bytes=10**18, mode=mode)
    assert huge.status is CheckStatus.BLOQUANT and "libérez de la place" in huge.detail
    first_day = preflight.check_disk(
        tmp_path, [(Source.FEDERGEX, "SPX")], hours=1, max_segment_bytes=1, mode=mode
    )
    assert (
        first_day.status is CheckStatus.ATTENTION and "aucune archive antérieure pour SPX" in first_day.detail
    )


def test_secret_check_never_shows_the_value() -> None:
    assert preflight.check_secret(True, "FLUXES_FEDERGEX_API_KEY").status is CheckStatus.OK
    missing = preflight.check_secret(False, "FLUXES_FEDERGEX_API_KEY")
    assert missing.status is CheckStatus.BLOQUANT and "--sans-federgex" in missing.detail
    assert preflight.blocking([missing]) == [missing]


# ================================================================================ supervisor
def _child(tmp_path: Path, key: str, code: str) -> ChildSpec:
    return ChildSpec(key, key.upper(), (sys.executable, "-c", code), tmp_path / f"{key}.log")


def _stamp(ns: int) -> str:
    return f"t{ns}"


def test_both_collections_run_side_by_side_and_are_logged(tmp_path: Path) -> None:
    lines: list[str] = []
    end = time.time_ns() + int(0.3 * NS_PER_S)
    specs = [
        _child(tmp_path, "a", "print('première ligne é'); print('fin a')"),
        _child(tmp_path, "b", "import time; time.sleep(0.3); print('fin b')"),
    ]
    outcome = Supervisor(specs, end_ns=end, out=lines.append, stamp=_stamp, poll_s=0.02).run()
    assert not outcome.interrupted
    assert [c.clean for c in outcome.children] == [True, True]
    assert "A | première ligne é" in lines and "B | fin b" in lines
    assert (tmp_path / "a.log").read_text(encoding="utf-8") == "première ligne é\nfin a\n"
    assert list(outcome.children[1].tail) == ["fin b"]


def test_a_collection_that_stops_early_leaves_the_other_running(tmp_path: Path) -> None:
    lines: list[str] = []
    end = time.time_ns() + 3 * NS_PER_S
    specs = [
        _child(tmp_path, "fgx", "import sys; print('ERREUR (AuthenticationError)'); sys.exit(1)"),
        _child(tmp_path, "of", "import time; time.sleep(2.2); print('bilan')"),
    ]
    supervisor = Supervisor(
        specs, end_ns=end, out=lines.append, stamp=_stamp, early_margin_s=2.0, poll_s=0.02
    )
    outcome = supervisor.run()
    fgx, of = outcome.children
    assert fgx.stopped_early and fgx.returncode == 1 and not fgx.clean
    assert of.clean and of.returncode == 0
    warning = next(line for line in lines if line.startswith("!! FGX s'est arrêté"))
    assert "(code 1), avant l'heure prévue" in warning and "OF continue." in warning
    assert "OF | bilan" in lines


def test_a_collection_still_running_after_the_grace_period_is_stopped(tmp_path: Path) -> None:
    lines: list[str] = []
    end = time.time_ns() + int(0.2 * NS_PER_S)
    specs = [_child(tmp_path, "slow", "import time; print('début', flush=True); time.sleep(60)")]
    started = time.monotonic()
    outcome = Supervisor(specs, end_ns=end, out=lines.append, stamp=_stamp, grace_s=0.5, poll_s=0.02).run()
    assert time.monotonic() - started < 20
    child = outcome.children[0]
    assert child.forced and not child.clean and child.returncode != 0
    assert any("arrêt forcé" in line for line in lines)


def test_ctrl_c_waits_for_both_collections_to_finish(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    real_sleep = time.sleep
    calls = {"n": 0}

    def sleep(seconds: float) -> None:
        calls["n"] += 1
        if calls["n"] == 1:
            raise KeyboardInterrupt
        real_sleep(seconds)

    monkeypatch.setattr(time, "sleep", sleep)  # the supervisor's polling pause: Ctrl+C lands there
    lines: list[str] = []
    end = time.time_ns() + 60 * NS_PER_S
    specs = [_child(tmp_path, "x", "import time; time.sleep(0.5); print('archive scellée')")]
    outcome = Supervisor(specs, end_ns=end, out=lines.append, stamp=_stamp, poll_s=0.02).run()
    assert outcome.interrupted
    child = outcome.children[0]
    assert child.clean and not child.stopped_early  # stopped by you, not by an incident
    assert lines[0].startswith("Arrêt demandé : chaque collecte s'arrête proprement")
    assert "X | archive scellée" in lines


def test_children_get_unbuffered_utf8_output() -> None:
    env = session_module.child_environment({"PATH": "x"})
    assert env == {"PATH": "x", "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}


# ======================================================================================== CLI
@pytest.fixture
def project_copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = Path(__file__).resolve().parents[2]
    shutil.copytree(root / "config", tmp_path / "config")
    shutil.copy(root / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR", "FLUXES_FEDERGEX_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def test_seance_refuses_what_cannot_be_collected(
    project_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["seance", "--donnees-de-test"]) == 1
    assert "FederGEX n'a pas de données de test" in capsys.readouterr().out
    assert cli.main(["seance", "--sans-federgex", "--sans-orderflow"]) == 1
    assert "Rien à collecter" in capsys.readouterr().out
    assert cli.main(["seance", "--duree", "0"]) == 1
    assert "nombre de secondes positif" in capsys.readouterr().out


def test_seance_stops_before_starting_without_the_federgex_key(
    project_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = cli.main(["seance", "--sans-orderflow", "--sans-horloge", "--duree", "60"])
    out = capsys.readouterr().out
    assert code == 1
    assert "[BLOQUANT] Clé FederGEX : FLUXES_FEDERGEX_API_KEY absente de .env" in out
    assert "Séance NON lancée" in out
    assert not (project_copy / "reports" / "seance").exists()


def test_seance_end_time_already_passed(project_copy: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["seance", "--jusqua", "00:00", "--sans-horloge"]) == 1
    assert "déjà passée ou dans moins d'une minute" in capsys.readouterr().out


def test_with_an_end_time_the_order_flow_runs_a_little_longer_to_close_its_last_bar(
    project_copy: Path,
) -> None:
    cfg = load_config(project_copy)
    args = cli.build_parser().parse_args(["seance"])
    specs = cli._seance_specs(cfg, args, project_copy, "S", 3600.0, cli._CLOSE_MARGIN_S)
    durations = {spec.key: spec.argv[spec.argv.index("--duree") + 1] for spec in specs}
    assert durations == {"federgex": "3600", "orderflow": "3615"}
    settings = OrderFlowSettings.from_config(cfg.quality, cfg.sessions, "America/New_York")
    assert settings.close_grace_ns < cli._CLOSE_MARGIN_S * NS_PER_S


def _send_when_listening(port: int, lines: list[bytes]) -> threading.Thread:
    def send() -> None:
        deadline = time.monotonic() + 20.0
        while True:
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=1.0) as sock:
                    for raw in lines:
                        sock.sendall(raw)
                return
            except OSError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(0.05)

    thread = threading.Thread(target=send, daemon=True)
    thread.start()
    return thread


def test_seance_runs_the_order_flow_collection_then_writes_inventory_and_report(
    project_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bridge = SyntheticBridge()
    now = time.time_ns()
    lines = [bridge.hello(now), *(bridge.trade(now + i * NS_PER_S, 6000.25, 1) for i in range(3))]
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = int(probe.getsockname()[1])
    sender = _send_when_listening(port, lines)
    argv = [
        "seance",
        "--sans-federgex",
        "--donnees-de-test",
        "--duree",
        "4",
        "--port",
        str(port),
        "--sans-horloge",
    ]
    assert cli.main(argv) == 0
    sender.join(timeout=5)
    out = capsys.readouterr().out
    assert "[OK] Port de la passerelle" in out
    assert "ES/MES   | Order flow en direct SYNTHETIC_TEST-" in out
    assert "ES/MES (orderflow suivre) : terminée normalement" in out
    assert "Inventaire du " in out and "DONNÉES DE TEST" in out
    report_dir = project_copy / "reports" / "seance"
    (bilan,) = report_dir.rglob("bilan_SYNTHETIC_TEST-*.md")
    assert "Bilan de la séance SYNTHETIC_TEST-" in bilan.read_text(encoding="utf-8")
    (log,) = report_dir.rglob("*_orderflow.log")
    assert "Order flow en direct" in log.read_text(encoding="utf-8")
    (inventory,) = (project_copy / "data" / "inventory" / "synthetic_test").glob("*.json")
    content = json.loads(inventory.read_text(encoding="utf-8"))
    assert content["mode"] == "SYNTHETIC_TEST"
    esz6 = next(s for s in content["flux"] if s["nom"] == "ESZ6")
    assert esz6["comptes"]["liaisons"] == 1


# ============================================================== validations after the session
def test_the_day_validations_follow_the_bilan_and_never_cost_it(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[tuple[str, dict[str, object]]] = []

    def options(args: object) -> int:
        calls.append(("options", vars(args)))
        raise RuntimeError("archive illisible")  # the cross-market check must still run

    def cross(args: object) -> int:
        calls.append(("intermarche", vars(args)))
        return 0

    monkeypatch.setattr(cli, "cmd_valider_options", options)
    monkeypatch.setattr(cli, "cmd_valider_intermarche", cross)
    day = datetime(2026, 12, 8, tzinfo=UTC).date()
    seance = cli.build_parser().parse_args(["seance", "--symboles", "ESZ6"])
    cli._day_validations(seance, day, test=False)
    assert [name for name, _ in calls] == ["options", "intermarche"]
    assert calls[0][1]["jour"] == calls[1][1]["jour"] == "2026-12-08"
    assert calls[1][1]["symboles"] == ["ESZ6"] and calls[1][1]["barre"] == 60.0
    out = capsys.readouterr().out
    assert "Validation options du jour impossible (RuntimeError : archive illisible)" in out
    assert "uv run fluxes valider options --jour 2026-12-08" in out

    calls.clear()
    cli._day_validations(cli.build_parser().parse_args(["seance", "--sans-orderflow"]), day, test=False)
    assert [name for name, _ in calls] == ["options"]  # no ES collected: nothing to pair
    calls.clear()
    cli._day_validations(cli.build_parser().parse_args(["seance", "--sans-federgex"]), day, test=False)
    cli._day_validations(seance, day, test=True)
    assert calls == []  # both checks need FederGEX answers, which have no test data
