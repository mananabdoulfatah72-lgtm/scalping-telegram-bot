"""What an invoice is, whatever the file it came from."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal

from .money import LIMIT

EXACT = "exact"          # structured e-invoice: every field was read as written
VERIFIED = "verified"    # read from a printed page, and every sum adds up
TO_CONFIRM = "to_confirm"  # read from a printed page, something does not add up or is missing
CONFIRMED = "confirmed"  # checked by a person


class ReadError(Exception):
    """The file cannot be read as an invoice. `code` names the reason, shown to the user in plain words."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code if not detail else f"{code}: {detail}")
        self.code = code
        self.detail = detail


@dataclass(slots=True)
class Party:
    name: str = ""
    vat_id: str = ""
    reg_id: str = ""
    email: str = ""
    country: str = ""
    endpoint: str = ""  # electronic address on the e-invoicing network, « scheme:value »


@dataclass(slots=True)
class Extra:
    """An amount added to (charge) or taken off (allowance) the whole invoice."""

    amount: Decimal
    reason: str = ""


@dataclass(slots=True)
class Tax:
    base: Decimal | None
    rate: Decimal | None
    amount: Decimal | None


@dataclass(slots=True)
class Line:
    position: int
    description: str = ""
    quantity: Decimal | None = None
    unit: str = ""
    unit_price: Decimal | None = None
    price_base: Decimal = Decimal(1)
    list_price: Decimal | None = None
    discount: Decimal = Decimal(0)
    charge: Decimal = Decimal(0)
    net: Decimal | None = None
    vat_rate: Decimal | None = None
    sku: str = ""
    buyer_sku: str = ""
    gtin: str = ""
    note: str = ""


@dataclass(slots=True)
class Invoice:
    kind: str = "invoice"  # or "credit"
    number: str = ""
    issue_date: date | None = None
    due_date: date | None = None
    currency: str = "EUR"
    seller: Party = field(default_factory=Party)
    buyer: Party = field(default_factory=Party)
    lines: list[Line] = field(default_factory=list)
    allowances: list[Extra] = field(default_factory=list)
    charges: list[Extra] = field(default_factory=list)
    taxes: list[Tax] = field(default_factory=list)
    lines_total: Decimal | None = None
    net_total: Decimal | None = None
    vat_total: Decimal | None = None
    gross_total: Decimal | None = None
    prepaid: Decimal = Decimal(0)
    rounding: Decimal = Decimal(0)
    withheld: Decimal = Decimal(0)
    payable: Decimal | None = None
    printed_total: Decimal | None = None  # only when the page and the attached data disagree
    ibans: list[str] = field(default_factory=list)
    order_ref: str = ""
    refers_to: list[str] = field(default_factory=list)
    note: str = ""
    source: str = ""
    reading: str = EXACT
    doubts: list[str] = field(default_factory=list)


def dump(invoice: Invoice) -> str:
    """The whole invoice as JSON, amounts as exact text."""
    return json.dumps(asdict(invoice), default=str, ensure_ascii=False, separators=(",", ":"))


def load(text: str) -> Invoice:
    raw = json.loads(text)
    invoice = Invoice(**{k: v for k, v in raw.items() if k in _PLAIN})
    invoice.issue_date, invoice.due_date = _day(raw.get("issue_date")), _day(raw.get("due_date"))
    invoice.seller, invoice.buyer = Party(**raw["seller"]), Party(**raw["buyer"])
    invoice.lines = [Line(**{k: _amount(v) if k in _LINE_AMOUNTS else v for k, v in line.items()}) for line in raw["lines"]]
    invoice.allowances = [Extra(Decimal(e["amount"]), e["reason"]) for e in raw["allowances"]]
    invoice.charges = [Extra(Decimal(e["amount"]), e["reason"]) for e in raw["charges"]]
    invoice.taxes = [Tax(_amount(t["base"]), _amount(t["rate"]), _amount(t["amount"])) for t in raw["taxes"]]
    for name in _AMOUNTS:
        value = _amount(raw.get(name))
        setattr(invoice, name, Decimal(0) if value is None and name in ("prepaid", "rounding", "withheld") else value)
    return invoice


def possible(invoice: Invoice) -> bool:
    """No number is larger than what an invoice can hold, quantity times price included."""
    numbers = [getattr(invoice, name) for name in _AMOUNTS] + [e.amount for e in (*invoice.allowances, *invoice.charges)]
    numbers += [value for tax in invoice.taxes for value in (tax.base, tax.rate, tax.amount)]
    for line in invoice.lines:
        numbers += [getattr(line, name) for name in _LINE_AMOUNTS]
        price = (line.unit_price or 0) / (line.price_base or 1)
        numbers += [price, price * (line.quantity or 0), (line.net or 0) / (line.quantity or 1)]
    return all(value is None or abs(value) < LIMIT for value in numbers)


_PLAIN = {"kind", "number", "currency", "ibans", "order_ref", "refers_to", "note", "source", "reading", "doubts"}
_AMOUNTS = ("lines_total", "net_total", "vat_total", "gross_total", "prepaid", "rounding", "withheld", "payable", "printed_total")
_LINE_AMOUNTS = {"quantity", "unit_price", "price_base", "list_price", "discount", "charge", "net", "vat_rate"}


def _amount(value: object) -> Decimal | None:
    return None if value is None else Decimal(str(value))


def _day(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None
