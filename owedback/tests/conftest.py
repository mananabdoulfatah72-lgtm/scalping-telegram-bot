"""Shared tools: a company with its own database, and small invoices written as CSV or UBL."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

import pytest

from owedback import accounts, books, db, disputes

SAMPLES = Path(__file__).parent / "samples"
HEADER = "Supplier,VAT ID,Invoice number,Invoice date,Due date,SKU,Description,Quantity,Unit,Unit price,VAT rate,Currency,IBAN,Type\n"


def csv_invoice(number: str, day: str, *lines: tuple, supplier: str = "Moulin SA", due: str = "", iban: str = "", currency: str = "EUR", vat: str = "", kind: str = "") -> bytes:
    """Lines are (sku, description, quantity, price) with an optional VAT rate."""
    rows = [f"{supplier},{vat},{number},{day},{due},{x[0]},{x[1]},{x[2]},KGM,{x[3]},{x[4] if len(x) > 4 else 5.5},{currency},{iban},{kind}\n" for x in lines]
    return (HEADER + "".join(rows)).encode()


@dataclass
class Shop:
    con: sqlite3.Connection
    user_id: int
    ws_id: int
    root: Path

    @property
    def ws(self) -> sqlite3.Row:
        return accounts.company_of(self.con, self.user_id, self.ws_id)

    def receive(self, data: bytes, name: str = "invoice.csv", **more: object) -> books.Received:
        got = books.receive(self.con, self.ws, self.user_id, self.root, name, data, **more)
        disputes.match_credits(self.con, self.ws, self.user_id, got.invoice_ids)
        return got

    def invoice(self, *args: object, **more: object) -> int:
        got = self.receive(csv_invoice(*args, **more))
        assert not got.error, got.error
        return got.invoice_ids[0]

    def findings(self, invoice_id: int, status: str = "open") -> dict[str, sqlite3.Row]:
        return {f["code"]: f for f in db.every(self.con, "SELECT * FROM findings WHERE invoice_id = ? AND status = ?", invoice_id, status)}


@pytest.fixture
def path(tmp_path: Path) -> Path:
    path = tmp_path / "test.db"
    db.prepare(path)
    return path


@pytest.fixture
def shop(path: Path, tmp_path: Path) -> Shop:
    con = db.connect(path)
    user_id, ws_id = accounts.sign_up(con, "camille@example.org", "correct horse battery", "Boulangerie du Port", "en", "FR")
    con.execute("UPDATE workspaces SET plan = 'pro'")
    yield Shop(con, user_id, ws_id, tmp_path / "files")
    con.close()
