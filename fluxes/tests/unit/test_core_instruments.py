from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
import yaml
from hypothesis import given
from hypothesis import strategies as st

from fluxes.core.enums import InstrumentKind
from fluxes.core.errors import ConfigurationError, OffTickPriceError, UnitError
from fluxes.core.instruments import InstrumentSpec, SpecVerification, load_instruments

pytestmark = pytest.mark.unit


@pytest.fixture(scope="module")
def registry() -> dict[str, InstrumentSpec]:
    path = Path(__file__).resolve().parents[2] / "config" / "instruments.yaml"
    return load_instruments(yaml.safe_load(path.read_text(encoding="utf-8")))


def test_project_instrument_file_is_consistent(registry: dict[str, InstrumentSpec]) -> None:
    es, mes = registry["ES"], registry["MES"]
    assert es.kind is InstrumentKind.FUTURE
    assert es.tick_size == Decimal("0.25") and es.tick_value_usd == Decimal("12.50")
    assert mes.tick_value_usd == Decimal("1.25") and mes.point_value_usd == Decimal("5")
    for root in ("SPX", "SPY", "NDX", "QQQ", "GLD", "USO"):
        assert registry[root].kind in (InstrumentKind.INDEX, InstrumentKind.ETF)
    assert all(spec.verification is SpecVerification.REFERENCE_CONFIG for spec in registry.values())


@pytest.mark.parametrize(
    ("price", "ticks"),
    [(6000.25, 24001), ("6000.50", 24002), (Decimal("6000.75"), 24003), (6000, 24000)],
)
def test_price_to_ticks(registry: dict[str, InstrumentSpec], price: object, ticks: int) -> None:
    assert registry["ES"].price_to_ticks(price) == ticks  # type: ignore[arg-type]


@pytest.mark.parametrize("bad", [6000.1, "6000.10", Decimal("6000.3")])
def test_off_tick_prices_are_refused(registry: dict[str, InstrumentSpec], bad: object) -> None:
    with pytest.raises(OffTickPriceError):
        registry["ES"].price_to_ticks(bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), True, "abc"])
def test_non_prices_are_refused(registry: dict[str, InstrumentSpec], bad: object) -> None:
    with pytest.raises(UnitError):
        registry["ES"].price_to_ticks(bad)  # type: ignore[arg-type]


def test_index_has_no_tick_grid(registry: dict[str, InstrumentSpec]) -> None:
    with pytest.raises(UnitError):
        registry["SPX"].price_to_ticks(6000.0)


def test_dollar_value(registry: dict[str, InstrumentSpec]) -> None:
    assert registry["ES"].ticks_to_usd(8) == Decimal("100.00")
    assert registry["MES"].ticks_to_usd(8, contracts=3) == Decimal("30.00")


@given(st.integers(min_value=0, max_value=200_000))
def test_tick_roundtrip_through_float(ticks: int) -> None:
    spec = InstrumentSpec(
        root="ES",
        kind=InstrumentKind.FUTURE,
        exchange="CME",
        description="t",
        currency="USD",
        exchange_timezone="America/Chicago",
        reference="t",
        verification=SpecVerification.REFERENCE_CONFIG,
        tick_size=Decimal("0.25"),
        tick_value_usd=Decimal("12.50"),
        point_value_usd=Decimal("50"),
    )
    assert spec.price_to_ticks(float(spec.ticks_to_price(ticks))) == ticks


def test_inconsistent_future_spec_is_refused() -> None:
    with pytest.raises(ConfigurationError, match="inconsistent"):
        InstrumentSpec.from_mapping(
            "XX",
            {
                "kind": "FUTURE",
                "exchange": "CME",
                "description": "t",
                "currency": "USD",
                "exchange_timezone": "America/Chicago",
                "reference": "t",
                "verification": "REFERENCE_CONFIG",
                "tick_size": "0.25",
                "tick_value_usd": "12.00",
                "point_value_usd": "50",
            },
        )


def test_float_values_in_yaml_are_refused() -> None:
    with pytest.raises(ConfigurationError, match="strings"):
        InstrumentSpec.from_mapping(
            "XX",
            {
                "kind": "FUTURE",
                "exchange": "CME",
                "description": "t",
                "currency": "USD",
                "exchange_timezone": "America/Chicago",
                "reference": "t",
                "verification": "REFERENCE_CONFIG",
                "tick_size": 0.25,
                "tick_value_usd": "12.50",
                "point_value_usd": "50",
            },
        )


def test_missing_field_is_reported() -> None:
    with pytest.raises(ConfigurationError, match="exchange"):
        InstrumentSpec.from_mapping("XX", {"kind": "INDEX"})


def test_index_requires_price_decimals() -> None:
    with pytest.raises(ConfigurationError, match="price_decimals"):
        InstrumentSpec.from_mapping(
            "IDX",
            {
                "kind": "INDEX",
                "exchange": "X",
                "description": "t",
                "currency": "USD",
                "exchange_timezone": "America/New_York",
                "reference": "t",
                "verification": "REFERENCE_CONFIG",
            },
        )
