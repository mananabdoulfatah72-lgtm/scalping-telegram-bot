"""Fusion table v1: written by the common replay, read back as written; a table that is not v1 is refused
whole, a line that cannot be read is left out with its reason (SYNTHETIC_TEST rows)."""

from __future__ import annotations

import io
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from fluxes.core.errors import ContractViolationError
from fluxes.core.time import datetime_to_ns
from fluxes.intelligence import fusion
from fluxes.intelligence.fusion import BarFacts, FusionRow, FutureCell

DIMENSIONS = ("periode", "volatilite", "options_gex_vol")
HORIZONS = ("30 s", "fin de séance")


def _row(minute: int = 0) -> FusionRow:
    start = datetime_to_ns(datetime(2026, 12, 9, 15, minute, tzinfo=UTC))
    facts = BarFacts(
        symbol="ESZ6",
        instrument="ES",
        day=date(2026, 12, 9),
        bar_start_ns=start,
        known_ns=start + 62_000_000_000,
        known_label="10:01:02 EST",
        bar_quality="OK",
        complete={"prix": True, "agresseur": True, "carnet": False},
        stopped=("intermarche",),
        costs="es_v1 | commission 3.98 $ aller-retour",
        fingerprint="0123456789abcdef",
        conditions=(("periode", "OUVERTURE"), ("volatilite", "INDETERMINE")),
        events=frozenset({"orderflow/DESEQUILIBRES_EMPILES/ACHAT", "structure/BOS/HAUSSE"}),
        degraded_events=frozenset({"orderflow/RETRAIT_LIQUIDITE/BID"}),
        options_events=frozenset({"SPX/CHANGEMENT_SIGNE_GEX/- (DEGRADED)"}),
    )
    return FusionRow(
        facts,
        {
            "30 s": FutureCell("COMPLET", -1, 2, -3, Decimal("-41.48"), Decimal("-16.48")),
            "fin de séance": FutureCell("INCOMPLET"),
        },
    )


def _table(*rows: FusionRow) -> str:
    return fusion.csv_line(fusion.header(DIMENSIONS, HORIZONS)) + "".join(
        fusion.csv_line(fusion.row_cells(r, DIMENSIONS, HORIZONS)) for r in rows
    )


def test_a_row_is_read_back_as_written() -> None:
    written = [_row(0), _row(1)]
    text = "﻿" + _table(*written)  # as written by the replay (utf-8-sig), the BOM kept by a plain read
    table = fusion.read_table("t.csv", io.StringIO(text))
    assert table.problems == ()
    assert table.dimensions == DIMENSIONS and table.horizons == HORIZONS
    assert list(table.rows) == written
    line = text.splitlines()[1]
    assert ";OUVERTURE;INDETERMINE;;" in line  # no options context: an empty cell, not a value
    assert "orderflow/DESEQUILIBRES_EMPILES/ACHAT | structure/BOS/HAUSSE" in line
    assert ";COMPLET;-1;2;-3;-41,48;-16,48;INCOMPLET;;;;;" in line + ";"


def test_a_table_that_is_not_v1_is_refused_whole() -> None:
    empty = fusion.read_table("vide.csv", io.StringIO(""))
    assert empty.rows == () and empty.problems == ("vide.csv : fichier vide",)
    other = fusion.read_table("autre.csv", io.StringIO("symbole;jour\nESZ6;2026-12-09\n"))
    assert other.rows == ()
    assert other.problems[0].startswith(
        "autre.csv : pas une table de fusion v1 (colonnes absentes : instrument,"
    )


def test_a_line_that_cannot_be_read_is_left_out_with_its_reason() -> None:
    good = fusion.row_cells(_row(0), DIMENSIONS, HORIZONS)
    short = good[:-1]
    status = list(good)
    status[-6] = "PEUT_ETRE"
    stamp = list(good)
    stamp[3] = "2026-12-09 15:00"
    money = list(good)
    money[-8] = "1,2,3"
    text = fusion.csv_line(fusion.header(DIMENSIONS, HORIZONS)) + "".join(
        fusion.csv_line(cells) for cells in (good, short, status, stamp, money, good)
    )
    table = fusion.read_table("t.csv", io.StringIO(text))
    assert len(table.rows) == 2
    assert table.problems == (
        f"t.csv, ligne 3 : {len(good) - 1} cellule(s) au lieu de {len(good)}",
        "t.csv, ligne 4 : statut inconnu à l'horizon fin de séance : 'PEUT_ETRE'",
        "t.csv, ligne 5 : not a strict ISO-8601 timestamp with explicit offset: '2026-12-09 15:00'",
        "t.csv, ligne 6 : montant illisible : '1,2,3'",
    )


def test_an_event_is_written_without_ambiguity() -> None:
    assert fusion.event_token("orderflow", "ABSORPTION_POTENTIELLE", "BID") == (
        "orderflow/ABSORPTION_POTENTIELLE/BID"
    )
    assert fusion.event_token("structure", "CONSOLIDATION", None) == "structure/CONSOLIDATION/-"
    for bad in (("orderflow", "A/B", None), ("orderflow", "A|B", None), ("", "A", None)):
        with pytest.raises(ContractViolationError):
            fusion.event_token(*bad)


def test_each_kind_of_event_needs_its_data() -> None:
    assert fusion.data_need("orderflow", "RETRAIT_LIQUIDITE") == "carnet"
    assert fusion.data_need("orderflow", "RECONSTITUTION_LIQUIDITE") == "carnet"
    assert fusion.data_need("orderflow", "ECHEC_CONTINUATION") == "prix"
    assert fusion.data_need("orderflow", "ABSORPTION_POTENTIELLE") == "agresseur"
    assert fusion.data_need("structure", "BOS") == "prix"
    assert fusion.data_need("volatilite", "EXPANSION_VOLATILITE") == "prix"
    assert fusion.data_need("SPX", "CHANGEMENT_SIGNE_GEX") is None
    assert FutureCell("INCOMPLET", net_buy_usd=Decimal("1")).net("ACHAT") is None
