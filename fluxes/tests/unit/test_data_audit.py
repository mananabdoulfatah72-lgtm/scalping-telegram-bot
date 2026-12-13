"""Data audit (directive phase 1): what the archive really holds, source by source (SYNTHETIC_TEST data)."""

from __future__ import annotations

import shutil
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from discovery_synthetic import row
from federgex_synthetic import payload, record, refreshed
from fluxes import cli
from fluxes.config.loader import load_config
from fluxes.core.enums import DataMode
from fluxes.core.time import NS_PER_MS, NS_PER_S, datetime_to_ns
from fluxes.cross_market.engine import CONTEXT_NAMES
from fluxes.ingestion.quantower.protocol import _ALLOWED, MessageType
from fluxes.ingestion.quantower.recorder import BridgeRecorder
from fluxes.intelligence.fusion import BOOK, PRICES, SIDES
from fluxes.normalization.federgex_mapping import load_mapping
from fluxes.options.engine import context_dimensions
from fluxes.runtime import data_audit as da
from fluxes.runtime import data_audit_render as render
from fluxes.runtime.inventory import Interval, _Scan
from fluxes.storage.compression import zstd_available
from fluxes.storage.raw_archive import RawArchiveWriter
from fluxes.volatility.engine import Dimension
from quantower_synthetic import SyntheticBridge

ROOT = Path(__file__).resolve().parents[2]
TZ = "America/New_York"
DAY = date(2026, 12, 7)
MODE = DataMode.SYNTHETIC_TEST
CODEC = "zstd" if zstd_available() else "gzip"
MS = NS_PER_MS


def ny(hour: int, minute: int, second: int = 0, ms: int = 0) -> int:
    moment = datetime(DAY.year, DAY.month, DAY.day, hour, minute, second, tzinfo=ZoneInfo(TZ))
    return datetime_to_ns(moment) + ms * MS


WINDOW = Interval(ny(10, 0), ny(10, 10))
AUDITED = {kind: tuple(f for f, _ in fields) for kind, fields in render.BRIDGE_FIELDS.items()}
MAPPING = load_mapping(ROOT / "config" / "mappings" / "federgex_snapshot_v1.yaml")


def _bridge(data_dir: Path) -> None:
    """ESZ6 over two links: every case the audit counts, once."""
    b = SyntheticBridge()
    writer = RawArchiveWriter(data_dir, data_mode=MODE, run_id="ofrun", compression=CODEC)
    rec = BridgeRecorder(
        writer, data_mode=MODE, run_id="ofrun", batch_max_seconds=1.0, batch_max_bytes=1 << 20
    )

    def add(link: int, line: bytes, t: int, lag_ms: int = 2) -> None:
        rec.add(link, line, t + lag_ms * MS)

    add(1, b.hello(ny(9, 59, 58)), ny(9, 59, 58))
    add(1, b.trade(ny(10, 0, 1), src_ns=ny(10, 0, 0, 990)), ny(10, 0, 1))
    add(1, b.trade(ny(10, 0, 2), 6000.30, aggr="Sell", src_ns=ny(10, 0, 1, 500)), ny(10, 0, 2))
    add(1, b.trade(ny(10, 0, 3), src_ns=ny(10, 0, 1)), ny(10, 0, 3))  # source time before the previous one
    add(1, b.quote(ny(10, 0, 4), bid=6000.5, ask=6000.25), ny(10, 0, 4))  # crossed
    add(1, b.l2(ny(10, 0, 5), "Bid", 6000.0, 3, "a"), ny(10, 0, 5))
    add(1, b.l2(ny(10, 0, 6), "Bid", 6000.0, 2, "b"), ny(10, 0, 6))  # two live ids at one price
    add(1, b.l2(ny(10, 0, 7), "Bid", 6000.0, 0, "a", closed=True), ny(10, 0, 7))
    add(1, b.mbp(ny(10, 0, 8)), ny(10, 0, 8))
    add(1, b.mbp(ny(10, 0, 9), bid_levels=5), ny(10, 0, 9))
    add(1, b.heartbeat(ny(10, 0, 10), queue=3), ny(10, 0, 10))
    b.seq += 3  # three messages lost during the link
    add(1, b.trade(ny(10, 0, 11)), ny(10, 0, 11))
    add(1, b'{"v":1,"type":"trade","sid":"x"}\n', ny(10, 0, 12))  # rejected by the strict parser
    b.seq += 5  # five messages sent while no receiver was connected
    add(2, b.hello(ny(10, 1)), ny(10, 1))
    add(2, b.trade(ny(10, 1, 1)), ny(10, 1, 1))
    add(2, b.trade(ny(10, 20)), ny(10, 20))  # same day, after the audited window
    rec.close()


def _federgex(data_dir: Path) -> None:
    def at(t: int, *, delay_ms: int = 1500) -> dict[str, object]:
        return payload("SPX", ts_ms=t // MS - delay_ms)

    first = at(ny(10, 0))
    changed = at(ny(10, 0, 10))
    changed["zeroGamma"] = None
    changed["champNouveau"] = 7
    del changed["netGexOi"]
    with RawArchiveWriter(data_dir, data_mode=MODE, run_id="fgxrun", compression=CODEC) as writer:
        writer.append(record("SPX", first, ny(10, 0), 1))
        writer.append(record("SPX", refreshed(first, 5), ny(10, 0, 5), 2))  # same content
        writer.append(record("SPX", changed, ny(10, 0, 10), 3))


# ===================================================================================== bridge
def test_the_bridge_audit_counts_every_type_time_field_loss_and_book_level(tmp_path: Path) -> None:
    _bridge(tmp_path)
    out = da.bridge_day(tmp_path, DAY, WINDOW, TZ, AUDITED, mode=MODE, scan=_Scan())
    audit = out["ESZ6"]
    trade, quote, l2, mbp = (audit.kinds[k] for k in ("trade", "quote", "l2", "mbp"))
    assert (trade.lines, trade.in_session, quote.lines, l2.lines, mbp.lines) == (6, 5, 1, 3, 2)
    assert sum(trade.per_second) == 5 and len(trade.per_second) == 600
    assert trade.values["aggr=Buy"] == 5 and trade.values["aggr=Sell"] == 1
    assert (trade.present["tid"], trade.present["tdir"], trade.off_tick, trade.tick_checked) == (6, 6, 1, 6)
    assert trade.out_of_order == 1 and trade.time_kinds == {"U": 6}
    assert quote.crossed == 1 and l2.several_ids == 1 and l2.null["implied"] == 3
    assert mbp.levels == {"bids=10": 1, "bids=5": 1, "asks=10": 2} and mbp.level_total == 35
    assert mbp.level_fields["time"] == 35 and mbp.level_fields["orders"] == 35
    assert (audit.lost_in_link, audit.lost_between_links, audit.seq_backwards) == (3, 5, 0)
    assert sum(audit.rejected.values()) == 1 and audit.heartbeats == 1 and audit.queue_max == 3
    assert audit.hello["levels_requested=10"] == 2 and len(audit.links) == 2
    first_delay = trade.bridge_delay  # tb - ts: 10, 500, 2000 ms, then 0 (source time = bridge time)
    assert first_delay.n == 6 and first_delay.negative == 0 and first_delay.high == pytest.approx(2000.0)
    assert trade.local_delay.quantile(0.5) == pytest.approx(2.0, rel=0.13)
    assert trade.local_delay.quantile(0.5) >= 2.0


def test_delay_quantiles_bound_their_class_and_keep_negative_delays_apart() -> None:
    d = da.Delays()
    for ms in (-3.0, 1.0, 2.0, 50.0, 1000.0):
        d.add(ms)
    assert d.n == 5 and d.negative == 1 and d.low == -3.0 and d.high == 1000.0
    assert d.quantile(0.2) is not None and d.quantile(0.2) < 0  # the negative delay sorts first
    median = d.quantile(0.5)
    assert median is not None and 2.0 <= median <= 2.0 * 10 ** (1 / 20)
    assert d.quantile(1.0) == 1000.0
    assert da.quantile([3.0, 1.0, 2.0], 0.5) == 2.0 and da.quantile([], 0.5) is None


# =================================================================================== FederGEX
def test_the_federgex_audit_counts_responses_delays_and_every_path(tmp_path: Path) -> None:
    _federgex(tmp_path)
    audit = da.federgex_day(tmp_path, "SPX", DAY, WINDOW, TZ, MAPPING, mode=MODE, scan=_Scan())
    assert (audit.responses, audit.in_session, audit.identical) == (3, 3, 1)
    assert audit.intervals_s == [5.0, 5.0] and audit.statuses == {"live": 3}
    assert audit.snapshot_delay_ms == [1500.0, 1500.0, 1500.0]
    assert audit.paths["zeroGamma"][:3] == [3, 3, 1]  # responses, values, null
    assert audit.unknown == {"champNouveau": 1} and audit.missing["netGexOi"] == 1
    assert render.federgex_class("champNouveau", MAPPING)[0] == "INCONNU"
    assert render.federgex_class("spot", MAPPING)[0] == "LU"
    assert render.federgex_class("state.*.strikes[].value", MAPPING)[0] == "NORMALISE_NON_LU"
    assert render.federgex_class("state.*.label", MAPPING)[0] == "CONNU_NON_LU"


# =================================================================================== registry
def test_the_registry_covers_every_field_the_bridge_can_send() -> None:
    for kind, fields in render.BRIDGE_FIELDS.items():
        sent = _ALLOWED[MessageType(kind)] - {"ts", "tk", "bids", "asks"}
        assert {f for f, _ in fields} == sent, kind
    assert set(render.LEVEL_FIELDS) == {"dom", "mbp"}


def test_every_path_said_read_is_one_the_mapping_reads() -> None:
    mapped = MAPPING.mapped_paths()
    assert set(render.FEDERGEX_READ) <= mapped
    for metric in MAPPING.metrics:
        assert metric.path in render.FEDERGEX_READ  # every top-level metric reaches an engine


def test_every_condition_and_data_need_of_the_fusion_table_has_a_nature() -> None:
    cfg = load_config(ROOT, environ={})
    names = ("periode", *(d.value for d in Dimension), "structure", "regime_structure")
    for name in (*names, *context_dimensions(cfg.options), *CONTEXT_NAMES):
        assert render.condition_nature(name)[0] != "NON_CLASSEE", name
    assert set(render.NEED_NATURE) == {PRICES, SIDES, BOOK}
    assert render.NEED_NATURE[BOOK][0] == render.APPROXIMATION
    assert render.condition_nature("intermarche_es_zero_gamma")[0] == render.APPROXIMATION


def test_integrated_counts_the_bars_of_the_fusion_tables_per_day() -> None:
    rows = [
        row(DAY, 0, conditions=[("options_fraicheur", "OK")], events=["orderflow/ABSORPTION/ACHAT"]),
        row(DAY, 1, conditions=[("options_fraicheur", "INDETERMINE")], quality="DEGRADE"),
        row(DAY, 2, options_events=["greeks SPY/SIGNE_DEX_NEGATIF/-"]),
    ]
    entry = da.integrated(rows)[(DAY.isoformat(), "ESZ6")]
    assert (entry.bars, entry.ok, entry.known["options_fraicheur"]) == (3, 2, 1)
    assert sum(entry.events.values()) == 1 and entry.options_events == {"greeks SPY": 1}


# ======================================================================================== CLI
def _home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    monkeypatch.setenv("FLUXES_HOME", str(tmp_path))
    for name in ("FLUXES_DATA_DIR", "FLUXES_LOG_DIR", "FLUXES_REPORT_DIR"):
        monkeypatch.delenv(name, raising=False)


def test_cli_writes_the_report_its_tables_and_the_provenance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _home(tmp_path, monkeypatch)
    assert cli.main(["audit", "donnees", "--donnees-de-test", "--sans-fusion"]) == 1
    assert "rien à auditer" in capsys.readouterr().out
    _bridge(tmp_path / "data")
    _federgex(tmp_path / "data")
    assert cli.main(["audit", "donnees", "--donnees-de-test", "--sans-fusion"]) == 0
    out = capsys.readouterr().out
    assert "2026-12-07 : ESZ6 12 lignes de marché (8 perdues, 1 rejetées)" in out
    assert "FederGEX SPX 3 réponses" in out
    folder = next((tmp_path / "reports" / "audit").iterdir())
    names = {p.name for p in folder.iterdir()}
    assert names == {
        "1_audit_donnees.md",
        "audit_passerelle.csv",
        "audit_passerelle_champs.csv",
        "audit_federgex.csv",
        "audit_federgex_chemins.csv",
        "audit_integre.csv",
        "audit_registre.csv",
        "provenance.json",
    }
    report = (folder / "1_audit_donnees.md").read_text(encoding="utf-8")
    for title in ("## 1.1 Résumé", "## 1.2 Quantower", "## 1.3 FederGEX", "## 1.4 Intégré", "## 1.6 Limites"):
        assert title in report
    assert "| trade | tid | 100,0 % |" in report and "non lu : identifiant de transaction" in report
    assert "`champNouveau` | INCONNU |" in report
    assert "Aucune table de fusion lue : niveau intégré non mesuré." in report
    assert cli.main(["audit", "donnees", "--jours", "07/12/2026"]) == 1
    assert "Jour invalide" in capsys.readouterr().out


def test_session_seconds_without_a_message_are_counted() -> None:
    kind = da.KindAudit(4)
    kind.per_second[1] = 3
    assert render._cadence(kind) == (0, 3, 3, 3)
    assert NS_PER_S == 1_000_000_000
