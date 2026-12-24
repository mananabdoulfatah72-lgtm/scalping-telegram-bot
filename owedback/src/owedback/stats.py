"""Figures shown on the pages. Everything is computed from the invoices, nothing is estimated."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from . import codes, db
from .books import NOT_TWICE, STATE_SQL
from .dates import months_back, parse, today
from .money import ZERO, from_micros

_CLAIMABLE = ", ".join(f"'{c}'" for c in codes.CLAIMABLE)
_CONTESTED = ", ".join(f"'{c}'" for c in (*codes.PRICE, "new_charge"))


@dataclass(slots=True)
class Sums:
    """Amounts of one currency."""

    currency: str
    to_claim: Decimal = ZERO
    waiting: Decimal = ZERO
    recovered: Decimal = ZERO
    recovered_year: Decimal = ZERO


def sums(con: sqlite3.Connection, ws: sqlite3.Row) -> list[Sums]:
    """One entry per currency, the company's own first."""
    found: dict[str, Sums] = {ws["currency"]: Sums(ws["currency"])}

    def put(field_name: str, sql: str, *values: object) -> None:
        for row in db.every(con, sql, *values):
            entry = found.setdefault(row["currency"], Sums(row["currency"]))
            setattr(entry, field_name, getattr(entry, field_name) + from_micros(row["total"] or 0))

    put(
        "to_claim", f"SELECT i.currency, SUM(f.amount) AS total FROM findings f JOIN invoices i ON i.id = f.invoice_id WHERE i.workspace_id = ? AND i.void = 0 AND f.status = 'open' "
        f"AND f.level != 'info' AND f.code IN ({_CLAIMABLE}) GROUP BY i.currency", ws["id"],
    )
    running = "SELECT currency, SUM(MAX(0, claimed - recovered)) AS total FROM disputes WHERE workspace_id = ? AND status IN {} GROUP BY currency"
    put("to_claim", running.format("('draft')"), ws["id"])
    put("waiting", running.format("('waiting', 'promised')"), ws["id"])
    money = (
        "SELECT d.currency, SUM(e.amount) AS total FROM dispute_events e JOIN disputes d ON d.id = e.dispute_id WHERE d.workspace_id = ? AND e.kind IN ('credit', 'refund') "
        "AND e.day >= ? GROUP BY d.currency"
    )
    put("recovered", money, ws["id"], "0000")
    put("recovered_year", money, ws["id"], f"{today().year}-01-01")
    return [s for s in found.values() if s.currency == ws["currency"] or s.to_claim or s.waiting or s.recovered]


def states(con: sqlite3.Connection, ws_id: int) -> dict[str, int]:
    rows = db.every(con, f"SELECT {STATE_SQL} AS state, COUNT(*) AS n FROM invoices i WHERE i.workspace_id = ? AND i.kind = 'invoice' GROUP BY state", ws_id)
    found = {row["state"]: row["n"] for row in rows}
    return {state: found.get(state, 0) for state in ("hold", "check", "disputed", "ok", "void")}


def invoices(
    con: sqlite3.Connection, ws_id: int, state: str = "", search: str = "", supplier_id: int | None = None, kind: str = "", unpaid: bool = False, order: str = "date", limit: int = 50, start: int = 0
) -> tuple[list[sqlite3.Row], int]:
    """A page of the list, with the state of each invoice, and how many there are in all."""
    where, values = ["i.workspace_id = ?"], [ws_id]
    if state in ("hold", "check", "disputed", "ok", "void"):
        where.append(f"({STATE_SQL}) = ?")
        values.append(state)
    elif state == "todo":
        where.append(f"({STATE_SQL}) IN ('hold', 'check')")
    elif state == "blocked":
        where.append(f"({STATE_SQL}) IN ('hold', 'check', 'disputed')")
    else:
        where.append("i.void = 0")
    if search:
        text = "%" + search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        where.append("(i.number LIKE ? ESCAPE '\\' OR s.name LIKE ? ESCAPE '\\' OR EXISTS (SELECT 1 FROM lines l WHERE l.invoice_id = i.id AND l.description LIKE ? ESCAPE '\\'))")
        values += [text, text, text]
    if supplier_id:
        where.append("i.supplier_id = ?")
        values.append(supplier_id)
    if kind:
        where.append("i.kind = ?")
        values.append(kind)
    if unpaid:
        where.append("i.paid_at IS NULL AND i.kind = 'invoice'")
    clause = " AND ".join(where)
    total = db.value(con, f"SELECT COUNT(*) FROM invoices i JOIN suppliers s ON s.id = i.supplier_id WHERE {clause}", *values)
    sort = "i.due_date IS NULL, i.due_date, i.id" if order == "due" else "i.created_at DESC, i.id DESC" if order == "arrival" else "i.issue_date IS NULL, i.issue_date DESC, i.id DESC"
    rows = db.every(
        con, f"SELECT i.*, s.name AS supplier, {STATE_SQL} AS state, (SELECT SUM(f.amount) FROM findings f WHERE f.invoice_id = i.id AND f.status IN ('open', 'disputed') AND f.level != 'info') AS at_stake, "
        f"(SELECT GROUP_CONCAT(f.code) FROM findings f WHERE f.invoice_id = i.id AND f.status IN ('open', 'disputed') AND f.level != 'info') AS codes "
        f"FROM invoices i JOIN suppliers s ON s.id = i.supplier_id WHERE {clause} ORDER BY {sort} LIMIT ? OFFSET ?", *values, limit, start,
    )
    return rows, total


@dataclass(slots=True)
class Purchase:
    day: date
    price: Decimal
    quantity: Decimal
    invoice_id: int
    number: str
    contested: bool


@dataclass(slots=True)
class History:
    """The price of one item over a period."""

    item_id: int
    name: str
    sku: str
    unit: str
    currency: str
    supplier_id: int
    supplier: str
    purchases: list[Purchase] = field(default_factory=list)

    @property
    def first(self) -> Decimal:
        return self.purchases[0].price

    @property
    def last(self) -> Decimal:
        return self.purchases[-1].price

    @property
    def quantity(self) -> Decimal:
        return sum((p.quantity for p in self.purchases), ZERO)

    @property
    def change(self) -> Decimal | None:
        """Percent between the first and the last price."""
        return (self.last - self.first) / self.first * 100 if len(self.purchases) > 1 and self.first else None

    @property
    def extra(self) -> Decimal:
        """What was really paid above the first price of the period."""
        return sum(((p.price - self.first) * p.quantity for p in self.purchases), ZERO)

    @property
    def yearly(self) -> Decimal:
        """What the change costs on the quantities bought during the period, at today's price."""
        return (self.last - self.first) * self.quantity


def histories(con: sqlite3.Connection, ws_id: int, supplier_id: int | None = None, item_id: int | None = None, since: date | None = None, minimum: int = 1) -> list[History]:
    where, values = ["i.workspace_id = ?", "i.kind = 'invoice'", "i.void = 0", "l.price > 0", "l.quantity > 0", "i.issue_date IS NOT NULL", NOT_TWICE], [ws_id]
    if supplier_id:
        where.append("i.supplier_id = ?")
        values.append(supplier_id)
    if item_id:
        where.append("l.item_id = ?")
        values.append(item_id)
    if since:
        where.append("i.issue_date >= ?")
        values.append(since.isoformat())
    rows = db.every(
        con, f"SELECT l.item_id, l.price, l.quantity, l.unit, i.id, i.number, i.issue_date, i.currency, i.supplier_id, t.name, t.sku, s.name AS supplier, "
        f"EXISTS (SELECT 1 FROM findings f WHERE f.invoice_id = i.id AND f.position = l.position AND f.code IN ({_CONTESTED}) AND f.status != 'accepted') AS contested "
        f"FROM lines l JOIN invoices i ON i.id = l.invoice_id JOIN items t ON t.id = l.item_id JOIN suppliers s ON s.id = i.supplier_id WHERE {' AND '.join(where)} "
        f"ORDER BY i.issue_date, i.id, l.position", *values,
    )
    found: dict[tuple[int, str], History] = {}
    for r in rows:
        key = (r["item_id"], r["currency"])
        if key not in found:
            found[key] = History(r["item_id"], r["name"], r["sku"], r["unit"], r["currency"], r["supplier_id"], r["supplier"])
        found[key].unit = r["unit"] or found[key].unit
        found[key].purchases.append(Purchase(parse(r["issue_date"]), from_micros(r["price"]), from_micros(r["quantity"]), r["id"], r["number"], bool(r["contested"])))
    return [h for h in found.values() if len(h.purchases) >= minimum]


@dataclass(slots=True)
class Index:
    """The same basket of items, at the first and at the last price of the period."""

    currency: str
    items: int
    before: Decimal
    after: Decimal
    extra: Decimal

    @property
    def change(self) -> Decimal:
        return (self.after - self.before) / self.before * 100


def index(some: list[History], currency: str) -> Index | None:
    basket = [h for h in some if h.currency == currency and len({p.day for p in h.purchases}) > 1]
    before = sum((h.first * h.quantity for h in basket), ZERO)
    if not before:
        return None
    return Index(currency, len(basket), before, sum((h.last * h.quantity for h in basket), ZERO), sum((h.extra for h in basket), ZERO))


def index_curve(some: list[History], currency: str, months: int = 12) -> list[tuple[date, Decimal]]:
    """The basket of the supplier month after month: 100 at the start."""
    basket = [h for h in some if h.currency == currency and len({p.day for p in h.purchases}) > 1]
    before = sum((h.first * h.quantity for h in basket), ZERO)
    if not before:
        return []
    days = sorted({p.day for h in basket for p in h.purchases})
    curve = []
    for day in days:
        now = ZERO
        for h in basket:
            known = [p.price for p in h.purchases if p.day <= day]
            now += (known[-1] if known else h.first) * h.quantity
        curve.append((day, now / before * 100))
    return curve


def suppliers(con: sqlite3.Connection, ws: sqlite3.Row, search: str = "") -> list[dict]:
    """One line per supplier: volume, price change over twelve months, money at stake and recovered."""
    since = months_back(today(), 12)
    by_supplier: dict[int, list[History]] = {}
    for h in histories(con, ws["id"], since=since):
        by_supplier.setdefault(h.supplier_id, []).append(h)
    rows = db.every(
        con, "SELECT s.*, (SELECT COUNT(*) FROM invoices i WHERE i.supplier_id = s.id AND i.void = 0) AS invoices, "
        "(SELECT MAX(i.issue_date) FROM invoices i WHERE i.supplier_id = s.id AND i.void = 0) AS last_day, "
        f"(SELECT SUM(CASE WHEN i.kind = 'credit' THEN -COALESCE(i.net_total, 0) ELSE COALESCE(i.net_total, 0) END) FROM invoices i WHERE i.supplier_id = s.id AND i.void = 0 AND {NOT_TWICE} AND i.issue_date >= ? AND i.currency = ?) AS spent, "
        "(SELECT COUNT(*) FROM disputes d WHERE d.supplier_id = s.id AND d.status IN ('draft', 'waiting', 'promised')) AS running, "
        "(SELECT SUM(d.recovered) FROM disputes d WHERE d.supplier_id = s.id AND d.currency = ?) AS recovered, "
        f"(SELECT SUM(f.amount) FROM findings f JOIN invoices i ON i.id = f.invoice_id WHERE i.supplier_id = s.id AND i.void = 0 AND i.currency = ? AND f.status = 'open' AND f.level != 'info' AND f.code IN ({_CLAIMABLE})) AS to_claim "
        "FROM suppliers s WHERE s.workspace_id = ? AND s.name LIKE ? ORDER BY spent DESC, s.name COLLATE NOCASE",
        since.isoformat(), ws["currency"], ws["currency"], ws["currency"], ws["id"], f"%{search}%",
    )
    return [{**dict(r), "index": index(by_supplier.get(r["id"], []), ws["currency"])} for r in rows]


def rises(con: sqlite3.Connection, ws: sqlite3.Row, months: int = 12) -> list[History]:
    """Items bought at least twice, the costliest change first."""
    some = [h for h in histories(con, ws["id"], since=months_back(today(), months), minimum=2) if h.change]
    return sorted(some, key=lambda h: h.yearly, reverse=True)
