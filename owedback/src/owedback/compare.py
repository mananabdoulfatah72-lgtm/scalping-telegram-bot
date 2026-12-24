"""Two invoices of the same supplier, side by side, with nothing stored. The free tool and the front page use it."""

from __future__ import annotations

from datetime import date

from .checks import Finding, Header, Memory, Past, Rules, charge_key, check, content, discount_rate, unit_price
from .matching import alike, keys, name_key, pack, same_company, tax_id
from .model import Invoice, Line
from .money import ZERO


def compare(before: Invoice, after: Invoice) -> tuple[list[Finding], int]:
    """What changed from one invoice to the next, and how many lines were found on both."""
    pairs = _pairs(before.lines, after.lines)
    memory = Memory(
        headers=[Header(0, before.number, before.issue_date, before.net_total or before.gross_total or ZERO, before.kind, content(before))],
        ibans=set(before.ibans), charges={charge_key(c.reason) for c in before.charges},
    )
    if before.issue_date and before.due_date:
        memory.terms = [(before.due_date - before.issue_date).days] * 3
    for position, old in pairs.items():
        price = unit_price(old)
        if price is None or old.quantity is None:
            continue
        listed = old.list_price if old.list_price is not None else old.unit_price if discount_rate(old) else None
        memory.lines[position] = [Past(before.issue_date or date.min, before.number, 0, old.quantity, price, old.unit, listed, old.vat_rate, old.description)]
    found = check(after, memory, Rules())
    return [f for f in found if f.code != "quantity_unusual"], len(pairs)


def same_supplier(one: Invoice, two: Invoice) -> bool:
    """False only when both pages say who they come from and it is not the same company."""
    if one.seller.vat_id and two.seller.vat_id:
        return tax_id(one.seller.vat_id) == tax_id(two.seller.vat_id)
    return not (one.seller.name and two.seller.name) or same_company(one.seller.name, two.seller.name)


def in_order(one: Invoice, two: Invoice) -> tuple[Invoice, Invoice]:
    """The older one first, whatever order they were given in."""
    if one.issue_date and two.issue_date and one.issue_date > two.issue_date:
        return two, one
    return one, two


def _pairs(old: list[Line], new: list[Line]) -> dict[int, Line]:
    """For each new line, the same item on the older invoice."""
    left = list(old)
    found: dict[int, Line] = {}
    for test in (_same_key, _same_name_other_pack, _nearly_same_name):
        for line in new:
            if line.position in found:
                continue
            match = next((o for o in left if test(o, line)), None)
            if match is not None:
                found[line.position] = match
                left.remove(match)
    return found


def _same_key(a: Line, b: Line) -> bool:
    shared = set(keys(a)) & set(keys(b))
    return bool(shared) and (alike(a.description, b.description) >= 0.3 or any(k.startswith("g:") for k in shared))


def _same_name_other_pack(a: Line, b: Line) -> bool:
    before, now = pack(a.description), pack(b.description)
    return bool(before and now and before.unit == now.unit and name_key(a.description) == name_key(b.description))


def _nearly_same_name(a: Line, b: Line) -> bool:
    return not (a.sku and b.sku) and alike(a.description, b.description) >= 0.8
