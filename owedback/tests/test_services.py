"""Subscriptions, daily e-mails and the API, with small servers standing in for Stripe and for the mail server."""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from conftest import SAMPLES, Shop, Visitor, csv_invoice
from flask import Flask
from servers import Mail, Stripe
from test_web import Page

from owedback import accounts, db, demo, disputes, jobs, mailer
from owedback.config import Config, from_environment
from owedback.dates import now, parse
from owedback.web import create_app

BUY = 'action="/app/settings/plan"'
MONDAY = datetime(2026, 12, 7, 7, 0, tzinfo=UTC)


@pytest.fixture
def stripe() -> Iterator[Stripe]:
    with Stripe() as server:
        yield server


@pytest.fixture
def mail() -> Iterator[Mail]:
    with Mail() as server:
        yield server


def opened(tmp_path: Path, **settings: object) -> Flask:
    return create_app(from_environment(tmp_path / "data", url="http://localhost", **settings))


@pytest.fixture
def paid(tmp_path: Path, stripe: Stripe) -> Iterator[Visitor]:
    """Somebody whose application has Stripe keys."""
    app = opened(tmp_path, **stripe.settings)
    yield Visitor(app).sign_up("Camille")
    for con in app.config.get("OPEN_IN_TESTS", []):
        con.close()


def tell(who: Visitor, stripe: Stripe, kind: str, thing: dict, name: str = "evt_1") -> int:
    payload = stripe.event(kind, thing, name)
    return who.web.post("/stripe/events", data=payload, headers=stripe.sign(payload)).status_code


# --- subscriptions


def test_no_payment_button_without_a_payment_service(camille: Visitor) -> None:
    page = camille.get("/app/settings/plan").text
    assert "€19" in page and "€49" in page and BUY not in page
    assert "payment" in camille.post("/app/settings/plan", plan="pro").text and camille.shop.ws["plan"] == "free"
    assert camille.web.post("/stripe/events", data=b"{}").status_code == 400


def test_paying_opens_the_page_of_stripe_and_changes_nothing_yet(paid: Visitor, stripe: Stripe) -> None:
    ws = paid.shop.ws_id
    assert BUY in paid.get("/app/settings/plan").text
    answer = paid.post("/app/settings/plan", follow=False, plan="pro")
    assert answer.status_code == 303 and answer.location == "https://checkout.stripe.com/c/pay/cs_1"
    method, path, fields, key = stripe.calls[-1]
    assert (method, path) == ("POST", "checkout/sessions") and key.startswith(f"checkout-{ws}-pro-")
    assert fields["mode"] == "subscription" and fields["line_items[0][price]"] == "price_pro" and fields["line_items[0][quantity]"] == "1"
    assert fields["client_reference_id"] == fields["subscription_data[metadata][workspace]"] == str(ws)
    assert fields["customer_email"] == "camille@example.org" and fields["success_url"].startswith("http://localhost/app/settings/plan")
    assert paid.shop.ws["plan"] == "free"
    assert paid.get("/app/settings/plan?done=1", follow_redirects=True).status_code == 200 and paid.shop.ws["plan"] == "free"  # the address alone buys nothing
    for plan in ("free", "gold", ""):
        assert paid.post("/app/settings/plan", follow=False, plan=plan).location.startswith("/") and paid.shop.ws["plan"] == "free"


def test_a_paid_subscription_opens_the_plan(paid: Visitor, stripe: Stripe) -> None:
    ws = paid.shop.ws_id
    subscription = stripe.subscribe("pro", ws)
    session = {"id": "cs_1", "object": "checkout.session", "client_reference_id": str(ws), "subscription": subscription["id"], "customer": "cus_1"}
    assert tell(paid, stripe, "checkout.session.completed", session) == 200
    row = paid.shop.ws
    assert (row["plan"], row["plan_status"], row["plan_until"], row["stripe_customer"], row["stripe_subscription"]) == ("pro", "active", "2027-01-01", "cus_1", "sub_1")
    asked = len(stripe.calls)
    assert tell(paid, stripe, "checkout.session.completed", session) == 200 and len(stripe.calls) == asked  # the same event again does nothing
    page = paid.get("/app/settings/plan").text
    assert Page(page).problems == [] and "/settings/plan/manage" in page and "Renews on 1 Jan 2027" in page.replace("\u00a0", " ")
    assert paid.post("/app/settings/plan/manage", follow=False).location == "https://billing.stripe.com/p/session/1"
    assert paid.post("/app/settings/plan", follow=False, plan="firm").location == "https://billing.stripe.com/p/session/1"  # a change goes through the portal: never two subscriptions
    assert stripe.calls[-1][2]["customer"] == "cus_1"


def test_events_out_of_order_and_the_end_of_a_subscription(paid: Visitor, stripe: Stripe) -> None:
    ws = paid.shop.ws_id
    paid.shop.receive(csv_invoice("1", "2026-11-02", ("A", "Flour", 10, "2")))
    old = json.loads(json.dumps(stripe.subscribe("starter", ws)))
    assert tell(paid, stripe, "customer.subscription.created", old, "evt_1") == 200 and paid.shop.ws["plan"] == "starter"
    stripe.subscribe("starter", ws, ending=True)
    assert tell(paid, stripe, "customer.subscription.updated", old, "evt_2") == 200
    assert (paid.shop.ws["plan"], paid.shop.ws["plan_status"]) == ("starter", "ending")
    stripe.subscribe("starter", ws, status="past_due")
    assert tell(paid, stripe, "customer.subscription.updated", old, "evt_3") == 200 and paid.shop.ws["plan"] == "starter"  # Stripe tries the card again: nothing stops
    stripe.subscribe("starter", ws, status="canceled")
    assert tell(paid, stripe, "customer.subscription.deleted", old, "evt_5") == 200 and paid.shop.ws["plan"] == "free"
    assert tell(paid, stripe, "customer.subscription.updated", old, "evt_4") == 200 and paid.shop.ws["plan"] == "free"  # arrives late and says « active »
    assert db.value(paid.con, "SELECT COUNT(*) FROM invoices") == 1  # nothing is lost
    assert tell(paid, stripe, "invoice.paid", {"id": "in_1"}, "evt_6") == 200


@pytest.mark.parametrize("wrong", ["secret", "late", "changed", "none", "garbage"])
def test_events_that_do_not_come_from_stripe(paid: Visitor, stripe: Stripe, wrong: str) -> None:
    ws = paid.shop.ws_id
    payload = stripe.event("customer.subscription.created", stripe.subscribe("firm", ws))
    headers = {
        "secret": stripe.sign(payload, "whsec_other"), "late": stripe.sign(payload, at=int(time.time()) - 301), "changed": stripe.sign(payload + b" "), "none": {},
        "garbage": {"Stripe-Signature": "t=x,v1=,,=,v1"},
    }[wrong]
    assert paid.web.post("/stripe/events", data=payload, headers=headers).status_code == 400
    assert paid.shop.ws["plan"] == "free" and stripe.calls == []


def test_stripe_is_asked_again_when_it_did_not_answer(paid: Visitor, stripe: Stripe) -> None:
    subscription = stripe.subscribe("pro", paid.shop.ws_id)
    stripe.down = True
    assert tell(paid, stripe, "customer.subscription.created", subscription) == 503 and paid.shop.ws["plan"] == "free"
    assert "The payment service did not answer. Nothing was charged." in paid.post("/app/settings/plan", plan="pro").text
    stripe.down = False
    assert tell(paid, stripe, "customer.subscription.created", subscription) == 200 and paid.shop.ws["plan"] == "pro"


def test_the_companies_of_a_firm_follow_its_subscription(paid: Visitor, stripe: Stripe) -> None:
    first = paid.shop.ws_id
    subscription = stripe.subscribe("firm", first)
    tell(paid, stripe, "customer.subscription.created", subscription, "evt_1")
    paid.post("/app/companies", company="Client One", country="FR")
    second = paid.shop.ws_id
    assert second != first and (paid.shop.ws["plan"], paid.shop.ws["plan_status"]) == ("firm", "shared")
    stripe.subscribe("firm", first, status="canceled")
    tell(paid, stripe, "customer.subscription.deleted", subscription, "evt_2")
    assert [r["plan"] for r in db.every(paid.con, "SELECT plan FROM workspaces ORDER BY id")] == ["free", "free"]


def test_deleting_the_company_or_the_account_stops_the_subscription(paid: Visitor, stripe: Stripe) -> None:
    ws = paid.shop.ws
    tell(paid, stripe, "customer.subscription.created", stripe.subscribe("pro", ws["id"]))
    stripe.down = True
    paid.post("/app/settings/delete-company", confirm=ws["name"])  # refused: nobody keeps paying for something deleted
    assert db.value(paid.con, "SELECT COUNT(*) FROM workspaces") == 1
    stripe.down = False
    assert paid.post("/app/settings/delete-account", confirm="camille@example.org").status_code == 200
    assert stripe.calls[-1][:2] == ("DELETE", "subscriptions/sub_1") and stripe.subscriptions["sub_1"]["status"] == "canceled"
    assert db.value(paid.con, "SELECT COUNT(*) FROM workspaces") == 0


def test_a_subscription_already_stopped_does_not_prevent_deletion(paid: Visitor, stripe: Stripe) -> None:
    ws = paid.shop.ws
    tell(paid, stripe, "customer.subscription.created", stripe.subscribe("pro", ws["id"]))
    stripe.subscribe("pro", ws["id"], status="canceled")  # stopped at Stripe, and the news was lost
    assert paid.post("/app/settings/delete-company", confirm=ws["name"]).status_code == 200
    assert db.value(paid.con, "SELECT COUNT(*) FROM workspaces") == 0


# --- daily e-mail


def due_claim(shop: Shop, sent_on: str = "2026-11-10") -> int:
    """A claim sent some weeks ago, that nobody answered."""
    shop.receive(csv_invoice("1", "2026-10-02", ("A", "Flour", 100, "2")))
    late = shop.invoice("2", "2026-11-02", ("A", "Flour", 100, "2.40"))
    finding = shop.findings(late)["price_up"]
    claim = disputes.open_dispute(shop.con, shop.ws, shop.user_id, [finding["id"]])
    disputes.mark_sent(shop.con, shop.ws, shop.user_id, claim, "Dear supplier", day=parse(sent_on))
    return claim


@pytest.fixture
def writing(tmp_path: Path, mail: Mail) -> Config:
    return from_environment(tmp_path / "data", url="https://app.example", **mail.settings)


@pytest.fixture
def office(writing: Config) -> Iterator[Shop]:
    """A company with an owner whose address is confirmed."""
    db.prepare(writing.database)
    con = db.connect(writing.database)
    user_id, ws_id = accounts.sign_up(con, "camille@example.org", "correct horse battery", "Boulangerie du Port", "en", "FR")
    con.execute("UPDATE workspaces SET plan = 'pro'")
    con.execute("UPDATE users SET verified_at = ?", (now(),))
    yield Shop(con, user_id, ws_id, writing.files)
    con.close()


def test_one_e_mail_a_day_when_a_reminder_is_due(writing: Config, mail: Mail, office: Shop) -> None:
    claim = due_claim(office)
    assert jobs.run(writing, MONDAY) == 1 and jobs.run(writing, MONDAY + timedelta(hours=3)) == 0
    (to, message), = mail.received
    assert to == ["camille@example.org"] and message["Subject"] == "Boulangerie du Port: €40.00 to chase today"
    text = message.get_content()
    assert "Moulin SA" in text and f"https://app.example/app/disputes/{claim}" in text and "10 November 2026" in text and "/app/settings/account" in text
    assert "{" not in text and message["Auto-Submitted"] == "auto-generated"
    office.con.execute("UPDATE workspaces SET digest_on = '2026-12-01'")  # another day
    assert jobs.run(writing, MONDAY + timedelta(days=1)) == 1


@pytest.mark.parametrize("clock", [MONDAY.replace(hour=5), MONDAY + timedelta(days=5), MONDAY + timedelta(days=6)])
def test_no_e_mail_at_night_nor_at_the_week_end(writing: Config, mail: Mail, office: Shop, clock: datetime) -> None:
    due_claim(office)
    assert jobs.run(writing, clock) == 0 and mail.received == []


def test_no_e_mail_when_nothing_waits_or_when_it_is_not_wanted(writing: Config, mail: Mail, office: Shop) -> None:
    office.receive(csv_invoice("1", "2026-10-02", ("A", "Flour", 100, "2")))
    assert jobs.run(writing, MONDAY) == 0
    due_claim_later = office.invoice("2", "2026-11-02", ("A", "Flour", 100, "2.40"))
    disputes.open_dispute(office.con, office.ws, office.user_id, [office.findings(due_claim_later)["price_up"]["id"]])
    for change in ("UPDATE users SET digest = 0", "UPDATE users SET digest = 1, verified_at = NULL", "UPDATE members SET role = 'viewer'"):
        office.con.execute(change)
        office.con.execute("UPDATE workspaces SET digest_on = NULL")
        assert jobs.run(writing, MONDAY) == 0
    assert mail.received == []


def test_each_person_gets_their_own_language(writing: Config, mail: Mail, office: Shop) -> None:
    due_claim(office)
    link = accounts.invite(office.con, office.ws, office.user_id, "dominique@example.org", "member")
    accounts.join_new(office.con, link, "another good phrase", "Dominique", "fr")
    assert db.value(office.con, "SELECT verified_at FROM users WHERE email LIKE 'dom%'") is None  # the link may have been handed over by somebody else
    office.con.execute("UPDATE users SET verified_at = ?", (now(),))
    assert jobs.run(writing, MONDAY) == 2
    texts = {to[0]: (m["Subject"], m.get_content()) for to, m in mail.received}
    subject, text = texts["dominique@example.org"]
    assert "40,00" in subject and "à relancer" in subject and "10 novembre 2026" in text and "supplier" not in text


def test_a_mail_server_that_refuses_changes_nothing(writing: Config, mail: Mail, office: Shop) -> None:
    due_claim(office)
    mail.refusing = True
    assert jobs.run(writing, MONDAY) == 0
    assert mailer.send(replace(writing, smtp_port=1), "a@example.org", "Hello", "text") is False
    assert mailer.send(from_environment(writing.data), "a@example.org", "Hello", "text") is False
    mail.refusing = False
    assert mailer.send(writing, "a@example.org", "Two\r\nBcc: other@example.org", "text") is True  # a title can never add a recipient
    to, message = mail.received[-1]
    assert to == ["a@example.org"] and message["Bcc"] is None


def test_cleaning(writing: Config, office: Shop) -> None:
    con = office.con
    _, tried = demo.create(con, writing.files, "en")
    assert any((writing.files / str(tried)).iterdir())
    con.execute("INSERT INTO hits (key, slot, count) VALUES ('sign-in:x/600', 1, 5)")
    accounts.open_session(con, office.user_id)
    accounts.start_reset(con, "camille@example.org")
    accounts.invite(con, office.ws, office.user_id, "guest@example.org", "viewer")
    jobs.run(writing, MONDAY)
    assert [db.value(con, f"SELECT COUNT(*) FROM {t}") for t in ("sessions", "resets", "invitations", "hits")] == [1, 1, 1, 0]
    for table in ("sessions", "resets", "invitations"):
        con.execute(f"UPDATE {table} SET expires_at = '2020-01-01T00:00:00Z'")
    con.execute("UPDATE workspaces SET expires_at = '2020-01-01T00:00:00Z' WHERE id = ?", (tried,))
    jobs.run(writing, MONDAY)
    assert [db.value(con, f"SELECT COUNT(*) FROM {t}") for t in ("sessions", "resets", "invitations")] == [0, 0, 0]
    assert [r["id"] for r in db.every(con, "SELECT id FROM workspaces")] == [office.ws_id] and not (writing.files / str(tried)).exists()
    assert [r["email"] for r in db.every(con, "SELECT email FROM users")] == ["camille@example.org"]


# --- API


@pytest.fixture
def token(camille: Visitor) -> dict[str, str]:
    camille.con.execute("UPDATE workspaces SET plan = 'pro'")
    shop = camille.shop
    return {"Authorization": f"Bearer {accounts.new_token(shop.con, shop.ws, shop.user_id, 'mailbox')}"}


def test_adding_and_reading_through_the_api(camille: Visitor, token: dict[str, str]) -> None:
    def add(data: bytes, name: str, **more: object) -> object:
        return camille.web.post(f"/api/v1/invoices?filename={name}", data=data, headers=token, **more)

    first = add(csv_invoice("1", "2026-10-02", ("A", "Flour", 100, "2")), "one.csv")
    assert first.status_code == 201 and first.json["invoices"][0]["state"] == "ok" and first.json["already_received"] is False
    second = add(csv_invoice("2", "2026-11-02", ("A", "Flour", 100, "2.40")), "two.csv").json["invoices"][0]
    assert (second["state"], second["supplier"], second["number"], second["net"], second["total"]) == ("check", "Moulin SA", "2", "240.00", "253.20")
    problem, = second["problems"]
    assert (problem["code"], problem["amount"], problem["line"], problem["status"]) == ("price_up", "40.00", 1, "open") and "20" in problem["text"]
    again = add(csv_invoice("2", "2026-11-02", ("A", "Flour", 100, "2.40")), "copy.csv")
    assert again.status_code == 200 and again.json["already_received"] is True
    one = camille.web.get(f"/api/v1/invoices/{second['id']}?lang=fr", headers=token).json
    assert one["lines"] == [{"line": 1, "description": "Flour", "quantity": "100", "unit": "KGM", "price": "2.4", "amount": "240.00"}] and "hausse" in one["problems"][0]["title"].lower()
    listed = camille.web.get("/api/v1/invoices?state=check", headers=token).json
    assert listed["total"] == 1 and [i["number"] for i in listed["invoices"]] == ["2"]
    assert [i["number"] for i in camille.web.get("/api/v1/invoices?limit=1&offset=1", headers=token).json["invoices"]] == ["1"]
    form = camille.web.post("/api/v1/invoices", data={"file": ((SAMPLES / "EN16931_Einfach.ubl.xml").open("rb"), "a.xml")}, headers=token)
    assert form.status_code == 201 and form.json["invoices"][0]["supplier"] == "Lieferant GmbH"
    assert camille.web.get("/api/v1/disputes", headers=token).json == {"disputes": []}


def test_claims_through_the_api(camille: Visitor, token: dict[str, str]) -> None:
    claim = due_claim(camille.shop)
    row, = camille.web.get("/api/v1/disputes?due=1", headers=token).json["disputes"]
    assert (row["id"], row["status"], row["supplier"], row["claimed"], row["recovered"], row["sent_on"]) == (claim, "waiting", "Moulin SA", "40.00", "0.00", "2026-11-10")
    assert camille.web.get("/api/v1/invoices?state=disputed", headers=token).json["total"] == 1


def test_what_the_api_refuses(camille: Visitor, token: dict[str, str]) -> None:
    web = camille.web
    assert web.get("/api/v1/invoices").status_code == web.get("/api/v1/invoices", headers={"Authorization": "Bearer nothing"}).status_code == 401
    assert web.get("/api/v1/invoices", headers={"Authorization": f"Bearer {'x' * 43}"}).json["error"]
    empty, scan, words = (web.post(f"/api/v1/invoices?filename={n}", data=d, headers=token) for n, d in (("a.pdf", b""), ("a.png", b"\x89PNG\r\n\x1a\nxx"), ("a.txt", b"hello")))
    assert [r.status_code for r in (empty, scan, words)] == [400, 422, 422] and scan.json["error"] == "picture" and words.json["message"]
    assert web.get("/api/v1/invoices?state=lost", headers=token).status_code == 400 and web.get("/api/v1/invoices/999", headers=token).status_code == 404
    assert web.get("/api/v1/nothing", headers=token).status_code == 404 and web.delete("/api/v1/invoices", headers=token).status_code == 405
    row = db.one(camille.con, "SELECT id FROM api_tokens")
    camille.post(f"/app/settings/access/{row['id']}/delete")
    assert web.get("/api/v1/invoices", headers=token).status_code == 401


def test_the_api_needs_its_plan_and_keeps_its_pace(camille: Visitor, token: dict[str, str]) -> None:
    answers = [camille.web.get("/api/v1/disputes", headers=token).status_code for _ in range(121)]
    assert answers[:119] == [200] * 119 and answers[-1] == 429
    camille.con.execute("UPDATE workspaces SET plan = 'free'")
    camille.con.execute("DELETE FROM hits")
    assert camille.web.get("/api/v1/disputes", headers=token).status_code == 401
