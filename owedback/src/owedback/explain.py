"""Every problem in plain words: a title, what was seen, and what to do."""

from __future__ import annotations

from decimal import Decimal

from .codes import PROBLEMS
from .dates import show_day
from .i18n import translate
from .matching import unit_name
from .money import show_money, show_number, show_percent

TITLES = {
    "reading": "Numbers to confirm",
    "page_differs": "The page and its data disagree",
    "duplicate_number": "Already received",
    "duplicate_content": "Same delivery billed twice?",
    "wrong_buyer": "Made out to another company",
    "iban_invalid": "Account number with a mistake",
    "iban_changed": "New bank account",
    "line_math": "Wrong multiplication",
    "total_math": "The total does not match the lines",
    "vat_math": "Wrong VAT amount",
    "gross_math": "Wrong total with VAT",
    "price_over_agreed": "Above the agreed price",
    "price_up": "Price went up",
    "price_creep": "Creeping price",
    "discount_lost": "Discount missing",
    "pack_shrunk": "Smaller pack",
    "unit_changed": "Billing unit changed",
    "vat_rate_changed": "VAT rate changed",
    "quantity_unusual": "Unusual quantity",
    "duplicate_line": "Line billed twice",
    "new_charge": "New charge",
    "terms_shorter": "Less time to pay",
    "quantity_missing": "Quantity missing",
    "not_delivered": "Not delivered",
    "damaged": "Damaged goods",
    "wrong_item": "Wrong item",
    "price_quoted": "Not the quoted price",
    "not_ordered": "Not ordered",
    "other": "Other problem",
}
WHAT = {
    "page_differs": "The page says {printed}, the electronic data inside the file say {data}.",
    "duplicate_number": "This number was already received: invoice {number} of {date}.",
    "duplicate_content": "Same items, same quantities and same amounts as invoice {number} of {date}.",
    "wrong_buyer": "The invoice is made out to {buyer} ({vat_id}). This VAT number is not yours.",
    "iban_invalid": "{iban} is not a valid account number: its check digits are wrong.",
    "iban_changed": "This invoice asks you to pay {iban}. Until now you paid {known}.",
    "line_math": "Billed {billed}. Quantity × price gives {expected}.",
    "total_math": "Billed {billed}. The lines add up to {expected}.",
    "vat_math": "VAT billed: {billed}. The calculation gives {expected}.",
    "gross_math": "Total billed: {billed}. The calculation gives {expected}.",
    "price_over_agreed": "{new} instead of the {old} you agreed on ({percent}).",
    "price_up": "{new} instead of {old} on invoice {number} of {date} ({percent}).",
    "price_creep": "{new} instead of {old} on {date}: {steps} small rises, {percent} in all.",
    "discount_lost": "Your discount is {discount} points lower than on invoice {number} of {date}: {new} instead of {old}.",
    "pack_shrunk": "The pack went from {before} to {after}. At the price you paid on {date}, it should cost {old}, not {new}.",
    "unit_changed": "Billed by {new_unit}, by {old_unit} on invoice {number} of {date}. The prices cannot be compared.",
    "vat_rate_changed": "{new_rate} instead of {old_rate} on invoice {number} of {date}.",
    "quantity_unusual": "{quantity} billed. You never bought more than {most} at once.",
    "duplicate_line": "Same item, same quantity and same amount as line {line}.",
    "new_charge": "“{what}” was not on the previous invoices of this supplier.",
    "terms_shorter": "{days} days to pay. Usually you have {usual}.",
    "quantity_missing": "{part} missing.",
    "damaged": "{part} received damaged.",
    "price_quoted": "{new} billed, {old} on the quote ({percent}).",
}
TODO = {
    "reading": "Compare with the page, correct if needed, then confirm.",
    "page_differs": "Do not pay before the supplier says which one is right.",
    "duplicate_number": "Do not pay it twice. Set this invoice aside or ask for its cancellation.",
    "duplicate_content": "Check that you received this delivery twice before paying.",
    "wrong_buyer": "Ask for an invoice in your company's name, or VAT cannot be recovered.",
    "iban_invalid": "Do not pay to this account. Ask for the right one by phone.",
    "iban_changed": "Call the supplier on a number you already know, never the one on this invoice. Confirm only after that call.",
    "vat_math": "Ask for a corrected invoice.",
    "gross_math": "Ask for a corrected invoice.",
    "unit_changed": "Check the price per unit, then confirm.",
    "vat_rate_changed": "Ask the supplier which rate is right.",
    "quantity_unusual": "Compare with the delivery note.",
    "terms_shorter": "Ask the supplier to keep your usual terms.",
}
DOUBTS = {
    "no_lines": "The lines of this invoice could not be read.",
    "sum_mismatch": "The lines that were read do not add up to the printed total: one may be missing.",
    "totals_not_found": "The printed totals were not found.",
    "prices_include_vat": "The prices on this page include VAT.",
    "no_number": "The invoice number was not found.",
    "no_date": "The invoice date was not found.",
    "line_without_amount": "A line has no amount.",
    "ai_unproven": "Read by the AI, but the numbers do not add up.",
}
FILES = {
    "empty": "This file is empty.",
    "too_large": "This file is too large. The limit is 15 MB.",
    "signed_p7m": "This is a signed file (.p7m). Upload the .xml file it contains.",
    "office_file": "This is a Word or Excel file. Save it as PDF or CSV, then upload it again.",
    "picture": "This is a picture. It can only be read by the AI, which is not available here. You can type the invoice in.",
    "scanned_pdf": "This PDF is a scan: it holds a picture, no text. It can only be read by the AI, which is not available here. You can type the invoice in.",
    "unknown_format": "This is not an invoice format we can read.",
    "locked_pdf": "This PDF is protected by a password. Save a copy without password, then upload it again.",
    "broken_pdf": "This PDF is damaged and cannot be opened.",
    "slow_pdf": "This PDF took too long to read.",
    "broken_xml": "This XML file is damaged.",
    "doctype_refused": "This XML file contains instructions that invoices never need. It was refused for safety.",
    "broken_csv": "This CSV file is damaged.",
    "csv_columns": "Some columns were not found: {detail}. Needed: supplier, invoice number, description, quantity and price.",
    "no_invoice": "No invoice was found in this file.",
    "ai_failed": "The AI could not read this file. You can type the invoice in.",
}
_PRICES = {"price_up", "price_over_agreed", "price_creep", "discount_lost", "pack_shrunk", "price_quoted"}


def title(code: str, locale: str) -> str:
    return translate(TITLES.get(code, code), locale)


def file_error(code: str, detail: str, locale: str) -> str:
    text = FILES.get(code, FILES["unknown_format"])
    return translate(text, locale, detail=detail) if "{detail}" in text else translate(text, locale)


def what(code: str, facts: dict[str, str], currency: str, locale: str, quantity: Decimal | None = None, unit: str = "") -> str:
    """What was seen, with its evidence."""
    if code == "reading":
        doubts = [translate(DOUBTS[d], locale) for d in facts.get("doubts", "").split(",") if d in DOUBTS]
        return " ".join(doubts) or translate("This page was read automatically.", locale)
    extra = facts.get("what", "") if PROBLEMS[code].claim and code not in ("new_charge",) else ""
    text = WHAT.get(code, "")
    if not text:
        return extra
    unit_word = unit_name(unit)
    values: dict[str, str] = {**facts, "date": show_day(facts.get("date"), locale, short=True)}
    if code in _PRICES:
        values |= {k: show_money(Decimal(facts[k]), currency, locale, True) for k in ("old", "new")}
        values["percent"] = show_percent(Decimal(facts["percent"]), locale, True)
    for name in ("billed", "expected", "printed", "data"):
        if facts.get(name):
            values[name] = show_money(Decimal(facts[name]), currency, locale)
    if code == "discount_lost":
        values["discount"] = show_number(Decimal(facts["discount"]), locale, 0, 1)
    if code == "vat_rate_changed":
        values |= {"old_rate": show_percent(Decimal(facts["old"]), locale), "new_rate": show_percent(Decimal(facts["new"]), locale)}
    if code == "unit_changed":
        values |= {"old_unit": unit_name(facts["old"]) or translate("piece", locale), "new_unit": unit_name(facts["new"]) or translate("piece", locale)}
    if code == "quantity_unusual":
        values |= {"quantity": f"{show_number(Decimal(facts['quantity']), locale, 0, 3)} {unit_word}".strip(), "most": show_number(Decimal(facts["most"]), locale, 0, 3)}
    if facts.get("part"):
        values["part"] = f"{show_number(Decimal(facts['part']), locale, 0, 3)} {unit_word}".strip()
    if code in ("iban_changed", "iban_invalid"):
        values |= {k: spaced(facts[k]) for k in ("iban", "known") if facts.get(k)}
    if code == "new_charge" and not facts.get("what"):
        values["what"] = translate("Charge", locale)
    return f"{translate(text, locale, **values)} {extra}".strip()


def todo(code: str, locale: str) -> str:
    text = TODO.get(code)
    return translate(text, locale) if text else ""


def spaced(account: str) -> str:
    """An account number in groups of four, to be read aloud."""
    return " ".join(account[k : k + 4] for k in range(0, len(account), 4))
