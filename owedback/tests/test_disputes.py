"""From the question to the money."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal as D

import pytest

from owedback import books, db, disputes, samples, stats
from owedback.books import Refused
from owedback.dates import today

FLOUR = ("FAR25", "Farine T55 25 kg")


@pytest.fixture
def claim(shop):
    """A price rise of 18.00 in one invoice and 20.00 in the next, claimed together."""
    shop.invoice("F-1", "2026-09-05", (*FLOUR, 10, 18.00))
    second, third = shop.invoice("F-2", "2026-10-05", (*FLOUR, 10, 19.80)), shop.invoice("F-3", "2026-11-05", (*FLOUR, 10, 20.00))
    ids = [shop.findings(i)["price_up"]["id"] for i in (second, third)]
    return disputes.open_dispute(shop.con, shop.ws, shop.user_id, ids)


def row(shop, dispute_id):
    return disputes.dispute_row(shop.con, shop.ws, dispute_id)


def send(shop, dispute_id):
    text = disputes.message(shop.con, shop.ws, row(shop, dispute_id)).body
    disputes.mark_sent(shop.con, shop.ws, shop.user_id, dispute_id, text)
    return text


def test_nothing_is_claimed_on_a_reading_nobody_checked(shop):
    before, after = samples.pair("en")
    shop.receive(samples.pdf(before), "old.pdf")
    (doubtful,) = shop.receive(samples.pdf(replace(after, printed_total=after.totals[2] + 1)), "new.pdf").invoice_ids  # a total that does not add up
    found = shop.findings(doubtful)
    assert found["price_up"]["amount"] and "reading" in found
    supplier = books.invoice_row(shop.con, shop.ws, doubtful)["supplier_id"]
    asked = lambda: (len(disputes.claimable(shop.con, shop.ws, supplier)), stats.sums(shop.con, shop.ws)[0].to_claim, stats.suppliers(shop.con, shop.ws)[0]["to_claim"])  # noqa: E731
    assert asked() == (0, 0, None)
    with pytest.raises(Refused, match="confirm_first"):
        disputes.open_dispute(shop.con, shop.ws, shop.user_id, [found["price_up"]["id"]])
    books.accept(shop.con, shop.ws, shop.user_id, found["reading"]["id"])  # somebody compared with the page
    count, total, same = asked()
    assert count >= 2 and total > 18 and same == total * 1_000_000
    assert disputes.open_dispute(shop.con, shop.ws, shop.user_id, [shop.findings(doubtful)["price_up"]["id"]])


def test_claim_then_reminders(shop, claim):
    assert row(shop, claim)["claimed"] == 38_000_000
    message = disputes.message(shop.con, shop.ws, row(shop, claim), "en")
    assert "€38.00" in message.subject and "F-2" in message.body and "F-3" in message.body and "OWB-1" in message.body
    assert not disputes.due(shop.con, shop.ws_id), "a draft is not chased"
    send(shop, claim)
    assert row(shop, claim)["status"] == "waiting"
    assert not disputes.due(shop.con, shop.ws_id) and disputes.due(shop.con, shop.ws_id, today() + timedelta(days=8))
    assert "have not received your answer" in disputes.message(shop.con, shop.ws, row(shop, claim), "en").body
    send(shop, claim)
    assert row(shop, claim)["reminders"] == 1
    assert "Despite our reminder" in disputes.message(shop.con, shop.ws, row(shop, claim), "en").body
    disputes.promise(shop.con, shop.ws, shop.user_id, claim, "By phone")
    assert "on its way" in disputes.message(shop.con, shop.ws, row(shop, claim), "en").body


def test_credit_note_is_linked_when_it_names_the_invoice(shop, claim):
    send(shop, claim)
    shop.invoice("A-1", "2026-12-01", ("FAR25", "Avoir sur facture F-2", -1, 18), kind="credit")
    now = row(shop, claim)
    assert (now["status"], now["recovered"]) == ("waiting", 18_000_000)
    body = disputes.message(shop.con, shop.ws, now, "en").body
    assert "€20.00 is still missing" in body
    send(shop, claim)
    assert "We received part of the credit note" in disputes.message(shop.con, shop.ws, row(shop, claim), "en").body
    disputes.refund(shop.con, shop.ws, shop.user_id, claim, D(20))
    assert row(shop, claim)["status"] == "recovered"
    assert stats.sums(shop.con, shop.ws)[0].recovered == 38
    later = shop.invoice("F-4", "2026-12-05", (*FLOUR, 10, 19.80))
    assert "price_up" in shop.findings(later), "the old price stays the reference after a credit note"


def test_unrelated_credit_note_is_only_suggested(shop, claim):
    send(shop, claim)
    credit = shop.invoice("A-2", "2026-12-01", ("CAISSE", "Retour de caisses", -4, 5), kind="credit")
    assert row(shop, claim)["recovered"] == 0
    assert [c["id"] for c in disputes.credit_notes(shop.con, shop.ws, row(shop, claim))] == [credit]
    disputes.link_credit(shop.con, shop.ws, shop.user_id, claim, credit)
    assert row(shop, claim)["recovered"] == 20_000_000
    event = next(e for e in disputes.events(shop.con, claim) if e["kind"] == "credit")
    disputes.undo_credit(shop.con, shop.ws, shop.user_id, claim, event["id"])
    assert (row(shop, claim)["recovered"], row(shop, claim)["status"]) == (0, "waiting")
    assert len(disputes.credit_notes(shop.con, shop.ws, row(shop, claim))) == 1


def test_recovered_never_exceeds_the_claim(shop, claim):
    send(shop, claim)
    credit = shop.invoice("A-3", "2026-12-01", ("X", "Avoir commercial", -1, 500), kind="credit")
    disputes.link_credit(shop.con, shop.ws, shop.user_id, claim, credit)
    assert row(shop, claim)["recovered"] == row(shop, claim)["claimed"]
    with pytest.raises(Refused):
        disputes.refund(shop.con, shop.ws, shop.user_id, claim, D(1))


def test_giving_up_with_or_without_the_new_price(shop, claim):
    send(shop, claim)
    disputes.close(shop.con, shop.ws, shop.user_id, claim, "refused", accept_price=False)
    later = shop.invoice("F-4", "2026-12-05", (*FLOUR, 10, 20.00))
    found = shop.findings(later)["price_up"]
    assert db.unpack(found["facts"])["old"] == "18"
    again = disputes.open_dispute(shop.con, shop.ws, shop.user_id, [found["id"]])
    send(shop, again)
    disputes.close(shop.con, shop.ws, shop.user_id, again, "dropped", accept_price=True)
    assert not shop.findings(shop.invoice("F-5", "2026-12-15", (*FLOUR, 9, 20.00)))
    with pytest.raises(Refused, match="already_closed"):
        disputes.close(shop.con, shop.ws, shop.user_id, again, "dropped", True)


def test_a_draft_can_be_cancelled(shop, claim):
    disputes.cancel(shop.con, shop.ws, shop.user_id, claim)
    assert db.value(shop.con, "SELECT COUNT(*) FROM findings WHERE status = 'open'") == 2
    other = disputes.open_dispute(shop.con, shop.ws, shop.user_id, [db.value(shop.con, "SELECT id FROM findings LIMIT 1")])
    send(shop, other)
    with pytest.raises(Refused, match="already_sent"):
        disputes.cancel(shop.con, shop.ws, shop.user_id, other)


def test_disputed_invoices_cannot_disappear(shop, claim):
    document = db.value(shop.con, "SELECT document_id FROM invoices WHERE number = 'F-2'")
    with pytest.raises(Refused, match="in_dispute"):
        books.remove_document(shop.con, shop.ws, shop.user_id, shop.root, document)
    assert db.value(shop.con, "SELECT COUNT(*) FROM documents") == 3


def test_one_supplier_and_only_what_can_be_claimed(shop, claim):
    shop.invoice("G-1", "2026-09-05", ("X", "Sel", 100, 1.00), supplier="Sel SARL", iban="FR7630006000011234567890189")
    second = shop.invoice("G-2", "2026-10-05", ("X", "Sel", 100, 1.20), supplier="Sel SARL", iban="DE89370400440532013000")
    found = shop.findings(second)
    with pytest.raises(Refused, match="already_decided"):
        disputes.open_dispute(shop.con, shop.ws, shop.user_id, [found["iban_changed"]["id"]])
    disputes.cancel(shop.con, shop.ws, shop.user_id, claim)
    mine = db.value(shop.con, "SELECT f.id FROM findings f JOIN invoices i ON i.id = f.invoice_id WHERE i.number = 'F-2'")
    with pytest.raises(Refused, match="one_supplier"):
        disputes.open_dispute(shop.con, shop.ws, shop.user_id, [mine, found["price_up"]["id"]])
