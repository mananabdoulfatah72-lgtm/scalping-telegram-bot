"""Everything a company entered, in files any spreadsheet opens."""

from __future__ import annotations

import csv
import io
import re
import sqlite3
import zipfile
from collections.abc import Iterable
from decimal import Decimal
from pathlib import Path

from . import books, db, explain
from .disputes import code_of
from .i18n import translate
from .model import load
from .money import from_micros, plain

_NUMBER = re.compile(r"^-?\d+(?:[.,]\d+)?$")


def table(header: list[str], rows: Iterable[Iterable[object]], locale: str) -> bytes:
    """CSV the way the spreadsheet of this language expects it, with nothing it could run as a formula."""
    out = io.StringIO()
    french = locale == "fr"
    writer = csv.writer(out, delimiter=";" if french else ",", lineterminator="\r\n")
    writer.writerow([translate(name, locale) for name in header])
    for row in rows:
        writer.writerow([_cell(value, french) for value in row])
    return b"\xef\xbb\xbf" + out.getvalue().encode()


def _cell(value: object, french: bool) -> str:
    if value is None:
        return ""
    if isinstance(value, Decimal):
        text = plain(value, 2)
        return text.replace(".", ",") if french else text
    text = str(value)
    return f"'{text}" if text[:1] in "=+-@\t\r" and not _NUMBER.match(text) else text


def payments(con: sqlite3.Connection, rows: list[sqlite3.Row], locale: str) -> bytes:
    """Invoices ready to pay. Only an account that was already trusted is written, never one that has just appeared."""
    header = ["Due date", "Supplier", "Invoice number", "Invoice date", "Amount to pay", "Currency", "Account number"]
    lines = []
    for r in rows:
        trusted = [a["iban"] for a in db.every(con, "SELECT iban FROM supplier_ibans WHERE supplier_id = ? ORDER BY created_at DESC, rowid DESC", r["supplier_id"])]
        account = next((a for a in load(r["data"]).ibans if a in trusted), trusted[0] if trusted else "")
        lines.append((r["due_date"], r["supplier"], r["number"], r["issue_date"], from_micros(r["payable"] if r["payable"] is not None else r["gross_total"]), r["currency"], account))
    return table(header, lines, locale)


def everything(con: sqlite3.Connection, ws: sqlite3.Row, root: Path, locale: str, target: io.BufferedIOBase) -> None:
    """A ZIP with the tables and every original file."""
    ws_id = ws["id"]

    def say(names: dict[str, str], code: str) -> str:
        return translate(names[code], locale)

    tables = {
        "invoices.csv": (
            ["Supplier", "Type", "Invoice number", "Invoice date", "Due date", "Currency", "Total before VAT", "VAT", "Total with VAT", "Paid on", "Set aside", "How it was read"],
            [
                (r["supplier"], say(explain.KINDS, r["kind"]), r["number"], r["issue_date"], r["due_date"], r["currency"], *(from_micros(r[k]) for k in ("net_total", "vat_total", "gross_total")), r["paid_at"],
                 translate("Yes", locale) if r["void"] else "", say(explain.READING, r["reading"]))
                for r in db.every(con, "SELECT i.*, s.name AS supplier FROM invoices i JOIN suppliers s ON s.id = i.supplier_id WHERE i.workspace_id = ? ORDER BY i.issue_date, i.id", ws_id)
            ],
        ),
        "lines.csv": (
            ["Supplier", "Invoice number", "Line", "Item code", "Description", "Quantity", "Unit", "Unit price", "Amount", "VAT rate", "Currency"],
            [
                (r["supplier"], r["number"], r["position"], r["sku"], r["description"], from_micros(r["quantity"]), r["unit"], from_micros(r["price"]), from_micros(r["net"]), from_micros(r["vat_rate"]), r["currency"])
                for r in db.every(
                    con, "SELECT l.*, i.number, i.currency, s.name AS supplier, t.sku FROM lines l JOIN invoices i ON i.id = l.invoice_id JOIN suppliers s ON s.id = i.supplier_id "
                    "LEFT JOIN items t ON t.id = l.item_id WHERE i.workspace_id = ? ORDER BY i.issue_date, i.id, l.position", ws_id,
                )
            ],
        ),
        "problems.csv": (
            ["Supplier", "Invoice number", "Invoice date", "Line", "Problem", "What was seen", "Amount", "Currency", "Status", "Dispute"],
            [
                (r["supplier"], r["number"], r["issue_date"], r["position"], explain.title(r["code"], locale), explain.what(r["code"], db.unpack(r["facts"]), r["currency"], locale), from_micros(r["amount"]), r["currency"], say(explain.FOUND, r["status"]),
                 f"OWB-{r['dispute']}" if r["dispute"] else "")
                for r in db.every(
                    con, "SELECT f.*, i.number, i.issue_date, i.currency, s.name AS supplier, d.number AS dispute FROM findings f JOIN invoices i ON i.id = f.invoice_id "
                    "JOIN suppliers s ON s.id = i.supplier_id LEFT JOIN disputes d ON d.id = f.dispute_id WHERE i.workspace_id = ? ORDER BY i.issue_date, f.id", ws_id,
                )
            ],
        ),
        "disputes.csv": (
            ["Dispute", "Supplier", "Status", "Currency", "Claimed", "Recovered", "First sent on", "Reminders", "Closed on"],
            [
                (code_of(r), r["supplier"], say(explain.DISPUTES, r["status"]), r["currency"], from_micros(r["claimed"]), from_micros(r["recovered"]), r["sent_on"], r["reminders"], r["closed_on"])
                for r in db.every(con, "SELECT d.*, s.name AS supplier FROM disputes d JOIN suppliers s ON s.id = d.supplier_id WHERE d.workspace_id = ? ORDER BY d.number", ws_id)
            ],
        ),
        "messages.csv": (
            ["Dispute", "Date", "Event", "Amount", "Text"],
            [
                (code_of(r), r["day"], say(explain.EVENTS, r["kind"]), from_micros(r["amount"]), "" if r["text"] == "automatic" else r["text"])
                for r in db.every(con, "SELECT e.*, d.number FROM dispute_events e JOIN disputes d ON d.id = e.dispute_id WHERE d.workspace_id = ? ORDER BY d.number, e.day, e.id", ws_id)
            ],
        ),
        "suppliers.csv": (
            ["Supplier", "VAT number", "E-mail", "Phone", "Known accounts", "Note"],
            [
                (r["name"], r["vat_id"], r["email"], r["phone"], " ".join(a["iban"] for a in db.every(con, "SELECT iban FROM supplier_ibans WHERE supplier_id = ?", r["id"])), r["note"])
                for r in db.every(con, "SELECT * FROM suppliers WHERE workspace_id = ? ORDER BY name COLLATE NOCASE", ws_id)
            ],
        ),
        "agreed_prices.csv": (
            ["Supplier", "Description", "Item code", "Price", "Valid from", "Note"],
            [
                (r["supplier"], r["name"], r["sku"], from_micros(r["price"]), r["valid_from"], r["note"])
                for r in db.every(
                    con, "SELECT a.*, t.name, t.sku, s.name AS supplier FROM agreed_prices a JOIN items t ON t.id = a.item_id JOIN suppliers s ON s.id = t.supplier_id WHERE s.workspace_id = ? ORDER BY s.name, t.name, a.valid_from",
                    ws_id,
                )
            ],
        ),
    }
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as pack:
        for name, (header, rows) in tables.items():
            pack.writestr(name, table(header, rows, locale))
        names: set[str] = set()
        for document in db.every(con, "SELECT * FROM documents WHERE workspace_id = ? ORDER BY id", ws_id):
            path = books.file_path(root, ws_id, document["sha256"])
            if not path.exists():
                continue
            name = document["filename"]
            if name.lower() in names:
                name = f"{document['id']}-{name}"
            names.add(name.lower())
            pack.write(path, f"files/{name}")
