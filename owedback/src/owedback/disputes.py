"""Disputes: from the question to the money. draft > waiting > (promised) > recovered, partial, refused or dropped.

« Recovered » only grows when a credit note is linked or a refund is written down.
"""

from __future__ import annotations

import re
import sqlite3
from datetime import date
from decimal import Decimal

from . import codes, db, letters
from .books import CLAIM_SQL, Refused, invoice_row, log, recheck_after
from .dates import now, parse, today, working_days
from .matching import reference
from .model import TO_CONFIRM, load
from .money import ZERO, from_micros, micros

OPEN = ("draft", "waiting", "promised")
CLOSED = ("recovered", "partial", "refused", "dropped")


def dispute_row(con: sqlite3.Connection, ws: sqlite3.Row, dispute_id: int) -> sqlite3.Row:
    row = db.one(
        con, "SELECT d.*, s.name AS supplier, s.email, s.phone, s.endpoint AS supplier_endpoint, s.language AS supplier_language FROM disputes d "
        "JOIN suppliers s ON s.id = d.supplier_id WHERE d.id = ? AND d.workspace_id = ?", dispute_id, ws["id"],
    )
    if row is None:
        raise Refused("not_found")
    return row


def code_of(row: sqlite3.Row) -> str:
    """The reference written in the messages."""
    return f"OWB-{row['number']}"


def claimable(con: sqlite3.Connection, ws: sqlite3.Row, supplier_id: int) -> list[sqlite3.Row]:
    """Open problems of this supplier that can be written to them."""
    return db.every(
        con, f"SELECT f.*, i.number, i.issue_date, i.currency, i.kind, l.description FROM findings f JOIN invoices i ON i.id = f.invoice_id "
        f"LEFT JOIN lines l ON l.invoice_id = f.invoice_id AND l.position = f.position WHERE i.workspace_id = ? AND i.supplier_id = ? "
        f"AND {CLAIM_SQL} ORDER BY i.issue_date DESC, i.id DESC, f.position", ws["id"], supplier_id,
    )


def open_dispute(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, finding_ids: list[int]) -> int:
    """Gather problems of one supplier in one message."""
    if not finding_ids:
        raise Refused("choose_problem")
    marks = ", ".join("?" * len(finding_ids))
    rows = db.every(
        con, f"SELECT f.*, i.supplier_id, i.currency, i.reading FROM findings f JOIN invoices i ON i.id = f.invoice_id WHERE f.id IN ({marks}) AND i.workspace_id = ?", *finding_ids, ws["id"]
    )
    if len(rows) != len(set(finding_ids)):
        raise Refused("not_found")
    if any(r["status"] != "open" or not codes.PROBLEMS[r["code"]].claim for r in rows):
        raise Refused("already_decided")
    if any(r["reading"] == TO_CONFIRM for r in rows):
        raise Refused("confirm_first")
    if len({(r["supplier_id"], r["currency"]) for r in rows}) != 1:
        raise Refused("one_supplier")
    supplier = db.one(con, "SELECT * FROM suppliers WHERE id = ?", rows[0]["supplier_id"])
    speaker = db.value(con, "SELECT locale FROM users WHERE id = ?", user_id) if user_id else None
    with db.write(con):
        number = (db.value(con, "SELECT disputes FROM workspaces WHERE id = ?", ws["id"]) or 0) + 1
        db.change(con, "workspaces", ws["id"], disputes=number)
        dispute_id = db.add(
            con, "disputes", workspace_id=ws["id"], supplier_id=supplier["id"], number=number, status="draft", language=supplier["language"] or speaker or "en",
            currency=rows[0]["currency"], claimed=sum(r["amount"] or 0 for r in rows), created_by=user_id, created_at=now(),
        )
        con.execute(f"UPDATE findings SET status = 'disputed', dispute_id = ?, decided_by = ?, decided_at = ? WHERE id IN ({marks})", (dispute_id, user_id, now(), *finding_ids))
        log(con, ws["id"], user_id, "dispute_opened", f"OWB-{number} {supplier['name']}")
    return dispute_id


def problems(con: sqlite3.Connection, dispute_id: int) -> list[sqlite3.Row]:
    return db.every(
        con, "SELECT f.*, i.number, i.issue_date, i.currency, i.paid_at, l.description, l.quantity, l.unit FROM findings f JOIN invoices i ON i.id = f.invoice_id "
        "LEFT JOIN lines l ON l.invoice_id = f.invoice_id AND l.position = f.position WHERE f.dispute_id = ? ORDER BY i.issue_date, i.id, f.position", dispute_id,
    )


def issues(rows: list[sqlite3.Row]) -> list[letters.Issue]:
    return [
        letters.Issue(
            r["code"], r["number"], parse(r["issue_date"]), r["currency"], r["description"] or "", from_micros(r["quantity"]), r["unit"] or "", from_micros(r["amount"]),
            db.unpack(r["facts"]),
        )
        for r in rows
    ]


def events(con: sqlite3.Connection, dispute_id: int) -> list[sqlite3.Row]:
    return db.every(
        con, "SELECT e.*, u.name AS person, u.email, i.number AS invoice FROM dispute_events e LEFT JOIN users u ON u.id = e.user_id LEFT JOIN invoices i ON i.id = e.invoice_id "
        "WHERE e.dispute_id = ? ORDER BY e.day, e.id", dispute_id,
    )


def missing(row: sqlite3.Row) -> Decimal:
    return max(ZERO, (from_micros(row["claimed"]) or ZERO) - (from_micros(row["recovered"]) or ZERO))


def message(con: sqlite3.Connection, ws: sqlite3.Row, row: sqlite3.Row, language: str = "", payment: str = "") -> letters.Message:
    """The next message to send, according to what already happened."""
    some = issues(problems(con, row["id"]))
    language = language if language in letters.LANGUAGES else row["language"]
    deadline = working_days(today(), ws["follow_days"])
    signature, ours = ws["signature"], code_of(row)
    if row["status"] == "draft":
        return letters.claim(some, language, deadline, signature, ours, payment or row["payment"] or ws["payment"])
    credit = db.one(
        con, "SELECT i.number, i.issue_date FROM dispute_events e JOIN invoices i ON i.id = e.invoice_id WHERE e.dispute_id = ? AND e.kind = 'credit' ORDER BY e.id DESC LIMIT 1", row["id"]
    )
    recovered = from_micros(row["recovered"]) or ZERO
    chased = db.value(con, "SELECT COUNT(*) FROM dispute_events WHERE dispute_id = ? AND kind IN ('reminder', 'sent') AND id > COALESCE((SELECT MAX(id) FROM dispute_events WHERE dispute_id = ? AND kind IN ('credit', 'refund')), 0)", row["id"], row["id"])
    if credit and recovered and missing(row) and not chased:
        return letters.incomplete(some, language, deadline, signature, ours, credit["number"], parse(credit["issue_date"]), recovered)
    left = missing(row) if recovered else None
    return letters.reminder(some, language, deadline, signature, ours, parse(row["sent_on"]) or today(), row["reminders"], row["status"] == "promised", left)


def _event(con: sqlite3.Connection, dispute_id: int, user_id: int | None, kind: str, text: str = "", amount: Decimal | None = None, invoice_id: int | None = None, day: date | None = None) -> None:
    db.add(
        con, "dispute_events", dispute_id=dispute_id, kind=kind, day=(day or today()).isoformat(), amount=micros(amount), invoice_id=invoice_id, text=text.strip()[:6000],
        user_id=user_id, created_at=now(),
    )


def write_in(con: sqlite3.Connection, ws: sqlite3.Row, dispute_id: int, language: str, payment: str) -> None:
    """The language of the message and what it says about the payment, kept until it leaves."""
    row = dispute_row(con, ws, dispute_id)
    if row["status"] in CLOSED:
        raise Refused("already_closed")
    db.change(con, "disputes", dispute_id, language=language if language in letters.LANGUAGES else row["language"], payment=payment if payment in letters.PAYMENT else row["payment"])


def mark_sent(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, dispute_id: int, text: str, language: str = "", day: date | None = None) -> None:
    """The person says the message left. The next reminder date starts from here."""
    row = dispute_row(con, ws, dispute_id)
    day = day or today()
    if row["status"] in CLOSED:
        raise Refused("already_closed")
    if day > today():
        raise Refused("bad_date")
    first = row["status"] == "draft"
    with db.write(con):
        fields: dict[str, object] = {"next_on": working_days(day, ws["follow_days"]).isoformat()}
        if language in letters.LANGUAGES:
            fields["language"] = language
            db.change(con, "suppliers", row["supplier_id"], language=language)
        if first:
            fields |= {"status": "waiting", "sent_on": day.isoformat()}
        else:
            fields |= {"status": "waiting", "reminders": row["reminders"] + 1}
        db.change(con, "disputes", dispute_id, **fields)
        _event(con, dispute_id, user_id, "sent" if first else "reminder", text, day=day)
        log(con, ws["id"], user_id, "dispute_sent" if first else "dispute_reminded", code_of(row))


def promise(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, dispute_id: int, text: str = "") -> None:
    """The supplier says a credit note is coming."""
    row = _running(con, ws, dispute_id)
    with db.write(con):
        db.change(con, "disputes", dispute_id, status="promised", next_on=working_days(today(), max(5, ws["follow_days"])).isoformat())
        _event(con, dispute_id, user_id, "promised", text)
        log(con, ws["id"], user_id, "dispute_promised", code_of(row))


def note(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, dispute_id: int, text: str) -> None:
    dispute_row(con, ws, dispute_id)
    if not text.strip():
        raise Refused("say_what")
    with db.write(con):
        _event(con, dispute_id, user_id, "note", text)


def postpone(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, dispute_id: int, day: date) -> None:
    _running(con, ws, dispute_id)
    if day <= today():
        raise Refused("bad_date")
    db.change(con, "disputes", dispute_id, next_on=day.isoformat())


def _running(con: sqlite3.Connection, ws: sqlite3.Row, dispute_id: int) -> sqlite3.Row:
    row = dispute_row(con, ws, dispute_id)
    if row["status"] not in ("waiting", "promised"):
        raise Refused("not_sent" if row["status"] == "draft" else "already_closed")
    return row


def credit_notes(con: sqlite3.Connection, ws: sqlite3.Row, row: sqlite3.Row) -> list[sqlite3.Row]:
    """Credit notes of this supplier that answer no dispute yet."""
    return db.every(
        con, "SELECT * FROM invoices WHERE workspace_id = ? AND supplier_id = ? AND kind = 'credit' AND void = 0 AND dispute_id IS NULL AND currency = ? ORDER BY issue_date DESC, id DESC LIMIT 30",
        ws["id"], row["supplier_id"], row["currency"],
    )


def quotes(con: sqlite3.Connection, credit: sqlite3.Row, dispute_id: int) -> bool:
    """Does the credit note name an invoice of this dispute?"""
    wanted = {reference(r["number"]) for r in problems(con, dispute_id)}
    invoice = load(credit["data"])
    if wanted & {reference(n) for n in invoice.refers_to}:
        return True
    text = " ".join([invoice.note, *(line.description for line in invoice.lines), *(line.note for line in invoice.lines)])
    return bool(wanted & {reference(word) for word in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-_/.]*\d[A-Za-z0-9\-_/]*", text)})


def link_credit(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, dispute_id: int, credit_id: int, automatic: bool = False) -> None:
    """The credit note answers this dispute: its amount counts as recovered, up to what was claimed."""
    row, credit = dispute_row(con, ws, dispute_id), invoice_row(con, ws, credit_id)
    if row["status"] in CLOSED:
        raise Refused("already_closed")
    if credit["kind"] != "credit" or credit["dispute_id"] or credit["supplier_id"] != row["supplier_id"] or credit["currency"] != row["currency"]:
        raise Refused("not_a_match")
    worth = abs(from_micros(credit["net_total"] if credit["net_total"] is not None else credit["gross_total"]) or ZERO)
    counted = min(worth, missing(row)) if row["claimed"] else worth
    with db.write(con):
        db.change(con, "invoices", credit_id, dispute_id=dispute_id)
        _event(con, dispute_id, None if automatic else user_id, "credit", "automatic" if automatic else "", counted, credit_id, parse(credit["issue_date"]))
        _received(con, ws, user_id, row, counted)


def refund(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, dispute_id: int, amount: Decimal, day: date | None = None, text: str = "") -> None:
    """Money really received, or taken off a later invoice with the supplier's agreement."""
    row = dispute_row(con, ws, dispute_id)
    if row["status"] in CLOSED:
        raise Refused("already_closed")
    if amount <= 0 or (row["claimed"] and amount > missing(row)):
        raise Refused("bad_amount")
    if day and day > today():
        raise Refused("bad_date")
    with db.write(con):
        _event(con, dispute_id, user_id, "refund", text, amount, day=day)
        _received(con, ws, user_id, row, amount)


def _received(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, row: sqlite3.Row, amount: Decimal) -> None:
    recovered = (from_micros(row["recovered"]) or ZERO) + amount
    fields: dict[str, object] = {"recovered": micros(recovered)}
    if recovered >= (from_micros(row["claimed"]) or ZERO) - Decimal("0.02"):
        fields |= {"status": "recovered", "closed_on": today().isoformat(), "next_on": None}
    else:  # part of the money is still missing: the message is ready now
        fields |= {"status": "waiting", "next_on": today().isoformat(), "sent_on": row["sent_on"] or today().isoformat()}
    db.change(con, "disputes", row["id"], **fields)
    if fields["status"] == "recovered":
        _settle(con, user_id, row["id"])
    log(con, ws["id"], user_id, "dispute_money", f"{code_of(row)} {amount} {row['currency']}")


def _settle(con: sqlite3.Connection, user_id: int | None, dispute_id: int) -> None:
    con.execute("UPDATE findings SET status = 'settled', decided_at = ? WHERE dispute_id = ?", (now(), dispute_id))


def close(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, dispute_id: int, status: str, accept_price: bool, text: str = "") -> None:
    """End without (all) the money. `accept_price`: the new prices become the reference; otherwise the old ones stay."""
    row = dispute_row(con, ws, dispute_id)
    if row["status"] in CLOSED or status not in ("partial", "refused", "dropped"):
        raise Refused("already_closed")
    if status == "partial" and not row["recovered"]:
        raise Refused("nothing_recovered")
    with db.write(con):
        db.change(con, "disputes", dispute_id, status=status, closed_on=today().isoformat(), next_on=None)
        touched = [r["invoice_id"] for r in db.every(con, "SELECT DISTINCT invoice_id FROM findings WHERE dispute_id = ?", dispute_id)]
        _settle(con, user_id, dispute_id)
        if accept_price:
            con.execute("UPDATE findings SET status = 'accepted' WHERE dispute_id = ?", (dispute_id,))
        _event(con, dispute_id, user_id, status, text)
        log(con, ws["id"], user_id, f"dispute_{status}", code_of(row))
        recheck_after(con, ws, touched)


def cancel(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, dispute_id: int) -> int:
    """A draft that was never sent: its problems are open again."""
    row = dispute_row(con, ws, dispute_id)
    if row["status"] != "draft":
        raise Refused("already_sent")
    with db.write(con):
        con.execute("UPDATE findings SET status = 'open', dispute_id = NULL, decided_by = NULL, decided_at = NULL WHERE dispute_id = ?", (dispute_id,))
        con.execute("UPDATE invoices SET dispute_id = NULL WHERE dispute_id = ?", (dispute_id,))
        con.execute("DELETE FROM disputes WHERE id = ?", (dispute_id,))
        log(con, ws["id"], user_id, "dispute_cancelled", code_of(row))
    return row["supplier_id"]


def undo_credit(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, dispute_id: int, event_id: int) -> None:
    """The credit note or the refund did not belong here."""
    row = dispute_row(con, ws, dispute_id)
    event = db.one(con, "SELECT * FROM dispute_events WHERE id = ? AND dispute_id = ? AND kind IN ('credit', 'refund')", event_id, dispute_id)
    if event is None or row["status"] in ("partial", "refused", "dropped"):
        raise Refused("not_found")
    with db.write(con):
        con.execute("DELETE FROM dispute_events WHERE id = ?", (event_id,))
        if event["invoice_id"]:
            db.change(con, "invoices", event["invoice_id"], dispute_id=None)
        status = "waiting" if row["sent_on"] else "draft"
        db.change(
            con, "disputes", dispute_id, recovered=max(0, row["recovered"] - (event["amount"] or 0)), status=status, closed_on=None,
            next_on=working_days(today(), ws["follow_days"]).isoformat() if status == "waiting" else None,
        )
        con.execute("UPDATE findings SET status = 'disputed' WHERE dispute_id = ?", (dispute_id,))
        log(con, ws["id"], user_id, "credit_unlinked", code_of(row))


def match_credits(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, invoice_ids: list[int]) -> list[int]:
    """A credit note that names a disputed invoice is linked by itself, when only one dispute fits. The person can undo it."""
    linked = []
    for invoice_id in invoice_ids:
        credit = db.one(con, "SELECT * FROM invoices WHERE id = ? AND kind = 'credit' AND dispute_id IS NULL AND void = 0", invoice_id)
        if credit is None:
            continue
        running = db.every(
            con, "SELECT * FROM disputes WHERE workspace_id = ? AND supplier_id = ? AND currency = ? AND status IN ('draft', 'waiting', 'promised')", ws["id"], credit["supplier_id"], credit["currency"]
        )
        fits = [d for d in running if quotes(con, credit, d["id"])]
        if len(fits) == 1:
            link_credit(con, ws, user_id, fits[0]["id"], invoice_id, automatic=True)
            linked.append(fits[0]["id"])
    return linked


def due(con: sqlite3.Connection, ws_id: int, day: date | None = None) -> list[sqlite3.Row]:
    """Disputes to chase today."""
    return db.every(
        con, "SELECT d.*, s.name AS supplier FROM disputes d JOIN suppliers s ON s.id = d.supplier_id WHERE d.workspace_id = ? AND d.status IN ('waiting', 'promised') "
        "AND d.next_on <= ? ORDER BY d.next_on, d.claimed DESC", ws_id, (day or today()).isoformat(),
    )


def response_file(con: sqlite3.Connection, ws: sqlite3.Row, row: sqlite3.Row, invoice_id: int) -> bytes | None:
    """The Peppol « Invoice Response » for one invoice, when both network addresses are known."""
    invoice = invoice_row(con, ws, invoice_id)
    some = [r for r in problems(con, row["id"]) if r["invoice_id"] == invoice_id]
    full = load(invoice["data"])
    buyer, seller = full.buyer.endpoint or ws["endpoint"], full.seller.endpoint or row["supplier_endpoint"]
    if not some or not buyer or not seller:
        return None
    text = " ".join(letters.sentence(i, row["language"]) for i in issues(some))
    return codes.invoice_response(
        f"{code_of(row)}-{invoice_id}", today(), (ws["name"], buyer), (row["supplier"], seller), (invoice["number"], parse(invoice["issue_date"])), [r["code"] for r in some], text,
        bool(invoice["paid_at"]),
    )
