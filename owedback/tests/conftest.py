"""Shared tools: a company with its own database, and small invoices written as CSV or UBL."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from flask import Flask
from werkzeug.test import TestResponse

from owedback import accounts, books, db, disputes
from owedback.config import Config, from_environment
from owedback.web import create_app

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


class Visitor:
    """Somebody with a browser: it keeps the cookies and sends the token of the forms, like the pages do."""

    def __init__(self, app: Flask, language: str = "en") -> None:
        self.app, self.web, self.headers = app, app.test_client(), {"Accept-Language": language}

    @property
    def con(self) -> sqlite3.Connection:
        con = db.connect(self.app.config["OWEDBACK"].database)
        self.app.config.setdefault("OPEN_IN_TESTS", []).append(con)
        return con

    def session(self) -> sqlite3.Row | None:
        cookie = self.web.get_cookie("owb")
        return accounts.session(self.con, cookie.value) if cookie else None

    def get(self, path: str, **more: object) -> TestResponse:
        return self.web.get(path, headers=self.headers | more.pop("headers", {}), **more)

    def post(self, path: str, follow: bool = True, headers: dict | None = None, **fields: object) -> TestResponse:
        session = self.session()
        data = {"csrf": session["csrf"] if session else "", **fields}
        return self.web.post(path, data=data, headers=self.headers | (headers or {}), follow_redirects=follow, content_type="multipart/form-data")

    def sign_up(self, name: str) -> Visitor:
        answer = self.post("/sign-up", company=f"{name} Ltd", email=f"{name}@example.org".lower(), password="correct horse battery", country="FR")
        assert "Add your first invoices" in answer.text or "premières factures" in answer.text, answer.text[:3000]
        return self

    @property
    def shop(self) -> Shop:
        """The same company, without the browser."""
        session = self.session()
        return Shop(self.con, session["user_id"], session["workspace_id"], self.app.config["OWEDBACK"].files)


@pytest.fixture(autouse=True)
def no_settings_from_this_computer(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in list(os.environ):
        if name.startswith(("OWEDBACK_", "SMTP_", "MAIL_", "STRIPE_", "ANTHROPIC_")):
            monkeypatch.delenv(name)


@pytest.fixture
def config(tmp_path: Path) -> Config:
    return from_environment(tmp_path / "data", url="http://localhost", scanner=False)


@pytest.fixture
def app(config: Config) -> Iterator[Flask]:
    app = create_app(config)
    yield app
    for con in app.config.get("OPEN_IN_TESTS", []):
        con.close()


@pytest.fixture
def camille(app: Flask) -> Visitor:
    return Visitor(app).sign_up("Camille")


@pytest.fixture
def path(tmp_path: Path) -> Path:
    path = tmp_path / "test.db"
    db.prepare(path)
    return path


@pytest.fixture
def shop(path: Path, tmp_path: Path) -> Iterator[Shop]:
    con = db.connect(path)
    user_id, ws_id = accounts.sign_up(con, "camille@example.org", "correct horse battery", "Boulangerie du Port", "en", "FR")
    con.execute("UPDATE workspaces SET plan = 'pro'")
    yield Shop(con, user_id, ws_id, tmp_path / "files")
    con.close()
