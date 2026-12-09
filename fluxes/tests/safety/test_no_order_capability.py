"""Safety invariants: FLUXES cannot send orders, and engines cannot read the wall clock.

These tests scan the source tree statically, so a regression is caught even in code that is
never executed by the unit tests.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path

import pytest

from fluxes.core.enums import DataMode
from fluxes.core.errors import ContractViolationError, ForbiddenOperationError
from fluxes.core.safety import FORBIDDEN_FUNCTION_NAMES, FORBIDDEN_OUTBOUND_TERMS
from fluxes.ingestion.rithmic.gateway import GatewayCapabilities, MarketDataStream, OutboundGuard

pytestmark = pytest.mark.safety

SRC = Path(__file__).resolve().parents[2] / "src" / "fluxes"
DEFINITION_SITES = {SRC / "core" / "safety.py"}

PURE_PACKAGES = (
    "configurations",
    "contracts",
    "contradictions",
    "core",
    "cross_market",
    "data_quality",
    "gamma",
    "greeks",
    "intelligence",
    "market_structure",
    "multi_horizon",
    "normalization",
    "options",
    "orderflow",
    "risk",
    "validation",
    "volatility",
)
"""Analysis layers: time is an INPUT. Reading the clock here would break replay determinism
and could leak information that was not available at decision time."""

CLOCK_CALLS = {
    ("time", "time"),
    ("time", "time_ns"),
    ("time", "monotonic"),
    ("time", "monotonic_ns"),
    ("time", "perf_counter"),
    ("time", "perf_counter_ns"),
    ("datetime", "now"),
    ("datetime", "utcnow"),
    ("datetime", "today"),
    ("date", "today"),
}


def python_files(root: Path = SRC) -> Iterator[Path]:
    yield from sorted(root.rglob("*.py"))


def test_source_tree_is_scanned() -> None:
    files = list(python_files())
    assert len(files) > 40
    assert SRC / "ingestion" / "federgex" / "client.py" in files


@pytest.mark.parametrize("path", list(python_files()), ids=lambda p: str(p.relative_to(SRC)))
def test_no_order_function_defined_or_called(path: Path) -> None:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    forbidden = {name.lower() for name in FORBIDDEN_FUNCTION_NAMES}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            assert node.name.lower() not in forbidden, f"{path}:{node.lineno} defines {node.name}"
        elif isinstance(node, ast.Call):
            func = node.func
            name = (
                func.id
                if isinstance(func, ast.Name)
                else func.attr
                if isinstance(func, ast.Attribute)
                else ""
            )
            assert name.lower() not in forbidden, f"{path}:{node.lineno} calls {name}"


@pytest.mark.parametrize("path", list(python_files()), ids=lambda p: str(p.relative_to(SRC)))
def test_order_message_names_appear_only_where_forbidden(path: Path) -> None:
    if path in DEFINITION_SITES:
        return
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            for term in FORBIDDEN_OUTBOUND_TERMS:
                assert term not in node.value, f"{path}:{node.lineno} contains {term!r}"


@pytest.mark.parametrize("package", PURE_PACKAGES)
def test_analysis_layers_do_not_read_the_clock(package: str) -> None:
    for path in python_files(SRC / package):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                assert (node.value.id, node.attr) not in CLOCK_CALLS, (
                    f"{path}:{node.lineno} reads the clock ({node.value.id}.{node.attr}); pass time in"
                )
            if isinstance(node, ast.ImportFrom) and node.module == "time":
                names = {alias.name for alias in node.names}
                assert not names & {attr for mod, attr in CLOCK_CALLS if mod == "time"}, (
                    f"{path}:{node.lineno} imports a clock from time"
                )


def test_outbound_guard_denies_by_default() -> None:
    guard = OutboundGuard()
    with pytest.raises(ForbiddenOperationError, match="not in the outbound allowlist"):
        guard.check("AnyMarketDataRequest", "TICKER_PLANT")


@pytest.mark.parametrize("term", FORBIDDEN_OUTBOUND_TERMS)
def test_order_messages_refused_even_if_allowlisted(term: str) -> None:
    with pytest.raises(ForbiddenOperationError, match="never be allowlisted"):
        OutboundGuard(frozenset({term}))
    with pytest.raises(ForbiddenOperationError, match="order-related"):
        OutboundGuard().check(term, "TICKER_PLANT")


@pytest.mark.parametrize("plant", ["ORDER_PLANT", "PNL_PLANT", "REPOSITORY_PLANT", ""])
def test_only_market_data_plants(plant: str) -> None:
    guard = OutboundGuard(frozenset({"SomeAllowedRequest"}))
    with pytest.raises(ForbiddenOperationError):
        guard.check("SomeAllowedRequest", plant)
    guard.check("SomeAllowedRequest", "HISTORY_PLANT")  # allowed message on a permitted plant


def test_capabilities_refuse_order_plants() -> None:
    streams = frozenset({MarketDataStream.LAST_TRADE})
    with pytest.raises(ForbiddenOperationError):
        GatewayCapabilities(frozenset({"TICKER_PLANT", "ORDER_PLANT"}), streams, 10)
    with pytest.raises(ContractViolationError):
        GatewayCapabilities(frozenset(), streams, 10)
    caps = GatewayCapabilities(frozenset({"TICKER_PLANT"}), streams, 10)
    assert caps.aggressor_side_provided is None  # unknown until observed on real data


def test_live_and_test_data_never_share_a_mode() -> None:
    assert DataMode.LIVE != DataMode.SYNTHETIC_TEST
    assert {m.value for m in DataMode} >= {"LIVE", "REPLAY", "SIMULATED", "SYNTHETIC_TEST"}
