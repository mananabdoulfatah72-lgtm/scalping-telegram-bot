"""SYNTHETIC_TEST lines of the Quantower bridge protocol, for unit tests only.

They follow protocol v1 as written by bridges/quantower/FluxesDataBridge. Values are invented
test fixtures (connection vendor "SYNTHETIC_TEST"): they never represent real market data.
"""

from __future__ import annotations

import json
from typing import Any

from fluxes.ingestion.quantower.protocol import DOTNET_UNIX_EPOCH_TICKS

NS = 1_000_000_000
T0_NS = 1_796_000_000 * NS  # arbitrary synthetic instant (2026-12)


def ticks(ns: int) -> int:
    return DOTNET_UNIX_EPOCH_TICKS + ns // 100


COUNTERS = dict.fromkeys(
    (
        "n_trade",
        "n_quote",
        "n_l2",
        "n_dom",
        "n_mbp",
        "n_conn",
        "n_err",
        "drop_noclient",
        "drop_full",
        "lost_write",
        "sent",
        "tcp_connects",
    ),
    0,
)


class SyntheticBridge:
    """Builds the lines one bridge session would send. ``vendor`` defaults to a NON-Rithmic name."""

    def __init__(
        self,
        sid: str = "s" * 32,
        sym: str = "ESZ6",
        *,
        vendor: str = "SYNTHETIC_TEST",
        root: str | None = "ES",
        tick_size: float = 0.25,
    ) -> None:
        self.sid, self.sym, self.vendor, self.root, self.tick_size = sid, sym, vendor, root, tick_size
        self.seq = 0
        self.state = "Connected"

    def _base(self, kind: str, t_ns: int, *, seq: bool = True) -> dict[str, Any]:
        out: dict[str, Any] = {"v": 1, "type": kind, "sid": self.sid, "sym": self.sym, "tb": ticks(t_ns)}
        if seq:
            self.seq += 1
            out["seq"] = self.seq
        return out

    def _conn(self) -> dict[str, Any]:
        return {
            "conn_found": True,
            "conn_state": self.state,
            "conn_name": "SYNTHETIC",
            "conn_vendor": self.vendor,
            "conn_ping": 1.5,
        }

    @staticmethod
    def _line(data: dict[str, Any]) -> bytes:
        return (json.dumps(data, separators=(",", ":")) + "\n").encode("utf-8")

    def hello(self, t_ns: int, *, levels: int = 10) -> bytes:
        data = self._base("hello", t_ns, seq=False)
        data.update(
            bridge_version="0.1.0",
            quantower_version="synthetic",
            runtime="synthetic",
            sym_id=self.sym,
            sym_root=self.root,
            sym_description="SYNTHETIC TEST DATA",
            sym_exchange="SYNTHETIC",
            sym_expiration="2026-12-18T00:00:00.0000000Z",
            sym_tick_size=self.tick_size,
            levels_requested=levels,
            snapshot_interval_ms=250,
            clock_resolution_us=0.1,
            stopwatch_high_resolution=True,
            seq_next=self.seq + 1,
            **self._conn(),
            **COUNTERS,
        )
        return self._line(data)

    def trade(
        self,
        t_ns: int,
        price: float = 6000.25,
        size: float = 1,
        *,
        aggr: str = "Buy",
        src_ns: int | None = None,
    ) -> bytes:
        data = self._base("trade", t_ns)
        data.update(
            px=price,
            sz=size,
            aggr=aggr,
            tid=str(self.seq),
            tdir="Undefined",
            ts=ticks(src_ns or t_ns),
            tk="U",
        )
        return self._line(data)

    def quote(self, t_ns: int, bid: float = 6000.0, ask: float = 6000.25) -> bytes:
        data = self._base("quote", t_ns)
        data.update(bid=bid, bsz=10, ask=ask, asz=12, ts=ticks(t_ns), tk="U")
        return self._line(data)

    def l2(
        self, t_ns: int, side: str, price: float, size: float, order_id: str, *, closed: bool = False
    ) -> bytes:
        data = self._base("l2", t_ns)
        data.update(
            side=side,
            px=price,
            sz=size,
            closed=closed,
            id=order_id,
            n=1,
            prio=0,
            implied=None,
            ts=ticks(t_ns),
            tk="U",
        )
        return self._line(data)

    def mbp(
        self,
        t_ns: int,
        *,
        bid_levels: int = 10,
        ask_levels: int = 10,
        best_bid: float = 6000.0,
        req: int = 10,
    ) -> bytes:
        data = self._base("mbp", t_ns)
        data.update(
            req=req,
            bids=[[best_bid - i * self.tick_size, 10 + i, 2, ticks(t_ns), "U"] for i in range(bid_levels)],
            asks=[
                [best_bid + (i + 1) * self.tick_size, 10 + i, 2, ticks(t_ns), "U"] for i in range(ask_levels)
            ],
        )
        return self._line(data)

    def heartbeat(self, t_ns: int, *, ping: float | None = 1.5, queue: int = 0) -> bytes:
        data = self._base("hb", t_ns)
        data.update(t_qt=ticks(t_ns), t_qt_kind="U", queue=queue, last_error=None, **self._conn(), **COUNTERS)
        data["conn_ping"] = ping
        return self._line(data)

    def connection(self, t_ns: int, state: str) -> bytes:
        self.state = state
        data = self._base("conn", t_ns)
        data.update(self._conn())
        return self._line(data)

    def bye(self, t_ns: int) -> bytes:
        data = self._base("bye", t_ns)
        data.update(**self._conn(), **COUNTERS)
        return self._line(data)
