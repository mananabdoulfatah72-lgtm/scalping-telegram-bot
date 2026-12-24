"""The application: what to do today, invoices, payments, disputes, suppliers, prices."""

from __future__ import annotations

import sqlite3
from decimal import Decimal
from urllib.parse import quote

from flask import Flask, Response, abort, jsonify, make_response, redirect, render_template, request, send_file, url_for

from .. import accounts, books, codes, db, disputes, explain, export, letters, readers, scans, stats, summary, together, trial
from ..books import Refused
from ..dates import months_back, parse, today
from ..model import TO_CONFIRM, VERIFIED, Invoice, Line, load, possible
from ..money import ZERO, cents, from_micros, parse_number, show_number
from . import view
from .base import back, company_page, con, config, locale, me, note, say, wants_json

PAGE = 50
_PICTURES = {b"\x89PNG": "image/png", b"\xff\xd8\xff": "image/jpeg", b"GIF8": "image/gif", b"RIFF": "image/webp"}


# --- today ------------------------------------------------------------------------------------------------------------------


@company_page()
def home(ws: sqlite3.Row) -> object:
    states = stats.states(con(), ws["id"])
    holds, _ = stats.invoices(con(), ws["id"], state="hold", limit=6)
    checks, _ = stats.invoices(con(), ws["id"], state="check", limit=8)
    failed = db.every(con(), "SELECT * FROM documents WHERE workspace_id = ? AND status = 'failed' ORDER BY id DESC LIMIT 5", ws["id"])
    waiting = db.every(con(), "SELECT * FROM documents WHERE workspace_id = ? AND status IN ('waiting', 'reading') ORDER BY id", ws["id"])
    drafts = db.every(con(), "SELECT d.*, s.name AS supplier FROM disputes d JOIN suppliers s ON s.id = d.supplier_id WHERE d.workspace_id = ? AND d.status = 'draft' ORDER BY d.id", ws["id"])
    return render_template(
        "home.html", sums=stats.sums(con(), ws), states=states, holds=holds, checks=checks, failed=failed, drafts=drafts, due=disputes.due(con(), ws["id"]),
        rises=[h for h in stats.rises(con(), ws) if h.yearly > 0][:5], empty=not any(states.values()) and not failed and not waiting, reasons=_reasons,
        file_text=lambda row: explain.file_error(row["error"], row["detail"], locale()), waiting=waiting, pictures=bool(eyes(ws)), again=books.AI_AGAIN if ai_on(ws) else (),
    )


def _reasons(row: sqlite3.Row, most: int = 3) -> str:
    """« Price went up, New charge »."""
    names = list(dict.fromkeys(say(explain.TITLES.get(c, c)) for c in (row["codes"] or "").split(",") if c))
    return ", ".join(names[:most]) + ("…" if len(names) > most else "")


@company_page()
def one_page(ws: sqlite3.Row) -> object:
    """The page to print and to go through with the owner. A trial covers every invoice; a company looks at its last twelve months."""
    trying = bool(config().trial)
    page = summary.build(con(), ws, None if trying else 12, decided=trying)
    texts = {p.id: explain.what(p.code, p.facts, p.currency, locale(), p.quantity, p.unit) for p in page.problems}
    return render_template(
        "summary.html", page=page, texts=texts, total=lambda rows: summary.total(rows, ws["currency"]), left=sum(not p.verdict for p in (*page.proven, *page.asked)), trial=trial,
        file_text=lambda row: explain.file_error(row["error"], row["detail"], locale()),
    )


# --- invoices ---------------------------------------------------------------------------------------------------------------


@company_page()
def invoices(ws: sqlite3.Row) -> object:
    state, search, page = request.args.get("state", ""), request.args.get("q", "").strip()[:80], max(1, request.args.get("page", 1, int))
    kind = request.args.get("kind", "") if request.args.get("kind") in ("invoice", "credit") else ""
    supplier_id = request.args.get("supplier", type=int)
    rows, total = stats.invoices(con(), ws["id"], state, search, supplier_id, kind, order="arrival" if request.args.get("order") == "arrival" else "date", limit=PAGE, start=(page - 1) * PAGE)
    return render_template(
        "invoices.html", rows=rows, total=total, page=page, pages=-(-total // PAGE), state=state, search=search, kind=kind, states=stats.states(con(), ws["id"]), reasons=_reasons,
        supplier=books.supplier_row(con(), ws, supplier_id) if supplier_id else None, room=books.room(con(), ws),
    )


@company_page("member")
def upload(ws: sqlite3.Row) -> object:
    """One or several files. Each one is read on its own: a bad file never blocks the others."""
    files = [f for f in request.files.getlist("files") if f.filename][:40]
    if not files:
        raise Refused("no_file")
    if not accounts.allow(con(), f"upload:{ws['id']}", 600, 3600):
        raise Refused("too_many")
    results = [_receive(ws, f.filename or "", f.read(readers.MAX_FILE + 1)) for f in files]
    if wants_json():
        return jsonify(results=results)
    if len(results) == 1 and len(results[0]["invoices"]) == 1:
        return redirect(results[0]["invoices"][0]["url"], 303)
    return render_template("received.html", results=results)


def _receive(ws: sqlite3.Row, filename: str, data: bytes) -> dict:
    name = books.clean_name(filename)
    try:
        got = books.receive(con(), ws, me(), config().files, filename, data, eyes=eyes(ws))
    except Refused as problem:
        return {"file": name, "invoices": [], "error": explain.refused(problem.code, problem.facts, locale()), "again": False, "type_url": "", "waiting": False}
    if got.waiting:
        scans.announce()
    elif not got.again:
        disputes.match_credits(con(), ws, me(), got.invoice_ids)
    return _result(ws, name, got)


def _result(ws: sqlite3.Row, name: str, got: books.Received) -> dict:
    """What became of one file, for the page that sent it."""
    result: dict = {"file": name, "invoices": [], "error": "", "again": got.again, "type_url": "", "waiting": got.waiting, "state_url": ""}
    if got.document_id:
        result["state_url"] = url_for("file_state", document_id=got.document_id)
    if got.waiting:
        return result
    if got.error:
        return {**result, "error": explain.file_error(got.error, got.detail, locale()), "type_url": url_for("type_invoice", document=got.document_id)}
    result["joined"] = _joined(got.pages)
    for invoice_id in got.invoice_ids:
        row = books.invoice_row(con(), ws, invoice_id)
        found = db.every(con(), "SELECT code, amount FROM findings WHERE invoice_id = ? AND status = 'open' AND level != 'info'", invoice_id)
        claim = sum((f["amount"] or 0 for f in found if codes.PROBLEMS[f["code"]].claim), 0) if row["reading"] != TO_CONFIRM else 0
        result["invoices"].append({
            "id": invoice_id, "url": url_for("invoice", invoice_id=invoice_id), "supplier": row["supplier"] or say("Unknown supplier"), "number": row["number"],
            "total": view.money(row["gross_total"], row["currency"]), "problems": [explain.title(f["code"], locale()) for f in found], "claim": view.money(claim, row["currency"]) if claim else "",
            "state": db.value(con(), f"SELECT {books.STATE_SQL} FROM invoices i WHERE i.id = ?", invoice_id), "credit": row["kind"] == "credit",
            "dispute": url_for("dispute", dispute_id=row["dispute_id"]) if row["dispute_id"] and not got.again else "",
        })
    return result


def _joined(pages: int) -> str:
    return view.count("{n} page put together", "{n} pages put together", pages) if pages > 1 else ""


# --- scans and photos -------------------------------------------------------------------------------------------------------


def ai_on(ws: sqlite3.Row) -> bool:
    return scans.ai_on(config(), ws)


def eyes(ws: sqlite3.Row) -> tuple[str, ...]:
    return scans.eyes(config(), ws)


def received(row: sqlite3.Row) -> books.Received:
    """Where a file stands now. A page of an invoice stands where the invoice does."""
    holder = row["page_of"] or row["id"]
    ids = books.invoices_of(con(), holder)
    return books.Received(row["id"], ids, "" if ids else row["error"], row["detail"], waiting=row["status"] in ("waiting", "reading"), pages=len(books.pages_of(con(), holder)))


def document_row(ws: sqlite3.Row, document_id: int) -> sqlite3.Row:
    return db.one(con(), "SELECT * FROM documents WHERE id = ? AND workspace_id = ?", document_id, ws["id"]) or abort(404)


@company_page()
def file_state(ws: sqlite3.Row, document_id: int) -> Response:
    row = document_row(ws, document_id)
    return jsonify(_result(ws, row["filename"], received(row)))


@company_page()
def files_waiting(ws: sqlite3.Row) -> Response:
    return jsonify(waiting=db.value(con(), "SELECT COUNT(*) FROM documents WHERE workspace_id = ? AND status IN ('waiting', 'reading')", ws["id"]))


@company_page("member")
def ask_ai(ws: sqlite3.Row, document_id: int) -> Response:
    row = document_row(ws, document_id)
    if not ai_on(ws):
        raise Refused("ai_off")
    books.ask_ai(con(), ws, me(), config().files, row)
    scans.announce()
    note("The AI is reading it. This can take a minute.")
    return back(url_for("home"))


@company_page()
def invoice(ws: sqlite3.Row, invoice_id: int) -> object:
    row = books.invoice_row(con(), ws, invoice_id)
    full = load(row["data"])
    findings = db.every(con(), "SELECT * FROM findings WHERE invoice_id = ? ORDER BY CASE level WHEN 'hold' THEN 0 WHEN 'check' THEN 1 ELSE 2 END, position, id", invoice_id)
    running = {r["id"]: r["number"] for r in db.every(con(), "SELECT id, number FROM disputes WHERE workspace_id = ? AND supplier_id = ?", ws["id"], row["supplier_id"])}
    items = {r["position"]: r["item_id"] for r in db.every(con(), "SELECT position, item_id FROM lines WHERE invoice_id = ? AND item_id IS NOT NULL", invoice_id)}
    notes = view.notes_from(findings, full, running)
    files = books.pages_of(con(), row["document_id"]) if row["document_id"] else []
    document = next((f for f in files if f["id"] == row["document_id"]), None)
    frozen = any(n.status in ("disputed", "settled") for n in notes) or bool(row["dispute_id"])
    open_claims = [n for n in notes if n.status == "open" and n.claim and row["reading"] != TO_CONFIRM]
    return render_template(
        "invoice.html", row=row, invoice=full, paper=view.paper(full, notes, items), document=document, files=files, state=db.value(con(), f"SELECT {books.STATE_SQL} FROM invoices i WHERE i.id = ?", invoice_id),
        claims=open_claims, claim_total=sum((n.amount or ZERO for n in open_claims), ZERO), manual=codes.MANUAL, viewable=document is not None and document["kind"] in ("pdf", "picture"),
        frozen=frozen, dispute_number=running.get(row["dispute_id"]), copied=row["source"] in books.COPIED and row["reading"] == VERIFIED, **_second_reading(ws, row, document),
        joined=_joined(len(files)), can_separate=len(files) > 1 and not frozen and bool(eyes(ws)),
        others=together.candidates(con(), ws, row) if row["source"] in books.COPIED and row["reading"] == TO_CONFIRM and not frozen and eyes(ws) else [],
    )


@company_page("member")
def add_page(ws: sqlite3.Row, invoice_id: int) -> Response:
    """Two photos that nothing could put together: a person knows better."""
    books.attach(con(), ws, me(), config().files, invoice_id, request.form.get("document", 0, int), eyes(ws))
    scans.announce()
    return redirect(url_for("invoice", invoice_id=invoice_id), 303)


@company_page("member")
def separate_pages(ws: sqlite3.Row, invoice_id: int) -> Response:
    books.separate(con(), ws, me(), config().files, invoice_id, eyes(ws))
    scans.announce()
    note("The pages are separated: each one is read again on its own.")
    return redirect(url_for("home"), 303)


def _second_reading(ws: sqlite3.Row, row: sqlite3.Row, document: sqlite3.Row | None) -> dict[str, object]:
    """The AI can be asked to read again a page whose numbers are not proven."""
    if document is None or row["reading"] != TO_CONFIRM:
        return {"ai_text": "", "ai_waits": False, "can_ask_ai": False}
    waits, error = document["status"] in ("waiting", "reading"), document["error"]
    if waits:
        text = say("The AI is reading it. This can take a minute." if document["step"] == books.BY_AI else "Its pages are being read together. This can take a minute.")
    else:
        text = explain.file_error(error, document["detail"], locale()) if error else ""
    return {"ai_text": text, "ai_waits": waits, "can_ask_ai": ai_on(ws) and row["source"] in ("pdf", "scan") and not waits and error in ("", *books.AI_AGAIN)}


@company_page()
def document_file(ws: sqlite3.Row, document_id: int) -> Response:
    """The original file, exactly as received."""
    row = document_row(ws, document_id)
    path = books.file_path(config().files, ws["id"], row["sha256"])
    if not path.exists():
        abort(404)
    with path.open("rb") as file:
        start = file.read(12)
    kind = "application/pdf" if start.startswith(b"%PDF") else next((m for sign, m in _PICTURES.items() if start.startswith(sign)), "")
    answer = send_file(path, mimetype=kind or "application/octet-stream", as_attachment=not kind or "download" in request.args, download_name=row["filename"], max_age=0)
    answer.headers["Content-Security-Policy"] = "frame-ancestors 'self'" if kind == "application/pdf" else "default-src 'none'; frame-ancestors 'self'; sandbox"
    answer.headers["X-Frame-Options"] = "SAMEORIGIN"
    return answer


@company_page("member")
def decide(ws: sqlite3.Row, finding_id: int, action: str) -> Response:
    reading = action == "accept" and books.finding_row(con(), ws, finding_id)["code"] == "reading"
    {"accept": books.accept, "reopen": books.reopen, "forget": books.forget}[action](con(), ws, me(), finding_id)
    left, following = books.next_to_confirm(con(), ws) if reading else (0, 0)
    if left:  # a pile of photos is confirmed page after page
        note(view.count("Confirmed. {n} invoice left to confirm: here it is.", "Confirmed. {n} invoices left to confirm: here is the first one.", left))
        return redirect(url_for("invoice", invoice_id=following), 303)
    return back(url_for("invoices"))


@company_page("member")
def report(ws: sqlite3.Row, invoice_id: int) -> Response:
    form = request.form
    books.report(
        con(), ws, me(), invoice_id, form.get("code", ""), form.get("line", type=int), part=parse_number(form.get("part", "")), price=parse_number(form.get("price", "")),
        amount=parse_number(form.get("amount", "")), what=form.get("what", ""),
    )
    note("The problem was added.")
    return redirect(url_for("invoice", invoice_id=invoice_id), 303)


@company_page("member")
def invoice_action(ws: sqlite3.Row, invoice_id: int, action: str) -> Response:
    here = url_for("invoice", invoice_id=invoice_id)
    if action in ("aside", "restore"):
        books.set_aside(con(), ws, me(), invoice_id, action == "aside")
    elif action in ("paid", "unpaid"):
        books.invoice_row(con(), ws, invoice_id)
        books.set_paid(con(), ws, me(), [invoice_id], action == "paid")
    elif action == "delete":
        row = books.invoice_row(con(), ws, invoice_id)
        if row["document_id"]:
            books.remove_document(con(), ws, me(), config().files, row["document_id"])
        else:
            books.remove_typed(con(), ws, me(), invoice_id)
        note("Deleted.")
        return redirect(url_for("invoices"), 303)
    return redirect(here, 303)


@company_page("member")
def remove_file(ws: sqlite3.Row, document_id: int) -> Response:
    books.remove_document(con(), ws, me(), config().files, document_id)
    note("Deleted.")
    return back(url_for("home"))


@company_page("member")
def correct_invoice(ws: sqlite3.Row, invoice_id: int) -> object:
    row = books.invoice_row(con(), ws, invoice_id)
    old, files = load(row["data"]), books.pages_of(con(), row["document_id"]) if row["document_id"] else []
    if request.method == "GET":
        return render_template("invoice_form.html", row=row, form=_form_of(old), files=files, errors=[], blanks=2)
    fresh, errors = _from_form(old)
    if errors:
        return render_template("invoice_form.html", row=row, form=_form_again(), files=files, errors=errors, blanks=0), 422
    books.correct(con(), ws, me(), invoice_id, fresh)
    note("Saved. Every check was run again.")
    return redirect(url_for("invoice", invoice_id=invoice_id), 303)


@company_page("member")
def type_invoice(ws: sqlite3.Row) -> object:
    """An invoice typed by hand, next to its picture when there is one."""
    document_id = request.values.get("document", type=int)
    document = db.one(con(), "SELECT * FROM documents WHERE id = ? AND workspace_id = ? AND status = 'failed'", document_id, ws["id"]) if document_id else None
    if document_id and document is None:
        abort(404)
    if request.method == "GET":
        return render_template("invoice_form.html", row=None, form=_form_of(Invoice(currency=ws["currency"])), files=[document] if document else [], errors=[], blanks=4)
    fresh, errors = _from_form(Invoice(currency=ws["currency"]))
    if errors:
        return render_template("invoice_form.html", row=None, form=_form_again(), files=[document] if document else [], errors=errors, blanks=0), 422
    invoice_id = books.type_in(con(), ws, me(), fresh, document["id"] if document else None)
    disputes.match_credits(con(), ws, me(), [invoice_id])
    return redirect(url_for("invoice", invoice_id=invoice_id), 303)


_FIELDS = ("kind", "supplier", "vat_id", "number", "issue_date", "due_date", "currency", "iban", "net_total", "vat_total", "gross_total")
_LINE_FIELDS = ("name", "sku", "quantity", "unit", "price", "discount", "net")


def _form_of(old: Invoice) -> dict[str, object]:
    """The fields of the form, filled with what was read."""
    show = lambda v, least=0: "" if v is None else show_number(v, locale(), least, 6).replace("\u202f", " ").replace("\u00a0", " ").replace("\u2212", "-")  # noqa: E731
    form: dict[str, object] = {
        "kind": old.kind, "supplier": old.seller.name, "vat_id": old.seller.vat_id, "number": old.number, "issue_date": old.issue_date.isoformat() if old.issue_date else "",
        "due_date": old.due_date.isoformat() if old.due_date else "", "currency": old.currency, "iban": old.ibans[0] if old.ibans else "", "net_total": show(old.net_total, 2),
        "vat_total": show(old.vat_total, 2), "gross_total": show(old.gross_total, 2),
    }
    lines = []
    for line in old.lines:
        price = line.unit_price / line.price_base if line.unit_price is not None else None
        rate = show(line.discount / (line.quantity * price) * 100) if line.discount and line.quantity and price else ""
        lines.append((line.description, line.sku, show(line.quantity), line.unit, show(price, 2), rate, show(line.net, 2)))
    form["lines"] = lines
    return form


def _form_again() -> dict[str, object]:
    """The form as it was sent, to be corrected."""
    form: dict[str, object] = {name: request.form.get(name, "") for name in _FIELDS}
    form["lines"] = [list(cells) for cells in zip(*(request.form.getlist(f"line_{name}") for name in _LINE_FIELDS), strict=False)] or [[""] * len(_LINE_FIELDS)]
    return form


def _from_form(old: Invoice) -> tuple[Invoice, list[str]]:
    """The typed invoice, and the names of the fields that need a correction."""
    form, errors = request.form, []
    text = lambda name, size=120: " ".join(form.get(name, "").split())[:size]  # noqa: E731

    def amount(raw: str, label: str) -> Decimal | None:
        if not raw.strip():
            return None
        value = parse_number(raw)
        if value is None or abs(value) > 10**9:
            errors.append(label)
        return value

    fresh = Invoice(kind="credit" if form.get("kind") == "credit" else "invoice", number=text("number", 80), issue_date=parse(text("issue_date")), due_date=parse(text("due_date")))
    fresh.currency = text("currency", 3).upper() or "EUR"
    fresh.seller, fresh.buyer = old.seller, old.buyer
    fresh.seller.name, fresh.seller.vat_id = text("supplier"), text("vat_id", 30)
    fresh.order_ref, fresh.refers_to, fresh.source, fresh.note = old.order_ref, old.refers_to, old.source, old.note
    account = "".join(form.get("iban", "").split()).upper()[:34]
    fresh.ibans = [account] if account else []
    if not fresh.seller.name:
        errors.append(say("Supplier"))
    if not fresh.number:
        errors.append(say("Invoice number"))
    if fresh.issue_date is None or not 2000 <= fresh.issue_date.year <= today().year + 1:
        errors.append(say("Invoice date"))
    columns = [form.getlist(f"line_{name}") for name in _LINE_FIELDS]
    before = {line.description: line for line in old.lines}
    for values in zip(*columns, strict=False):
        cells = [" ".join(v.split()) for v in values]
        name, sku, quantity, unit, price, discount, net = cells
        if not any((name, sku, quantity, price, net)):
            continue
        position = len(fresh.lines) + 1
        label = say("Line {n}", n=position)
        line = Line(position, name[:300], amount(quantity, label), unit[:20], amount(price, label), sku=sku[:60])
        line.net, rate = amount(net, label), amount(discount, label)
        kept = before.get(name)
        if kept is not None:
            line.vat_rate, line.gtin, line.note = kept.vat_rate, kept.gtin, kept.note
        if line.quantity is not None and line.unit_price is not None:
            full = line.quantity * line.unit_price
            if rate:
                line.discount = cents(full * rate / 100, fresh.currency)
            if line.net is None:
                line.net = cents(full - line.discount, fresh.currency)
        elif line.net is None:
            errors.append(label)
        elif line.quantity is None and line.unit_price is None:
            line.quantity, line.unit_price = Decimal(1), line.net
        if not name:
            errors.append(label)
        fresh.lines.append(line)
    if not fresh.lines or not possible(fresh):
        errors.append(say("Lines"))
    fresh.lines_total = sum((line.net or ZERO for line in fresh.lines), ZERO)
    fresh.net_total, fresh.vat_total = amount(form.get("net_total", ""), say("Total before VAT")), amount(form.get("vat_total", ""), say("VAT"))
    fresh.gross_total = amount(form.get("gross_total", ""), say("Total with VAT"))
    if fresh.net_total is None:
        fresh.net_total = fresh.lines_total if fresh.gross_total is None else fresh.gross_total - (fresh.vat_total or ZERO)
    elif old.net_total == fresh.net_total:
        fresh.charges, fresh.allowances = old.charges, old.allowances
    if fresh.gross_total is None:
        fresh.gross_total = fresh.net_total + (fresh.vat_total or ZERO)
    fresh.payable = fresh.gross_total
    return fresh, list(dict.fromkeys(errors))


# --- payments ---------------------------------------------------------------------------------------------------------------


@company_page()
def payments(ws: sqlite3.Row) -> object:
    ready, _ = stats.invoices(con(), ws["id"], state="ok", unpaid=True, order="due", limit=500)
    blocked, _ = stats.invoices(con(), ws["id"], state="blocked", unpaid=True, order="due", limit=500)
    return render_template("payments.html", ready=ready, blocked=blocked, totals=_totals(ready), blocked_totals=_totals(blocked), reasons=_reasons, day=today().isoformat())


def _totals(rows: list[sqlite3.Row]) -> dict[str, Decimal]:
    found: dict[str, Decimal] = {}
    for r in rows:
        found[r["currency"]] = found.get(r["currency"], ZERO) + (from_micros(r["payable"] if r["payable"] is not None else r["gross_total"]) or ZERO)
    return found


@company_page("member")
def mark_paid(ws: sqlite3.Row) -> Response:
    ids = request.form.getlist("invoice", type=int)
    if not ids:
        raise Refused("no_choice")
    done = books.set_paid(con(), ws, me(), ids, True)
    note("{n} marked as paid.", n=done)
    return redirect(url_for("payments"), 303)


@company_page()
def payments_csv(ws: sqlite3.Row) -> Response:
    rows, _ = stats.invoices(con(), ws["id"], state="ok", unpaid=True, order="due", limit=5000)
    return _download(export.payments(con(), rows, locale()), f"owedback-payments-{today()}.csv", "text/csv")


def _download(data: bytes, name: str, kind: str) -> Response:
    answer = make_response(data)
    answer.headers["Content-Type"] = kind if kind.startswith("application/") else f"{kind}; charset=utf-8"
    answer.headers["Content-Disposition"] = f"attachment; filename=\"{name}\""
    return answer


# --- disputes ---------------------------------------------------------------------------------------------------------------


@company_page()
def dispute_list(ws: sqlite3.Row) -> object:
    rows = db.every(
        con(), "SELECT d.*, s.name AS supplier, (SELECT COUNT(*) FROM findings f WHERE f.dispute_id = d.id) AS problems, "
        "(SELECT GROUP_CONCAT(f.code) FROM findings f WHERE f.dispute_id = d.id) AS codes FROM disputes d JOIN suppliers s ON s.id = d.supplier_id "
        "WHERE d.workspace_id = ? ORDER BY d.status = 'draft' DESC, d.next_on IS NULL, d.next_on, d.id DESC", ws["id"],
    )
    day = today().isoformat()
    open_rows = [r for r in rows if r["status"] in disputes.OPEN]
    return render_template(
        "disputes.html", now=[r for r in open_rows if r["status"] == "draft" or (r["next_on"] or "9") <= day], later=[r for r in open_rows if r["status"] != "draft" and (r["next_on"] or "9") > day],
        closed=[r for r in rows if r["status"] in disputes.CLOSED], sums=stats.sums(con(), ws), reasons=_reasons, to_claim=_to_claim(ws),
    )


def _to_claim(ws: sqlite3.Row) -> list[dict]:
    """Suppliers with problems nobody wrote about yet."""
    return sorted((s for s in stats.suppliers(con(), ws) if s["to_claim"]), key=lambda s: -s["to_claim"])


@company_page("member")
def new_dispute(ws: sqlite3.Row) -> object:
    if request.method == "POST":
        dispute_id = disputes.open_dispute(con(), ws, me(), request.form.getlist("finding", type=int))
        return redirect(url_for("dispute", dispute_id=dispute_id), 303)
    supplier = books.supplier_row(con(), ws, request.args.get("supplier", 0, int))
    rows = disputes.claimable(con(), ws, supplier["id"])
    chosen, invoice_id = request.args.get("finding", type=int), request.args.get("invoice", type=int)
    texts = {r["id"]: explain.what(r["code"], db.unpack(r["facts"]), r["currency"], locale()) for r in rows}
    return render_template("dispute_new.html", supplier=supplier, rows=rows, texts=texts, chosen=chosen, invoice_id=invoice_id)


@company_page()
def dispute(ws: sqlite3.Row, dispute_id: int) -> object:
    row = disputes.dispute_row(con(), ws, dispute_id)
    problems = disputes.problems(con(), dispute_id)
    open_now = row["status"] in disputes.OPEN
    message = disputes.message(con(), ws, row) if open_now else None
    kinds = [r["code"] for r in problems]
    texts = {r["id"]: explain.what(r["code"], db.unpack(r["facts"]), r["currency"], locale(), from_micros(r["quantity"]), r["unit"] or "") for r in problems}
    credits_ = disputes.credit_notes(con(), ws, row) if open_now else []
    numbers = list(dict.fromkeys((r["invoice_id"], r["number"]) for r in problems))
    ready = bool((ws["endpoint"] or any(load(books.invoice_row(con(), ws, i)["data"]).buyer.endpoint for i, _ in numbers[:1])) and row["supplier_endpoint"])
    return render_template(
        "dispute.html", row=row, problems=problems, texts=texts, message=message, language=row["language"], payment=row["payment"] or ws["payment"],
        events=disputes.events(con(), dispute_id), missing=disputes.missing(row), credits=[(c, disputes.quotes(con(), c, dispute_id)) for c in credits_], open_now=open_now,
        french=codes.french(kinds), peppol=codes.reasons(kinds), action=codes.action(kinds, any(r["paid_at"] for r in problems)), FRENCH=codes.FRENCH_REASONS, PEPPOL=codes.PEPPOL_REASONS,
        ACTIONS=codes.PEPPOL_ACTIONS, numbers=numbers, network=ready, mailto=_mailto(row["email"], message) if message else "", prices=any(codes.PROBLEMS[k].price for k in kinds),
        due=bool(row["next_on"] and row["next_on"] <= today().isoformat()), payments=letters.PAYMENT,
    )


def _mailto(address: str, message: letters.Message) -> str:
    return f"mailto:{quote(address, safe='@+')}?subject={quote(message.subject)}&body={quote(message.body)}"


@company_page("member")
def dispute_action(ws: sqlite3.Row, dispute_id: int, action: str) -> Response:
    form, here = request.form, url_for("dispute", dispute_id=dispute_id)
    text = form.get("text", "")
    if action == "words":
        disputes.write_in(con(), ws, dispute_id, form.get("language", ""), form.get("payment", ""))
    elif action == "sent":
        if "email" in form:
            address = form["email"].strip()
            db.change(con(), "suppliers", disputes.dispute_row(con(), ws, dispute_id)["supplier_id"], email=accounts.clean_email(address) if address else "")
        disputes.mark_sent(con(), ws, me(), dispute_id, text, form.get("language", ""), parse(form.get("day")))
        note("Noted. We will remind you if the supplier does not answer.")
    elif action == "promise":
        disputes.promise(con(), ws, me(), dispute_id, text)
    elif action == "note":
        disputes.note(con(), ws, me(), dispute_id, text)
    elif action == "postpone":
        day = parse(form.get("day"))
        if day is None:
            raise Refused("bad_date")
        disputes.postpone(con(), ws, me(), dispute_id, day)
    elif action == "credit":
        disputes.link_credit(con(), ws, me(), dispute_id, form.get("credit", 0, int))
    elif action == "refund":
        disputes.refund(con(), ws, me(), dispute_id, parse_number(form.get("amount", "")) or ZERO, parse(form.get("day")), text)
    elif action == "undo":
        disputes.undo_credit(con(), ws, me(), dispute_id, form.get("event", 0, int))
    elif action == "close":
        disputes.close(con(), ws, me(), dispute_id, form.get("status", ""), form.get("price") == "new", text)
    elif action == "cancel":
        disputes.cancel(con(), ws, me(), dispute_id)
        note("The draft was cancelled. Its problems are open again.")
        return redirect(url_for("dispute_list"), 303)
    return redirect(here, 303)


@company_page()
def dispute_file(ws: sqlite3.Row, dispute_id: int, invoice_id: int) -> Response:
    row = disputes.dispute_row(con(), ws, dispute_id)
    data = disputes.response_file(con(), ws, row, invoice_id)
    if data is None:
        abort(404)
    return _download(data, f"{disputes.code_of(row)}-{invoice_id}.xml", "application/xml")


# --- suppliers, items, prices -------------------------------------------------------------------------------------------------


@company_page()
def suppliers(ws: sqlite3.Row) -> object:
    search = request.args.get("q", "").strip()[:80]
    return render_template("suppliers.html", rows=stats.suppliers(con(), ws, search), search=search)


@company_page()
def supplier(ws: sqlite3.Row, supplier_id: int) -> object:
    row = books.supplier_row(con(), ws, supplier_id)
    since = months_back(today(), 12)
    some = stats.histories(con(), ws["id"], supplier_id=supplier_id, since=since)
    currency = ws["currency"] if any(h.currency == ws["currency"] for h in some) or not some else some[0].currency
    curve = [(day, value, {}) for day, value in stats.index_curve(some, currency)]
    bills, count_all = stats.invoices(con(), ws["id"], supplier_id=supplier_id, limit=8)
    others = db.every(con(), "SELECT id, name FROM suppliers WHERE workspace_id = ? AND id != ? ORDER BY name COLLATE NOCASE", ws["id"], supplier_id)
    return render_template(
        "supplier.html", row=row, histories=sorted(some, key=lambda h: (-abs(h.yearly), h.name)), index=stats.index(some, currency), currency=currency,
        chart=view.chart(curve, lambda v: show_number(v, locale(), 0, 1)), bills=bills, count_all=count_all, others=others, reasons=_reasons,
        ibans=db.every(con(), "SELECT * FROM supplier_ibans WHERE supplier_id = ? ORDER BY created_at", supplier_id), claims=disputes.claimable(con(), ws, supplier_id),
        disputes=db.every(con(), "SELECT * FROM disputes WHERE supplier_id = ? ORDER BY id DESC", supplier_id),
    )


@company_page()
def supplier_sheet(ws: sqlite3.Row, supplier_id: int) -> object:
    """One printable page to take to the negotiation."""
    row = books.supplier_row(con(), ws, supplier_id)
    some = stats.histories(con(), ws["id"], supplier_id=supplier_id, since=months_back(today(), 12))
    currency = ws["currency"] if any(h.currency == ws["currency"] for h in some) or not some else some[0].currency
    closed = db.every(con(), "SELECT * FROM disputes WHERE supplier_id = ? AND currency = ? ORDER BY id", supplier_id, currency)
    return render_template(
        "sheet.html", row=row, index=stats.index(some, currency), currency=currency, rows=sorted((h for h in some if h.change and h.currency == currency), key=lambda h: -h.yearly), disputes=closed,
        claims=[c for c in disputes.claimable(con(), ws, supplier_id) if c["currency"] == currency],
    )


@company_page("member")
def supplier_action(ws: sqlite3.Row, supplier_id: int, action: str) -> Response:
    form, here = request.form, url_for("supplier", supplier_id=supplier_id)
    row = books.supplier_row(con(), ws, supplier_id)
    if action == "save":
        name = " ".join(form.get("name", "").split())[:120]
        if not name:
            raise Refused("name_missing")
        email = form.get("email", "").strip()
        language = form.get("language", "")
        with db.write(con()):
            db.change(
                con(), "suppliers", supplier_id, name=name, email=accounts.clean_email(email) if email else "", phone=form.get("phone", "").strip()[:40],
                language=language if language in letters.LANGUAGES else "", endpoint=form.get("endpoint", "").strip()[:100], note=form.get("note", "").strip()[:2000],
            )
            books.log(con(), ws["id"], me(), "supplier_changed", row["name"])
        note("Saved.")
    elif action == "merge":
        books.merge_suppliers(con(), ws, me(), supplier_id, form.get("other", 0, int))
        note("The two suppliers are now one. Every check was run again.")
    elif action == "iban":
        con().execute("DELETE FROM supplier_ibans WHERE supplier_id = ? AND iban = ?", (supplier_id, form.get("iban", "")))
        books.log(con(), ws["id"], me(), "iban_removed", row["name"])
        books.recheck_supplier(con(), ws, supplier_id)
    return redirect(here, 303)


@company_page()
def item(ws: sqlite3.Row, item_id: int) -> object:
    row = books.item_row(con(), ws, item_id)
    some = stats.histories(con(), ws["id"], item_id=item_id)
    some.sort(key=lambda h: (h.currency != ws["currency"], h.currency))
    history = some[0] if some else None
    points = [
        (p.day, p.price, {"detail": f"{show_number(p.quantity, locale(), 0, 3)} × · {p.number}", "flagged": p.contested, "link": url_for("invoice", invoice_id=p.invoice_id)})
        for p in (history.purchases if history else [])
    ]
    return render_template(
        "item.html", row=row, history=history, chart=view.chart(points, lambda v: view.money(v, history.currency if history else ws["currency"], True), steps=True),
        agreed=db.every(con(), "SELECT * FROM agreed_prices WHERE item_id = ? ORDER BY valid_from IS NULL, valid_from DESC, id DESC", item_id),
        others=db.every(con(), "SELECT id, name, sku FROM items WHERE supplier_id = ? AND id != ? ORDER BY name COLLATE NOCASE LIMIT 500", row["supplier_id"], item_id),
    )


@company_page("member")
def item_action(ws: sqlite3.Row, item_id: int, action: str) -> Response:
    form = request.form
    if action == "agree":
        price = parse_number(form.get("price", ""))
        if price is None:
            raise Refused("bad_price")
        books.agree(con(), ws, me(), item_id, price, parse(form.get("from")), form.get("note", ""))
        note("Saved. Every check was run again.")
    elif action == "drop":
        books.drop_agreed(con(), ws, me(), form.get("agreed", 0, int))
    elif action == "watch":
        choice = form.get("watch", "")
        books.watch(con(), ws, me(), item_id, {"rule": None, "never": Decimal(-1)}.get(choice, parse_number(form.get("tolerance", "")) or Decimal(20)))
        note("Saved. Every check was run again.")
    elif action == "merge":
        books.merge_items(con(), ws, me(), item_id, form.get("other", 0, int))
        note("The two items are now one. Every check was run again.")
    return redirect(url_for("item", item_id=item_id), 303)


@company_page()
def prices(ws: sqlite3.Row) -> object:
    months = request.args.get("months", 12, int)
    months = months if months in (3, 6, 12, 24) else 12
    rows = stats.rises(con(), ws, months)
    return render_template("prices.html", rows=[h for h in rows if h.yearly > 0], falls=[h for h in rows if h.yearly < 0][::-1], months=months)


def register(app: Flask) -> None:
    add, post, both = app.add_url_rule, ["POST"], ["GET", "POST"]
    add("/app", "home", home)
    add("/app/summary", "summary", one_page)
    add("/app/invoices", "invoices", invoices)
    add("/app/invoices", "upload", upload, methods=post)
    add("/app/invoices/new", "type_invoice", type_invoice, methods=both)
    add("/app/invoices/<int:invoice_id>", "invoice", invoice)
    add("/app/invoices/<int:invoice_id>/correct", "correct_invoice", correct_invoice, methods=both)
    add("/app/invoices/<int:invoice_id>/report", "report", report, methods=post)
    add("/app/invoices/<int:invoice_id>/pages", "add_page", add_page, methods=post)
    add("/app/invoices/<int:invoice_id>/separate", "separate_pages", separate_pages, methods=post)
    add("/app/invoices/<int:invoice_id>/<any(aside,restore,paid,unpaid,delete):action>", "invoice_action", invoice_action, methods=post)
    add("/app/problems/<int:finding_id>/<any(accept,reopen,forget):action>", "decide", decide, methods=post)
    add("/app/files/<int:document_id>", "document_file", document_file)
    add("/app/files/<int:document_id>/state", "file_state", file_state)
    add("/app/files/<int:document_id>/read", "ask_ai", ask_ai, methods=post)
    add("/app/files/waiting", "files_waiting", files_waiting)
    add("/app/files/<int:document_id>/delete", "remove_file", remove_file, methods=post)
    add("/app/payments", "payments", payments)
    add("/app/payments", "mark_paid", mark_paid, methods=post)
    add("/app/payments.csv", "payments_csv", payments_csv)
    add("/app/disputes", "dispute_list", dispute_list)
    add("/app/disputes/new", "new_dispute", new_dispute, methods=both)
    add("/app/disputes/<int:dispute_id>", "dispute", dispute)
    add("/app/disputes/<int:dispute_id>/<any(words,sent,promise,note,postpone,credit,refund,undo,close,cancel):action>", "dispute_action", dispute_action, methods=post)
    add("/app/disputes/<int:dispute_id>/response-<int:invoice_id>.xml", "dispute_file", dispute_file)
    add("/app/suppliers", "suppliers", suppliers)
    add("/app/suppliers/<int:supplier_id>", "supplier", supplier)
    add("/app/suppliers/<int:supplier_id>/sheet", "supplier_sheet", supplier_sheet)
    add("/app/suppliers/<int:supplier_id>/<any(save,merge,iban):action>", "supplier_action", supplier_action, methods=post)
    add("/app/items/<int:item_id>", "item", item)
    add("/app/items/<int:item_id>/<any(agree,drop,watch,merge):action>", "item_action", item_action, methods=post)
    add("/app/prices", "prices", prices)
