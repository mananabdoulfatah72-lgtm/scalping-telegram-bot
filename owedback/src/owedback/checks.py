"""The checks. Pure functions: an invoice, what was seen before, and the findings with their evidence."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import Decimal
from statistics import median

from .matching import Pack, pack, plain, reference, tax_id
from .model import TO_CONFIRM, Invoice, Line
from .money import ZERO, cents, coin_of, digits, show_number
from .readers.pdf import iban_ok

HOLD, CHECK, INFO = "hold", "check", "info"
FEE = re.compile(
    r"(?i)surcharge|fuel|delivery|shipping|freight|carriage|postage|handling|admin(?:istration)?\s*(?:fee|charge)|service\s*charge|small\s*order|environment|energy\s*(?:fee|charge)"
    r"|\bfee\b|frais|participation|transport|livraison|\bport\b|gazole|carburant|zuschlag|versand|fracht|energiekosten|verpackung|toeslag|bezorg|verzend|brandstof|recargo|gastos|spese|contributo"
)


@dataclass(slots=True)
class Past:
    """One earlier purchase of the same item from the same supplier."""

    day: date
    number: str
    invoice_id: int
    quantity: Decimal
    price: Decimal
    unit: str = ""
    list_price: Decimal | None = None
    vat_rate: Decimal | None = None
    description: str = ""
    contested: bool = False  # the price is questioned, claimed or was refused: never a reference
    accepted: bool = False  # a person accepted this new price: small rises are counted from here


@dataclass(slots=True)
class Header:
    """One earlier invoice of the same supplier."""

    invoice_id: int
    number: str
    day: date | None
    total: Decimal
    kind: str = "invoice"
    content: tuple = ()


@dataclass(slots=True)
class Memory:
    """What is already known when the invoice arrives."""

    lines: dict[int, list[Past]] = field(default_factory=dict)
    agreed: dict[int, tuple[Decimal, date | None]] = field(default_factory=dict)
    headers: list[Header] = field(default_factory=list)
    ibans: set[str] = field(default_factory=set)
    terms: list[int] = field(default_factory=list)
    charges: set[str] = field(default_factory=set)
    company_ids: set[str] = field(default_factory=set)
    tolerances: dict[int, Decimal | None] = field(default_factory=dict)  # per line; None: never look at this price


@dataclass(slots=True)
class Rules:
    tolerance: Decimal = Decimal(1)  # percent
    smallest: Decimal = Decimal(1)  # currency units on the whole line
    creep: Decimal = Decimal(5)  # percent over a year
    charge_after: int = 1  # invoices seen before a charge can be called new


@dataclass(slots=True)
class Finding:
    code: str
    level: str
    line: int | None = None
    amount: Decimal | None = None  # what the supplier would have to give back, before VAT
    facts: dict[str, str] = field(default_factory=dict)


def unit_price(line: Line) -> Decimal | None:
    """The price really paid for one unit, discounts included."""
    if not line.quantity or line.net is None:
        return line.unit_price / line.price_base if line.unit_price is not None and line.price_base else None
    if line.unit_price is not None and abs(_expected(line) - line.net) > _slack(line):
        return line.unit_price / line.price_base  # the line does not multiply: trust the printed price
    return line.net / line.quantity


def discount_rate(line: Line) -> Decimal:
    """Discount in percent of the list price, 0 when none is shown."""
    paid = unit_price(line)
    listed = line.list_price
    if listed is None and line.discount and line.quantity and line.unit_price:
        listed = line.unit_price / line.price_base
    if not listed or paid is None or listed <= paid:
        return ZERO
    return (listed - paid) / listed * 100


def content(invoice: Invoice) -> tuple:
    """What was billed, whatever the number and the date: used to spot the same delivery billed twice."""
    return tuple(sorted((plain(line.sku or line.description)[:60], str(line.quantity.normalize()) if line.quantity else "", str(line.net)) for line in invoice.lines))


def _expected(line: Line) -> Decimal:
    return (line.quantity or ZERO) * (line.unit_price or ZERO) / (line.price_base or 1) - line.discount + line.charge


def _slack(line: Line, currency: str = "EUR") -> Decimal:
    """Room left for prices printed with fewer decimals than the supplier used."""
    coin = coin_of(currency)
    places = max(digits(currency), -int(line.unit_price.as_tuple().exponent)) if line.unit_price is not None else digits(currency)
    return max(2 * coin, abs(line.quantity or ZERO) * Decimal(5).scaleb(-places - 1) / (line.price_base or 1) + coin)


def multiplies(line: Line, currency: str = "EUR") -> bool:
    """Quantity x price gives the amount, or one of the three is not printed."""
    return line.quantity is None or line.unit_price is None or line.net is None or abs(line.net - _expected(line)) <= _slack(line, currency)


def check(invoice: Invoice, memory: Memory, rules: Rules | None = None) -> list[Finding]:
    """Every check, in the order a careful person would read the invoice."""
    rules = rules or Rules()
    found: list[Finding] = []
    if invoice.reading == TO_CONFIRM:
        found.append(Finding("reading", CHECK, facts={"doubts": ",".join(invoice.doubts)}))
    if invoice.printed_total is not None:
        found.append(Finding("page_differs", HOLD, facts={"printed": str(invoice.printed_total), "data": str(invoice.gross_total)}))
    twice = _already_received(invoice, memory)
    found += twice
    found += _addressee(invoice, memory)
    found += _bank(invoice, memory)
    if invoice.kind == "invoice":
        found += _arithmetic(invoice)
        if not any(f.code == "duplicate_number" for f in twice):
            for line in invoice.lines:
                found += _line(invoice, line, memory, rules)
            found += _repeated_lines(invoice)
            found += _charges(invoice, memory, rules)
        found += _terms(invoice, memory)
    return found


def verdict(findings: list[Finding]) -> str:
    levels = {f.level for f in findings}
    return HOLD if HOLD in levels else CHECK if CHECK in levels else "ok"


def _already_received(invoice: Invoice, memory: Memory) -> list[Finding]:
    total = invoice.net_total if invoice.net_total is not None else invoice.gross_total
    mine = reference(invoice.number)
    for other in memory.headers:
        if other.kind == invoice.kind and mine and reference(other.number) == mine and _same_period(invoice.issue_date, other.day):
            return [Finding("duplicate_number", HOLD, amount=total, facts=_seen(other))]
    if invoice.kind != "invoice" or not invoice.lines:
        return []
    what = content(invoice)
    same = [o for o in memory.headers if o.kind == "invoice" and o.content == what and o.day and invoice.issue_date]
    close = [o for o in same if abs((invoice.issue_date - o.day).days) <= 12]
    if not close:
        return []
    other = max(close, key=lambda o: o.day or date.min)
    days = sorted({o.day for o in same if o.day} | {invoice.issue_date})
    gaps = [(b - a).days for a, b in zip(days, days[1:], strict=False)]
    if len(gaps) >= 2 and max(gaps) - min(gaps) <= 2 and min(gaps) >= 1:
        return []  # a regular order, delivered at a steady pace
    return [Finding("duplicate_content", HOLD if other.day == invoice.issue_date else CHECK, amount=total, facts=_seen(other))]


def _same_period(a: date | None, b: date | None) -> bool:
    """Some suppliers restart their numbers every year."""
    return a is None or b is None or abs((a - b).days) < 300


def _seen(other: Header) -> dict[str, str]:
    return {"number": other.number, "date": other.day.isoformat() if other.day else "", "invoice_id": str(other.invoice_id)}


def _addressee(invoice: Invoice, memory: Memory) -> list[Finding]:
    buyer = tax_id(invoice.buyer.vat_id)
    if not buyer or not memory.company_ids or buyer in memory.company_ids:
        return []
    return [Finding("wrong_buyer", HOLD, facts={"buyer": invoice.buyer.name or buyer, "vat_id": buyer})]


def _bank(invoice: Invoice, memory: Memory) -> list[Finding]:
    found = [Finding("iban_invalid", CHECK, facts={"iban": account}) for account in invoice.ibans if not iban_ok(account)]
    fresh = [a for a in invoice.ibans if a not in memory.ibans and iban_ok(a)]
    if memory.ibans and fresh:
        known = any(a in memory.ibans for a in invoice.ibans)
        found.append(Finding("iban_changed", CHECK if known else HOLD, facts={"iban": fresh[0], "known": sorted(memory.ibans)[0]}))
    return found


def _arithmetic(invoice: Invoice) -> list[Finding]:
    """Multiplications, sums and VAT, recomputed."""
    found: list[Finding] = []
    for line in invoice.lines:
        if multiplies(line, invoice.currency) or line.net is None:
            continue
        expected = _expected(line)
        gap = line.net - expected
        found.append(
            Finding(
                "line_math", CHECK if gap > 0 else INFO, line.position, cents(gap, invoice.currency) if gap > 0 else None,
                {"billed": str(line.net), "expected": str(cents(expected, invoice.currency))},
            )
        )
    if invoice.reading == TO_CONFIRM or not invoice.lines:
        return found
    room = coin_of(invoice.currency) * (2 + Decimal("0.5") * len(invoice.lines))
    lines = sum((line.net or ZERO for line in invoice.lines), ZERO)
    net = lines + sum((c.amount for c in invoice.charges), ZERO) - sum((a.amount for a in invoice.allowances), ZERO)
    if invoice.net_total is not None and abs(net - invoice.net_total) > room:
        found.append(_sum("total_math", invoice.net_total, net))
    for tax in invoice.taxes:
        if tax.base is None or tax.rate is None or tax.amount is None:
            continue
        expected = cents(tax.base * tax.rate / 100, invoice.currency)
        if abs(tax.amount - expected) > room:
            found.append(_sum("vat_math", tax.amount, expected, rate=str(tax.rate), claim=False))
    if invoice.net_total is not None and invoice.gross_total is not None and invoice.vat_total is not None:
        expected = invoice.net_total + invoice.vat_total
        if abs(invoice.gross_total - expected) > room:
            found.append(_sum("gross_math", invoice.gross_total, expected, claim=False))
    return found


def _sum(code: str, billed: Decimal, expected: Decimal, claim: bool = True, **facts: str) -> Finding:
    gap = billed - expected
    return Finding(code, CHECK if gap > 0 else INFO, amount=gap if claim and gap > 0 else None, facts={"billed": str(billed), "expected": str(expected), **facts})


def _line(invoice: Invoice, line: Line, memory: Memory, rules: Rules) -> list[Finding]:
    price = unit_price(line)
    if price is None or price <= 0 or not line.quantity or line.quantity <= 0:
        return []
    if line.position in memory.tolerances:
        own = memory.tolerances[line.position]
        if own is None:
            return []
        rules = replace(rules, tolerance=own, creep=max(rules.creep, own))
    past = sorted((p for p in memory.lines.get(line.position, []) if p.price > 0), key=lambda p: (p.day, p.invoice_id))
    if invoice.issue_date:
        past = [p for p in past if p.day <= invoice.issue_date]
    found: list[Finding] = []
    agreed = memory.agreed.get(line.position)
    if agreed and (agreed[1] is None or invoice.issue_date is None or agreed[1] <= invoice.issue_date):
        gap = _gap(price, agreed[0], line.quantity, invoice.currency, rules)
        if gap is not None:
            found.append(Finding("price_over_agreed", CHECK, line.position, gap, {**_change(agreed[0], price), "date": agreed[1].isoformat() if agreed[1] else ""}))
    sound = [p for p in past if not p.contested]
    if not sound:
        if not found and FEE.search(line.description) and len(memory.headers) >= rules.charge_after:
            found.append(Finding("new_charge", CHECK, line.position, line.net, {"what": line.description[:120]}))
        return found
    last = sound[-1]
    if last.unit and line.unit and last.unit != line.unit:
        return [*found, Finding("unit_changed", CHECK, line.position, facts={"old": last.unit, "new": line.unit, **_origin(last)})]
    before, now = pack(last.description), pack(line.description)
    shrunk = _shrunk(before, now)
    if not found and shrunk and before and now:
        fair = last.price * now.size / before.size
        fair = cents(fair, invoice.currency) if fair >= 1 else fair.quantize(Decimal("0.0001"))
        gap = _gap(price, fair, line.quantity, invoice.currency, rules)
        if gap is not None:
            found.append(
                Finding("pack_shrunk", CHECK, line.position, gap, {**_change(fair, price), "before": before.text, "after": now.text, "paid": str(last.price), **_origin(last)})
            )
    if not found and not shrunk:
        gap = _gap(price, last.price, line.quantity, invoice.currency, rules)
        slow = _creep(invoice, line, price, sound, rules)
        if slow and (gap is None or (price - last.price) / last.price * 100 <= rules.creep):
            found += slow
        elif gap is not None:
            lost = _discount_lost(line, last)
            code = "discount_lost" if lost else "price_up"
            found.append(Finding(code, CHECK, line.position, gap, {**_change(last.price, price), **_origin(last), **({"discount": show_number(lost, "en", 0, 1)} if lost else {})}))
    if line.vat_rate is not None and last.vat_rate is not None and line.vat_rate != last.vat_rate:
        found.append(Finding("vat_rate_changed", CHECK, line.position, facts={"old": str(last.vat_rate), "new": str(line.vat_rate), **_origin(last)}))
    if len(sound) >= 4:
        most = max(p.quantity for p in sound)
        if line.quantity >= most * 5 and line.quantity - most >= 5:
            found.append(Finding("quantity_unusual", CHECK, line.position, facts={"quantity": str(line.quantity), "most": str(most)}))
    return found


def _gap(price: Decimal, reference_price: Decimal, quantity: Decimal, currency: str, rules: Rules) -> Decimal | None:
    """The overcharge on the line when it is worth a claim, else None."""
    if price <= reference_price:
        return None
    gap = cents((price - reference_price) * quantity, currency)
    rise = (price - reference_price) / reference_price * 100
    return gap if rise > rules.tolerance and gap >= rules.smallest else None


def _change(old: Decimal, new: Decimal) -> dict[str, str]:
    return {"old": str(old), "new": str(new), "percent": str(((new - old) / old * 100).quantize(Decimal("0.1")))}


def _origin(past: Past) -> dict[str, str]:
    return {"number": past.number, "date": past.day.isoformat(), "invoice_id": str(past.invoice_id)}


def _shrunk(before: Pack | None, now: Pack | None) -> bool:
    return bool(before and now and before.unit == now.unit and now.size < before.size * Decimal("0.99"))


def _discount_lost(line: Line, last: Past) -> Decimal | None:
    """The list price did not move, the discount did: percentage points lost."""
    if last.list_price is None or last.list_price <= last.price:
        return None
    listed = line.list_price if line.list_price is not None else (line.unit_price / line.price_base if line.unit_price is not None else None)
    if listed is None or abs(listed - last.list_price) > last.list_price * Decimal("0.005"):
        return None
    before = (last.list_price - last.price) / last.list_price * 100
    return before - discount_rate(line)


def _creep(invoice: Invoice, line: Line, price: Decimal, sound: list[Past], rules: Rules) -> list[Finding]:
    """Many small rises, each below the tolerance, that add up over a year."""
    if invoice.issue_date is None or len(sound) < 3:
        return []
    year = [p for p in sound if p.day >= invoice.issue_date - timedelta(days=372)]
    restart = max((k for k, p in enumerate(year) if p.accepted), default=0)
    year = year[restart:]
    if len(year) < 3:
        return []
    first = year[0]
    steps = [p.price for p in year] + [price]
    if any(b < a for a, b in zip(steps, steps[1:], strict=False)) or price == year[-1].price:
        return []
    rise = (price - first.price) / first.price * 100
    gap = cents((price - first.price) * (line.quantity or ZERO), invoice.currency)
    if rise <= rules.creep or gap < rules.smallest:
        return []
    return [Finding("price_creep", CHECK, line.position, gap, {**_change(first.price, price), **_origin(first), "steps": str(sum(1 for a, b in zip(steps, steps[1:], strict=False) if b > a))})]


def _repeated_lines(invoice: Invoice) -> list[Finding]:
    seen: dict[tuple, Line] = {}
    found = []
    for line in invoice.lines:
        if not line.net or line.net <= 0:
            continue
        key = (plain(line.sku), plain(line.description), plain(line.note), line.quantity, line.net)
        if key in seen and key[1]:
            found.append(Finding("duplicate_line", CHECK, line.position, line.net, {"line": str(seen[key].position)}))
        else:
            seen[key] = line
    return found


def charge_key(reason: str) -> str:
    return " ".join(w for w in plain(reason).split() if not any(c.isdigit() for c in w)) or "charge"


def _charges(invoice: Invoice, memory: Memory, rules: Rules) -> list[Finding]:
    if len(memory.headers) < rules.charge_after:
        return []
    return [
        Finding("new_charge", CHECK, amount=c.amount, facts={"what": c.reason[:120]})
        for c in invoice.charges
        if c.amount > 0 and charge_key(c.reason) not in memory.charges
    ]


def _terms(invoice: Invoice, memory: Memory) -> list[Finding]:
    if invoice.due_date is None or invoice.issue_date is None or len(memory.terms) < 2:
        return []
    days, usual = (invoice.due_date - invoice.issue_date).days, int(median(memory.terms))
    if days < 0 or usual - days < 5:
        return []
    return [Finding("terms_shorter", CHECK, facts={"days": str(days), "usual": str(usual)})]
