"""Scans and photos read on this computer, without sending them anywhere and without paying for each page.

The writing is copied twice, at two widths. What is copied is believed only when the sums of the invoice prove it. What sums cannot prove (number, dates,
supplier, account) is believed when the two copies agree; otherwise the invoice waits for a person, who is told where to look.
"""

from __future__ import annotations

import json
import re
import subprocess  # noqa: S404 - runs our own reader, never the uploaded file
import sys
from importlib.util import find_spec
from pathlib import Path

from ..matching import plain, same_company, tax_id
from ..model import TO_CONFIRM, VERIFIED, Invoice, ReadError, possible
from .pdf import find_dates, has_company_form, read_text

MAX_PAGES = 40  # of one file: a pile of invoices scanned in one go
START, PER_PAGE = 60, 25  # seconds before giving up
Copies = list[tuple[str, str]]  # what is written on each page, copied twice


def folder() -> Path | None:
    """Where the networks are, when the part that reads scans is installed."""
    spec = find_spec("rapidocr")
    if spec is None or not spec.submodule_search_locations or not all(find_spec(name) for name in ("onnxruntime", "numpy", "PIL", "pypdfium2")):
        return None
    models = Path(spec.submodule_search_locations[0]) / "models"
    return models if models.is_dir() else None


def copy(data: bytes, kind: str, pages: int = 1, threads: int = 2) -> Copies:
    """The writing of a scan or a photo, page after page. A separate process does it, so that a hostile picture can neither freeze nor fill the server."""
    order = json.dumps({"models": str(folder()), "kind": kind, "pages": MAX_PAGES, "threads": threads}).encode()
    try:
        done = subprocess.run(
            [sys.executable, "-m", "owedback.readers.ocr"], input=order + b"\n" + data, capture_output=True, timeout=START + PER_PAGE * min(pages, MAX_PAGES), check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0),
        )
    except subprocess.TimeoutExpired:
        raise ReadError("slow_scan") from None
    if done.returncode != 0 or not done.stdout:
        raise ReadError("broken_pdf" if kind == "pdf" else "broken_picture")
    return [(first, second) for first, second in json.loads(done.stdout)]


# --- what is believed ----------------------------------------------------------------------------------------------------------


def believe(pages: Copies, own: tuple[str, ...] = (), whole: bool = False) -> list[Invoice]:
    """The invoices written on the pages. `own`: names and VAT numbers of the company that receives them. `whole`: they are the pages of a single invoice."""
    texts = [first for first, _ in pages], [second for _, second in pages]
    found, chosen = _invoices(texts[0], own, whole), 0
    if any(invoice.reading != VERIFIED for _, invoice in found):
        other = _invoices(texts[1], own, whole)
        if _worth(other) > _worth(found):
            found, chosen = other, 1
    kept = []
    for where, invoice in found:
        if not invoice.lines and invoice.gross_total is None or not possible(invoice):
            continue
        doubt(invoice, *("\n".join(texts[k][page] for page in where) for k in (chosen, 1 - chosen)), own)
        kept.append(invoice)
    return kept


def _worth(found: list[tuple[range, Invoice]]) -> tuple[int, int]:
    """How much is proven: whole invoices first, then lines."""
    proven = sum(len(pages) for pages, invoice in found if invoice.reading == VERIFIED)
    return proven, sum(len(invoice.lines) for _, invoice in found if invoice.net_total is not None) - sum(len(invoice.doubts) for _, invoice in found)


def _invoices(texts: list[str], own: tuple[str, ...], single: bool) -> list[tuple[range, Invoice]]:
    """One invoice on several pages, or a pile of invoices scanned in one go: what is proven decides."""
    whole = [(range(len(texts)), read_text(texts, own))]
    if single or len(texts) == 1 or whole[0][1].reading == VERIFIED:
        return whole
    starts, last = [0], read_text(texts[:1], own).number
    for page in range(1, len(texts)):
        number = read_text(texts[page : page + 1], own).number
        if number and number != last:
            starts.append(page)
            last = number
    if len(starts) == 1:
        return whole
    pile = [(range(a, b), read_text(texts[a:b], own)) for a, b in zip(starts, [*starts[1:], len(texts)], strict=True)]
    return pile if any(invoice.reading == VERIFIED for _, invoice in pile) else whole


def doubt(invoice: Invoice, text: str, witness: str, own: tuple[str, ...] = ()) -> None:
    """Everything the sums do not prove, compared with the second copy of the page."""
    invoice.source = "scan"
    seen, dates = plain(witness).replace(" ", ""), {day for _, day in find_dates(witness, invoice.currency)}
    shown = lambda value: plain(value).replace(" ", "") in seen  # noqa: E731
    unsure = []
    name = invoice.seller.name
    if invoice.seller.vat_id and tax_id(invoice.seller.vat_id).lower() not in seen:
        invoice.seller.vat_id = ""  # better none than a wrong one: the name recognises the supplier
    if name and (not shown(name) or not (invoice.seller.vat_id or has_company_form(name)) or any(same_company(name, mine) for mine in own)):
        unsure.append("supplier")  # without a VAT number nor a company form, the first words of the page are only a guess
    if invoice.number and not re.search(rf"(?<![\w/-]){re.escape(invoice.number)}(?![\w/-])", witness):
        unsure.append("number")
    unsure += [name for name in ("issue_date", "due_date") if (day := getattr(invoice, name)) is not None and day not in dates]
    if not invoice.ibans and re.search(r"(?i)\bIBAN\b", text) and invoice.kind == "invoice":
        unsure.append("bank_account")  # one wrong digit is enough to fail the control of an IBAN
    for line in invoice.lines:
        if line.sku and not shown(line.sku):
            line.sku = ""
        if line.gtin and not shown(line.gtin):
            line.gtin = ""
    invoice.doubts += [f"unsure_{name}" for name in unsure]
    if invoice.doubts:
        invoice.reading = TO_CONFIRM
