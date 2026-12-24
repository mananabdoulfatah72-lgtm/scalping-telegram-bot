"""An invoice of two pages is often two photos. Read alone, the first has no total and the second has a total that its lines do not reach. Together, they prove each other.

Photos are put together without asking when the sums prove it, or when both show the same invoice number, or the amount that one page carries to the next. A person can do it
too, and undo it.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass, field
from decimal import Decimal
from itertools import pairwise, permutations

from . import books, db
from .checks import content
from .matching import blurred, reference, same_company, tax_id
from .model import Invoice, load
from .money import ZERO
from .readers import scan
from .readers.pdf import Signs, adds_up, signs

NEAR = 12  # unproven files tried with a new one whatever they say, the closest first
FAR = 60  # those that need a sign: the number, the amount carried from page to page, or the very sum that is missing


@dataclass(slots=True)
class Part:
    """An invoice whose sums prove nothing yet, and the files it was read on, in the order of its pages."""

    files: dict[int, scan.Copies]
    invoice: Invoice
    signs: dict[int, list[Signs]] = field(init=False)
    added: Decimal = field(init=False)  # what its lines come to

    def __post_init__(self) -> None:
        read = self.invoice
        self.signs = {document_id: signs_of(pages) for document_id, pages in self.files.items()}
        self.added = sum((line.net or ZERO for line in read.lines), ZERO) + sum((x.amount for x in read.charges), ZERO) - sum((x.amount for x in read.allowances), ZERO)

    @property
    def pages(self) -> list[Signs]:
        return [sign for said in self.signs.values() for sign in said]


def signs_of(pages: scan.Copies) -> list[Signs]:
    """What either copy of each page says of its place."""
    said = []
    for one, two in (map(signs, page) for page in pages):
        place = one if one.place else two
        before, after = (one.before if one.before is not None else two.before), (one.after if one.after is not None else two.after)
        said.append(Signs(place.place, place.last, before, after, one.total or two.total))
    return said


def find(con: sqlite3.Connection, ws: sqlite3.Row, file: sqlite3.Row, pages: scan.Copies, found: list[Invoice]) -> Part | None:
    """The file just read with the others that are pages of the same invoice, or None when it stays alone."""
    if file["apart"] or len(found) != 1 or adds_up(found[0]):
        return None
    own, new, others = books.own_names(ws), Part({file["id"]: pages}, found[0]), _waiting(con, ws, file["id"])
    while True:
        for group in _groups(new, others):
            whole = _read([*group, new], own)
            if whole and adds_up(whole.invoice):
                return whole
        other = next((part for part in others if _possible([part, new]) and (_carried(part, new) or _carried(new, part) or _same_invoice(part, new))), None)
        joined = _read([other, new], own) if other else None
        if joined is None:
            return new if len(new.files) > 1 else None
        new, others = joined, [part for part in others if part is not other]


def _waiting(con: sqlite3.Connection, ws: sqlite3.Row, besides: int) -> list[Part]:
    rows = db.every(
        con, f"SELECT d.id, i.data FROM documents d JOIN invoices i ON i.document_id = d.id WHERE d.workspace_id = ? AND d.id != ? AND d.apart = 0 AND d.copies != '' "
        f"AND d.status != 'reading' AND {books.UNTOUCHED} ORDER BY ABS(d.id - ?) LIMIT ?", ws["id"], besides, besides, FAR,
    )
    parts = [Part({file["id"]: books.copies_of(file) for file in books.pages_of(con, row["id"])}, load(row["data"])) for row in rows]
    return [part for part in parts if all(part.files.values())]


def _groups(new: Part, others: list[Part]) -> Iterator[list[Part]]:
    """What can be tried with the new file: each of the others, then the few that came just before."""
    pairs = [[part] for k, part in enumerate(others) if k < NEAR or _complete(part, new) or _complete(new, part)]
    runs = [others[:n] for n in range(2, min(len(others), books.MOST_FILES - 1) + 1)]
    return (group for group in pairs + runs if _possible([*group, new]))


def _complete(one: Part, other: Part) -> bool:
    """The lines of both come to the total printed on the first."""
    return one.invoice.net_total is not None and one.added + other.added == one.invoice.net_total


def _possible(parts: list[Part]) -> bool:
    """Nothing printed says that these are not the pages of one invoice."""
    pages = [sign for part in parts for sign in part.pages]
    places = [sign for sign in pages if sign.place]
    sellers = {tax_id(part.invoice.seller.vat_id) for part in parts} - {""}
    if sum(len(part.files) for part in parts) > books.MOST_FILES or len(sellers) > 1:
        return False
    return len({s.place for s in places}) == len(places) and len({s.last for s in places}) <= 1 and all(s.last >= len(pages) for s in places)


def _carried(one: Part, other: Part) -> bool:
    """The first ends with the very amount that begins the other."""
    return not {sign.after for sign in one.pages}.isdisjoint({sign.before for sign in other.pages} - {None})


def _same_invoice(a: Part, b: Part) -> bool:
    """The same number on both, and not the same lines: two pages, not two photos of one page."""
    x, y = a.invoice, b.invoice
    if not reference(x.number) or reference(x.number) != reference(y.number) or x.issue_date and y.issue_date and x.issue_date != y.issue_date:
        return False
    if all(any(sign.total for sign in part.pages) for part in (a, b)):
        return False  # the invoice was sent again, or photographed twice
    named = [i.seller.name for i in (x, y) if i.seller.name and books.NAMING.isdisjoint(i.doubts)]
    if len(named) == 2 and not same_company(*named) and blurred(named[0]) != blurred(named[1]):
        return False
    left, right = set(content(x)), set(content(y))
    return 2 * len(left & right) < min(len(left), len(right)) if left and right else True


def _read(parts: list[Part], own: tuple[str, ...]) -> Part | None:
    """The files of these parts, read as one invoice."""
    files = {document_id: pages for part in parts for document_id, pages in part.files.items()}
    order = in_order({document_id: said for part in parts for document_id, said in part.signs.items()})
    try:
        found = scan.believe([page for document_id in order for page in files[document_id]], own, whole=True)
    except ArithmeticError:  # a number too long to be multiplied
        return None
    return Part({document_id: files[document_id] for document_id in order}, found[0]) if found else None


def in_order(said: dict[int, list[Signs]]) -> list[int]:
    """The files in the order of their pages: what is printed on them decides, then the order in which they came."""
    return list(min(permutations(sorted(said)), key=lambda order: _disorder([sign for document_id in order for sign in said[document_id]])))


def _disorder(pages: list[Signs]) -> int:
    printed = [sign.place for sign in pages if sign.place]
    whole = any(sign.last == len(pages) for sign in pages)  # no page is missing: « Page 2/3 » is the second one
    wrong = sum(a > b for a, b in pairwise(printed)) + whole * sum(sign.place not in (0, k) for k, sign in enumerate(pages, 1))
    return 2 * wrong + (pages[0].before is not None) + (pages[-1].after is not None) + any(sign.total for sign in pages[:-1])


def candidates(con: sqlite3.Connection, ws: sqlite3.Row, invoice: sqlite3.Row) -> list[sqlite3.Row]:
    """The files a person can add to this invoice: those nobody confirmed and those that could not be read."""
    if invoice["document_id"] is None or len(books.pages_of(con, invoice["document_id"])) >= books.MOST_FILES:
        return []
    return db.every(
        con, f"SELECT d.id, d.filename, i.number, i.gross_total, i.currency, s.name AS supplier FROM documents d LEFT JOIN invoices i ON i.document_id = d.id AND {books.UNTOUCHED} "
        "LEFT JOIN suppliers s ON s.id = i.supplier_id WHERE d.workspace_id = ? AND d.id != ? AND d.page_of IS NULL AND d.step != '' AND "
        f"(i.id IS NOT NULL AND d.status != 'reading' OR d.status = 'failed' AND d.error IN ({books.UNREAD})) ORDER BY ABS(d.id - ?) LIMIT 30",
        ws["id"], invoice["document_id"], invoice["document_id"],
    )
