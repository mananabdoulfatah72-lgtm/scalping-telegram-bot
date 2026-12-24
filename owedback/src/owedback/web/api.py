"""The same checks for other software (Zapier, Make, n8n, a script). One token gives access to one company."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from functools import wraps

from flask import Flask, abort, g, jsonify, request, url_for

from .. import accounts, books, db, disputes, explain, readers, scans, stats
from ..i18n import LOCALES
from ..money import from_micros, plain
from .base import con, config
from .pages import document_row, eyes, received


def _token(view: Callable) -> Callable:
    @wraps(view)
    def run(*args: object, **more: object) -> object:
        wanted = request.args.get("lang", "")
        g.locale = wanted if wanted in LOCALES else "en"
        kind, _, token = request.headers.get("Authorization", "").partition(" ")
        ws = accounts.company_of_token(con(), token.strip()) if kind.lower() == "bearer" and 20 < len(token) < 100 else None
        if ws is None:
            if not accounts.allow(con(), f"api-bad:{request.remote_addr}", 60, 600):
                abort(429)
            abort(401)
        if not accounts.allow(con(), f"api:{ws['id']}", 120, 60):
            abort(429)
        return view(ws, *args, **more)

    return run


def _amount(value: int | None) -> str | None:
    return None if value is None else plain(from_micros(value), 2)


def _problem(row: sqlite3.Row, currency: str) -> dict:
    return {
        "id": row["id"], "code": row["code"], "level": row["level"], "title": explain.title(row["code"], g.locale), "text": explain.what(row["code"], db.unpack(row["facts"]), currency, g.locale),
        "line": row["position"], "amount": _amount(row["amount"]), "status": row["status"],
    }


def _invoice(row: sqlite3.Row, full: bool = False) -> dict:
    problems = db.every(con(), "SELECT * FROM findings WHERE invoice_id = ? AND level != 'info' ORDER BY position, id", row["id"])
    shown = {
        "id": row["id"], "kind": row["kind"], "state": db.value(con(), f"SELECT {books.STATE_SQL} FROM invoices i WHERE i.id = ?", row["id"]), "supplier": row["supplier"], "number": row["number"],
        "date": row["issue_date"], "due_date": row["due_date"], "currency": row["currency"], "net": _amount(row["net_total"]), "vat": _amount(row["vat_total"]), "total": _amount(row["gross_total"]),
        "reading": row["reading"], "paid_on": row["paid_at"], "problems": [_problem(p, row["currency"]) for p in problems], "url": config().url + url_for("invoice", invoice_id=row["id"]),
    }
    if full:
        shown["lines"] = [
            {"line": r["position"], "description": r["description"], "quantity": plain(from_micros(r["quantity"])) or None, "unit": r["unit"], "price": plain(from_micros(r["price"])) or None, "amount": _amount(r["net"])}
            for r in db.every(con(), "SELECT * FROM lines WHERE invoice_id = ? ORDER BY position", row["id"])
        ]
    return shown


@_token
def add_invoice(ws: sqlite3.Row) -> object:
    """One file: as a form field named « file », or as the body with ?filename=."""
    file = request.files.get("file")
    if file is not None:
        name, data = file.filename or "invoice", file.read(readers.MAX_FILE + 1)
    else:
        name, data = request.args.get("filename", "invoice"), request.get_data(cache=False)[: readers.MAX_FILE + 1]
    if not data:
        return jsonify(error="no_file", message=explain.refused("no_file", {}, g.locale)), 400
    got = books.receive(con(), ws, None, config().files, name, data, source="api", eyes=eyes(ws))
    if got.waiting:
        scans.announce()
        return jsonify(_file(got)), 202
    linked = disputes.match_credits(con(), ws, None, got.invoice_ids) if not got.again else []
    if got.error:
        return jsonify(error=got.error, message=explain.file_error(got.error, got.detail, g.locale)), 422
    return jsonify(already_received=got.again, invoices=[_invoice(books.invoice_row(con(), ws, i)) for i in got.invoice_ids], linked_disputes=linked), 200 if got.again else 201


def _file(got: books.Received) -> dict:
    return {"file": got.document_id, "waiting": got.waiting, "status_url": config().url + url_for("api_file", document_id=got.document_id)}


@_token
def one_file(ws: sqlite3.Row, document_id: int) -> object:
    """A scan or a photo is read a little later: ask here until it is no longer waiting."""
    got = received(document_row(ws, document_id))
    problem = {"error": got.error, "message": explain.file_error(got.error, got.detail, g.locale)} if got.error else {}
    return jsonify(**_file(got), **problem, invoices=[_invoice(books.invoice_row(con(), ws, i)) for i in got.invoice_ids])


@_token
def list_invoices(ws: sqlite3.Row) -> object:
    state = request.args.get("state", "")
    if state and state not in ("hold", "check", "disputed", "ok", "void", "todo", "blocked"):
        return jsonify(error="bad_state", message="state: hold, check, disputed, ok, void, todo or blocked"), 400
    limit, start = min(100, max(1, request.args.get("limit", 50, int))), max(0, request.args.get("offset", 0, int))
    rows, total = stats.invoices(con(), ws["id"], state, order="arrival", limit=limit, start=start, unpaid=request.args.get("unpaid") == "1")
    return jsonify(total=total, limit=limit, offset=start, invoices=[_invoice(r) for r in rows])


@_token
def one_invoice(ws: sqlite3.Row, invoice_id: int) -> object:
    return jsonify(_invoice(books.invoice_row(con(), ws, invoice_id), full=True))


@_token
def list_disputes(ws: sqlite3.Row) -> object:
    only_due = request.args.get("due") == "1"
    rows = disputes.due(con(), ws["id"]) if only_due else db.every(
        con(), "SELECT d.*, s.name AS supplier FROM disputes d JOIN suppliers s ON s.id = d.supplier_id WHERE d.workspace_id = ? ORDER BY d.id DESC LIMIT 500", ws["id"]
    )
    return jsonify(disputes=[
        {
            "id": r["id"], "reference": disputes.code_of(r), "status": r["status"], "supplier": r["supplier"], "currency": r["currency"], "claimed": _amount(r["claimed"]), "recovered": _amount(r["recovered"]),
            "sent_on": r["sent_on"], "next_on": r["next_on"], "reminders": r["reminders"], "closed_on": r["closed_on"],
            "url": config().url + url_for("dispute", dispute_id=r["id"]),
        }
        for r in rows
    ])


def register(app: Flask) -> None:
    app.add_url_rule("/api/v1/invoices", "api_add_invoice", add_invoice, methods=["POST"])
    app.add_url_rule("/api/v1/invoices", "api_invoices", list_invoices)
    app.add_url_rule("/api/v1/invoices/<int:invoice_id>", "api_invoice", one_invoice)
    app.add_url_rule("/api/v1/files/<int:document_id>", "api_file", one_file)
    app.add_url_rule("/api/v1/disputes", "api_disputes", list_disputes)
