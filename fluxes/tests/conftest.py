"""Shared pytest configuration.

Tests marked ``live`` need real credentials and network access; they are skipped unless
``--run-live`` is given. No test ever fabricates provider data and presents it as real:
helpers in ``fluxes_testkit`` build SYNTHETIC_TEST objects only.
"""

from __future__ import annotations

from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--run-live",
        action="store_true",
        default=False,
        help="run tests that contact real data sources (requires .env credentials)",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if config.getoption("--run-live"):
        return
    skip_live = pytest.mark.skip(reason="live test: pass --run-live with real credentials configured")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip_live)


@pytest.fixture
def project_root() -> Path:
    return PROJECT_ROOT
