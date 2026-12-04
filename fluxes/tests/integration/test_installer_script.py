"""scripts/installer.ps1 is the user's single entry point: its control flow is run for real under
PowerShell (Windows PowerShell 5.1 when present, else PowerShell 7), with every step replaced by a
stand-in (no winget, uv, dotnet or Quantower is touched). Skipped when no PowerShell is installed.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")
if POWERSHELL is None:
    pytest.skip("PowerShell not installed", allow_module_level=True)

BOOTSTRAP_STUB = """param([switch]$InstallUv, [switch]$SkipTests, [switch]$FromInstaller)
$flags = "InstallUv={0} SkipTests={1} FromInstaller={2}" -f $InstallUv, $SkipTests, $FromInstaller
Write-Host ("STUB bootstrap " + $flags)
exit [int]$env:STUB_BOOTSTRAP_EXIT
"""
BUILD_STUB = """param([string]$QuantowerRoot = '')
Write-Host ("STUB build QuantowerRoot=[{0}]" -f $QuantowerRoot)
exit [int]$env:STUB_BUILD_EXIT
"""
# Stand-ins for the external programs, defined as functions (they take precedence over any real
# program of the same name).
RUNNER = """param([string]$QuantowerRoot = '')
$global:DotnetInstalled = ($env:STUB_DOTNET_PRESENT -eq '1')
function dotnet { if ($global:DotnetInstalled) { '8.0.100 [C:\\stub\\sdk]' } }
function winget { Write-Host 'STUB winget' $args; $global:DotnetInstalled = $true; $global:LASTEXITCODE = 0 }
function uv {
    if ($args -contains 'pytest') {
        Write-Host 'STUB pytest'
        $global:LASTEXITCODE = [int]$env:STUB_PYTEST_EXIT
    }
    else { Write-Host 'STUB fluxes status'; $global:LASTEXITCODE = 0 }
}
if ($QuantowerRoot) { & (Join-Path $PSScriptRoot 'scripts\\installer.ps1') -QuantowerRoot $QuantowerRoot }
else { & (Join-Path $PSScriptRoot 'scripts\\installer.ps1') }
exit $LASTEXITCODE
"""


def _run(tmp_path: Path, *extra: str, **stub_env: str) -> tuple[int, str]:
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    shutil.copy2(ROOT / "scripts" / "installer.ps1", scripts / "installer.ps1")
    (scripts / "bootstrap.ps1").write_text(BOOTSTRAP_STUB, encoding="ascii")
    (scripts / "build_quantower_bridge.ps1").write_text(BUILD_STUB, encoding="ascii")
    (tmp_path / "pyproject.toml").write_text("", encoding="ascii")
    (tmp_path / "run.ps1").write_text(RUNNER, encoding="ascii")
    env = {
        **os.environ,
        "USERPROFILE": str(tmp_path),
        "STUB_BOOTSTRAP_EXIT": "0",
        "STUB_BUILD_EXIT": "0",
        "STUB_PYTEST_EXIT": "0",
        "STUB_DOTNET_PRESENT": "1",
        **stub_env,
    }
    command = [str(POWERSHELL), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass"]
    command += ["-File", str(tmp_path / "run.ps1"), *extra]
    done = subprocess.run(command, capture_output=True, text=True, timeout=120, env=env, check=False)  # noqa: S603
    return done.returncode, done.stdout + done.stderr


def test_normal_installation_runs_the_four_steps_in_order(tmp_path: Path) -> None:
    code, out = _run(tmp_path)
    assert code == 0, out
    order = [
        "STUB bootstrap InstallUv=True SkipTests=True FromInstaller=True",
        "SDK .NET deja installe",
        "STUB build QuantowerRoot=[]",
        "STUB pytest",
        "STUB fluxes status",
        "INSTALLATION TERMINEE.",
        "quantower recette --duree 600",
    ]
    positions = [out.find(marker) for marker in order]
    assert -1 not in positions and positions == sorted(positions), out
    assert "STUB winget" not in out


def test_missing_dotnet_sdk_is_installed_with_winget(tmp_path: Path) -> None:
    code, out = _run(tmp_path, STUB_DOTNET_PRESENT="0")
    assert code == 0, out
    assert "STUB winget install --id Microsoft.DotNet.SDK.8" in out
    assert "SDK .NET installe" in out


def test_a_failed_python_installation_stops_everything(tmp_path: Path) -> None:
    code, out = _run(tmp_path, STUB_BOOTSTRAP_EXIT="1")
    assert code == 1
    assert "ERREUR : l'installation de Python / FLUXES a echoue" in out
    assert "Etape 2/4" not in out


def test_a_failed_bridge_installation_stops_before_the_tests(tmp_path: Path) -> None:
    code, out = _run(tmp_path, STUB_BUILD_EXIT="1")
    assert code == 1
    assert "la passerelle Quantower n'a pas ete installee" in out
    assert "STUB pytest" not in out


def test_failed_tests_do_not_hide_the_next_steps(tmp_path: Path) -> None:
    code, out = _run(tmp_path, STUB_PYTEST_EXIT="1")
    assert code == 0, out
    assert "INSTALLATION TERMINEE AVEC DES AVERTISSEMENTS" in out
    assert "quantower recette --duree 600" in out


def test_quantower_folder_is_passed_through(tmp_path: Path) -> None:
    code, out = _run(tmp_path, "-QuantowerRoot", "D:\\Trading\\Quantower")
    assert code == 0, out
    assert "STUB build QuantowerRoot=[D:\\Trading\\Quantower]" in out
