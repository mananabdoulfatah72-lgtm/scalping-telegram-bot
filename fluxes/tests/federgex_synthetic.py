"""SYNTHETIC_TEST FederGEX responses, for unit tests only.

They reuse the field NAMES observed in real FederGEX responses (docs/02, mapping federgex_snapshot_v1) with
fictitious values. Nothing here represents, imitates or replaces real FederGEX data.
"""

from __future__ import annotations

import copy
import json
from datetime import UTC, datetime
from typing import Any

from fluxes.core.enums import DataMode, Source
from fluxes.core.time import datetime_to_ns
from fluxes.storage.raw_archive import RawRecord

NS = 1_000_000_000
MS = 1_000_000
# Thursday 2026-12-03, 15:00 New York (UTC-5 in December): inside the regular session.
T_SESSION = datetime_to_ns(datetime(2026, 12, 3, 20, 0, tzinfo=UTC))
T_SESSION_MS = T_SESSION // MS


def pulse(price: float, *, last_ms: int = 0, net: float = 1.0, is_add: bool = True) -> dict[str, Any]:
    return {
        "price": price,
        "net": net,
        "maxPos": 2.0,
        "maxNeg": -1.0,
        "lastPulseTime": last_ms,
        "lastPulseIsAdd": is_add,
        "lastPulseAmt": 0.5,
        "addCount": 3,
        "removeCount": 1,
    }


def greek_block(ticker: str, name: str, source_ms: int, spot: float) -> dict[str, Any]:
    return {
        "schemaVersion": 1,
        "ticker": ticker,
        "greek": name,
        "label": f"synthetic {name}",
        "category": "synthetic",
        "sourceTimestamp": source_ms,
        "receivedAt": source_ms + 150,
        "sessionId": "2026-12-03",
        "minDte": 0,
        "nextMinDte": 1,
        "spot": spot,
        "strikes": [
            {"strike": spot + 5, "value": 2.5, "callIv": 0.0, "putIv": 0.18, "priors": [1.0, 2.0, 3.0]},
            {"strike": spot - 5, "value": -1.5, "callIv": 0.21, "putIv": 0.0, "priors": [1.0, 2.0, 3.0]},
        ],
        "summary": {
            "positive": 10.0,
            "negative": -4.0,
            "net": 6.0,
            "maxPositive": {"strike": spot + 5, "value": 2.5},
            "maxNegative": {"strike": spot - 5, "value": -1.5},
        },
        "providerLevels": {
            "majorPositive": spot + 10,
            "majorNegative": spot - 10,
            "majorLongGamma": spot + 20,
            "majorShortGamma": spot - 20,
        },
        "units": "provider_native_unverified",
    }


def payload(
    ticker: str = "SPX",
    *,
    ts_ms: int = T_SESSION_MS,
    spot: float = 6000.0,
    status: str = "live",
    age_ms: int | None = 400,
    greeks: bool = True,
    greek_source_ms: int | None = None,
    step: float = 5.0,
) -> dict[str, Any]:
    """A SYNTHETIC_TEST response with the observed structure (fictitious values)."""
    data: dict[str, Any] = {
        "ticker": ticker,
        "session_id": "2026-12-03",
        "timestamp": ts_ms,
        "spot": spot,
        "zeroGamma": spot - 15,
        "majorPosVol": spot + 25,
        "majorNegVol": spot - 30,
        "netGexVol": 1.234e9,
        "netGexOi": -5.6e8,
        # deliberately unsorted: the normaliser sorts strikes
        "strikes": [
            {"spx": spot + step, "gammaVol": 3.0, "gammaOi": 30.0},
            {"spx": spot - step, "gammaVol": -2.0, "gammaOi": 20.0},
            {"spx": spot, "gammaVol": 1.0, "gammaOi": 10.0},
        ],
        "flow": [pulse(spot, last_ms=ts_ms - 2_000), pulse(0)],
        "build": [pulse(spot + step, last_ms=ts_ms - 60_000, is_add=False)],
        "fetchedAt": ts_ms + 300,
        "status": status,
    }
    if age_ms is not None:
        data["age_ms"] = age_ms
    if greeks:
        source = greek_source_ms if greek_source_ms is not None else ts_ms - 1_000
        data["state"] = {
            name: greek_block(ticker, name, source, spot) for name in ("charm", "delta", "vanna")
        }
    return data


def refreshed(data: dict[str, Any], seconds: int, *, age_ms: int = 700) -> dict[str, Any]:
    """The same content sent again later: only the volatile fields move (as observed when frozen)."""
    out = copy.deepcopy(data)
    out["timestamp"] += seconds * 1_000
    out["fetchedAt"] += seconds * 1_000
    out["age_ms"] = age_ms
    for block in out.get("state", {}).values():
        block["receivedAt"] += seconds * 1_000
    return out


def body(data: dict[str, Any]) -> bytes:
    return json.dumps(data).encode("utf-8")


def record(channel: str, data: dict[str, Any], at_ns: int, n: int) -> RawRecord:
    """An archived SYNTHETIC_TEST response of ``channel`` received at ``at_ns``."""
    return RawRecord(
        record_id=f"fgx-test-{n:010d}",
        source=Source.FEDERGEX,
        stream=channel,
        data_mode=DataMode.SYNTHETIC_TEST,
        ts_recv_ns=at_ns,
        ts_recv_mono_ns=at_ns,
        body=body(data),
    )
