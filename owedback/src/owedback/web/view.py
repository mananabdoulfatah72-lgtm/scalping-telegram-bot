"""What the templates show: amounts, dates, problems next to the line they are about, charts."""

from __future__ import annotations

import hashlib
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from functools import cache
from pathlib import Path

from flask import Flask, g, request, url_for
from markupsafe import Markup, escape

from .. import codes, db, disputes, explain, stats
from ..books import plan_of
from ..checks import Finding, unit_price
from ..dates import months_back, parse, show_day, today
from ..i18n import LOCALES, plural
from ..letters import LANGUAGES
from ..matching import unit_name
from ..model import EXACT, TO_CONFIRM, VERIFIED, Invoice, Line
from ..money import ZERO, from_micros, show_money, show_number, show_percent
from .base import can, con, config, locale, say

STATES = {"hold": "Do not pay yet", "check": "To check", "disputed": "In dispute", "ok": "Nothing to report", "void": "Set aside"}
DISPUTES = {
    "draft": "To send", "waiting": "Waiting for an answer", "promised": "Credit note promised", "recovered": "Recovered", "partial": "Partly recovered", "refused": "Refused",
    "dropped": "Dropped",
}
READING = {
    EXACT: "Electronic invoice, read exactly", VERIFIED: "Printed page, read and proven by its own sums", TO_CONFIRM: "Printed page, to confirm", "confirmed": "Confirmed by a person",
}
SOURCES = {
    "ubl": "UBL e-invoice", "cii": "CII e-invoice", "facturx": "Factur-X / ZUGFeRD", "fatturapa": "FatturaPA", "csv": "CSV file", "pdf": "PDF", "ai": "Read by AI", "typed": "Typed in",
}
LANGUAGE_NAMES = {"en": "English", "fr": "French", "de": "German", "nl": "Dutch", "es": "Spanish", "it": "Italian"}
ROLES = {"owner": "Owner", "member": "Member", "viewer": "Viewer"}
PLAN_NAMES = {"free": "Free", "starter": "Starter", "pro": "Pro", "firm": "Firm"}
FIELDS = {
    "name": "Name", "vat_ids": "Your VAT numbers", "signature": "Signature of the messages", "endpoint": "Your Peppol address", "country": "Country", "currency": "Main currency",
    "payment": "About the payment, say", "follow_days": "Working days before a reminder", "tolerance": "When to raise an alert", "smallest": "When to raise an alert", "creep": "When to raise an alert",
}
# The cell each problem is about, so that the red pencil lands on it
_CELL = {
    "price_over_agreed": "price", "price_up": "price", "price_creep": "price", "discount_lost": "discount", "price_quoted": "price", "pack_shrunk": "name", "unit_changed": "quantity",
    "vat_rate_changed": "vat", "quantity_unusual": "quantity", "quantity_missing": "quantity", "damaged": "quantity", "line_math": "net", "duplicate_line": "name", "new_charge": "name",
    "not_delivered": "name", "wrong_item": "name", "not_ordered": "name", "duplicate_number": "number", "duplicate_content": "number", "wrong_buyer": "buyer", "iban_invalid": "iban",
    "iban_changed": "iban", "terms_shorter": "due", "total_math": "net_total", "vat_math": "vat_total", "gross_math": "gross_total", "page_differs": "gross_total",
}
_TOP = ("number", "buyer", "due", "date")


@dataclass(slots=True)
class Note:
    """A problem, ready to be read by a person."""

    code: str
    level: str
    title: str
    what: str
    todo: str
    amount: Decimal | None
    currency: str
    cell: str
    position: int | None
    status: str = "open"
    id: int = 0
    manual: bool = False
    dispute_id: int | None = None
    dispute: str = ""

    @property
    def claim(self) -> bool:
        return self.level != "info" and codes.PROBLEMS[self.code].claim

    @property
    def tone(self) -> str:
        if self.status in ("accepted", "settled"):
            return "done"
        return "error" if self.level in ("hold", "check") and self.code != "reading" else "soft"


@dataclass(slots=True)
class Row:
    line: Line
    price: Decimal | None
    listed: Decimal | None
    notes: list[Note]
    marks: set[str]
    item_id: int | None = None


@dataclass(slots=True)
class Paper:
    """An invoice laid out like the page, with the problems in its margin."""

    invoice: Invoice
    rows: list[Row]
    top: list[Note] = field(default_factory=list)
    bottom: list[Note] = field(default_factory=list)
    marks: set[str] = field(default_factory=set)
    discounts: bool = False
    skus: bool = False
    rates: bool = False

    @property
    def notes(self) -> list[Note]:
        return [*self.top, *(n for row in self.rows for n in row.notes), *self.bottom]


def note_of(code: str, level: str, position: int | None, amount: Decimal | None, facts: dict[str, str], invoice: Invoice, **more: object) -> Note:
    where, line = locale(), next((x for x in invoice.lines if x.position == position), None)
    text = explain.what(code, facts, invoice.currency, where, line.quantity if line else None, line.unit if line else "")
    return Note(code, level, explain.title(code, where), text, explain.todo(code, where), amount, invoice.currency, _CELL.get(code, ""), position, **more)  # type: ignore[arg-type]


def notes_of(findings: Iterable[Finding], invoice: Invoice) -> list[Note]:
    return [note_of(f.code, f.level, f.line, f.amount, f.facts, invoice) for f in findings]


def notes_from(rows: Iterable[sqlite3.Row], invoice: Invoice, numbers: dict[int, int] | None = None) -> list[Note]:
    numbers = numbers or {}
    return [
        note_of(
            r["code"], r["level"], r["position"], from_micros(r["amount"]), db.unpack(r["facts"]), invoice, status=r["status"], id=r["id"], manual=bool(r["manual"]),
            dispute_id=r["dispute_id"], dispute=f"OWB-{numbers[r['dispute_id']]}" if r["dispute_id"] in numbers else "",
        )
        for r in rows
    ]


def paper(invoice: Invoice, notes: list[Note], items: dict[int, int] | None = None) -> Paper:
    items = items or {}
    live = [n for n in notes if n.status in ("open", "disputed")]
    positions = {line.position for line in invoice.lines}
    rows = []
    for line in invoice.lines:
        mine = [n for n in notes if n.position == line.position]
        marks = {n.cell for n in mine if n in live and n.code != "reading"}
        price = unit_price(line)
        listed = line.list_price if line.list_price is not None else line.unit_price / line.price_base if line.discount and line.unit_price is not None else None
        if "discount" in marks and listed is None:
            marks.add("price")
        rows.append(Row(line, price, listed, mine, marks, items.get(line.position)))
    rest = [n for n in notes if n.position not in positions]
    top = [n for n in rest if n.cell in _TOP or n.code in ("reading", "other")]
    return Paper(
        invoice, rows, top, [n for n in rest if n not in top], {n.cell for n in rest if n in live and n.code != "reading"},
        discounts=any(r.listed is not None and r.price is not None and r.listed != r.price for r in rows), skus=any(line.sku for line in invoice.lines),
        rates=len({line.vat_rate for line in invoice.lines if line.vat_rate is not None}) > 1 or any("vat" in r.marks for r in rows),
    )


# --- charts ---------------------------------------------------------------------------------------------------------------


@dataclass(slots=True)
class Dot:
    x: float
    y: float
    label: str
    value: str
    detail: str = ""
    flagged: bool = False
    link: str = ""


@dataclass(slots=True)
class Chart:
    """A line chart computed on the server: one series, dates across, one scale."""

    width: int
    height: int
    dots: list[Dot]
    ticks: list[tuple[float, str]]
    days: list[tuple[float, str]]
    left: int
    right: int
    bottom: int
    steps: bool = False

    @property
    def path(self) -> str:
        parts = [f"M{self.dots[0].x:.1f} {self.dots[0].y:.1f}"]
        for dot in self.dots[1:]:
            parts.append(f"H{dot.x:.1f}V{dot.y:.1f}" if self.steps else f"L{dot.x:.1f} {dot.y:.1f}")
        return "".join(parts)


def chart(points: list[tuple[date, Decimal, dict]], show: object, steps: bool = False) -> list[Chart]:
    """The same drawing twice, for a wide screen and for a phone, so that its texts keep their size. Points are (day, value, {detail, flagged, link})."""
    return [_draw(points, show, 980, 260, 9, steps), _draw(points, show, 350, 210, 4, steps)] if len(points) > 1 else []


def _draw(points: list[tuple[date, Decimal, dict]], show: object, width: int, height: int, months: int, steps: bool) -> Chart:
    """The scale starts near the lowest value and says so on its axis."""
    left, right, top, bottom = 60, width - 12, 16, height - 30
    values = [float(v) for _, v, _ in points]
    low, high = min(values), max(values)
    ticks = _ticks(low, high)
    base, roof = ticks[0], ticks[-1]
    first, last = points[0][0], points[-1][0]
    days = max(1, (last - first).days)

    def across(day: date) -> float:
        return left + (day - first).days / days * (right - left)

    def up(value: float) -> float:
        return bottom - (value - base) / (roof - base) * (bottom - top)

    where = locale()
    dots = [Dot(across(d), up(float(v)), show_day(d, where, True), show(v), more.get("detail", ""), bool(more.get("flagged")), more.get("link", "")) for d, v, more in points]  # type: ignore[operator]
    marks: list[tuple[float, str]] = []
    month = date(first.year, first.month, 1)
    step = max(1, -(-days // (30 * months)))
    while month <= last:
        if month >= first:
            marks.append((across(month), show_day(month, where, True).split("\u00a0", 1)[1].rsplit("\u00a0", 1)[0]))
        ahead = month.month - 1 + step
        month = date(month.year + ahead // 12, ahead % 12 + 1, 1)
    return Chart(width, height, dots, [(up(t), show(Decimal(str(t)))) for t in ticks], [m for m in marks if m[0] <= right - 8], left, right, bottom, steps)  # type: ignore[operator]


def _ticks(low: float, high: float) -> list[float]:
    span = high - low or max(abs(high) * 0.1, 0.1)
    raw = span / 3
    power = 10 ** (len(str(int(raw))) - 1) if raw >= 1 else 10 ** -next(k for k in range(1, 9) if raw * 10**k >= 1)
    step = next(m * power for m in (1, 2, 2.5, 5, 10) if m * power >= raw)
    start = int((low - span * 0.08) / step) * step
    ticks = [start]
    while ticks[-1] < high:
        ticks.append(round(ticks[-1] + step, 9))
    return ticks


# --- template tools ---------------------------------------------------------------------------------------------------------


def money(value: object, currency: str = "EUR", unit: bool = False) -> str:
    return show_money(_decimal(value), currency, locale(), unit)


def number(value: object, least: int = 0, most: int = 3) -> str:
    return show_number(_decimal(value), locale(), least, most)


def whole(value: int) -> str:
    """A count, not an amount."""
    return show_number(Decimal(value), locale(), 0, 0)


def price(value: Decimal) -> str:
    """The price of a plan: €19, not €19.00."""
    text = show_money(value, "EUR", locale())
    return text.replace(".00", "").replace(",00", "")


def percent(value: object, signed: bool = False) -> str:
    return show_percent(_decimal(value), locale(), signed)


def _decimal(value: object) -> Decimal | None:
    """Database amounts are whole millionths."""
    return from_micros(value) if isinstance(value, int) else value  # type: ignore[return-value]


def trace(row: sqlite3.Row) -> str:
    """The detail of a line of the history, in words."""
    detail = row["detail"] or ""
    first, _, rest = detail.partition(" ")
    if first in explain.TITLES:
        return f"{say(explain.TITLES[first])}, {rest}" if rest else say(explain.TITLES[first])
    if row["action"] in ("paid", "unpaid") and first.isdigit():
        return count("{n} invoice", "{n} invoices", int(first))
    if row["action"] == "settings_changed":
        return ", ".join(dict.fromkeys(say(FIELDS[name]) for name in detail.split() if name in FIELDS))
    if row["action"] == "plan_changed":
        return say(PLAN_NAMES.get(first, first))
    if row["action"] == "dispute_money":
        return f"{first}, {show_money(Decimal(rest.split()[0]), rest.split()[1], locale())}"
    if row["action"] in ("invited", "role_changed") and rest in ROLES:
        return f"{first}, {say(ROLES[rest])}"
    return detail


def day(value: date | str | None, short: bool = True) -> str:
    return show_day(value, locale(), short)


def unit(code: str) -> str:
    return unit_name(code)


def rich(text: str, **values: object) -> Markup:
    """A translated sentence with links inside. Everything is escaped except values that are already markup."""
    return Markup(escape(say(text))).format(**values)  # noqa: S704 - escaped just above


def count(one: str, many: str, number_of: int, **values: object) -> str:
    return plural(one, many, number_of, locale(), **values)


def since_days(value: str | None) -> int:
    start = parse(value)
    return (today() - start).days if start else 0


@cache
def _stamp(name: str) -> str:
    path = Path(__file__).parent.parent / "static" / name
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10] if path.exists() else "0"


def asset(name: str) -> str:
    """A static file that can be kept a year: its address changes when its content does."""
    return url_for("static", filename=name, v=_stamp(name))


def companies() -> list[sqlite3.Row]:
    from .. import accounts

    return accounts.companies_of(con(), g.user["user_id"]) if g.get("user") is not None else []


def other_language() -> tuple[str, str, str]:
    """The same public page in the other language: (code, name, address)."""
    code = "en" if locale() == "fr" else "fr"
    values = {**(request.view_args or {}), "lang": code}
    try:
        address = url_for(request.endpoint, **values) if request.endpoint in g.get("public_endpoints", ()) else url_for("change_language", code=code)
    except Exception:  # an address that cannot be built is replaced by the plain switch
        address = url_for("change_language", code=code)
    return code, LOCALES[code], address


def register(app: Flask) -> None:
    app.jinja_env.filters.update(money=money, number=number, whole=whole, price=price, percent=percent, day=day, trace=trace, unit=unit, since_days=since_days, spaced=explain.spaced)
    app.jinja_env.globals.update(
        t=say, rich=rich, count=count, asset=asset, can=can, STATES=STATES, DISPUTES=DISPUTES, READING=READING, SOURCES=SOURCES, LANGUAGES=LANGUAGES, LANGUAGE_NAMES=LANGUAGE_NAMES, ROLES=ROLES, PLAN_NAMES=PLAN_NAMES,
        LOCALES=LOCALES, plan_of=plan_of, titles=explain.TITLES, ZERO=ZERO, companies=companies, other_language=other_language, today=today, months_back=months_back,
    )

    @app.context_processor
    def always() -> dict[str, object]:
        ws = g.get("ws")
        counts = {}
        if ws is not None:
            states = stats.states(con(), ws["id"])
            drafts = db.value(con(), "SELECT COUNT(*) FROM disputes WHERE workspace_id = ? AND status = 'draft'", ws["id"])
            counts = {"invoices": states["hold"] + states["check"], "dispute_list": len(disputes.due(con(), ws["id"])) + drafts}
        return {"counts": counts, "user": g.get("user"), "ws": g.get("ws"), "locale": locale(), "csrf": g.user["csrf"] if g.get("user") is not None else "", "config": config()}
