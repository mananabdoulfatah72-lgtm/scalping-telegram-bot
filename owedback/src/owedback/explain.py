"""Every problem in plain words: a title, what was seen, and what to do."""

from __future__ import annotations

from decimal import Decimal

from .codes import PROBLEMS
from .dates import show_day
from .i18n import plural, translate
from .matching import unit_name
from .model import EXACT, TO_CONFIRM, VERIFIED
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
    "pages_missing": "Add the photo of the other page like any other file: the two are put together when their sums or their number match.",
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
    "pages_missing": "The page says that this invoice has other pages, and they are not here.",
    "no_lines": "The lines of this invoice could not be read.",
    "sum_mismatch": "The lines that were read do not add up to the printed total: one may be missing.",
    "totals_not_found": "The printed totals were not found.",
    "prices_include_vat": "The prices on this page include VAT.",
    "no_supplier": "The name of the supplier was not found.",
    "corrected_supplier": "The name of the supplier was hard to read. It comes from a correction made on another invoice.",
    "no_number": "The invoice number was not found.",
    "no_date": "The invoice date was not found.",
    "line_without_amount": "A line has no amount.",
    "total_mismatch": "The total before VAT and the VAT do not give the total.",
    "vat_mismatch": "The amounts of VAT do not match their rates.",
}
UNSURE = {
    "supplier": "the supplier", "number": "the number", "issue_date": "the date", "due_date": "the due date", "bank_account": "the account to pay", "descriptions": "the names of the items",
}
FILES = {
    "empty": "This file is empty.",
    "too_large": "This file is too large. The limit is 15 MB.",
    "signed_p7m": "This is a signed file (.p7m). Upload the .xml file it contains.",
    "office_file": "This is a Word or Excel file. Save it as PDF or CSV, then upload it again.",
    "picture": "This is a picture, and the part that reads pictures is not installed here. You can type the invoice in.",
    "heic_picture": "This photo is in the HEIC format of some phones. Save it as JPEG, then upload it again.",
    "broken_picture": "This picture is damaged or far too large. Take it again, then upload it.",
    "scanned_pdf": "This PDF is a scan: it holds a picture, no text. The part that reads pictures is not installed here. You can type the invoice in.",
    "scan_unreadable": "No invoice could be read on this picture. Take it again from above, flat and in good light, or type the invoice in.",
    "slow_scan": "This computer could not finish reading this picture. Take a smaller one, or type the invoice in.",
    "scan_too_long": "A scan can have {detail} pages at most, and this file has more. Split it, then upload it again.",
    "unknown_format": "This is not an invoice format we can read.",
    "locked_pdf": "This PDF is protected by a password. Save a copy without password, then upload it again.",
    "broken_pdf": "This PDF is damaged and cannot be opened.",
    "slow_pdf": "This PDF took too long to read.",
    "broken_xml": "This XML file is damaged.",
    "doctype_refused": "This XML file contains instructions that invoices never need. It was refused for safety.",
    "broken_csv": "This CSV file is damaged.",
    "csv_columns": "This file has no column for: {detail}. Its first row must name the columns, with one invoice line on each row below.",
    "no_invoice": "No invoice was found in this file.",
    "impossible": "An amount in this file is far too large to be real. Check the file, or type the invoice in.",
    "ai_failed": "The AI could not read this file. You can type the invoice in.",
    "ai_busy": "The AI did not answer. Ask it again later, or type the invoice in.",
    "ai_full": "The AI has no pages left in your plan this month. You can type the invoice in.",
    "ai_too_long": "The AI reads {detail} pages at most, and this file has more. Split it, or type the invoice in.",
    "ai_unproven": "The AI did not find better numbers on this page. The first reading was kept.",
    "plan_full": "Your plan has no room left this month for the invoices of this file.",
}
COLUMNS = {"supplier": "the supplier", "number": "the invoice number", "description": "the item", "quantity": "the quantity", "price": "the price"}
_PRICES = {"price_up", "price_over_agreed", "price_creep", "discount_lost", "pack_shrunk", "price_quoted"}


def title(code: str, locale: str) -> str:
    return translate(TITLES.get(code, code), locale)


def file_error(code: str, detail: str, locale: str) -> str:
    text = FILES.get(code, FILES["unknown_format"])
    if code == "csv_columns":
        detail = ", ".join(translate(COLUMNS[name], locale) for name in detail.split(", ") if name in COLUMNS)
    return translate(text, locale, detail=detail) if "{detail}" in text else translate(text, locale)


def what(code: str, facts: dict[str, str], currency: str, locale: str, quantity: Decimal | None = None, unit: str = "") -> str:
    """What was seen, with its evidence."""
    if code == "reading":
        return _doubts(facts.get("doubts", "").split(","), locale) or translate("This page was read automatically.", locale)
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


def _doubts(codes: list[str], locale: str) -> str:
    if "pages_missing" in codes:  # the rest follows from it
        codes = [code for code in codes if code not in ("no_lines", "sum_mismatch", "total_mismatch", "totals_not_found")]
    said = [translate(DOUBTS[code], locale) for code in codes if code in DOUBTS]
    lines = [code.removeprefix("line_math:") for code in codes if code.startswith("line_math:")]
    if lines:
        said.append(plural("The numbers of line {lines} do not multiply: misread, or a mistake of the supplier.", "The numbers of lines {lines} do not multiply: misread, or mistakes of the supplier.", len(lines), locale, lines=", ".join(lines)))
    hard = [translate(UNSURE[name], locale) for code in codes if (name := code.removeprefix("unsure_")) in UNSURE]
    if hard:
        said.append(translate("Hard to read: {what}.", locale, what=", ".join(hard)))
    return " ".join(said)


def todo(code: str, locale: str) -> str:
    text = TODO.get(code)
    return translate(text, locale) if text else ""


def spaced(account: str) -> str:
    """An account number in groups of four, to be read aloud."""
    return " ".join(account[k : k + 4] for k in range(0, len(account), 4))


# What the codes kept in the database are called on the pages and in the exported tables
STATES = {"hold": "Do not pay yet", "check": "To check", "disputed": "In dispute", "ok": "Nothing to report", "void": "Set aside"}
DISPUTES = {
    "draft": "To send", "waiting": "Waiting for an answer", "promised": "Credit note promised", "recovered": "Recovered", "partial": "Partly recovered", "refused": "Refused",
    "dropped": "Dropped",
}
READING = {
    EXACT: "Electronic invoice, read exactly", VERIFIED: "Printed page, read and proven by its own sums", TO_CONFIRM: "Printed page, to confirm", "confirmed": "Confirmed by a person",
}
SOURCES = {
    "ubl": "UBL e-invoice", "cii": "CII e-invoice", "facturx": "Factur-X / ZUGFeRD", "fatturapa": "FatturaPA", "csv": "CSV file", "pdf": "PDF", "scan": "Scan or photo", "ai": "Read by AI", "typed": "Typed in",
}
KINDS = {"invoice": "Invoice", "credit": "Credit note"}
FOUND = {"open": "To decide", "accepted": "Accepted", "disputed": "In dispute", "settled": "Settled"}
EVENTS = {
    "sent": "First message sent", "reminder": "Reminder sent", "promised": "Credit note promised", "note": "Note", "credit": "Credit note received", "refund": "Refund or deduction",
    "partial": "Closed, partly recovered", "refused": "Closed, refused", "dropped": "Dropped",
}
REFUSED = {
    "plan_full": "Your plan covers {limit} invoices a month and they are used. Change plan in Settings, or wait for next month.",
    "ai_off": "The AI is switched off for this company. An owner can switch it on in Settings.",
    "ai_cannot": "The AI cannot open this file.",
    "ai_full": "Your plan covers {limit} pages read by AI a month, and this file needs more than what is left. Change plan in Settings, or wait for next month.",
    "ai_too_long": "The AI reads {most} pages at most, and this file has more. Split it, or type the invoice in.",
    "too_many_pages": "An invoice can be made of {most} files at most.",
    "not_found": "This was not found. It may have been deleted.",
    "already_decided": "This was already decided. The page is now up to date.",
    "confirm_first": "Confirm the numbers of this invoice first: nothing is claimed on a reading nobody checked.",
    "unknown_problem": "Choose a problem in the list.",
    "choose_line": "Choose the line of the invoice.",
    "bad_quantity": "The quantity must be between 0 and {most}.",
    "bad_price": "This price is not possible. Enter a price above 0 and, for a quote, below the billed price.",
    "say_what": "Write a few words first.",
    "impossible": "This amount is far too large to be real.",
    "bad_amount": "This amount is not possible. It must be above 0 and at most what is still missing.",
    "in_dispute": "A dispute relies on this invoice. Cancel or close the dispute first.",
    "same_supplier": "Choose another supplier.",
    "other_supplier": "Choose another item of the same supplier.",
    "password_short": "The password needs at least 10 characters.",
    "password_weak": "This password is too easy to guess. Choose another one.",
    "bad_email": "This e-mail address is not valid.",
    "company_missing": "Enter the name of your company.",
    "email_taken": "An account already uses this address. Sign in instead.",
    "plan_companies": "Companies in your plan: {limit}. Change plan in Settings to add another.",
    "bad_login": "Wrong address or wrong password.",
    "bad_role": "Choose a role in the list.",
    "already_member": "This person is already in your team.",
    "plan_members": "Your plan covers {limit} people, invitations included. Change plan in Settings to add more.",
    "link_expired": "This link is no longer valid. Ask for a new one.",
    "other_address": "This invitation is for {email}. Sign in with that address.",
    "last_owner": "A company needs at least one owner. Give the role to somebody else first.",
    "plan_api": "Access by other software is part of the Pro and Firm plans.",
    "name_missing": "Enter a name.",
    "choose_problem": "Choose at least one problem.",
    "one_supplier": "One dispute covers one supplier and one currency.",
    "already_closed": "This dispute is already closed.",
    "not_sent": "Send the first message before this step.",
    "already_sent": "This message was already sent: the dispute can be closed, not cancelled.",
    "bad_date": "This date is not possible.",
    "not_a_match": "This credit note cannot be linked here: other supplier, other currency or already used.",
    "nothing_recovered": "Nothing was recovered yet. Choose “The supplier refused” or “I drop it”.",
    "too_many": "Too many attempts. Try again in a few minutes.",
    "signup_closed": "New accounts are closed on this installation.",
    "bad_invoice": "Some fields need a correction: {fields}.",
    "no_file": "Choose at least one file.",
    "no_choice": "Choose at least one invoice.",
    "billing_failed": "The payment service did not answer. Nothing was charged. Try again in a few minutes.",
    "no_mail": "This installation cannot send e-mails.",
    "demo_only": "Not in the demonstration. Create your own account for this.",
    "confirm_name": "Write the exact name of the company to confirm.",
    "confirm_email": "Write your e-mail address to confirm.",
    "no_agreement": "Ask for the written agreement of the business first.",
    "no_answer": "Choose the kind of business and what its owner answered.",
    "file_in_use": "{file} is open in another program. Close it, then try again: nothing was erased.",
}
ACTIONS = {
    "company_created": "Company created", "settings_changed": "Settings changed", "invited": "Invitation created", "joined": "Joined the team", "role_changed": "Role changed",
    "member_removed": "Removed from the team", "token_created": "Access token created", "token_removed": "Access token deleted", "file_read": "File read", "file_failed": "File not readable", "ai_asked": "Sent to the AI",
    "file_removed": "File deleted", "invoice_removed": "Invoice deleted", "accepted": "Accepted", "reopened": "Reopened", "reported": "Problem added", "report_removed": "Problem removed",
    "corrected": "Reading corrected", "typed": "Invoice typed in", "set_aside": "Set aside", "taken_back": "Taken back", "paid": "Marked as paid", "unpaid": "Marked as not paid",
    "suppliers_merged": "Suppliers merged", "supplier_changed": "Supplier changed", "iban_removed": "Account number forgotten", "items_merged": "Items merged", "price_agreed": "Agreed price written down",
    "price_agreement_removed": "Agreed price removed", "watch_changed": "Alert level changed", "dispute_opened": "Dispute prepared", "dispute_sent": "First message sent", "dispute_reminded": "Reminder sent",
    "dispute_promised": "Credit note promised", "dispute_money": "Money recovered", "dispute_partial": "Dispute closed, partly recovered", "dispute_refused": "Dispute closed, refused",
    "dispute_dropped": "Dispute dropped", "dispute_cancelled": "Draft cancelled", "credit_unlinked": "Credit unlinked", "exported": "Data exported", "plan_changed": "Plan changed",
}
HTTP = {
    400: "This request was not understood.",
    401: "You were signed out. Sign in again.",
    403: "You do not have access to this, or the page was open for too long. Go back, reload the page and try again.",
    404: "This page does not exist, or it was deleted.",
    405: "This action is not possible here.",
    413: "These files are too large. Send at most 64 MB at once.",
    429: "Too many attempts. Try again in a few minutes.",
}


def refused(code: str, facts: dict[str, object], locale: str) -> str:
    text = translate(REFUSED.get(code, "This action was refused."), locale)
    values = {"limit": "", "most": "", "email": "", "fields": "", **facts}
    return text.format(**values)


def http_error(code: int, locale: str) -> str:
    return translate(HTTP.get(code, "Something went wrong on our side. The problem was recorded. Try again in a moment."), locale)
