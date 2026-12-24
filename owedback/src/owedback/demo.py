"""A fictitious company with nine months of invoices, dated from today, entered through the real reader and the real checks."""

from __future__ import annotations

import secrets
import sqlite3
from collections.abc import Iterator
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal as D
from pathlib import Path

from . import accounts, books, db, disputes, samples
from .dates import later, today
from .samples import FOOD, Sale, Sample, seller

HOURS = 24
MILL_IBAN, POWER_IBAN, POWER_NEW_IBAN = "FR7630006000011234567890189", "DE89370400440532013000", "NL91ABNA0417164300"


def create(con: sqlite3.Connection, root: Path, locale: str) -> tuple[int, int]:
    """A person and a company that disappear after a day."""
    user_id, ws_id = accounts.sign_up(
        con, f"{secrets.token_hex(8)}@demo.invalid", secrets.token_urlsafe(24), samples.BUYER[locale if locale in samples.BUYER else "en"][0], locale, "FR"
    )
    con.execute(
        "UPDATE workspaces SET is_demo = 1, plan = 'pro', plan_status = 'demo', expires_at = ?, vat_ids = ?, signature = ? WHERE id = ?",
        (later(hours=HOURS), samples.BUYER_VAT, "Camille Martin", ws_id),
    )
    fill(con, accounts.company_of(con, user_id, ws_id), user_id, root, locale)
    return user_id, ws_id


def fill(con: sqlite3.Connection, ws: sqlite3.Row, user_id: int, root: Path, locale: str) -> None:
    language = "fr" if locale == "fr" else "en"

    def put(sample: Sample, form: str = "xml") -> int:
        data = samples.pdf(sample) if form == "pdf" else samples.ubl(sample)
        got = books.receive(con, ws, user_id, root, f"{sample.number}.{form}", data, source="sample")
        disputes.match_credits(con, ws, user_id, got.invoice_ids)
        return got.invoice_ids[0]

    def finding(invoice_id: int, code: str) -> int:
        return db.value(con, "SELECT id FROM findings WHERE invoice_id = ? AND code = ? AND status = 'open'", invoice_id, code)

    def send(dispute_id: int, day: date) -> None:
        row = disputes.dispute_row(con, ws, dispute_id)
        disputes.mark_sent(con, ws, user_id, dispute_id, disputes.message(con, ws, row).body, day=day)

    ids = {key: put(sample, form) for key, sample, form in _history(language)}
    # past decisions of the fictitious company
    books.accept(con, ws, user_id, finding(ids["mill-6"], "price_up"))
    butter = disputes.open_dispute(con, ws, user_id, [finding(ids["mill-4"], "price_up")])
    send(butter, _day(4) + timedelta(days=2))
    credit = Sample(
        *seller("mill", language), f"NM-{_day(3):%y%m}-C09", _day(4) + timedelta(days=11), [Sale("BT10", samples.name("butter", language), D(3), D("6.80"), vat=FOOD)], language, credit=True,
        about=("Avoir sur la facture " if language == "fr" else "Credit for invoice ") + _number("NM", 4, 41),
    )
    put(credit, "pdf")
    con.execute("UPDATE disputes SET closed_on = ? WHERE id = ?", (credit.day.isoformat(), butter))
    prices = disputes.open_dispute(con, ws, user_id, [finding(ids["mill-1"], "price_up"), finding(ids["mill-1"], "pack_shrunk")])
    send(prices, today() - timedelta(days=9))
    boxes = books.report(con, ws, user_id, ids["pack-1"], "quantity_missing", 2, part=D(2))
    missing = disputes.open_dispute(con, ws, user_id, [boxes])
    send(missing, today() - timedelta(days=5))
    disputes.promise(con, ws, user_id, missing, "Par téléphone : l'avoir part cette semaine." if language == "fr" else "By phone: the credit note leaves this week.")
    old = [r["id"] for r in db.every(con, "SELECT id FROM invoices WHERE workspace_id = ? AND kind = 'invoice' AND issue_date < ?", ws["id"], (today() - timedelta(days=40)).isoformat())]
    books.set_paid(con, ws, user_id, old, True)


def _day(count: int, shift: int = 0) -> date:
    """A day of the month, `count` months ago, at the same distance from today."""
    return today() - timedelta(days=30 * count + 6 + shift)


def _number(letters: str, count: int, number: int) -> str:
    return f"{letters}-{_day(count):%y%m}-{number:03}"


def _history(language: str) -> Iterator[tuple[str, Sample, str]]:
    say = lambda key, **values: samples.name(key, language, **values)  # noqa: E731
    mail = "compta@nordval.example" if language == "fr" else "accounts@northfield-mill.example"
    for k in range(8, -1, -1):
        flour = D("17.60") if k > 6 else D("18.00") if k > 1 else D("19.80")
        butter, size = D("74.80") if k == 4 else D("68.00"), 640 if k <= 1 else 700
        sales = [
            Sale("FL25", say("flour"), D(10 + k % 3), flour, vat=FOOD), Sale("BT10", say("butter"), D(3), butter, vat=FOOD),
            Sale("PS12", say("passata", size=size), D(5 + k % 2), D("14.40"), vat=FOOD), Sale("YS01", say("yeast"), D(4), D("6.20"), vat=FOOD),
        ]
        yield f"mill-{k}", Sample(*seller("mill", language), _number("NM", k, 41), _day(k), sales, language, MILL_IBAN, email=mail), "xml"
    for k in range(8, -1, -1):
        cola = D("14.10") + D("0.13") * (8 - k)
        sales = [Sale("CO33", say("cola"), D(12 + k % 4), cola, vat=FOOD), Sale("WA50", say("water"), D(10), D("6.90"), vat=FOOD), Sale("OJ06", say("juice"), D(4), D("11.60"), vat=FOOD)]
        order = Sample(*seller("drinks", language), _number("HD", k, 388), _day(k, 4), sales, language, email="compta@haldene.example" if language == "fr" else "billing@halden-drinks.example")
        yield f"drinks-{k}", order, "xml"
        if k == 1:
            yield "drinks-twice", replace(order), "pdf"
    for k in range(5, -1, -1):
        sales = [Sale("BG1K", say("bags"), D(4), D("46.00"), discount=D(5) if k == 0 else D(10)), Sale("CB10", say("boxes"), D(6), D("21.50")), Sale("FF30", say("film"), D(2 + k % 2), D("9.80"))]
        if k == 0:
            sales.append(Sale("ENV", say("green"), D(1), D("9.50")))
        yield f"pack-{k}", Sample(*seller("pack", language), _number("BP", k, 117), _day(k, 2), sales, language, email="contact@briskel.example" if language == "fr" else "hello@brisk-packaging.example"), "xml"
    for k in range(4, -1, -1):
        sales = [Sale("", say("power"), D(1), D("264.00"))]
        yield f"power-{k}", Sample(*seller("power", language), _number("LP", k, 902), _day(k, 1), sales, language, POWER_NEW_IBAN if k == 0 else POWER_IBAN), "xml"
    sales = [Sale("CR-24", say("service"), D(1), D("180.00")), Sale("SEAL", say("seal"), D(2), D("34.50"))]
    yield "cold", Sample(*seller("cold", language), _number("CS", 0, 55), _day(0, -3), sales, language, printed_total=D("321.00")), "pdf"
