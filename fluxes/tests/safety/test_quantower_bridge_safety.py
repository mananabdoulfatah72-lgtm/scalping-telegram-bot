"""Safety invariants of the Quantower data bridge (C#, runs INSIDE Quantower).

The bridge must never touch orders, positions or accounts, and must only talk to 127.0.0.1.
The C# source is scanned statically (comments and string literals removed first, so that the
French explanations in the file cannot hide or fake a match).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.safety

BRIDGE = Path(__file__).resolve().parents[2] / "bridges" / "quantower"
PRODUCTION = sorted((BRIDGE / "FluxesDataBridge").glob("*.cs"))
STUB = BRIDGE / "tests" / "ApiStub" / "QuantowerApiStub.cs"

FORBIDDEN_IDENTIFIERS = (
    # order routing and position management (Quantower Core API)
    "PlaceOrder",
    "CancelOrder",
    "ModifyOrder",
    "ClosePosition",
    "PlaceOrderRequestParameters",
    "CancelOrderRequestParameters",
    "ModifyOrderRequestParameters",
    "ClosePositionRequestParameters",
    "TradingOperationResult",
    "AdvancedTradingOperations",
    "OrderPlacingStrategies",
    "LocalOrders",
    "TradingProtection",
    "LockAccount",
    "RiskManager",
    "OrderType",
    "OrderTypes",
    "Side",
    # accounts, positions, orders, fills
    "Account",
    "Accounts",
    "ICurrentAccount",
    "Position",
    "Positions",
    "Order",
    "Orders",
    "Trades",
    "GetTrades",
    "GetOrdersHistory",
    "PositionAdded",
    "OrderAdded",
    "TradeAdded",
)
FORBIDDEN_NETWORK = (
    "IPAddress.Any",
    "IPAddress.IPv6Any",
    "TcpListener",
    "HttpClient",
    "WebClient",
    "WebSocket",
    "Dns.",
)


def _code_only(source: str) -> str:
    """C# source without comments, string literals and char literals."""
    source = re.sub(r"/\*.*?\*/", " ", source, flags=re.S)
    source = re.sub(r"//[^\n]*", " ", source)
    source = re.sub(r'@"(?:[^"]|"")*"', '""', source)
    source = re.sub(r'"(?:\\.|[^"\\])*"', '""', source)
    return re.sub(r"'(?:\\.|[^'\\])+'", "''", source)


def test_bridge_sources_are_found() -> None:
    assert [p.name for p in PRODUCTION] == ["FluxesDataBridge.cs"]


@pytest.mark.parametrize("path", PRODUCTION, ids=lambda p: p.name)
@pytest.mark.parametrize("identifier", FORBIDDEN_IDENTIFIERS)
def test_no_order_position_or_account_api(path: Path, identifier: str) -> None:
    code = _code_only(path.read_text(encoding="utf-8"))
    match = re.search(rf"\b{re.escape(identifier)}\b", code)
    context = "" if match is None else code[match.start() - 60 : match.end() + 20]
    assert match is None, f"{path.name}: forbidden identifier {identifier!r} near {context!r}"


@pytest.mark.parametrize("path", PRODUCTION, ids=lambda p: p.name)
def test_only_loopback_networking(path: Path) -> None:
    code = _code_only(path.read_text(encoding="utf-8"))
    for term in FORBIDDEN_NETWORK:
        assert term not in code, f"{path.name}: {term}"
    assert "IPAddress.Loopback" in code
    assert "BeginConnect(IPAddress.Loopback" in code.replace(" ", "")


def test_strategy_has_no_account_input() -> None:
    code = _code_only((BRIDGE / "FluxesDataBridge" / "FluxesDataBridge.cs").read_text(encoding="utf-8"))
    inputs = re.findall(r"\[InputParameter\([^\]]*\)\]\s*public\s+(\w+)\s+(\w+)", code)
    assert inputs == [
        ("Symbol", "CurrentSymbol"),
        ("int", "Port"),
        ("int", "LevelsRequested"),
        ("int", "SnapshotIntervalMs"),
    ]


def test_api_test_copy_has_no_order_api_either() -> None:
    """Second line of defence: the bridge is compiled against this copy in tests, so a call to an
    order API would not even compile there."""
    code = _code_only(STUB.read_text(encoding="utf-8"))
    for identifier in (
        "PlaceOrder",
        "CancelOrder",
        "ModifyOrder",
        "ClosePosition",
        "Account",
        "Position",
        "Order",
    ):
        assert re.search(rf"\b{identifier}\b", code) is None, identifier


def test_scanner_sees_code_but_not_comments_or_strings() -> None:
    assert re.search(r"\bPlaceOrder\b", _code_only("Core.Instance.PlaceOrder(request); // fine"))
    assert not re.search(
        r"\bPlaceOrder\b", _code_only('// PlaceOrder\nvar s = "PlaceOrder"; /* PlaceOrder */')
    )


def test_install_script_passes_the_framework_through_the_project_property() -> None:
    """``dotnet build -p:TargetFramework=...`` is not forwarded to the implicit NuGet restore, which
    breaks the net48 build (MSB3644). The script must use the project's own property."""
    script = (Path(__file__).resolve().parents[2] / "scripts" / "build_quantower_bridge.ps1").read_text(
        encoding="utf-8"
    )
    build_lines = [line for line in script.splitlines() if line.lstrip().startswith("& dotnet build")]
    assert len(build_lines) == 1
    assert '"-p:FluxesTargetFramework=$TargetFramework"' in build_lines[0]
    assert "-p:TargetFramework=" not in build_lines[0]
