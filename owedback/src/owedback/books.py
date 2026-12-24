"""The books: files received, suppliers, items, invoices, and the checks run on them.

Every function takes the company (`ws`, a row of `workspaces`) and only touches its rows.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path

from . import codes, db, readers
from .checks import CHECK, HOLD, Finding, Header, Memory, Past, Rules, charge_key, check, content, unit_price
from .dates import now, parse, today
from .matching import alike, blurred, company, keys, name_key, pack, plain, same_company, tax_id
from .model import CONFIRMED, EXACT, TO_CONFIRM, VERIFIED, Invoice, Line, Party, ReadError, dump, load
from .money import ZERO, cents, from_micros, micros
from .readers import scan
from .readers.pdf import adds_up

PLANS = {
    "free": {"invoices": 10, "members": 1, "companies": 1, "ai_pages": 5, "api": False},
    "starter": {"invoices": 100, "members": 3, "companies": 1, "ai_pages": 100, "api": False},
    "pro": {"invoices": 500, "members": 10, "companies": 3, "ai_pages": 500, "api": True},
    "firm": {"invoices": 2000, "members": 30, "companies": 10, "ai_pages": 2000, "api": True},
}
TRIAL = {"invoices": 100_000, "members": 1, "companies": 1, "ai_pages": 0, "api": False}  # the plan « trial »: real invoices on this computer, never sold
PICTURES = {"scanned_pdf", "picture"}  # files without any text in them: read a moment later, by this computer or by the AI
COPIED = ("scan", "ai")  # invoices read on a picture, where one letter can be taken for another
NAMING = {"no_supplier", "unsure_supplier"}  # the doubts that go away once the supplier is known
HERE, BY_AI = "here", "ai"  # who reads them. This computer goes first, the AI only sees what it could not prove
AI_AGAIN = PICTURES | {"scan_unreadable", "slow_scan", "ai_busy", "ai_full", "ai_failed", "plan_full"}  # asking the AI can succeed
AI_PAGES = 20  # for one file
AI_TRIES = 6
MOST_FILES = 6  # photos that are the pages of one invoice
# an invoice read on a picture that nobody confirmed, corrected, claimed or paid yet: it can still be put together with other pages
UNTOUCHED = (
    "i.reading = 'to_confirm' AND i.source IN ('scan', 'ai') AND i.void = 0 AND i.paid_at IS NULL AND i.dispute_id IS NULL AND d.page_of IS NULL AND NOT EXISTS "
    "(SELECT 1 FROM findings f WHERE f.invoice_id = i.id AND (f.manual = 1 OR f.status != 'open')) AND NOT EXISTS (SELECT 1 FROM invoices o WHERE o.document_id = i.document_id AND o.id != i.id)"
)
UNREAD = "'scan_unreadable', 'slow_scan', 'ai_failed', 'no_invoice'"  # a photo without any amount can still be a page


class Refused(Exception):
    """The action is not possible. `code` is explained to the user in plain words."""

    def __init__(self, code: str, **facts: object) -> None:
        super().__init__(code)
        self.code = code
        self.facts = facts


@dataclass(slots=True)
class Received:
    document_id: int
    invoice_ids: list[int] = field(default_factory=list)
    error: str = ""
    detail: str = ""
    again: bool = False
    waiting: bool = False  # it is read in a moment
    pages: int = 1  # files put together to make the invoice


def month_of(day: date | None = None) -> str:
    return (day or today()).strftime("%Y-%m")


def plan_of(ws: sqlite3.Row) -> dict:
    return TRIAL if ws["plan"] == "trial" else PLANS.get(ws["plan"], PLANS["free"])


def used(con: sqlite3.Connection, ws: sqlite3.Row, what: str = "invoices") -> int:
    row = db.one(con, "SELECT invoices, ai_pages FROM usage WHERE workspace_id = ? AND month = ?", ws["id"], month_of())
    return row[what] if row else 0


def room(con: sqlite3.Connection, ws: sqlite3.Row, what: str = "invoices") -> int:
    return max(0, plan_of(ws)[what] - used(con, ws, what))


def count_use(con: sqlite3.Connection, ws: sqlite3.Row, invoices: int = 0, ai_pages: int = 0) -> None:
    """A negative number gives back pages the AI did not read, or halves of an invoice put together."""
    con.execute("INSERT OR IGNORE INTO usage (workspace_id, month) VALUES (?, ?)", (ws["id"], month_of()))
    con.execute(
        "UPDATE usage SET invoices = MAX(0, invoices + ?), ai_pages = MAX(0, ai_pages + ?) WHERE workspace_id = ? AND month = ?", (invoices, ai_pages, ws["id"], month_of())
    )


def log(con: sqlite3.Connection, ws_id: int | None, user_id: int | None, action: str, detail: str = "") -> None:
    db.add(con, "audit_log", workspace_id=ws_id, user_id=user_id, action=action, detail=detail[:300], at=now())


# --- files -----------------------------------------------------------------------------------------------------------


def file_path(root: Path, ws_id: int, sha256: str) -> Path:
    return root / str(ws_id) / sha256


def _store(root: Path, ws_id: int, sha256: str, data: bytes) -> None:
    path = file_path(root, ws_id, sha256)
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(f".{os.getpid()}.part")
    part.write_bytes(data)
    part.replace(path)


def clean_name(filename: str) -> str:
    name = re.split(r"[\\/]", filename)[-1]
    name = "".join(c for c in name if c.isprintable()).strip(". ")
    return name[-120:] or "invoice"


def receive(
    con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, root: Path, filename: str, data: bytes, source: str = "upload", eyes: tuple[str, ...] = ()
) -> Received:
    """Read a file, keep it, enter its invoices and check them. The same file is never entered twice. `eyes`: who can read scans and photos, in this order."""
    filename, sha256 = clean_name(filename), hashlib.sha256(data).hexdigest()
    known = db.one(con, "SELECT * FROM documents WHERE workspace_id = ? AND sha256 = ?", ws["id"], sha256)
    if known and known["status"] != "failed":
        ids = invoices_of(con, known["page_of"] or known["id"])
        return Received(known["id"], ids, again=bool(ids) or known["status"] == "read", waiting=not ids and known["status"] != "read")
    if room(con, ws) <= 0:
        raise Refused("plan_full", limit=plan_of(ws)["invoices"])
    kind = readers.kind_of(data, filename) if data else "unknown"
    kind = "picture" if kind in ("png", "jpeg", "webp") else kind
    found, error, detail = [], "", ""
    try:
        found = readers.read(data, filename, own=own_names(ws))
    except ReadError as problem:
        error, detail = problem.code, problem.detail
    if found and len(found) > room(con, ws):
        raise Refused("plan_full", limit=plan_of(ws)["invoices"], needed=len(found))
    if data and len(data) <= readers.MAX_FILE:
        _store(root, ws["id"], sha256, data)
    with db.write(con):
        waiting, step = False, ""
        if eyes and error in PICTURES:
            step, pages = eyes[0], int(detail or 1)
            error = _reserve(con, ws, pages) if step == BY_AI else "scan_too_long" if pages > scan.MAX_PAGES else ""
            detail, waiting = str({"ai_too_long": AI_PAGES, "scan_too_long": scan.MAX_PAGES}.get(error, pages)), not error
        fields = {"status": "waiting" if waiting else "read" if found else "failed", "error": error, "detail": detail[:200], "reader": "file", "tries": 0, "step": step}
        if known:
            document_id = known["id"]
            db.change(con, "documents", document_id, **fields)
        else:
            document_id = db.add(
                con, "documents", workspace_id=ws["id"], filename=filename, sha256=sha256, size=len(data), kind=kind, source=source, uploaded_by=user_id, created_at=now(), **fields
            )
        ids = [enter(con, ws, invoice, document_id) for invoice in found]
        if ids:
            count_use(con, ws, invoices=len(ids))
            recheck_after(con, ws, ids)
            _spread(con, ws)
        if not waiting:
            log(con, ws["id"], user_id, "file_read" if found else "file_failed", filename)
    return Received(document_id, ids, error, detail, waiting=waiting)


def own_names(ws: sqlite3.Row) -> tuple[str, ...]:
    """The name and VAT numbers of the company itself: never those of a supplier."""
    return ws["name"], *ws["vat_ids"].split()


# --- scans and photos, read by this computer, then by the AI -------------------------------------------------------------


def read_later(con: sqlite3.Connection, ws: sqlite3.Row, document_id: int, found: list[Invoice], ai: bool = False, copies: dict[int, scan.Copies] | None = None) -> list[int]:
    """Enter what was read on a picture. A file that had already given an invoice to confirm keeps it, unless the new reading is better.

    `ai`: the AI may have a look at an invoice this computer could not prove. `copies`: what is written on the pages of each file.
    """
    with db.write(con):
        document = db.one(con, "SELECT * FROM documents WHERE id = ? AND status = 'reading'", document_id)
        if document is None:
            return []  # deleted in the meantime
        reader = "ai" if document["step"] == BY_AI else "scan"
        before = invoices_of(con, document_id)
        if before:
            ids = _second_reading(con, ws, document, before, found, reader)
            _keep_copies(con, ids, copies)
            if document["reader"] == "" and document["step"] == HERE:
                _ask_next(con, ws, document_id, ids, ai)
            return ids
        if len(found) > room(con, ws):
            _give_up(con, ws, document, "plan_full")
            return []
        db.change(con, "documents", document_id, status="read", error="", detail="", reader=reader)
        ids = [enter(con, ws, invoice, document_id) for invoice in found]
        count_use(con, ws, invoices=len(ids))
        recheck_after(con, ws, ids)
        _spread(con, ws)
        _keep_copies(con, ids, copies)
        log(con, ws["id"], document["uploaded_by"], "file_read", document["filename"])
        _ask_next(con, ws, document_id, ids, ai and document["step"] == HERE, int(document["detail"] or 1))
    return ids


def _unproven(con: sqlite3.Connection, ids: list[int]) -> sqlite3.Row | None:
    return db.one(con, f"SELECT * FROM invoices WHERE id = ? AND reading = '{TO_CONFIRM}'", ids[0]) if len(ids) == 1 else None


def _keep_copies(con: sqlite3.Connection, ids: list[int], copies: dict[int, scan.Copies] | None) -> None:
    """What was copied from a page is kept as long as another photo can complete the invoice, not longer."""
    row = _unproven(con, ids) if copies else None
    if copies and row is not None and not adds_up(load(row["data"])):
        for document_id, pages in copies.items():
            if len(pages) <= MOST_FILES:
                db.change(con, "documents", document_id, copies=json.dumps(pages, ensure_ascii=False))


def _forget_copies(con: sqlite3.Connection, document_id: int | None) -> None:
    con.execute("UPDATE documents SET copies = '' WHERE id = ? OR page_of = ?", (document_id, document_id))


def _ask_next(con: sqlite3.Connection, ws: sqlite3.Row, document_id: int, ids: list[int], ai: bool, pages: int = 0) -> None:
    """The AI has a look at what this computer could not prove, unless a page is missing: it could not prove it either."""
    row = _unproven(con, ids) if ai else None
    if row is not None and "pages_missing" not in load(row["data"]).doubts:
        _pass_on(con, ws, document_id, pages or sum(len(copies_of(file)) or 1 for file in pages_of(con, document_id)))


def copies_of(file: sqlite3.Row) -> scan.Copies:
    return [(first, second) for first, second in json.loads(file["copies"] or "[]")]


def _pass_on(con: sqlite3.Connection, ws: sqlite3.Row, document_id: int, pages: int) -> bool:
    """This computer did what it could: the AI is next, when the plan has pages left for it."""
    if _reserve(con, ws, pages):
        return False
    db.change(con, "documents", document_id, status="waiting", step=BY_AI, error="", detail=str(pages), tries=0)
    return True


def _reserve(con: sqlite3.Connection, ws: sqlite3.Row, pages: int) -> str:
    """Count the pages before they are read, so that files sent together never pass the limit of the plan. Gives the reason when they do."""
    if pages > AI_PAGES:
        return "ai_too_long"
    if pages > room(con, ws, "ai_pages"):
        return "ai_full"
    count_use(con, ws, ai_pages=pages)
    return ""


def ask_ai(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, root: Path, document: sqlite3.Row) -> None:
    """A person asks for it: a scan that failed before, or a page whose numbers could not be proven."""
    files = pages_of(con, document["id"])
    if document["page_of"] or any(file["kind"] not in ("pdf", "picture") or not file_path(root, ws["id"], file["sha256"]).exists() for file in files):
        raise Refused("ai_cannot")
    ids = invoices_of(con, document["id"])
    if document["status"] not in ("read", "failed") or (ids and (len(ids) > 1 or invoice_row(con, ws, ids[0])["reading"] != TO_CONFIRM)):
        raise Refused("already_decided")
    pages = sum(_count_pages(ws, root, file) for file in files)
    with db.write(con):
        reason = _reserve(con, ws, pages)
        if reason:
            raise Refused(reason, limit=plan_of(ws)["ai_pages"], most=AI_PAGES)
        db.change(con, "documents", document["id"], status="waiting", step=BY_AI, error="", detail=str(pages), tries=0)
        log(con, ws["id"], user_id, "ai_asked", document["filename"])


def _count_pages(ws: sqlite3.Row, root: Path, file: sqlite3.Row) -> int:
    try:
        return 1 if file["kind"] == "picture" else readers.page_count(file_path(root, ws["id"], file["sha256"]).read_bytes())
    except (ReadError, OSError):
        raise Refused("ai_cannot") from None


def _second_reading(con: sqlite3.Connection, ws: sqlite3.Row, document: sqlite3.Row, before: list[int], found: list[Invoice], reader: str) -> list[int]:
    row = invoice_row(con, ws, before[0])
    asked = row["reading"] == TO_CONFIRM and not _claimed(con, row["id"])  # nobody corrected or claimed it in the meantime
    better = asked and len(found) == 1 and (found[0].reading == VERIFIED or not load(row["data"]).lines or document["reader"] == "")  # or a page was added
    if better:
        _replace(con, ws, row, found[0])
    db.change(con, "documents", document["id"], status="read", error="ai_unproven" if asked and not better else "", detail="", reader=reader if better else document["reader"] or reader)
    if better:
        log(con, ws["id"], None, "file_read", document["filename"])
    return before if better else []


def not_read(con: sqlite3.Connection, ws: sqlite3.Row, document_id: int, reason: str, ai: bool = False) -> bool:
    """Nothing could be read: the file says why. True when it only waits for a better moment, because the AI did not answer."""
    with db.write(con):
        document = db.one(con, "SELECT * FROM documents WHERE id = ? AND status = 'reading'", document_id)
        if document is None:
            return False
        if reason == "ai_busy" and document["tries"] + 1 < AI_TRIES:
            db.change(con, "documents", document_id, status="waiting", tries=document["tries"] + 1)
            return True
        if not (ai and document["step"] == HERE and reason in ("scan_unreadable", "slow_scan") and _pass_on(con, ws, document_id, int(document["detail"] or 1))):
            _give_up(con, ws, document, reason)
    return False


def _give_up(con: sqlite3.Connection, ws: sqlite3.Row, document: sqlite3.Row, reason: str) -> None:
    if document["step"] == BY_AI and (reason == "ai_busy" or reason in PICTURES):  # nothing was read: the pages are given back
        count_use(con, ws, ai_pages=-int(document["detail"] or 0))
    db.change(con, "documents", document["id"], status="read" if invoices_of(con, document["id"]) else "failed", error=reason, detail="")
    log(con, ws["id"], document["uploaded_by"], "file_failed", document["filename"])


def invoices_of(con: sqlite3.Connection, document_id: int) -> list[int]:
    return [r["id"] for r in db.every(con, "SELECT id FROM invoices WHERE document_id = ? ORDER BY id", document_id)]


# --- several photos, one invoice (see together.py) ------------------------------------------------------------------------


def pages_of(con: sqlite3.Connection, document_id: int) -> list[sqlite3.Row]:
    """The files of one invoice, in the order of its pages. `document_id`: the one that holds the invoice."""
    return db.every(con, "SELECT * FROM documents WHERE id = ? OR page_of = ? ORDER BY page, id", document_id, document_id)


def bind(con: sqlite3.Connection, holder: int, order: list[int]) -> None:
    """These files are the pages of one invoice, in this order. `holder`: the one that keeps the invoice."""
    with db.write(con):
        for page, document_id in enumerate(order, 1):
            db.change(con, "documents", document_id, page_of=None if document_id == holder else holder, page=page)


def _take_back(con: sqlite3.Connection, ws: sqlite3.Row, document: sqlite3.Row) -> None:
    """It no longer waits for the AI: the pages counted for it are given back."""
    if document["status"] == "waiting" and document["step"] == BY_AI:
        count_use(con, ws, ai_pages=-int(document["detail"] or 0))


def put_together(con: sqlite3.Connection, ws: sqlite3.Row, file_id: int, order: list[int], invoice: Invoice, copies: dict[int, scan.Copies], ai: bool = False) -> list[int]:
    """The file just read and others read before are the pages of one invoice, in this order: what was entered for the others becomes the whole invoice."""
    marks = ", ".join("?" * len(order))
    with db.write(con):
        halves = db.every(
            con, f"SELECT i.id, i.document_id, d.status, d.step, d.detail FROM invoices i JOIN documents d ON d.id = i.document_id WHERE d.id IN ({marks}) AND d.status != 'reading' "
            f"AND {UNTOUCHED} ORDER BY i.id", *order,
        )
        files = {file["id"] for half in halves for file in pages_of(con, half["document_id"])}
        if files != set(order) - {file_id} or not db.value(con, "SELECT COUNT(*) FROM documents WHERE id = ? AND status = 'reading'", file_id):
            return []  # a person decided something, or deleted one of them, in the meantime
        kept, holder = halves[0]["id"], halves[0]["document_id"]
        for half in halves:
            _take_back(con, ws, half)
        bind(con, holder, order)
        for document_id in order:
            db.change(con, "documents", document_id, status="read", step=HERE, error="", detail="", reader="scan")
        for half in halves[1:]:
            _remove_invoice(con, ws, half["id"])
        count_use(con, ws, invoices=1 - len(halves))
        _replace(con, ws, invoice_row(con, ws, kept), invoice)
        _spread(con, ws)
        _keep_copies(con, [kept], copies)
        log(con, ws["id"], None, "pages_joined", invoice.number)
        _ask_next(con, ws, holder, [kept], ai)
    return [kept]


def attach(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, root: Path, invoice_id: int, document_id: int, eyes: tuple[str, ...]) -> None:
    """A person says that this file is another page of the invoice: all its pages are read again together."""
    invoice_row(con, ws, invoice_id)
    with db.write(con):
        half = db.one(con, f"SELECT d.* FROM invoices i JOIN documents d ON d.id = i.document_id WHERE i.id = ? AND i.workspace_id = ? AND d.status != 'reading' AND {UNTOUCHED}", invoice_id, ws["id"])
        other = db.one(
            con, f"SELECT d.*, i.id AS invoice_id FROM documents d LEFT JOIN invoices i ON i.document_id = d.id AND {UNTOUCHED} WHERE d.id = ? AND d.workspace_id = ? AND d.page_of IS NULL "
            f"AND d.step != '' AND (i.id IS NOT NULL AND d.status != 'reading' OR d.status = 'failed' AND d.error IN ({UNREAD}))", document_id, ws["id"],
        )
        if half is None or other is None or half["id"] == other["id"] or not eyes:
            raise Refused("already_decided")
        files = [*pages_of(con, half["id"]), *pages_of(con, other["id"])]
        if len(files) > MOST_FILES:
            raise Refused("too_many_pages", most=MOST_FILES)
        for file in (half, other):
            _take_back(con, ws, file)
        if other["invoice_id"]:
            _remove_invoice(con, ws, other["invoice_id"])
            count_use(con, ws, invoices=-1)
        bind(con, half["id"], [file["id"] for file in files])
        for file in files:
            db.change(con, "documents", file["id"], status="read", error="", detail="", apart=0)
        _read_again(con, ws, half["id"], eyes[0], sum(_count_pages(ws, root, file) for file in files))
        log(con, ws["id"], user_id, "page_added", other["filename"])


def separate(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, root: Path, invoice_id: int, eyes: tuple[str, ...]) -> None:
    """The opposite: each file is read again on its own, and never put with another one without asking."""
    row = invoice_row(con, ws, invoice_id)
    files = pages_of(con, row["document_id"]) if row["document_id"] else []
    if len(files) < 2 or not eyes:
        raise Refused("already_decided")
    with db.write(con):
        for file in files:
            _take_back(con, ws, file)
        _remove_invoice(con, ws, invoice_id)
        count_use(con, ws, invoices=-1)
        for file in files:
            db.change(con, "documents", file["id"], page_of=None, page=1, apart=1)
            _read_again(con, ws, file["id"], eyes[0], _count_pages(ws, root, file))
        log(con, ws["id"], user_id, "pages_separated", row["number"])


def _read_again(con: sqlite3.Connection, ws: sqlite3.Row, document_id: int, step: str, pages: int) -> None:
    if step == BY_AI and (reason := _reserve(con, ws, pages)):
        raise Refused(reason, limit=plan_of(ws)["ai_pages"], most=AI_PAGES)
    db.change(con, "documents", document_id, status="waiting", step=step, error="", detail=str(pages), tries=0, reader="")


# --- suppliers and items ----------------------------------------------------------------------------------------------


def supplier_for(con: sqlite3.Connection, ws: sqlite3.Row, party: Party, exact: bool = True) -> int:
    """The supplier behind this name and VAT number, created the first time. Not `exact`: the number was copied from a page."""
    vat, name = tax_id(party.vat_id), " ".join(party.name.split())[:120]
    vat_key = f"v:{vat}" if len(vat) >= 8 else ""
    short = company(name)
    known_key = f"n:{_word(name)}" if name else ""  # suppliers nobody could name are never taken for one another
    found = _by_key(con, ws["id"], vat_key) if vat_key else None
    if found is None:
        found = _by_key(con, ws["id"], known_key) if known_key else None
        if found is None and short:
            for row in db.every(con, "SELECT * FROM suppliers WHERE workspace_id = ? AND name != ''", ws["id"]):
                if same_company(row["name"], name) or not exact and blurred(row["name"]) == blurred(name):
                    found = row
                    break
        if found is not None and vat_key and found["vat_id"] and tax_id(found["vat_id"]) != vat and (exact or not _misread(tax_id(found["vat_id"]), vat)):
            found = None  # the same trade name, another company
            known_key = f"n:{short} {vat.lower()}"
    if found is None:
        supplier_id = db.add(
            con, "suppliers", workspace_id=ws["id"], name=name, vat_id=vat, email=party.email[:200], endpoint=party.endpoint[:100],
            language=_language(party, vat), created_at=now(),
        )
    else:
        supplier_id = found["id"]
        fresh = {
            field: value
            for field, value in (("name", name), ("vat_id", vat), ("email", party.email[:200]), ("endpoint", party.endpoint[:100]), ("language", _language(party, vat)))
            if value and not found[field]
        }
        if fresh:
            db.change(con, "suppliers", supplier_id, **fresh)
    for key in (vat_key, known_key):
        if key:
            con.execute("INSERT OR IGNORE INTO supplier_keys (workspace_id, key, supplier_id) VALUES (?, ?, ?)", (ws["id"], key, supplier_id))
    return supplier_id


def _misread(known: str, vat: str) -> bool:
    """The same number but for one or two characters: a copying mistake, not another company."""
    return len(known) == len(vat) and sum(a != b for a, b in zip(known, vat, strict=True)) <= 2


def _by_key(con: sqlite3.Connection, ws_id: int, key: str) -> sqlite3.Row | None:
    return db.one(con, "SELECT s.* FROM supplier_keys k JOIN suppliers s ON s.id = k.supplier_id WHERE k.workspace_id = ? AND k.key = ?", ws_id, key)


def _language(party: Party, vat: str) -> str:
    """The language of the messages, guessed from the country when it leaves no doubt."""
    country = (party.country or vat[:2]).upper()
    return {"FR": "fr", "DE": "de", "AT": "de", "NL": "nl", "ES": "es", "IT": "it", "GB": "en", "IE": "en", "US": "en", "AU": "en", "NZ": "en", "MC": "fr"}.get(country, "")


def item_for(con: sqlite3.Connection, supplier_id: int, line: Line, taken: set[int], copied: bool = False) -> int | None:
    """The item behind an invoice line: same code, same barcode or same name. A smaller pack of the same thing is the same item.

    `copied`: the line was read on a picture, where one letter can be taken for another.
    """
    mine = keys(line)
    if not mine:
        return None
    found = None
    for key in mine:
        row = db.one(con, "SELECT i.* FROM item_keys k JOIN items i ON i.id = k.item_id WHERE k.supplier_id = ? AND k.key = ?", supplier_id, key)
        if row is None:
            continue
        if key.startswith("s:") and not line.gtin and alike(line.description, row["name"]) < 0.3 and plain(line.description):
            continue  # one code for everything (« DIVERS », « MISC »): the name decides
        if key.startswith("d:") and line.sku and row["sku"] and plain(line.sku) != plain(row["sku"]) and not (copied and blurred(line.sku) == blurred(row["sku"])):
            continue  # same name, two codes: two items
        found = row
        break
    if found is None and copied:
        found = _misread_name(con, supplier_id, line)
    if found is None:
        found = _other_pack(con, supplier_id, line, taken)
    item_id = found["id"] if found is not None else db.add(con, "items", supplier_id=supplier_id, name=line.description[:200] or line.sku, sku=line.sku[:60], created_at=now())
    for key in [*mine, name_key(line.description)]:
        con.execute("INSERT OR IGNORE INTO item_keys (supplier_id, key, item_id) VALUES (?, ?, ?)", (supplier_id, key, item_id))
    return item_id


def _misread_name(con: sqlite3.Connection, supplier_id: int, line: Line) -> sqlite3.Row | None:
    """The only item of this supplier that looks the same, when « 0,5 l » was taken for « 0,51 »."""
    name, code = blurred(line.description), blurred(line.sku)
    if len(name) < 4:
        return None
    seen = [
        row for row in db.every(con, "SELECT * FROM items WHERE supplier_id = ? LIMIT 5000", supplier_id)
        if blurred(row["name"]) == name and (not code or not row["sku"] or blurred(row["sku"]) == code)
    ]
    return seen[0] if len(seen) == 1 else None


def _other_pack(con: sqlite3.Connection, supplier_id: int, line: Line, taken: set[int]) -> sqlite3.Row | None:
    now_pack = pack(line.description)
    if now_pack is None or line.sku:
        return None
    row = db.one(con, "SELECT i.* FROM item_keys k JOIN items i ON i.id = k.item_id WHERE k.supplier_id = ? AND k.key = ?", supplier_id, name_key(line.description))
    before = pack(row["name"]) if row else None
    if row is None or before is None or row["id"] in taken or before.unit != now_pack.unit:
        return None
    return row if Decimal("0.75") <= now_pack.size / before.size <= Decimal("1.34") else None


# --- entering an invoice ------------------------------------------------------------------------------------------------


def _fields(invoice: Invoice) -> dict[str, object]:
    return {
        "kind": invoice.kind, "number": invoice.number[:80], "issue_date": invoice.issue_date.isoformat() if invoice.issue_date else None,
        "due_date": invoice.due_date.isoformat() if invoice.due_date else None, "currency": invoice.currency[:3].upper(), "net_total": micros(invoice.net_total),
        "vat_total": micros(invoice.vat_total), "gross_total": micros(invoice.gross_total),
        "payable": micros(invoice.payable if invoice.payable is not None else invoice.gross_total), "reading": invoice.reading, "source": invoice.source,
        "content": hashlib.sha256(repr(content(invoice)).encode()).hexdigest()[:32] if invoice.lines else "", "data": dump(invoice),
    }


def _recognise(con: sqlite3.Connection, ws: sqlite3.Row, invoice: Invoice) -> int:
    """The supplier. A name that is only a drawing, or that was hard to read, is asked once: after that, the supplier is known."""
    seller = invoice.seller
    if invoice.source in COPIED and seller.name and not seller.vat_id and (known := _by_key(con, ws["id"], f"r:{_word(seller.name)}")):
        seller.name = known["name"]  # a person wrote what these words mean, and confirms it here too: another page can hold the same ones
        invoice.doubts = [*(d for d in invoice.doubts if d not in NAMING), "corrected_supplier"]
        invoice.reading = TO_CONFIRM
    supplier_id = supplier_for(con, ws, seller, invoice.reading == EXACT)
    if not NAMING.isdisjoint(invoice.doubts) and (name := _vouched(con, ws, supplier_id, seller)):
        seller.name, invoice.doubts = name, [d for d in invoice.doubts if d not in NAMING]
        if not invoice.doubts:
            invoice.reading = VERIFIED
    return supplier_id


def _word(name: str) -> str:
    """A name reduced to what tells it from the others. In the keys of a supplier, « n: » is its name, « r: » what was read of it by mistake."""
    return company(name) or name.casefold()


def _vouched(con: sqlite3.Connection, ws: sqlite3.Row, supplier_id: int, seller: Party) -> str:
    """The name of this supplier, when its VAT number or its name were already on an invoice nobody doubts."""
    row = db.one(con, "SELECT * FROM suppliers WHERE id = ?", supplier_id)
    assert row is not None
    if not seller.name:
        return row["name"]
    sure = _sure_names(con, supplier_id)
    by_number = bool(sure and seller.vat_id) and tax_id(seller.vat_id) == tax_id(row["vat_id"])
    by_name = _word(seller.name) in sure and not any(same_company(seller.name, mine) for mine in own_names(ws))
    return row["name"] if by_number or by_name else ""


def _sure_names(con: sqlite3.Connection, supplier_id: int) -> set[str]:
    """The names of a supplier on the invoices nobody doubts."""
    rows = db.every(con, f"SELECT DISTINCT json_extract(data, '$.seller.name') AS name FROM invoices WHERE supplier_id = ? AND void = 0 AND reading != '{TO_CONFIRM}'", supplier_id)
    return {_word(r["name"]) for r in rows if r["name"]}


def _spread(con: sqlite3.Connection, ws: sqlite3.Row) -> None:
    """A supplier has just been vouched for: the invoices that only waited for its name stop waiting."""
    for row in db.every(con, f"SELECT * FROM invoices WHERE workspace_id = ? AND reading = '{TO_CONFIRM}' AND void = 0 ORDER BY issue_date, id", ws["id"]):
        invoice = load(row["data"])
        doubts, known = list(invoice.doubts), invoice.seller.name or invoice.seller.vat_id  # without both, it would be one more supplier each time
        if known and not NAMING.isdisjoint(doubts) and not _claimed(con, row["id"]):
            supplier_id = _recognise(con, ws, invoice)
            if invoice.doubts != doubts or supplier_id != row["supplier_id"]:
                _replace(con, ws, row, invoice)


def next_to_confirm(con: sqlite3.Connection, ws: sqlite3.Row) -> tuple[int, int]:
    """How many invoices wait for a person, and the first of them."""
    row = db.one(con, f"SELECT COUNT(*) AS n, MIN(id) AS first FROM invoices WHERE workspace_id = ? AND reading = '{TO_CONFIRM}' AND void = 0", ws["id"])
    assert row is not None
    return row["n"], row["first"] or 0


def enter(con: sqlite3.Connection, ws: sqlite3.Row, invoice: Invoice, document_id: int | None) -> int:
    supplier_id = _recognise(con, ws, invoice)
    invoice_id = db.add(con, "invoices", workspace_id=ws["id"], supplier_id=supplier_id, document_id=document_id, created_at=now(), **_fields(invoice))
    _enter_lines(con, supplier_id, invoice_id, invoice)
    if invoice.ibans and invoice.kind == "invoice" and not db.value(con, "SELECT COUNT(*) FROM supplier_ibans WHERE supplier_id = ?", supplier_id):
        for account in invoice.ibans:
            con.execute("INSERT OR IGNORE INTO supplier_ibans (supplier_id, iban, created_at) VALUES (?, ?, ?)", (supplier_id, account, now()))
    return invoice_id


def _enter_lines(con: sqlite3.Connection, supplier_id: int, invoice_id: int, invoice: Invoice) -> None:
    taken: set[int] = set()
    for line in invoice.lines:
        item_id = item_for(con, supplier_id, line, taken, invoice.source in COPIED) if invoice.kind == "invoice" else _known_item(con, supplier_id, line)
        if item_id:
            taken.add(item_id)
        db.add(
            con, "lines", invoice_id=invoice_id, item_id=item_id, position=line.position, description=line.description[:300], quantity=micros(line.quantity),
            unit=line.unit[:20], price=micros(unit_price(line)), list_price=micros(_list_price(line)), net=micros(line.net), vat_rate=micros(line.vat_rate),
        )


def _known_item(con: sqlite3.Connection, supplier_id: int, line: Line) -> int | None:
    for key in keys(line):
        row = db.one(con, "SELECT item_id FROM item_keys WHERE supplier_id = ? AND key = ?", supplier_id, key)
        if row:
            return row["item_id"]
    return None


def _list_price(line: Line) -> Decimal | None:
    """The price before discount, when a discount is shown."""
    if line.list_price is not None:
        return line.list_price
    return line.unit_price / line.price_base if line.discount and line.unit_price is not None else None


# --- checks -------------------------------------------------------------------------------------------------------------

_CONTESTED = ", ".join(f"'{code}'" for code in (*codes.PRICE, "new_charge"))


def rules_of(ws: sqlite3.Row) -> Rules:
    return Rules(from_micros(ws["tolerance"]) or ZERO, from_micros(ws["smallest"]) or ZERO, from_micros(ws["creep"]) or Decimal(5))


def _before(row: sqlite3.Row, alias: str = "i") -> tuple[str, tuple]:
    """SQL for « earlier than this invoice »: by date, then by order of arrival."""
    if row["issue_date"] is None:
        return f"{alias}.id < ?", (row["id"],)
    return f"({alias}.issue_date IS NOT NULL AND ({alias}.issue_date < ? OR ({alias}.issue_date = ? AND {alias}.id < ?)))", (row["issue_date"], row["issue_date"], row["id"])


def memory(con: sqlite3.Connection, ws: sqlite3.Row, row: sqlite3.Row, invoice: Invoice) -> Memory:
    """What was known about this supplier when the invoice was issued."""
    earlier, values = _before(row)
    known = Memory(
        ibans={r["iban"] for r in db.every(con, "SELECT iban FROM supplier_ibans WHERE supplier_id = ?", row["supplier_id"])},
        company_ids={tax_id(v) for v in ws["vat_ids"].split() if v},
    )
    history = db.every(
        con, f"SELECT id, number, issue_date, due_date, net_total, gross_total, kind, content FROM invoices i WHERE supplier_id = ? AND void = 0 AND {earlier} ORDER BY issue_date DESC, id DESC LIMIT 400",
        row["supplier_id"], *values,
    )
    known.headers = [
        Header(r["id"], r["number"], parse(r["issue_date"]), from_micros(r["net_total"] if r["net_total"] is not None else r["gross_total"]) or ZERO, r["kind"], r["content"])
        for r in history
    ]
    bills = [r for r in history if r["kind"] == "invoice"]
    known.terms = [(due - issued).days for r in bills[:6] if (due := parse(r["due_date"])) and (issued := parse(r["issue_date"])) and due >= issued]
    if invoice.charges:
        for r in bills[:12]:
            refused = {
                charge_key(db.unpack(f["facts"]).get("what", ""))
                for f in db.every(con, "SELECT facts FROM findings WHERE invoice_id = ? AND code = 'new_charge' AND position IS NULL AND status != 'accepted'", r["id"])
            }
            known.charges |= {charge_key(c.reason) for c in load(db.value(con, "SELECT data FROM invoices WHERE id = ?", r["id"])).charges} - refused
    lines = db.every(con, "SELECT l.position, l.item_id, t.tolerance FROM lines l JOIN items t ON t.id = l.item_id WHERE l.invoice_id = ?", row["id"])
    by_item: dict[int, list[int]] = {}
    for line in lines:
        by_item.setdefault(line["item_id"], []).append(line["position"])
        if line["tolerance"] is not None:
            known.tolerances[line["position"]] = None if line["tolerance"] < 0 else from_micros(line["tolerance"])
    if by_item:
        marks = ", ".join("?" * len(by_item))
        for r in db.every(
            con,
            f"SELECT l.*, i.number, i.issue_date, EXISTS (SELECT 1 FROM findings f WHERE f.invoice_id = l.invoice_id AND f.position = l.position AND f.code IN ({_CONTESTED}) "
            f"AND f.status != 'accepted') AS contested, EXISTS (SELECT 1 FROM findings f WHERE f.invoice_id = l.invoice_id AND f.position = l.position AND f.code IN ({_CONTESTED}) "
            f"AND f.status = 'accepted') AS accepted FROM lines l JOIN invoices i ON i.id = l.invoice_id "
            f"WHERE l.item_id IN ({marks}) AND i.kind = 'invoice' AND i.void = 0 AND i.reading != '{TO_CONFIRM}' AND i.currency = ? AND l.price > 0 AND {NOT_TWICE} AND {earlier}",
            *by_item, row["currency"], *values,
        ):
            seen = Past(
                parse(r["issue_date"]) or date.min, r["number"], r["invoice_id"], from_micros(r["quantity"]) or ZERO, from_micros(r["price"]) or ZERO, r["unit"],
                from_micros(r["list_price"]), from_micros(r["vat_rate"]), r["description"], bool(r["contested"]), bool(r["accepted"]),
            )
            for position in by_item[r["item_id"]]:
                known.lines.setdefault(position, []).append(seen)
        limit = row["issue_date"] or "9999"
        for r in db.every(
            con, f"SELECT * FROM agreed_prices WHERE item_id IN ({marks}) AND (valid_from IS NULL OR valid_from <= ?) ORDER BY valid_from IS NOT NULL, valid_from, id", *by_item, limit
        ):
            for position in by_item[r["item_id"]]:
                known.agreed[position] = (from_micros(r["price"]) or ZERO, parse(r["valid_from"]))
    return known


def recheck(con: sqlite3.Connection, ws: sqlite3.Row, invoice_id: int) -> None:
    """Run the checks again. What a person already decided is never undone."""
    row = db.one(con, "SELECT * FROM invoices WHERE id = ?", invoice_id)
    if row is None or row["void"]:
        return
    invoice = load(row["data"])
    # the content is compared as a fingerprint: give the pure check the same kind of value
    known = memory(con, ws, row, invoice)
    for header in known.headers:
        header.content = content(invoice) if header.content and header.content == row["content"] else ()
    found = {(f.code, f.line): f for f in check(invoice, known, rules_of(ws))}
    for old in db.every(con, "SELECT * FROM findings WHERE invoice_id = ? AND manual = 0", invoice_id):
        same = found.pop((old["code"], old["position"]), None)
        if old["status"] != "open":
            continue
        if same is None:
            con.execute("DELETE FROM findings WHERE id = ?", (old["id"],))
        else:
            db.change(con, "findings", old["id"], level=same.level, amount=micros(same.amount), facts=db.pack(same.facts))
    for finding in found.values():
        _add_finding(con, invoice_id, finding)


def _add_finding(con: sqlite3.Connection, invoice_id: int, finding: Finding, manual: bool = False) -> int:
    return db.add(
        con, "findings", invoice_id=invoice_id, position=finding.line, code=finding.code, level=finding.level, amount=micros(finding.amount),
        facts=db.pack(finding.facts), manual=int(manual), created_at=now(),
    )


def recheck_after(con: sqlite3.Connection, ws: sqlite3.Row, invoice_ids: list[int]) -> None:
    """Check these invoices, then the later ones of the same suppliers: their reference may have changed."""
    marks = ", ".join("?" * len(invoice_ids))
    starts = db.every(con, f"SELECT supplier_id, MIN(COALESCE(issue_date, '')) AS start, MIN(id) AS first FROM invoices WHERE id IN ({marks}) GROUP BY supplier_id", *invoice_ids)
    for start in starts:
        for row in db.every(
            con, "SELECT id FROM invoices WHERE supplier_id = ? AND void = 0 AND (COALESCE(issue_date, '') > ? OR (COALESCE(issue_date, '') = ? AND id >= ?)) ORDER BY issue_date, id LIMIT 2000",
            start["supplier_id"], start["start"], start["start"], start["first"],
        ):
            recheck(con, ws, row["id"])


def recheck_supplier(con: sqlite3.Connection, ws: sqlite3.Row, supplier_id: int) -> None:
    for row in db.every(con, "SELECT id FROM invoices WHERE supplier_id = ? AND void = 0 ORDER BY issue_date, id LIMIT 2000", supplier_id):
        recheck(con, ws, row["id"])


# --- what a person decides ----------------------------------------------------------------------------------------------


def invoice_row(con: sqlite3.Connection, ws: sqlite3.Row, invoice_id: int) -> sqlite3.Row:
    row = db.one(con, "SELECT i.*, s.name AS supplier FROM invoices i JOIN suppliers s ON s.id = i.supplier_id WHERE i.id = ? AND i.workspace_id = ?", invoice_id, ws["id"])
    if row is None:
        raise Refused("not_found")
    return row


def finding_row(con: sqlite3.Connection, ws: sqlite3.Row, finding_id: int) -> sqlite3.Row:
    row = db.one(
        con, "SELECT f.*, i.supplier_id, i.reading, i.number FROM findings f JOIN invoices i ON i.id = f.invoice_id WHERE f.id = ? AND i.workspace_id = ?", finding_id, ws["id"]
    )
    if row is None:
        raise Refused("not_found")
    return row


def accept(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, finding_id: int) -> None:
    """« This is fine »: a new price becomes the reference, a new account becomes known, a reading is confirmed."""
    finding = finding_row(con, ws, finding_id)
    if finding["status"] != "open":
        raise Refused("already_decided")
    with db.write(con):
        db.change(con, "findings", finding_id, status="accepted", decided_by=user_id, decided_at=now())
        if finding["code"] == "iban_changed":
            account = db.unpack(finding["facts"]).get("iban", "")
            con.execute(
                "INSERT OR IGNORE INTO supplier_ibans (supplier_id, iban, confirmed_by, created_at) VALUES (?, ?, ?, ?)", (finding["supplier_id"], account, user_id, now())
            )
        if finding["code"] == "reading":
            _confirm_reading(con, finding["invoice_id"])
            _spread(con, ws)
        log(con, ws["id"], user_id, "accepted", f"{finding['code']} {finding['number']}")
        recheck_after(con, ws, [finding["invoice_id"]])


def _confirm_reading(con: sqlite3.Connection, invoice_id: int) -> None:
    invoice = load(db.value(con, "SELECT data FROM invoices WHERE id = ?", invoice_id))
    invoice.reading, invoice.doubts = CONFIRMED, []
    db.change(con, "invoices", invoice_id, reading=CONFIRMED, data=dump(invoice))
    _forget_copies(con, db.value(con, "SELECT document_id FROM invoices WHERE id = ?", invoice_id))


def reopen(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, finding_id: int) -> None:
    finding = finding_row(con, ws, finding_id)
    if finding["status"] != "accepted" or finding["code"] == "reading":
        raise Refused("already_decided")
    with db.write(con):
        db.change(con, "findings", finding_id, status="open", decided_by=None, decided_at=None)
        if finding["code"] == "iban_changed":
            con.execute("DELETE FROM supplier_ibans WHERE supplier_id = ? AND iban = ?", (finding["supplier_id"], db.unpack(finding["facts"]).get("iban", "")))
        log(con, ws["id"], user_id, "reopened", f"{finding['code']} {finding['number']}")
        recheck_after(con, ws, [finding["invoice_id"]])


def report(
    con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, invoice_id: int, code: str, position: int | None = None, part: Decimal | None = None,
    price: Decimal | None = None, amount: Decimal | None = None, what: str = "",
) -> int:
    """A problem only a person can see: missing goods, damage, a quote that was not respected."""
    row = invoice_row(con, ws, invoice_id)
    if code not in codes.MANUAL:
        raise Refused("unknown_problem")
    line = next((x for x in load(row["data"]).lines if x.position == position), None)
    if line is None and code != "other":
        raise Refused("choose_line")
    facts: dict[str, str] = {}
    if line is not None:
        paid = unit_price(line)
        full = line.quantity or ZERO
        if code in ("quantity_missing", "damaged"):
            if part is None or part <= 0 or part > full or paid is None:
                raise Refused("bad_quantity", most=str(full))
            facts["part"], amount = str(part), cents(part * paid, row["currency"])
        elif code == "price_quoted":
            if price is None or paid is None or price <= 0 or price >= paid:
                raise Refused("bad_price")
            facts |= {"old": str(price), "new": str(paid), "percent": str(((paid - price) / price * 100).quantize(Decimal("0.1")))}
            amount = cents((paid - price) * full, row["currency"])
        elif code in ("not_delivered", "wrong_item", "not_ordered"):
            amount = line.net
    what = " ".join(what.split())[:400]
    if code == "other" and not what:
        raise Refused("say_what")
    if what:
        facts["what"] = what
    if amount is not None and amount <= 0:
        raise Refused("bad_amount")
    with db.write(con):
        finding_id = _add_finding(con, invoice_id, Finding(code, CHECK, position if line is not None else None, amount, facts), manual=True)
        log(con, ws["id"], user_id, "reported", f"{code} {row['number']}")
    return finding_id


def forget(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, finding_id: int) -> None:
    """Remove a problem typed by mistake."""
    finding = finding_row(con, ws, finding_id)
    if not finding["manual"] or finding["status"] not in ("open", "accepted"):
        raise Refused("already_decided")
    with db.write(con):
        con.execute("DELETE FROM findings WHERE id = ?", (finding_id,))
        log(con, ws["id"], user_id, "report_removed", f"{finding['code']} {finding['number']}")


def correct(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, invoice_id: int, invoice: Invoice) -> None:
    """The reading was wrong: the numbers a person typed replace it, and every check runs again."""
    row = invoice_row(con, ws, invoice_id)
    if _claimed(con, invoice_id):
        raise Refused("in_dispute")
    invoice.reading, invoice.doubts = CONFIRMED, []
    with db.write(con):
        _remember(con, ws, row, _replace(con, ws, row, invoice), invoice.seller.name)
        _spread(con, ws)
        log(con, ws["id"], user_id, "corrected", invoice.number)


def _claimed(con: sqlite3.Connection, invoice_id: int) -> bool:
    return bool(db.value(con, "SELECT COUNT(*) FROM findings WHERE invoice_id = ? AND status IN ('disputed', 'settled')", invoice_id))


def _remember(con: sqlite3.Connection, ws: sqlite3.Row, before: sqlite3.Row, supplier_id: int, name: str) -> None:
    """A wrong name read on a picture comes back on every picture of the same supplier: it is only corrected once."""
    read = load(before["data"]).seller.name
    if before["source"] not in COPIED or not read or not name or same_company(read, name):
        return
    wrong, other = _word(read), _by_key(con, ws["id"], f"n:{_word(read)}")
    if other is not None and wrong in _sure_names(con, other["id"]):
        return  # another supplier really has this name
    if _word(supplier_row(con, ws, supplier_id)["name"]) == wrong:  # the supplier was born from the wrong reading
        db.change(con, "suppliers", supplier_id, name=" ".join(name.split())[:120])
    con.execute("INSERT OR REPLACE INTO supplier_keys (workspace_id, key, supplier_id) VALUES (?, ?, ?)", (ws["id"], f"r:{wrong}", supplier_id))


def _replace(con: sqlite3.Connection, ws: sqlite3.Row, row: sqlite3.Row, invoice: Invoice) -> int:
    supplier_id = _recognise(con, ws, invoice)
    con.execute("DELETE FROM findings WHERE invoice_id = ? AND manual = 0", (row["id"],))
    con.execute("DELETE FROM lines WHERE invoice_id = ?", (row["id"],))
    db.change(con, "invoices", row["id"], supplier_id=supplier_id, **_fields(invoice))
    if invoice.reading != TO_CONFIRM or adds_up(invoice):
        _forget_copies(con, row["document_id"])
    _enter_lines(con, supplier_id, row["id"], invoice)
    _forget_unused(con, row["supplier_id"])
    recheck_after(con, ws, [row["id"]])
    return supplier_id


def type_in(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, invoice: Invoice, document_id: int | None = None) -> int:
    """An invoice typed by hand, next to the picture that could not be read."""
    if room(con, ws) <= 0:
        raise Refused("plan_full", limit=plan_of(ws)["invoices"])
    invoice.reading, invoice.doubts, invoice.source = CONFIRMED, [], "typed"
    with db.write(con):
        if document_id is not None:
            document = db.one(con, "SELECT * FROM documents WHERE id = ? AND workspace_id = ?", document_id, ws["id"])
            if document is None or document["status"] == "read":
                raise Refused("not_found")
            db.change(con, "documents", document_id, status="read", error="", detail="", reader="person")
        invoice_id = enter(con, ws, invoice, document_id)
        count_use(con, ws, invoices=1)
        log(con, ws["id"], user_id, "typed", invoice.number)
        recheck_after(con, ws, [invoice_id])
        _spread(con, ws)
    return invoice_id


def set_aside(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, invoice_id: int, void: bool) -> None:
    """A cancelled or double invoice stays readable but no longer counts."""
    row = invoice_row(con, ws, invoice_id)
    with db.write(con):
        db.change(con, "invoices", invoice_id, void=int(void))
        log(con, ws["id"], user_id, "set_aside" if void else "taken_back", row["number"])
        if void:
            con.execute("DELETE FROM findings WHERE invoice_id = ? AND status = 'open'", (invoice_id,))
            recheck_after(con, ws, [invoice_id, *_later(con, row)])
        else:
            recheck_after(con, ws, [invoice_id])


def _later(con: sqlite3.Connection, row: sqlite3.Row) -> list[int]:
    later = db.one(con, "SELECT id FROM invoices WHERE supplier_id = ? AND void = 0 AND COALESCE(issue_date, '') >= ? ORDER BY issue_date, id LIMIT 1", row["supplier_id"], row["issue_date"] or "")
    return [later["id"]] if later else []


def set_paid(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, invoice_ids: list[int], paid: bool) -> int:
    with db.write(con):
        done = 0
        for invoice_id in invoice_ids:
            done += con.execute(
                "UPDATE invoices SET paid_at = ? WHERE id = ? AND workspace_id = ? AND kind = 'invoice'", (today().isoformat() if paid else None, invoice_id, ws["id"])
            ).rowcount
        log(con, ws["id"], user_id, "paid" if paid else "unpaid", str(done))
    return done


def remove_document(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, root: Path, document_id: int) -> None:
    """Delete a file, its invoices and what was found on them. Refused while a dispute relies on them."""
    document = db.one(con, "SELECT * FROM documents WHERE id = ? AND workspace_id = ? AND page_of IS NULL", document_id, ws["id"])
    if document is None:
        raise Refused("not_found")
    files = pages_of(con, document_id)
    with db.write(con):
        _take_back(con, ws, document)
        for invoice_id in invoices_of(con, document_id):
            _remove_invoice(con, ws, invoice_id)
        con.execute("DELETE FROM documents WHERE id = ?", (document_id,))  # the other pages go with it
        log(con, ws["id"], user_id, "file_removed", document["filename"])
    for file in files:
        file_path(root, ws["id"], file["sha256"]).unlink(missing_ok=True)


def remove_typed(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, invoice_id: int) -> None:
    row = invoice_row(con, ws, invoice_id)
    with db.write(con):
        _remove_invoice(con, ws, invoice_id)
        log(con, ws["id"], user_id, "invoice_removed", row["number"])


def _remove_invoice(con: sqlite3.Connection, ws: sqlite3.Row, invoice_id: int) -> None:
    row = invoice_row(con, ws, invoice_id)
    if _claimed(con, invoice_id) or row["dispute_id"]:
        raise Refused("in_dispute")
    con.execute("DELETE FROM invoices WHERE id = ?", (invoice_id,))
    later = _later(con, row)
    if later:
        recheck_after(con, ws, later)
    _forget_unused(con, row["supplier_id"])


def _forget_unused(con: sqlite3.Connection, supplier_id: int) -> None:
    """Items and suppliers that no invoice uses any more."""
    con.execute(
        "DELETE FROM items WHERE supplier_id = ? AND NOT EXISTS (SELECT 1 FROM lines WHERE item_id = items.id) AND NOT EXISTS (SELECT 1 FROM agreed_prices WHERE item_id = items.id)",
        (supplier_id,),
    )
    if not db.value(con, "SELECT COUNT(*) FROM invoices WHERE supplier_id = ?", supplier_id) and not db.value(con, "SELECT COUNT(*) FROM disputes WHERE supplier_id = ?", supplier_id):
        con.execute("DELETE FROM suppliers WHERE id = ?", (supplier_id,))


# --- suppliers and items, by hand -----------------------------------------------------------------------------------------


def supplier_row(con: sqlite3.Connection, ws: sqlite3.Row, supplier_id: int) -> sqlite3.Row:
    row = db.one(con, "SELECT * FROM suppliers WHERE id = ? AND workspace_id = ?", supplier_id, ws["id"])
    if row is None:
        raise Refused("not_found")
    return row


def item_row(con: sqlite3.Connection, ws: sqlite3.Row, item_id: int) -> sqlite3.Row:
    row = db.one(con, "SELECT i.*, s.name AS supplier FROM items i JOIN suppliers s ON s.id = i.supplier_id WHERE i.id = ? AND s.workspace_id = ?", item_id, ws["id"])
    if row is None:
        raise Refused("not_found")
    return row


def merge_suppliers(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, keep_id: int, other_id: int) -> None:
    """Two names, one supplier."""
    keep, other = supplier_row(con, ws, keep_id), supplier_row(con, ws, other_id)
    if keep_id == other_id:
        raise Refused("same_supplier")
    with db.write(con):
        con.execute("UPDATE supplier_keys SET supplier_id = ? WHERE supplier_id = ?", (keep_id, other_id))
        con.execute("UPDATE OR IGNORE supplier_ibans SET supplier_id = ? WHERE supplier_id = ?", (keep_id, other_id))
        for item in db.every(con, "SELECT * FROM items WHERE supplier_id = ?", other_id):
            target = None
            for key in db.every(con, "SELECT key FROM item_keys WHERE item_id = ? AND key NOT LIKE 'n:%'", item["id"]):
                target = target or db.value(con, "SELECT item_id FROM item_keys WHERE supplier_id = ? AND key = ?", keep_id, key["key"])
            if target:
                _merge_items(con, keep_id, target, item["id"])
            else:
                con.execute("UPDATE items SET supplier_id = ? WHERE id = ?", (keep_id, item["id"]))
                con.execute("UPDATE OR IGNORE item_keys SET supplier_id = ? WHERE item_id = ?", (keep_id, item["id"]))
        con.execute("UPDATE invoices SET supplier_id = ? WHERE supplier_id = ?", (keep_id, other_id))
        con.execute("UPDATE disputes SET supplier_id = ? WHERE supplier_id = ?", (keep_id, other_id))
        fresh = {f: other[f] for f in ("vat_id", "email", "phone", "language", "endpoint", "note") if other[f] and not keep[f]}
        if fresh:
            db.change(con, "suppliers", keep_id, **fresh)
        con.execute("DELETE FROM suppliers WHERE id = ?", (other_id,))
        log(con, ws["id"], user_id, "suppliers_merged", f"{other['name']} > {keep['name']}")
        recheck_supplier(con, ws, keep_id)


def merge_items(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, keep_id: int, other_id: int) -> None:
    """The supplier renamed or recoded an item: its price history continues."""
    keep, other = item_row(con, ws, keep_id), item_row(con, ws, other_id)
    if keep_id == other_id or keep["supplier_id"] != other["supplier_id"]:
        raise Refused("other_supplier")
    with db.write(con):
        _merge_items(con, keep["supplier_id"], keep_id, other_id)
        log(con, ws["id"], user_id, "items_merged", f"{other['name']} > {keep['name']}")
        recheck_supplier(con, ws, keep["supplier_id"])


def _merge_items(con: sqlite3.Connection, supplier_id: int, keep_id: int, other_id: int) -> None:
    con.execute("UPDATE OR IGNORE item_keys SET item_id = ?, supplier_id = ? WHERE item_id = ?", (keep_id, supplier_id, other_id))
    con.execute("UPDATE lines SET item_id = ? WHERE item_id = ?", (keep_id, other_id))
    con.execute("UPDATE agreed_prices SET item_id = ? WHERE item_id = ?", (keep_id, other_id))
    con.execute("DELETE FROM items WHERE id = ?", (other_id,))


def agree(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, item_id: int, price: Decimal, valid_from: date | None, note: str = "") -> None:
    """Write down a negotiated price: every later invoice is compared with it."""
    item = item_row(con, ws, item_id)
    if price <= 0:
        raise Refused("bad_price")
    with db.write(con):
        db.add(
            con, "agreed_prices", item_id=item_id, price=micros(price), valid_from=valid_from.isoformat() if valid_from else None, note=note.strip()[:200],
            created_by=user_id, created_at=now(),
        )
        log(con, ws["id"], user_id, "price_agreed", item["name"])
        recheck_supplier(con, ws, item["supplier_id"])


def drop_agreed(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, agreed_id: int) -> int:
    row = db.one(con, "SELECT a.item_id FROM agreed_prices a JOIN items i ON i.id = a.item_id JOIN suppliers s ON s.id = i.supplier_id WHERE a.id = ? AND s.workspace_id = ?", agreed_id, ws["id"])
    if row is None:
        raise Refused("not_found")
    item = item_row(con, ws, row["item_id"])
    with db.write(con):
        con.execute("DELETE FROM agreed_prices WHERE id = ?", (agreed_id,))
        log(con, ws["id"], user_id, "price_agreement_removed", item["name"])
        recheck_supplier(con, ws, item["supplier_id"])
    return row["item_id"]


def watch(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int | None, item_id: int, tolerance: Decimal | None) -> None:
    """How much this item may move before an alert. None: the company's rule; negative: never."""
    item = item_row(con, ws, item_id)
    with db.write(con):
        db.change(con, "items", item_id, tolerance=micros(tolerance))
        log(con, ws["id"], user_id, "watch_changed", item["name"])
        recheck_supplier(con, ws, item["supplier_id"])


# An invoice received twice counts once: neither its prices nor its amounts are used
NOT_TWICE = "NOT EXISTS (SELECT 1 FROM findings twice WHERE twice.invoice_id = i.id AND twice.code = 'duplicate_number' AND twice.status != 'accepted')"
STATES = ("hold", "check", "disputed", "ok")
# what can be asked back: never on the strength of numbers nobody proved or confirmed
CLAIM_SQL = (
    f"i.void = 0 AND i.reading != '{TO_CONFIRM}' AND f.status = 'open' AND f.level != 'info' AND f.code IN (" + ", ".join(f"'{code}'" for code in codes.CLAIMABLE) + ")"
)
STATE_SQL = f"""CASE WHEN i.void = 1 THEN 'void'
 WHEN EXISTS (SELECT 1 FROM findings f WHERE f.invoice_id = i.id AND f.status = 'open' AND f.level = '{HOLD}') THEN 'hold'
 WHEN EXISTS (SELECT 1 FROM findings f WHERE f.invoice_id = i.id AND f.status = 'open' AND f.level = '{CHECK}') THEN 'check'
 WHEN EXISTS (SELECT 1 FROM findings f WHERE f.invoice_id = i.id AND f.status = 'disputed') THEN 'disputed' ELSE 'ok' END"""
