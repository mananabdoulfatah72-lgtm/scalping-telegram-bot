"""The repository is PUBLIC: no secret, no market data, no generated report may be committed.

These tests scan every file that git would commit from the FLUXES project (tracked files plus
untracked files that are not ignored), so a leak is caught before the commit, not after.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from fluxes.observability.redaction import REDACTED, SECRET_TOKEN_SHAPES, redact

pytestmark = pytest.mark.safety

GIT = shutil.which("git")
CRITICAL_IGNORES = (".env", "/data/", "/logs/", "/reports/")
DATA_SUFFIXES = (".parquet", ".jsonl", ".zst", ".gz", ".csv", ".feather", ".arrow", ".duckdb", ".db")


def _committable_files(root: Path) -> list[Path]:
    if GIT is None:
        pytest.skip("git not available")
    out = subprocess.run(  # noqa: S603 - fixed arguments, no user input
        [GIT, "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--", "."],
        cwd=root,
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    return [root / name for name in out.split("\0") if name]


def test_critical_ignore_rules_present(project_root: Path) -> None:
    rules = (project_root / ".gitignore").read_text(encoding="utf-8").splitlines()
    for entry in CRITICAL_IGNORES:
        assert entry in rules, f"{entry} must stay in fluxes/.gitignore"


@pytest.mark.parametrize(
    "probe",
    [
        ".env",
        "notes cle API.env.txt",  # Notepad adds .txt to a file saved as "... .env"
        "cle.env",
        "data/raw/x.jsonl",
        "logs/fluxes.jsonl",
        "reports/r.md",
    ],
)
def test_sensitive_paths_are_ignored(project_root: Path, probe: str) -> None:
    if GIT is None:
        pytest.skip("git not available")
    result = subprocess.run(  # noqa: S603
        [GIT, "check-ignore", "-q", probe], cwd=project_root, check=False
    )
    assert result.returncode == 0, f"{probe} would be committed"


def test_no_secret_shapes_in_committable_files(project_root: Path) -> None:
    offenders = []
    for path in _committable_files(project_root):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for shape in SECRET_TOKEN_SHAPES:
            if shape.search(text):
                offenders.append(f"{path.relative_to(project_root)}: {shape.pattern}")
    assert not offenders, f"secret-like content would be committed: {offenders}"


def test_no_market_data_files_committable(project_root: Path) -> None:
    offenders = [
        str(p.relative_to(project_root))
        for p in _committable_files(project_root)
        if p.suffix in DATA_SUFFIXES and "fixtures/synthetic" not in p.as_posix()
    ]
    assert not offenders, f"data files must never be committed (public repo, licensing): {offenders}"


def test_env_example_has_no_values(project_root: Path) -> None:
    for line in (project_root / ".env.example").read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            name, _, value = stripped.partition("=")
            assert value == "", f"{name} must stay empty in .env.example"


def test_federgex_key_shape_is_redacted_even_unregistered() -> None:
    synthetic = "fgx_eli_" + "Q7" * 16  # synthetic value in the provider's key format
    out = redact(f"loaded key {synthetic} for SPX")
    assert synthetic not in out
    assert REDACTED in out
