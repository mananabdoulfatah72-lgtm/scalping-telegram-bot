"""End to end: the REAL bridge source (C#) compiled against the test copy of the Quantower API,
driven by the SYNTHETIC_TEST harness, streaming to the REAL Python receiver.

Proves the protocol, sequencing, reconnection and disconnection handling across the two
languages. It proves nothing about the live feed: only ``fluxes quantower recette`` on the
user's PC does. Skipped when the .NET SDK is not installed.
"""

from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from fluxes.config.loader import load_config
from fluxes.core.enums import DataMode
from fluxes.ingestion.quantower.acceptance import EventKind, Verdict
from fluxes.ingestion.quantower.recette import RecetteResult, run_recette

DOTNET = shutil.which("dotnet")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(DOTNET is None, reason=".NET SDK not installed"),
]

ROOT = Path(__file__).resolve().parents[2]
BRIDGE = ROOT / "bridges" / "quantower"
HARNESS_PROJECT = BRIDGE / "tests" / "SyntheticHarness" / "SyntheticHarness.csproj"
STUB_PROJECT = BRIDGE / "tests" / "ApiStub" / "QuantowerApiStub.csproj"
BRIDGE_PROJECT = BRIDGE / "FluxesDataBridge" / "FluxesDataBridge.csproj"
DOTNET_ENV = {**os.environ, "DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1"}


def _dotnet(*args: str | Path) -> None:
    run = subprocess.run(  # noqa: S603 - fixed arguments, no user input
        [DOTNET or "dotnet", *map(str, args)], capture_output=True, text=True, timeout=600, env=DOTNET_ENV
    )
    assert run.returncode == 0, run.stdout[-3000:] + run.stderr[-3000:]


@pytest.fixture(scope="module")
def harness(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("harness")
    _dotnet("build", HARNESS_PROJECT, "-c", "Release", "-o", out, "-nologo", "-v", "q")
    return out / ("SyntheticHarness.exe" if os.name == "nt" else "SyntheticHarness")


@pytest.mark.parametrize("framework", ["net8.0", "net48"])
def test_bridge_builds_with_the_install_script_command_for_each_framework(
    tmp_path: Path, framework: str
) -> None:
    """The build command of scripts/build_quantower_bridge.ps1, for the two frameworks Quantower may
    run on (the script reads which one from the Quantower installation)."""
    api = tmp_path / "api"
    _dotnet(
        "build", STUB_PROJECT, "-c", "Release", "-nologo", f"-p:FluxesTargetFramework={framework}", "-o", api
    )
    out = tmp_path / "deploy"
    _dotnet(
        "build", BRIDGE_PROJECT, "-c", "Release", "-nologo",
        f"-p:QuantowerBin={api}", f"-p:FluxesTargetFramework={framework}", "-o", out,
    )  # fmt: skip
    assert (out / "FluxesDataBridge.dll").is_file()
    # Quantower provides its own API: the copy used for compiling must never be shipped with the bridge
    assert not (out / "TradingPlatform.BusinessLayer.dll").exists()


def _run(
    harness: Path, tmp_path: Path, args: list[str], duration: float, record: bool
) -> tuple[RecetteResult, str]:
    cfg = load_config(ROOT, environ={})
    qt = cfg.quantower.model_copy(
        update={"acceptance": cfg.quantower.acceptance.model_copy(update={"min_duration_seconds": 10})}
    )

    async def main() -> tuple[RecetteResult, str]:
        loop = asyncio.get_running_loop()
        port: asyncio.Future[int] = loop.create_future()
        task = asyncio.create_task(
            run_recette(
                qt,
                duration_s=duration,
                record=record,
                data_dir=tmp_path,
                raw_storage=cfg.general.storage.raw,
                data_mode=DataMode.SYNTHETIC_TEST,
                port=0,
                on_listening=port.set_result,
                expected_tick_sizes={"ES": 0.25},
            )
        )
        proc = await asyncio.create_subprocess_exec(
            str(harness),
            "--port",
            str(await port),
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await proc.communicate()
        assert proc.returncode == 0, err.decode()[-2000:]
        return await task, out.decode() + err.decode()

    return asyncio.run(main())


def test_real_bridge_streams_to_the_python_receiver(harness: Path, tmp_path: Path) -> None:
    result, log = _run(
        harness, tmp_path, ["--seconds", "11", "--rate", "2000", "--conn-drop-at", "4"], 14, True
    )
    verdicts = {c.number: c.verdict for c in result.report.criteria}
    assert verdicts[1] is Verdict.ECHEC  # synthetic vendor: never mistaken for the Rithmic feed
    assert all(verdicts[n] is Verdict.OK for n in (2, 3, 4, 5, 6, 7, 8)), result.report.render()
    kinds = [e.kind for e in result.report.events]
    assert EventKind.QT_DISCONNECTED in kinds and EventKind.QT_RECONNECTED in kinds
    assert EventKind.CLEAN_STOP in kinds
    assert result.report.rejected_lines == 0
    session = next(iter(result.report.to_dict()["losses"]))
    assert "perdus pendant une liaison active 0" in session
    assert "Aucun ordre n'est possible" in log


def test_abrupt_end_of_quantower_is_detected(harness: Path, tmp_path: Path) -> None:
    result, _ = _run(harness, tmp_path, ["--seconds", "3", "--rate", "500", "--abrupt"], 6, False)
    kinds = [e.kind for e in result.report.events]
    assert EventKind.LINK_LOST in kinds and EventKind.CLEAN_STOP not in kinds
    assert result.report.criteria[7].verdict is Verdict.OK
