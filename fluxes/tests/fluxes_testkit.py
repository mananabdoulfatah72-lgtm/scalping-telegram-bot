"""Synthetic builders for unit tests.

Everything built here is tagged DataMode.SYNTHETIC_TEST. These objects test FLUXES logic;
they never represent, imitate or replace real FederGEX or Rithmic data.
"""

from __future__ import annotations

from datetime import UTC, datetime

from fluxes.contracts.market_data import EventHeader
from fluxes.contracts.quality import QualityAssessment
from fluxes.core.enums import DataMode, Provenance, QualityStatus, Source
from fluxes.core.metrics import MetricValue
from fluxes.core.time import datetime_to_ns
from fluxes.core.units import Unit

NS = 1_000_000_000
T0 = datetime_to_ns(datetime(2026, 12, 3, 14, 30, tzinfo=UTC))  # arbitrary synthetic instant


def header(
    event_id: str = "evt-1",
    *,
    instrument: str = "ESZ6",
    source: Source = Source.RITHMIC,
    ts_recv_ns: int = T0,
    ts_source_ns: int | None = None,
    seq: int | None = None,
) -> EventHeader:
    return EventHeader(
        event_id=event_id,
        source=source,
        data_mode=DataMode.SYNTHETIC_TEST,
        instrument=instrument,
        ts_recv_ns=ts_recv_ns,
        ts_recv_mono_ns=ts_recv_ns,
        ts_source_ns=ts_source_ns,
        seq=seq,
    )


def metric(
    name: str = "m",
    value: float | int | bool | str = 1.0,
    *,
    unit: Unit = Unit.COUNT,
    provenance: Provenance = Provenance.SOURCE_PROVIDED,
    source: Source = Source.FEDERGEX,
    quality: QualityStatus = QualityStatus.OK,
    formula_id: str | None = None,
) -> MetricValue:
    return MetricValue(
        name=name,
        value=value,
        unit=unit,
        provenance=provenance,
        source=source,
        ts_computed_ns=T0,
        quality=quality,
        formula_id=formula_id,
    )


def quality(feed_id: str = "feed", status: QualityStatus = QualityStatus.OK) -> QualityAssessment:
    reasons = () if status is QualityStatus.OK else (f"synthetic {status}",)
    return QualityAssessment(feed_id=feed_id, status=status, ts_evaluated_ns=T0, reasons=reasons)
