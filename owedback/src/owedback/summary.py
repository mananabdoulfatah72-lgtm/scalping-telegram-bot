"""A company on one page: the mistakes its invoices prove by themselves, the changes only its owner can judge, and what was not counted.

A problem is told once, however many invoices it touches: a price that went up in March is one question, with its amounts added up.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from . import codes, db, stats
from .books import NOT_TWICE
from .checks import charge_key
from .dates import months_back, parse, today
from .model import TO_CONFIRM
from .money import ZERO, from_micros

# The invoice contradicts itself, or a price that was written down: nobody has to remember what was agreed
PROVEN = ("line_math", "total_math", "vat_math", "gross_math", "page_differs", "iban_invalid", "price_over_agreed")
RISES = 10


@dataclass(slots=True)
class Problem:
    code: str
    supplier: str
    item: str
    currency: str
    facts: dict[str, str]
    quantity: Decimal | None
    unit: str
    manual: bool
    amount: Decimal = ZERO
    verdict: str = ""  # what the owner says, during a trial
    ids: list[int] = field(default_factory=list)  # the same problem, once per invoice
    invoices: list[tuple[int, str, date | None]] = field(default_factory=list)

    @property
    def id(self) -> int:
        return self.ids[-1]


@dataclass(slots=True)
class Summary:
    invoices: int  # those the page relies on: proven by their sums, exact, or confirmed by a person
    suppliers: int
    first: date | None
    last: date | None
    bought: dict[str, Decimal]  # before VAT, credit notes taken off, one amount for each currency
    problems: list[Problem]
    rises: list[stats.History]
    unsure: list[sqlite3.Row]  # invoices nobody confirmed yet: nothing is said about them
    failed: list[sqlite3.Row]
    waiting: int

    @property
    def proven(self) -> list[Problem]:
        return [p for p in self.problems if p.code in PROVEN and not p.manual]

    @property
    def asked(self) -> list[Problem]:
        return [p for p in self.problems if p.code not in PROVEN and not p.manual]

    @property
    def told(self) -> list[Problem]:
        return [p for p in self.problems if p.manual]


def total(problems: Iterable[Problem], first: str) -> dict[str, Decimal]:
    """What these problems are worth, one amount for each currency, the company's own first and always there."""
    found = {first: ZERO}
    for p in problems:
        found[p.currency] = found.get(p.currency, ZERO) + p.amount
    return {currency: amount for currency, amount in found.items() if amount or currency == first}


def build(con: sqlite3.Connection, ws: sqlite3.Row, months: int | None = None, decided: bool = False) -> Summary:
    """The last `months`, or everything. `decided`: also what was accepted on the pages of the invoices."""
    of = "i.workspace_id = ? AND i.void = 0 AND COALESCE(i.issue_date, '9999') >= ?"
    values = (ws["id"], months_back(today(), months).isoformat() if months else "")
    sure = f"{of} AND i.reading != '{TO_CONFIRM}' AND {NOT_TWICE}"
    count = db.one(con, f"SELECT COUNT(*) AS n, COUNT(DISTINCT supplier_id) AS suppliers, MIN(issue_date) AS first, MAX(issue_date) AS last FROM invoices i WHERE {sure} AND i.kind = 'invoice'", *values)
    assert count is not None
    bought = db.every(
        con, f"SELECT i.currency, SUM((CASE WHEN i.kind = 'credit' THEN -1 ELSE 1 END) * COALESCE(i.net_total, i.gross_total, 0)) AS total FROM invoices i WHERE {sure} "
        "GROUP BY i.currency ORDER BY i.currency != ?, total DESC", *values, ws["currency"],
    )
    return Summary(
        count["n"], count["suppliers"], parse(count["first"]), parse(count["last"]), {r["currency"]: from_micros(r["total"]) or ZERO for r in bought}, _problems(con, of, values, decided),
        [h for h in stats.rises(con, ws, months) if h.yearly > 0][:RISES],
        db.every(con, f"SELECT i.*, s.name AS supplier FROM invoices i JOIN suppliers s ON s.id = i.supplier_id WHERE {of} AND i.reading = '{TO_CONFIRM}' ORDER BY i.issue_date, i.id", *values),
        db.every(con, "SELECT * FROM documents WHERE workspace_id = ? AND status = 'failed' ORDER BY filename COLLATE NOCASE", ws["id"]),
        db.value(con, "SELECT COUNT(*) FROM documents WHERE workspace_id = ? AND status IN ('waiting', 'reading')", ws["id"]),
    )


def _problems(con: sqlite3.Connection, of: str, values: tuple, decided: bool) -> list[Problem]:
    """The costliest first. The second copy of an invoice says one thing only: that it is a second copy."""
    found: dict[tuple, Problem] = {}
    status = "f.status != 'settled'" if decided else "f.status IN ('open', 'disputed')"
    for r in db.every(
        con, "SELECT f.*, i.number, i.issue_date, i.currency, i.supplier_id, s.name AS supplier, l.item_id, l.quantity, l.unit, COALESCE(t.name, l.description, '') AS item "
        "FROM findings f JOIN invoices i ON i.id = f.invoice_id JOIN suppliers s ON s.id = i.supplier_id LEFT JOIN lines l ON l.invoice_id = i.id AND l.position = f.position "
        f"LEFT JOIN items t ON t.id = l.item_id WHERE {of} AND i.reading != '{TO_CONFIRM}' AND f.code != 'reading' AND f.level != 'info' AND {status} "
        f"AND (f.code = 'duplicate_number' OR {NOT_TWICE}) ORDER BY i.issue_date, i.id, f.position, f.id", *values,
    ):
        facts = db.unpack(r["facts"])
        p = found.setdefault(_key(r, facts), Problem(r["code"], r["supplier"], r["item"], r["currency"], facts, None, "", bool(r["manual"])))
        # the last invoice gives the words: it says how far the price has gone
        p.code, p.item, p.facts, p.quantity, p.unit = r["code"], r["item"], facts, from_micros(r["quantity"]), r["unit"] or ""
        p.amount += from_micros(r["amount"]) or _in_total(r["code"], facts)
        p.verdict = r["verdict"] or p.verdict or ("known" if r["status"] == "accepted" else "")
        p.ids.append(r["id"])
        if all(r["invoice_id"] != known for known, _, _ in p.invoices):
            p.invoices.append((r["invoice_id"], r["number"], parse(r["issue_date"])))
    return sorted(found.values(), key=lambda p: (-p.amount, p.supplier.casefold(), p.id))


def _in_total(code: str, facts: dict[str, str]) -> Decimal:
    """Wrong VAT and a wrong total are corrected on a new invoice, never claimed before VAT like a price. Paying them still costs the difference."""
    return max(ZERO, Decimal(facts["billed"]) - Decimal(facts["expected"])) if code in ("vat_math", "gross_math") else ZERO


def _key(row: sqlite3.Row, facts: dict[str, str]) -> tuple:
    """What makes two remarks the same one."""
    code, who = row["code"], (row["supplier_id"], row["currency"])
    if not row["manual"]:
        if row["item_id"] and code in codes.PRICE:
            return (*who, "price", row["item_id"])
        if row["item_id"] and code in ("unit_changed", "vat_rate_changed"):
            return (*who, code, row["item_id"])
        if code == "new_charge":
            return (*who, code, charge_key(facts.get("what", "")))
        if code in ("iban_changed", "iban_invalid"):
            return (*who, code, facts.get("iban", ""))
        if code == "wrong_buyer":
            return (*who, code, facts.get("vat_id", ""))
        if code == "terms_shorter":
            return (*who, code)
    return (row["id"],)
