"""Prices remembered, invoices compared, decisions kept."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal as D

import pytest
from conftest import csv_invoice

from owedback import accounts, books, db, explain, samples, stats
from owedback.books import Refused
from owedback.model import load
from owedback.money import from_micros, micros

FLOUR, YEAST = ("FAR25", "Farine T55 25 kg"), ("LEV", "Levure 1 kg")
GOOD, OTHER = "FR7630006000011234567890189", "DE89370400440532013000"


def test_price_rise_is_found_and_never_becomes_normal(shop):
    shop.invoice("F-1", "2026-09-05", (*FLOUR, 10, 18.00), (*YEAST, 4, 6.20))
    second = shop.invoice("F-2", "2026-10-05", (*FLOUR, 10, 19.80), (*YEAST, 4, 6.20))
    found = shop.findings(second)
    assert set(found) == {"price_up"}
    assert from_micros(found["price_up"]["amount"]) == D("18.00")
    assert db.unpack(found["price_up"]["facts"])["number"] == "F-1"
    third = shop.invoice("F-3", "2026-11-05", (*FLOUR, 5, 19.80))
    assert db.unpack(shop.findings(third)["price_up"]["facts"])["number"] == "F-1", "a questioned price is never the reference"


def test_accepting_a_price_makes_it_the_reference(shop):
    shop.invoice("F-1", "2026-09-05", (*FLOUR, 10, 18.00))
    second = shop.invoice("F-2", "2026-10-05", (*FLOUR, 10, 19.80))
    third = shop.invoice("F-3", "2026-11-05", (*FLOUR, 10, 19.80))
    books.accept(shop.con, shop.ws, shop.user_id, shop.findings(second)["price_up"]["id"])
    assert not shop.findings(second) and not shop.findings(third), "the later invoice is checked again"
    books.reopen(shop.con, shop.ws, shop.user_id, shop.findings(second, "accepted")["price_up"]["id"])
    assert set(shop.findings(third)) == {"price_up"}


def test_order_of_arrival_does_not_matter(shop):
    late = shop.invoice("F-3", "2026-11-05", (*FLOUR, 10, 19.80))
    assert not shop.findings(late)
    shop.invoice("F-1", "2026-09-05", (*FLOUR, 10, 18.00))
    assert db.unpack(shop.findings(late)["price_up"]["facts"])["number"] == "F-1"
    shop.invoice("F-2", "2026-10-05", (*FLOUR, 10, 18.10))
    assert db.unpack(shop.findings(late)["price_up"]["facts"])["number"] == "F-2"


def test_same_file_and_same_number(shop):
    data = csv_invoice("F-10", "2026-10-05", (*FLOUR, 10, 18.00))
    first = shop.receive(data)
    again = shop.receive(data, "copy.csv")
    assert again.again and again.invoice_ids == first.invoice_ids
    twin = shop.invoice("F 010", "2026-10-05", (*FLOUR, 10, 18.00), (*YEAST, 1, 6))
    assert set(shop.findings(twin)) == {"duplicate_number"}
    assert not shop.findings(shop.invoice("F-10", "2025-10-05", (*FLOUR, 10, 17.90))), "numbers may start again another year"


def test_duplicate_prices_are_not_a_reference(shop):
    shop.invoice("F-1", "2026-09-05", (*FLOUR, 10, 18.00))
    shop.invoice("F-2", "2026-10-05", (*FLOUR, 10, 19.80))
    shop.invoice("F2", "2026-10-05", (*FLOUR, 10, 19.80))
    assert "price_up" in shop.findings(shop.invoice("F-3", "2026-11-05", (*FLOUR, 10, 19.80)))


def test_same_delivery_billed_twice_but_not_a_regular_order(shop):
    shop.invoice("F-1", "2026-10-05", (*FLOUR, 10, 18.00))
    assert set(shop.findings(shop.invoice("F-2", "2026-10-09", (*FLOUR, 10, 18.00)))) == {"duplicate_content"}
    for k, day in enumerate(("2026-10-05", "2026-10-12", "2026-10-19", "2026-10-26")):
        last = shop.invoice(f"H-{k}", day, ("GAZ", "Location bouteille", 1, 30), supplier="Gaz SARL")
    assert not shop.findings(last), "a weekly bill is not a duplicate"


def test_new_bank_account_blocks_until_confirmed(shop):
    shop.invoice("F-1", "2026-09-05", (*FLOUR, 10, 18.00), iban=GOOD)
    second = shop.invoice("F-2", "2026-10-05", (*FLOUR, 10, 18.00), iban=OTHER)
    found = shop.findings(second)
    assert found["iban_changed"]["level"] == "hold"
    assert stats.invoices(shop.con, shop.ws_id, state="hold")[1] == 1
    books.accept(shop.con, shop.ws, shop.user_id, found["iban_changed"]["id"])
    assert not shop.findings(shop.invoice("F-3", "2026-11-05", (*FLOUR, 10, 18.00), iban=OTHER))
    assert set(shop.findings(shop.invoice("F-4", "2026-12-05", (*FLOUR, 10, 18.00), iban="FR7630006000011234567890188"))) == {"iban_invalid"}


def test_agreed_price_wins_from_its_date(shop):
    first = shop.invoice("F-1", "2026-09-05", (*FLOUR, 10, 18.00))
    item = db.value(shop.con, "SELECT item_id FROM lines WHERE invoice_id = ?", first)
    books.agree(shop.con, shop.ws, shop.user_id, item, D("17.50"), date(2026, 10, 1))
    assert not shop.findings(first)
    second = shop.invoice("F-2", "2026-10-05", (*FLOUR, 10, 18.00))
    assert from_micros(shop.findings(second)["price_over_agreed"]["amount"]) == D("5")


def test_smaller_pack_same_price(shop):
    shop.invoice("F-1", "2026-09-05", ("", "Passata 12x700g", 5, 14.40))
    second = shop.invoice("F-2", "2026-10-05", ("", "Passata 12x600g", 5, 14.40))
    found = shop.findings(second)["pack_shrunk"]
    assert from_micros(found["amount"]) == D("10.30")
    assert (db.unpack(found["facts"])["before"], db.unpack(found["facts"])["after"]) == ("12x700g", "12x600g")


def test_one_code_for_everything_is_not_one_item(shop):
    shop.invoice("F-1", "2026-09-05", ("DIVERS", "Clé de service", 1, 12))
    assert not shop.findings(shop.invoice("F-2", "2026-10-05", ("DIVERS", "Remplacement moteur four", 1, 480)))


def test_watching_an_item_less_or_not_at_all(shop):
    first = shop.invoice("F-1", "2026-09-05", ("TOM", "Tomates", 20, 2.00))
    second = shop.invoice("F-2", "2026-10-05", ("TOM", "Tomates", 20, 2.30))
    item = db.value(shop.con, "SELECT item_id FROM lines WHERE invoice_id = ?", first)
    assert "price_up" in shop.findings(second)
    books.watch(shop.con, shop.ws, shop.user_id, item, D(20))
    assert not shop.findings(second)
    books.watch(shop.con, shop.ws, shop.user_id, item, None)
    assert "price_up" in shop.findings(second)
    books.watch(shop.con, shop.ws, shop.user_id, item, D(-1))
    assert not shop.findings(shop.invoice("F-3", "2026-11-05", ("TOM", "Tomates", 20, 9.00)))


def test_new_charge_and_shorter_terms(shop):
    for k, day, due in ((1, "2026-08-05", "2026-09-04"), (2, "2026-09-05", "2026-10-05"), (3, "2026-10-05", "2026-11-04")):
        shop.invoice(f"F-{k}", day, (*FLOUR, 10, 18.00), due=due)
    last = shop.invoice("F-4", "2026-11-05", (*FLOUR, 10, 18.00), ("", "Fuel surcharge", 1, 6.50), due="2026-11-19")
    assert set(shop.findings(last)) == {"new_charge", "terms_shorter"}
    after = shop.invoice("F-5", "2026-12-05", (*FLOUR, 11, 18.00), ("", "Fuel surcharge", 1, 6.50), due="2027-01-04")
    assert set(shop.findings(after)) == {"new_charge"}, "still questioned as long as nobody accepted it"


def test_problems_reported_by_a_person(shop):
    invoice = shop.invoice("F-1", "2026-09-05", (*FLOUR, 10, 18.00))
    say = lambda *a, **k: books.report(shop.con, shop.ws, shop.user_id, invoice, *a, **k)  # noqa: E731
    say("quantity_missing", 1, part=D(2))
    say("price_quoted", 1, price=D("16.50"))
    say("other", what="The box was open")
    found = shop.findings(invoice)
    assert (from_micros(found["quantity_missing"]["amount"]), from_micros(found["price_quoted"]["amount"]), found["other"]["amount"]) == (D(36), D(15), None)
    for bad in (("quantity_missing", 1, {"part": D(11)}), ("price_quoted", 1, {"price": D(19)}), ("other", None, {}), ("damaged", 7, {"part": D(1)})):
        with pytest.raises(Refused):
            say(bad[0], bad[1], **bad[2])
    books.recheck(shop.con, shop.ws, invoice)
    assert len(shop.findings(invoice)) == 3
    books.forget(shop.con, shop.ws, shop.user_id, found["other"]["id"])
    assert len(shop.findings(invoice)) == 2


def test_a_supplier_whose_name_is_only_a_drawing_is_named_once(shop):
    """The page shows a logo and a VAT number, no name."""
    def page(number: str, vat: str = "VAT FR40303265045") -> bytes:
        before = samples.pair("en")[0]
        return samples.pdf(replace(before, supplier="(logo)", vat_id=vat.removeprefix("VAT "), number=number))

    first = shop.receive(page("L-1"), "1.pdf").invoice_ids[0]
    row = db.one(shop.con, "SELECT i.*, s.name, s.vat_id FROM invoices i JOIN suppliers s ON s.id = i.supplier_id WHERE i.id = ?", first)
    assert (row["reading"], row["name"], row["vat_id"]) == ("to_confirm", "", "FR40303265045") and "was not found" in explain.what("reading", db.unpack(shop.findings(first)["reading"]["facts"]), "EUR", "en")
    typed = load(row["data"])
    typed.seller.name = "Moulin SA"
    books.correct(shop.con, shop.ws, shop.user_id, first, typed)
    second = shop.receive(page("L-2"), "2.pdf").invoice_ids[0]
    row = db.one(shop.con, "SELECT i.*, s.name FROM invoices i JOIN suppliers s ON s.id = i.supplier_id WHERE i.id = ?", second)
    assert (row["reading"], row["name"], load(row["data"]).seller.name) == ("verified", "Moulin SA", "Moulin SA")
    # without a VAT number, two of them are never taken for the same
    others = [shop.receive(page(f"X-{k}", ""), f"x{k}.pdf").invoice_ids[0] for k in range(2)]
    assert len({db.value(shop.con, "SELECT supplier_id FROM invoices WHERE id = ?", i) for i in others}) == 2
    greek = [shop.invoice(f"G-{k}", f"2026-10-0{k}", ("A", "Oil", 1, "5"), supplier=name) for k, name in enumerate(("Ελαιώνας", "Μύλος", "ΕΛΑΙΏΝΑΣ"), 1)]
    owners = [db.value(shop.con, "SELECT supplier_id FROM invoices WHERE id = ?", i) for i in greek]
    assert owners[0] == owners[2] != owners[1]


def test_correcting_a_reading_runs_the_checks_again(shop):
    shop.invoice("F-1", "2026-09-05", (*FLOUR, 10, 18.00))
    second = shop.invoice("F-2", "2026-10-05", (*FLOUR, 10, 81.00))
    assert "price_up" in shop.findings(second)
    invoice = load(db.value(shop.con, "SELECT data FROM invoices WHERE id = ?", second))
    invoice.lines[0].unit_price, invoice.lines[0].net = D("18.00"), D("180.00")
    invoice.net_total = invoice.lines_total = D(180)
    invoice.vat_total, invoice.gross_total = D("9.90"), D("189.90")
    books.correct(shop.con, shop.ws, shop.user_id, second, invoice)
    assert not shop.findings(second)
    assert db.value(shop.con, "SELECT reading FROM invoices WHERE id = ?", second) == "confirmed"


def test_set_aside_paid_and_removed(shop):
    first = shop.receive(csv_invoice("F-1", "2026-09-05", (*FLOUR, 10, 18.00)))
    second = shop.invoice("F-2", "2026-10-05", (*FLOUR, 10, 19.80))
    books.set_aside(shop.con, shop.ws, shop.user_id, first.invoice_ids[0], True)
    assert not shop.findings(second), "nothing left to compare with"
    books.set_aside(shop.con, shop.ws, shop.user_id, first.invoice_ids[0], False)
    assert "price_up" in shop.findings(second)
    assert books.set_paid(shop.con, shop.ws, shop.user_id, [second], True) == 1
    assert stats.invoices(shop.con, shop.ws_id, unpaid=True)[1] == 1
    books.remove_document(shop.con, shop.ws, shop.user_id, shop.root, first.document_id)
    assert not shop.findings(second) and len(list(shop.root.glob("*/*"))) == 1


def test_merging_suppliers_and_items(shop):
    first = shop.invoice("F-1", "2026-09-05", ("A1", "Farine T55", 10, 18.00), supplier="Moulin SA")
    second = shop.invoice("F-2", "2026-10-05", ("B7", "Farine boulangere type 55", 10, 21.00), supplier="Grands Moulins Reunis")
    ids = [db.value(shop.con, "SELECT supplier_id FROM invoices WHERE id = ?", i) for i in (first, second)]
    assert ids[0] != ids[1]
    books.merge_suppliers(shop.con, shop.ws, shop.user_id, *ids)
    assert not shop.findings(second), "two codes: still two items"
    items = [db.value(shop.con, "SELECT item_id FROM lines WHERE invoice_id = ?", i) for i in (first, second)]
    books.merge_items(shop.con, shop.ws, shop.user_id, *items)
    assert "price_up" in shop.findings(second)
    third = shop.invoice("F-3", "2026-11-05", ("B7", "Farine boulangere type 55", 10, 21.00), supplier="GRANDS MOULINS REUNIS SARL")
    assert db.value(shop.con, "SELECT supplier_id FROM invoices WHERE id = ?", third) == ids[0]


def test_companies_never_see_each_other(shop):
    invoice = shop.invoice("F-1", "2026-09-05", (*FLOUR, 10, 18.00))
    user, ws_id = accounts.sign_up(shop.con, "other@example.org", "another good secret", "Other Ltd")
    other = accounts.company_of(shop.con, user, ws_id)
    supplier, item = db.value(shop.con, "SELECT supplier_id FROM invoices"), db.value(shop.con, "SELECT item_id FROM lines")
    for attempt in (
        lambda: books.invoice_row(shop.con, other, invoice), lambda: books.supplier_row(shop.con, other, supplier), lambda: books.item_row(shop.con, other, item),
        lambda: books.agree(shop.con, other, user, item, D(1), None), lambda: books.set_aside(shop.con, other, user, invoice, True),
        lambda: books.remove_document(shop.con, other, user, shop.root, 1), lambda: books.report(shop.con, other, user, invoice, "damaged", 1, part=D(1)),
    ):
        with pytest.raises(Refused, match="not_found"):
            attempt()
    assert books.set_paid(shop.con, other, user, [invoice], True) == 0
    assert accounts.company_of(shop.con, user, shop.ws_id) is None
    assert stats.invoices(shop.con, ws_id) == ([], 0)


def test_plan_limit(shop):
    shop.con.execute("UPDATE workspaces SET plan = 'free'")
    for k in range(10):
        shop.invoice(f"F-{k}", f"2026-10-{k + 1:02}", (*FLOUR, 10 + k, 18.00))
    with pytest.raises(Refused, match="plan_full"):
        shop.invoice("F-99", "2026-11-01", (*FLOUR, 10, 18.00))
    assert db.value(shop.con, "SELECT COUNT(*) FROM documents") == 10


def test_amounts_are_stored_exactly():
    for text in ("0.000001", "123456789.123456", "-18.10", "0"):
        assert from_micros(micros(D(text))) == D(text)
