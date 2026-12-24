"""Scans and photos: what is sent to the AI, what is believed of its answer, and what happens when it does not answer."""

from __future__ import annotations

import base64
import io
import time
from collections.abc import Iterator
from copy import deepcopy
from pathlib import Path

import pytest
from conftest import Visitor
from flask import Flask
from PIL import Image
from servers import Claude
from test_web import BAD_WORDS, Page

from owedback import accounts, books, db, explain, readers, samples, scans
from owedback.checks import iban_ok
from owedback.config import Config, from_environment
from owedback.model import load
from owedback.readers import ai
from owedback.web import create_app

ACCOUNT = "FR7630006000011234567890189"
PAGE = {
    "kind": "invoice", "number": "F-204", "issue_date": "2026-11-05", "due_date": "2026-12-05", "currency": "EUR", "order_number": "", "corrected_invoice": "",
    "seller": {"name": "Moulin SA", "vat_number": "FR 40 303 265 045", "email": "", "country_code": "FR"}, "buyer": {"name": "Camille Ltd", "vat_number": ""}, "accounts": ["FR76 3000 6000 0112 3456 7890 189"],
    "lines": [
        {"description": "Farine T55 25 kg", "item_code": "FT55", "quantity": 40, "unit": "sac", "unit_price": 18.00, "discount_percent": None, "amount": 720.00, "vat_rate": 5.5},
        {"description": "Beurre doux", "item_code": "3017620422003", "quantity": 10, "unit": "kg", "unit_price": 7.20, "discount_percent": 5, "amount": 68.40, "vat_rate": 5.5},
    ],
    "extras": [{"kind": "charge", "label": "Livraison", "amount": 12.00}], "vat": [{"rate": 5.5, "base": 800.40, "amount": 44.02}],
    "total_before_vat": 800.40, "total_vat": 44.02, "total_with_vat": 844.42, "already_paid": None, "prices_include_vat": False, "unsure": [],
}


def page(**changes: object) -> dict:
    """The answer of the AI for one invoice. « lines__0__amount » reaches inside."""
    copy = deepcopy(PAGE)
    for path, value in changes.items():
        *way, last = [int(p) if p.isdigit() else p for p in path.split("__")]
        place = copy
        for step in way:
            place = place[step]
        place[last] = value
    return {"invoices": [copy]}


def picture(kind: str = "JPEG", size: tuple[int, int] = (900, 1200), pages: int = 1, colour: str = "white", **more: object) -> bytes:
    """A page without any text in it."""
    out = io.BytesIO()
    sheets = [Image.new("RGB", size, colour) for _ in range(pages)]
    sheets[0].save(out, kind, **({"save_all": True, "append_images": sheets[1:]} if kind == "PDF" else {}), **more)
    return out.getvalue()


@pytest.fixture
def claude(monkeypatch: pytest.MonkeyPatch) -> Iterator[Claude]:
    monkeypatch.setattr(ai, "RETRIES", 0)
    with Claude() as claude:
        claude.pages = [page()]
        yield claude


@pytest.fixture
def config(tmp_path: Path, claude: Claude) -> Config:
    return from_environment(tmp_path / "data", url="http://localhost", scanner=False, **claude.settings)


def send(visitor: Visitor, data: bytes, name: str = "scan.pdf") -> dict:
    answer = visitor.post("/app/invoices", files=(io.BytesIO(data), name), headers={"Accept": "application/json"})
    return answer.json["results"][0]


def document(visitor: Visitor) -> dict:
    return dict(db.one(visitor.con, "SELECT * FROM documents ORDER BY id DESC LIMIT 1"))


def pages_used(visitor: Visitor) -> int:
    return db.value(visitor.con, "SELECT ai_pages FROM usage") or 0


# --- a good reading ----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("kind", "name"), [("PDF", "scan.pdf"), ("JPEG", "photo.jpg"), ("PNG", "photo.png"), ("WEBP", "photo.webp")])
def test_a_scan_is_read_in_the_background_and_proven_by_its_sums(camille: Visitor, config: Config, claude: Claude, kind: str, name: str) -> None:
    data = picture(kind)
    sent = send(camille, data, name)
    assert sent["waiting"] and not sent["invoices"] and claude.asked == []
    assert name in camille.get("/app").text and "Being read" in camille.get("/app").text
    assert camille.get("/app/files/waiting").json == {"waiting": 1}
    assert scans.read_next(config) == scans.DONE and scans.read_next(config) == scans.NOTHING
    done = camille.get(sent["state_url"]).json
    assert not done["waiting"] and done["error"] == "" and [i["number"] for i in done["invoices"]] == ["F-204"]
    row = db.one(camille.con, "SELECT * FROM invoices")
    assert (row["reading"], row["source"], row["net_total"], row["gross_total"], row["issue_date"], row["due_date"]) == ("verified", "ai", 800_400_000, 844_420_000, "2026-11-05", "2026-12-05")
    invoice = load(row["data"])
    assert invoice.ibans == [ACCOUNT] and [c.reason for c in invoice.charges] == ["Livraison"] and (invoice.lines[0].sku, invoice.lines[1].gtin) == ("FT55", "3017620422003")
    shown = camille.get(done["invoices"][0]["url"]).text
    assert "The sums prove the amounts copied from the picture" in shown and "/app/files/" in shown and "Read by AI" in shown
    assert pages_used(camille) == 1 and db.value(camille.con, "SELECT invoices FROM usage") == 1
    assert send(camille, data, name)["again"] and len(claude.asked) == 1


def test_a_scan_takes_part_in_the_checks(camille: Visitor, config: Config, claude: Claude) -> None:
    claude.pages = [page(), page(number="F-231", issue_date="2026-12-03", due_date="2027-01-02", lines__0__unit_price=19.80, lines__0__amount=792.00, total_before_vat=872.40, total_vat=47.98,
                                 total_with_vat=920.38, vat=[{"rate": 5.5, "base": 872.40, "amount": 47.98}], seller__vat_number="FR 40 303 265 046")]
    for colour in ("white", "ivory"):
        send(camille, picture(colour=colour))
        assert scans.read_next(config) == scans.DONE
    assert db.value(camille.con, "SELECT COUNT(*) FROM suppliers") == 1  # one digit of the VAT number was misread: the same supplier all the same
    last = db.value(camille.con, "SELECT MAX(id) FROM invoices")
    found = camille.shop.findings(last)
    assert found["price_up"]["amount"] == 72_000_000


def test_what_is_sent_and_what_is_not(camille: Visitor, config: Config, claude: Claude) -> None:
    camille.shop.con.execute("UPDATE workspaces SET vat_ids = 'FR99999999999'")
    data = picture("PDF", pages=2)
    send(camille, data)
    scans.read_next(config)
    (headers, body), = claude.asked
    assert headers["path"].startswith("/v1/messages") and "server-side-fallback-2026-07-01" in headers["anthropic-beta"]
    assert (body["model"], body["stream"], body["fallbacks"]) == ("model-of-the-test", True, "default")
    assert not {"thinking", "temperature", "top_p", "top_k", "tools", "metadata"} & body.keys()
    assert body["system"] == ai.RULES and body["output_config"] == {"effort": "medium", "format": {"type": "json_schema", "schema": ai.SCHEMA}}
    (message,) = body["messages"]
    assert [c["type"] for c in message["content"]] == ["document", "text"] and base64.b64decode(message["content"][0]["source"]["data"]) == data
    everything = str(body)
    assert not any(secret in everything for secret in ("Camille", "camille@example.org", "FR99999999999", "scan.pdf"))


def test_the_schema_stays_within_the_limits_of_the_service() -> None:
    unions = []

    def walk(part: dict) -> None:
        if isinstance(part.get("type"), list):
            unions.append(part)
        if part.get("type") == "object":
            assert part["additionalProperties"] is False and part["required"] == list(part["properties"])
            for inside in part["properties"].values():
                walk(inside)
        if part.get("type") == "array":
            walk(part["items"])
        assert not {"nullable", "minimum", "maximum", "minItems", "maxItems", "pattern"} & part.keys()

    walk(ai.SCHEMA)
    assert 0 < len(unions) <= 16
    assert set(ai.UNSURE) == set(explain.UNSURE)


def test_a_photo_leaves_upright_reduced_and_without_its_hidden_data(camille: Visitor, config: Config, claude: Claude) -> None:
    lying = Image.new("RGB", (4000, 3000), "white")  # what the phone stores when the page is held upright
    lying.paste("red", (0, 2000, 1000, 3000))
    details = Image.Exif()
    details[0x0112], details[0x010F] = 6, "Phone of Camille"  # turn by a quarter to look at it; the maker
    out = io.BytesIO()
    lying.save(out, "JPEG", exif=details)
    send(camille, out.getvalue(), "photo.jpg")
    scans.read_next(config)
    block = claude.asked[0][1]["messages"][0]["content"][0]
    data = base64.b64decode(block["source"]["data"])
    sent = Image.open(io.BytesIO(data))
    assert (block["type"], block["source"]["media_type"], sent.format, sent.size) == ("image", "image/jpeg", "JPEG", (1650, 2200))
    assert dict(sent.getexif()) == {} and b"Phone of Camille" not in data
    top_left, elsewhere = sent.getpixel((100, 100)), sent.getpixel((1500, 2000))
    assert top_left[0] > 200 > 60 > top_left[1] and min(elsewhere) > 240


# --- what is believed ---------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("changes", "doubts"),
    [
        ({"lines__0__quantity": 46}, ["line_math:1"]),
        ({"lines__1__amount": 86.40}, ["line_math:2", "sum_mismatch"]),
        ({"extras": []}, ["sum_mismatch"]),
        ({"total_before_vat": 860.40}, ["sum_mismatch", "total_mismatch"]),
        ({"total_with_vat": 884.42}, ["total_mismatch"]),
        ({"total_vat": 49.02}, ["total_mismatch", "vat_mismatch"]),
        ({"vat__0__rate": 20}, ["vat_mismatch"]),
        ({"lines__0__amount": None}, ["line_without_amount", "sum_mismatch"]),
        ({"total_before_vat": None, "total_with_vat": None}, ["totals_not_found"]),
        ({"prices_include_vat": True}, ["prices_include_vat"]),
        ({"lines": []}, ["no_lines"]),
        ({"number": ""}, ["no_number"]),
        ({"issue_date": "2062-11-05"}, ["no_date"]),
        ({"accounts": [ACCOUNT.replace("1234", "1334")]}, ["unsure_bank_account"]),
        ({"unsure": ["number", "due_date"]}, ["unsure_number", "unsure_due_date"]),
        ({"seller__name": "Camille Ltd."}, ["unsure_supplier"]),
        ({"seller__name": ""}, ["unsure_supplier"]),
    ],
)
def test_a_digit_read_wrong_is_never_called_proven(camille: Visitor, config: Config, claude: Claude, changes: dict, doubts: list[str]) -> None:
    claude.pages = [page(**changes)]
    send(camille, picture())
    scans.read_next(config)
    row = db.one(camille.con, "SELECT * FROM invoices")
    invoice = load(row["data"])
    assert (row["reading"], invoice.doubts) == ("to_confirm", doubts)
    assert all(iban_ok(account) for account in invoice.ibans)
    for language in ("en", "fr"):
        shown = camille.get(f"/app/invoices/{row['id']}", headers={"Accept-Language": language}).text
        assert explain.what("reading", {"doubts": ",".join(doubts)}, "EUR", "en") in shown.replace("&#39;", "'")
        assert "The sums prove the amounts" not in shown


@pytest.mark.parametrize(
    "changes",
    [
        {"lines__1__unit_price": 6.84},  # the price is printed after its discount
        {"lines__0__quantity": 40000, "lines__0__unit_price": 18.00},  # a price for 1,000 units
        {"total_vat": None}, {"total_before_vat": None}, {"already_paid": 100},
        {"vat": [], "total_vat": 0, "total_with_vat": 800.40}, {"vat": [], "total_vat": None, "total_with_vat": 800.40, "total_before_vat": None},
        {"kind": "CREDIT_NOTE"}, {"accounts": []}, {"lines__0__quantity": None}, {"lines__0__quantity": None, "lines__0__unit_price": None},
    ],
)
def test_the_ways_suppliers_print_their_amounts(changes: dict) -> None:
    raw = page(**changes)["invoices"][0]
    invoice = ai._invoice(ai.json.loads(ai.json.dumps(raw), parse_float=ai.Decimal, parse_int=ai.Decimal), ())
    assert (invoice.reading, invoice.doubts) == ("verified", [])
    assert invoice.payable == (invoice.gross_total or 0) - invoice.prepaid


def test_a_credit_note_printed_with_minus_signs() -> None:
    raw = page(kind="credit_note", extras=[], lines=[{**PAGE["lines"][0], "quantity": -2, "amount": -36.00}], vat=[{"rate": 5.5, "base": -36.00, "amount": -1.98}], total_before_vat=-36.00, total_vat=-1.98,
               total_with_vat=-37.98, corrected_invoice="F-190")["invoices"][0]
    credit = ai._invoice(ai.json.loads(ai.json.dumps(raw), parse_float=ai.Decimal, parse_int=ai.Decimal), ())
    assert (credit.kind, credit.reading, str(credit.net_total), str(credit.gross_total), credit.refers_to) == ("credit", "verified", "36.0", "37.98", ["F-190"])
    assert (str(credit.lines[0].quantity), str(credit.lines[0].net)) == ("2", "36.0")


def test_a_yen_invoice_is_rounded_to_the_yen() -> None:
    raw = page(currency="JPY", extras=[], lines=[{**PAGE["lines"][0], "quantity": 3, "unit_price": 333, "discount_percent": 10, "amount": 899}], vat=[{"rate": 10, "base": 899, "amount": 90}], total_before_vat=899,
               total_vat=90, total_with_vat=989)["invoices"][0]
    invoice = ai._invoice(ai.json.loads(ai.json.dumps(raw), parse_float=ai.Decimal, parse_int=ai.Decimal), ())
    assert (invoice.reading, invoice.doubts) == ("verified", [])


def test_other_papers_and_several_invoices_in_one_file(camille: Visitor, config: Config, claude: Claude) -> None:
    claude.pages = [{"invoices": page(kind="other")["invoices"]}, {"invoices": page()["invoices"] + page(number="F-205")["invoices"] + page(kind="Other")["invoices"]}]
    quote = send(camille, picture())
    scans.read_next(config)
    assert camille.get(quote["state_url"]).json["error"] == "No invoice was found in this file."
    two = send(camille, picture("PDF", pages=2))
    scans.read_next(config)
    assert [i["number"] for i in camille.get(two["state_url"]).json["invoices"]] == ["F-204", "F-205"]


# --- limits ----------------------------------------------------------------------------------------------------------------------


def test_the_pages_of_the_plan_are_never_passed(camille: Visitor, config: Config, claude: Claude) -> None:
    most = books.PLANS["free"]["ai_pages"]
    assert most == 5
    assert "at most" in send(camille, picture("PDF", pages=books.AI_PAGES + 1), "book.pdf")["error"]
    assert "no pages left" in send(camille, picture("PDF", pages=most + 1), "long.pdf")["error"]
    assert pages_used(camille) == 0
    assert send(camille, picture("PDF", pages=most))["waiting"] and pages_used(camille) == most  # counted before the reading, so that files sent together stay within the limit
    assert "no pages left" in send(camille, picture(), "photo.jpg")["error"]
    scans.read_next(config)
    assert len(claude.asked) == 1 and pages_used(camille) == most
    home = camille.get("/app").text
    assert "photo.jpg" in home and "Let the AI read it" in home
    refused = camille.post(f"/app/files/{document(camille)['id']}/read")
    assert "needs more than what is left" in refused.text and scans.read_next(config) == scans.NOTHING


def test_the_invoices_of_the_plan_are_never_passed(camille: Visitor, config: Config, claude: Claude) -> None:
    claude.pages = [{"invoices": [page(number=f"F-{n}")["invoices"][0] for n in range(11)]}]
    sent = send(camille, picture())
    scans.read_next(config)
    assert "no room left" in camille.get(sent["state_url"]).json["error"] and db.value(camille.con, "SELECT COUNT(*) FROM invoices") == 0


def test_a_company_can_refuse_the_ai(camille: Visitor, config: Config, claude: Claude) -> None:
    waiting = send(camille, picture())
    page_ = camille.get("/app/settings").text
    assert "Let the AI read scans and photos" in page_ and 'name="ai" value="1" checked' in page_
    camille.post("/app/settings", name="Camille Ltd", follow_days="5")
    assert camille.shop.ws["ai"] == 0
    assert scans.read_next(config) == scans.DONE
    assert "not installed here" in camille.get(waiting["state_url"]).json["error"] and pages_used(camille) == 0
    assert "not installed here" in send(camille, picture(colour="ivory"))["error"]
    assert "Let the AI read it" not in camille.get("/app").text
    assert "switched off" in camille.post(f"/app/files/{document(camille)['id']}/read").text
    camille.post("/app/settings", name="Camille Ltd", follow_days="5", ai="1")
    camille.post(f"/app/files/{document(camille)['id']}/read")
    assert claude.asked == [] and scans.read_next(config) == scans.DONE and document(camille)["status"] == "read"


def test_a_demonstration_and_an_installation_without_ai_send_nothing(app: Flask, claude: Claude, tmp_path: Path) -> None:
    visitor = Visitor(app)
    visitor.post("/demo")
    assert "not installed here" in send(visitor, picture())["error"]
    plain = Visitor(create_app(from_environment(tmp_path / "other", url="http://localhost", anthropic_key="key", scanner=False))).sign_up("Dominique")
    assert "not installed here" in send(plain, picture())["error"] and "Let the AI" not in plain.get("/app/settings").text
    assert claude.asked == []


# --- when it goes wrong -------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("mood", ["529 overloaded_error", "429 rate_limit_error", "500 api_error", "401 authentication_error", "404 not_found_error", "cut", "breaks"])
def test_a_silent_ai_is_asked_again_later(camille: Visitor, config: Config, claude: Claude, mood: str) -> None:
    claude.moods = [mood] * books.AI_TRIES
    sent = send(camille, picture())
    for _ in range(books.AI_TRIES - 1):
        assert scans.read_next(config) == scans.SILENT
    assert "asked again automatically" in camille.get("/app").text and camille.get(sent["state_url"]).json["waiting"] and pages_used(camille) == 1
    assert scans.read_next(config) == scans.DONE
    assert "did not answer" in camille.get(sent["state_url"]).json["error"] and pages_used(camille) == 0
    camille.post(f"/app/files/{document(camille)['id']}/read")
    assert scans.read_next(config) == scans.DONE and document(camille)["status"] == "read" and pages_used(camille) == 1


@pytest.mark.parametrize(("moods", "answers", "asked"), [(["refuses"], [], 1), (["too long"], [], 1), (["400 invalid_request_error"], [], 1), (["other fields"] * 2, [], 2), (["fine"] * 2, ["{not json", "[1"], 2)])
def test_an_answer_that_cannot_be_used(camille: Visitor, config: Config, claude: Claude, moods: list[str], answers: list[str], asked: int) -> None:
    claude.moods, claude.pages = moods, answers or claude.pages
    sent = send(camille, picture())
    assert scans.read_next(config) == scans.DONE and len(claude.asked) == asked
    answer = camille.get(sent["state_url"]).json
    assert "could not read this file" in answer["error"] and answer["type_url"] and pages_used(camille) == 1
    assert 'src="/app/files/' in camille.get(answer["type_url"]).text  # the photo is shown beside the fields to fill


def test_fields_that_did_not_fit_the_first_time(camille: Visitor, config: Config, claude: Claude) -> None:
    claude.moods = ["other fields"]
    send(camille, picture())
    assert scans.read_next(config) == scans.DONE and document(camille)["status"] == "read" and len(claude.asked) == 2


def test_a_mistake_of_ours_never_blocks_the_queue(camille: Visitor, config: Config, claude: Claude, monkeypatch: pytest.MonkeyPatch) -> None:
    claude.pages = [{"invoices": [{"kind": "invoice"}]}, page()]  # fields are missing
    send(camille, picture())
    send(camille, picture(colour="ivory"))
    assert [scans.read_next(config) for _ in range(3)] == [scans.DONE, scans.DONE, scans.NOTHING]
    assert [d["status"] for d in db.every(camille.con, "SELECT status FROM documents ORDER BY id")] == ["failed", "read"]


def test_photos_that_cannot_be_opened(camille: Visitor, config: Config, claude: Claude) -> None:
    sent = send(camille, picture()[:300], "photo.jpg")
    scans.read_next(config)
    assert "damaged" in camille.get(sent["state_url"]).json["error"] and claude.asked == []
    assert "JPEG" in send(camille, b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic", "photo.heic")["error"]


def test_a_restart_forgets_nothing(camille: Visitor, config: Config, claude: Claude) -> None:
    send(camille, picture())
    camille.con.execute("UPDATE documents SET status = 'reading'")  # the server stopped in the middle
    assert scans.read_next(config) == scans.NOTHING
    scans.resume(config)
    assert scans.read_next(config) == scans.DONE and document(camille)["status"] == "read"


def test_files_deleted_before_or_during_the_reading(camille: Visitor, config: Config, claude: Claude, monkeypatch: pytest.MonkeyPatch) -> None:
    send(camille, picture())
    camille.post(f"/app/files/{document(camille)['id']}/delete")
    assert scans.read_next(config) == scans.NOTHING and pages_used(camille) == 0
    send(camille, picture(colour="ivory"))
    real = ai.read

    def slow(*args: object) -> object:
        camille.post(f"/app/files/{document(camille)['id']}/delete")
        return real(*args)

    monkeypatch.setattr(ai, "read", slow)
    assert scans.read_next(config) == scans.DONE and db.value(camille.con, "SELECT COUNT(*) FROM invoices") == 0


def test_a_small_company_does_not_wait_behind_a_large_batch(app: Flask, camille: Visitor, config: Config) -> None:
    for colour in ("white", "ivory", "beige"):
        send(camille, picture(colour=colour))
    other = Visitor(app).sign_up("Dominique")
    send(other, picture())
    camille.con.execute("UPDATE documents SET status = 'reading' WHERE id = 1")
    scans.read_next(config)
    assert [d["status"] for d in db.every(camille.con, "SELECT status FROM documents ORDER BY id")] == ["reading", "waiting", "waiting", "read"]


def test_the_readers_work_by_themselves(camille: Visitor, config: Config, claude: Claude, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(scans, "PAUSES", (0.05,))
    claude.moods = ["529 overloaded_error"]
    started = scans.start(config)
    send(camille, picture())  # announced by the page: no need to wait for the next round
    limit = time.monotonic() + 10
    while document(camille)["status"] != "read" and time.monotonic() < limit:
        time.sleep(0.05)
    assert (document(camille)["status"], document(camille)["tries"]) == ("read", 1)
    for reader in started:
        reader.stop.set()
    scans.announce()
    for reader in started:
        reader.join(5)
    assert len(started) == 2 and not any(reader.is_alive() for reader in started)


# --- a second look at a PDF ------------------------------------------------------------------------------------------------------------


@pytest.fixture
def doubtful(camille: Visitor, monkeypatch: pytest.MonkeyPatch) -> int:
    """A PDF with text whose sums were not proven by the reader of this computer."""
    first = readers.read

    def unsure(content: bytes, name: str = "", own: tuple = ()) -> list:
        found = first(content, name, own)
        for invoice in found:
            invoice.reading, invoice.doubts = "to_confirm", ["sum_mismatch"]
        return found

    monkeypatch.setattr(readers, "read", unsure)
    return send(camille, samples.pdf(samples.pair()[0]), "invoice.pdf")["invoices"][0]["id"]


def test_the_ai_reads_a_pdf_only_when_asked_and_replaces_only_for_better(camille: Visitor, config: Config, claude: Claude, doubtful: int) -> None:
    shown = camille.get(f"/app/invoices/{doubtful}").text
    assert claude.asked == [] and "Let the AI read it" in shown
    claude.pages = [page(total_with_vat=900), page()]
    ask = f"/app/files/{document(camille)['id']}/read"
    camille.post(ask)
    waiting = camille.get(f"/app/invoices/{doubtful}").text
    assert "This can take a minute" in waiting and "Let the AI read it" not in waiting and "data-watch" in waiting
    before = db.value(camille.con, "SELECT data FROM invoices")
    scans.read_next(config)
    kept = camille.get(f"/app/invoices/{doubtful}").text
    assert db.value(camille.con, "SELECT data FROM invoices") == before and "The first reading was kept" in kept and "Let the AI read it" not in kept
    camille.post(ask)
    scans.read_next(config)
    row = db.one(camille.con, "SELECT * FROM invoices")
    assert (row["id"], row["number"], row["reading"], row["source"]) == (doubtful, "F-204", "verified", "ai") and pages_used(camille) == 2
    assert "already decided" in camille.post(ask).text


def test_what_a_person_confirmed_is_never_replaced(camille: Visitor, config: Config, claude: Claude, doubtful: int) -> None:
    camille.post(f"/app/files/{document(camille)['id']}/read")
    finding = camille.shop.findings(doubtful)["reading"]["id"]
    camille.post(f"/app/problems/{finding}/accept")
    before = db.value(camille.con, "SELECT data FROM invoices")
    scans.read_next(config)
    assert db.value(camille.con, "SELECT data FROM invoices") == before and document(camille)["error"] == ""


@pytest.mark.parametrize("language", ["en", "fr"])
def test_the_pages_that_speak_of_the_ai_are_well_written(app: Flask, config: Config, claude: Claude, language: str, monkeypatch: pytest.MonkeyPatch) -> None:
    visitor = Visitor(app, language).sign_up("Camille")
    claude.pages = [page(), page(lines__0__quantity=46, unsure=["number"], accounts=[]), page()]
    claude.moods = ["fine", "fine", "refuses", "529 overloaded_error"]
    for colour in ("white", "ivory", "beige", "pink", "grey"):
        send(visitor, picture(colour=colour), f"{colour}.jpg")
        if colour != "grey":
            scans.read_next(config)
    paths = ["/app", "/app/settings", "/app/invoices", "/app/invoices/1", "/app/invoices/2", "/app/settings/plan", "/app/settings/data", f"/app/invoices/new?document={3}"]
    for path in [*paths, *(f"{'/fr' if language == 'fr' else ''}/{p}" for p in ("privacy", "pricing", "developers", ""))]:
        answer = visitor.get(path, follow_redirects=True)
        assert answer.status_code == 200, path
        assert not Page(answer.text).problems, (path, Page(answer.text).problems)
        assert not [w for w in BAD_WORDS if w in answer.text], path
    home = visitor.get("/app").text
    assert all(f"{colour}.jpg" in home for colour in ("beige", "pink", "grey")) and 'data-before="2"' in home


# --- other software ------------------------------------------------------------------------------------------------------------------------


def test_scans_through_the_api(camille: Visitor, config: Config, claude: Claude) -> None:
    camille.shop.con.execute("UPDATE workspaces SET plan = 'pro'")
    key = {"Authorization": f"Bearer {accounts.new_token(camille.con, camille.shop.ws, camille.shop.user_id, 'script')}"}
    first = camille.web.post("/api/v1/invoices", data={"file": (io.BytesIO(picture()), "scan.jpg")}, headers=key)
    assert first.status_code == 202 and first.json["waiting"] and first.json["status_url"].endswith(f"/api/v1/files/{first.json['file']}")
    path = first.json["status_url"].removeprefix("http://localhost")
    assert camille.web.get(path, headers=key).json == {**first.json, "invoices": []}
    scans.read_next(config)
    done = camille.web.get(path, headers=key).json
    assert not done["waiting"] and done["invoices"][0]["number"] == "F-204"
    claude.moods = ["refuses"]
    bad = camille.web.post("/api/v1/invoices", data={"file": (io.BytesIO(picture(colour="ivory")), "scan.jpg")}, headers=key).json
    scans.read_next(config)
    answer = camille.web.get(bad["status_url"].removeprefix("http://localhost"), headers=key)
    assert answer.status_code == 200 and answer.json["error"] == "ai_failed" and answer.json["invoices"] == []
