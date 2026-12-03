from __future__ import annotations

import dataclasses
import re
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from fluxes.core.canonical import canonical_hash, canonical_json, sha256_hex
from fluxes.core.enums import DataMode, Provenance, QualityStatus, Source
from fluxes.core.errors import ContractViolationError
from fluxes.core.ids import IdSequence, deterministic_run_id, new_run_id
from fluxes.core.metrics import MetricValue
from fluxes.core.units import Unit
from fluxes_testkit import T0, metric

pytestmark = pytest.mark.unit


# ----------------------------------------------------------------------------- MetricValue
def test_source_provided_metric_is_usable() -> None:
    m = metric("netGexVol", 1.5e9, unit=Unit.PROVIDER_DEFINED)
    assert m.usable


def test_unknown_unit_is_not_usable() -> None:
    assert not metric("zeroGamma", 6000.0, unit=Unit.UNKNOWN).usable


def test_unavailable_metric_carries_reason_and_no_value() -> None:
    m = MetricValue.unavailable("vanna", Unit.UNKNOWN, Source.FEDERGEX, T0, "field absent from payload")
    assert m.provenance is Provenance.UNAVAILABLE and m.value is None and not m.usable


def test_invalid_metric_is_quality_invalid() -> None:
    m = MetricValue.invalid("spot", Unit.INDEX_POINTS, Source.FEDERGEX, T0, "negative spot")
    assert m.quality is QualityStatus.INVALID and not m.usable


@pytest.mark.parametrize(
    "kwargs",
    [
        {"value": None},  # absence must be declared explicitly
        {"value": float("nan")},
        {"value": float("inf")},
        {"provenance": Provenance.UNAVAILABLE},  # value present + UNAVAILABLE
        {"source": Source.FLUXES},  # SOURCE_PROVIDED computed by FLUXES?
        {"formula_id": "f1"},  # source-provided with a formula
        {"provenance": Provenance.INTERNALLY_CALCULATED},  # computed but source FEDERGEX, no formula
        {"name": ""},
    ],
)
def test_metric_invariants(kwargs: dict[str, object]) -> None:
    base: dict[str, object] = {
        "name": "m",
        "value": 1.0,
        "unit": Unit.COUNT,
        "provenance": Provenance.SOURCE_PROVIDED,
        "source": Source.FEDERGEX,
        "ts_computed_ns": T0,
    }
    base.update(kwargs)
    with pytest.raises(ContractViolationError):
        MetricValue(**base)  # type: ignore[arg-type]


def test_computed_metric_needs_formula_and_fluxes_source() -> None:
    m = metric(
        "cvd", 120, provenance=Provenance.INTERNALLY_CALCULATED, source=Source.FLUXES, formula_id="of.cvd.v1"
    )
    assert m.usable
    with pytest.raises(ContractViolationError):
        metric("cvd", 120, provenance=Provenance.MODEL_ESTIMATED, source=Source.FLUXES)


def test_metric_is_immutable() -> None:
    m = metric()
    with pytest.raises(dataclasses.FrozenInstanceError):
        m.value = 2.0  # type: ignore[misc]


# ----------------------------------------------------------------------------- canonical
def test_canonical_json_is_order_independent() -> None:
    assert (
        canonical_json({"b": 1, "a": [1, 2]}) == canonical_json({"a": [1, 2], "b": 1}) == '{"a":[1,2],"b":1}'
    )


def test_canonical_hash_known_value() -> None:
    assert canonical_hash({"a": 1}) == sha256_hex('{"a":1}')
    assert sha256_hex("") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"


def test_canonical_handles_enums_decimals_dataclasses_sets() -> None:
    m = metric("x", 2)
    text = canonical_json({"mode": DataMode.LIVE, "price": Decimal("12.50"), "m": m, "s": {3, 1, 2}})
    assert '"mode":"LIVE"' in text and '"price":"12.50"' in text and '"s":[1,2,3]' in text
    assert '"provenance":"SOURCE_PROVIDED"' in text


@pytest.mark.parametrize("bad", [{"x": float("nan")}, {1: "a"}, {"b": b"bytes"}, {"o": object()}])
def test_canonical_refuses_ambiguous_values(bad: object) -> None:
    with pytest.raises(ContractViolationError):
        canonical_json(bad)


@given(st.dictionaries(st.text(max_size=8), st.integers() | st.text(max_size=8) | st.booleans(), max_size=8))
def test_canonical_hash_is_deterministic(obj: dict[str, object]) -> None:
    assert canonical_hash(obj) == canonical_hash(dict(reversed(list(obj.items()))))


# ----------------------------------------------------------------------------- ids
def test_live_run_id_format_and_uniqueness() -> None:
    a, b = new_run_id(DataMode.LIVE, T0), new_run_id(DataMode.LIVE, T0)
    assert re.fullmatch(r"LIVE-20261203T143000Z-[0-9a-f]{8}", a)
    assert a != b


def test_replay_run_id_is_reproducible() -> None:
    first = deterministic_run_id(DataMode.REPLAY, T0, "dataset-sha", "config-sha", "0.1.0")
    assert first == deterministic_run_id(DataMode.REPLAY, T0, "dataset-sha", "config-sha", "0.1.0")
    assert first != deterministic_run_id(DataMode.REPLAY, T0, "dataset-sha", "config-sha", "0.1.1")
    with pytest.raises(ContractViolationError):
        deterministic_run_id(DataMode.REPLAY, T0)


def test_id_sequence() -> None:
    seq = IdSequence("trade", "LIVE-20261203T143000Z-abcd1234")
    assert seq.next() == "trade-LIVE-20261203T143000Z-abcd1234-0000000001"
    assert seq.next().endswith("0000000002") and seq.issued == 2
    with pytest.raises(ContractViolationError):
        IdSequence("Bad Prefix", "run")
