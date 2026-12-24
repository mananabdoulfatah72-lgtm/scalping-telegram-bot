"""The pages, used like a browser does. The most important promise first: a company never sees another one."""

from __future__ import annotations

import html
import io
import re
import zipfile
from collections import Counter
from html.parser import HTMLParser

import pytest
from conftest import Visitor, csv_invoice
from flask import Flask

from owedback import accounts, db, demo, samples

A = csv_invoice("F-1", "2026-10-05", ("FL25", "Bread flour 25 kg", 10, "18.00"), ("BT10", "Butter 10 kg", 3, "71.50"))
B = csv_invoice("F-2", "2026-11-05", ("FL25", "Bread flour 25 kg", 10, "19.80"), ("BT10", "Butter 10 kg", 3, "71.50"))
PEOPLE = {"save_account", "save_password", "confirm_again", "delete_account", "switch_company"}  # what concerns the person, whatever the role
OWNERS = {"save_company", "save_rules", "invite", "change_role", "drop_invitation", "new_token", "drop_token", "buy", "manage", "delete_company", "add_company"}


def file(data: bytes, name: str = "invoice.csv") -> tuple:
    return io.BytesIO(data), name


def filled(visitor: Visitor) -> dict[str, int]:
    """A company with something of everything, and one identifier of each kind."""
    shop = visitor.shop
    demo.fill(shop.con, _pro(shop), shop.user_id, shop.root, "en")
    accounts.new_token(shop.con, shop.ws, shop.user_id, "mailbox")
    accounts.invite(shop.con, shop.ws, shop.user_id, "somebody@example.org", "member")
    one = lambda sql: db.value(shop.con, sql, shop.ws_id)  # noqa: E731
    return {
        "invoice_id": one("SELECT MAX(id) FROM invoices WHERE workspace_id = ?"), "document_id": one("SELECT MAX(id) FROM documents WHERE workspace_id = ?"),
        "dispute_id": one("SELECT MAX(id) FROM disputes WHERE workspace_id = ? AND status = 'waiting'"), "supplier_id": one("SELECT MIN(id) FROM suppliers WHERE workspace_id = ?"),
        "item_id": one("SELECT MIN(i.id) FROM items i JOIN suppliers s ON s.id = i.supplier_id WHERE s.workspace_id = ?"),
        "finding_id": one("SELECT MAX(f.id) FROM findings f JOIN invoices i ON i.id = f.invoice_id WHERE i.workspace_id = ? AND f.status = 'open'"),
        "token_id": one("SELECT MAX(id) FROM api_tokens WHERE workspace_id = ?"), "invitation_id": one("SELECT MAX(id) FROM invitations WHERE workspace_id = ?"),
        "user_id": shop.user_id, "company_id": shop.ws_id,
    }


def _pro(shop: object) -> object:
    shop.con.execute("UPDATE workspaces SET plan = 'firm' WHERE id = ?", (shop.ws_id,))
    return shop.ws


def addresses(app: Flask, ids: dict[str, int], method: str, start: str = "/app") -> list[tuple[str, str]]:
    """Every address of the application that accepts this method, with these identifiers."""
    found = []
    for rule in app.url_map.iter_rules():
        if not str(rule).startswith(start) or method not in rule.methods:
            continue
        path = str(rule)
        choices = re.findall(r"<any\(([^)]*)\):[^>]+>", path)
        for choice in choices[0].split(",") if choices else [""]:
            address = re.sub(r"<any\([^)]*\):[^>]+>", choice, path)
            found.append((rule.endpoint, re.sub(r"<int:([^>]+)>", lambda m: str(ids[m[1]]), address)))
    return found


def everything_of(shop: object) -> dict[str, list[tuple]]:
    """Every row of a company, to prove that nothing moved."""
    own = "SELECT id FROM {} WHERE workspace_id = ?"
    where = dict.fromkeys(("members", "suppliers", "documents", "invoices", "disputes", "api_tokens", "invitations", "audit_log"), "workspace_id = ?")
    where |= {"workspaces": "id = ?", "lines": f"invoice_id IN ({own.format('invoices')})", "findings": f"invoice_id IN ({own.format('invoices')})", "dispute_events": f"dispute_id IN ({own.format('disputes')})"}
    where |= {t: f"supplier_id IN ({own.format('suppliers')})" for t in ("items", "supplier_ibans", "supplier_keys")}
    where |= {"agreed_prices": f"item_id IN (SELECT id FROM items WHERE supplier_id IN ({own.format('suppliers')}))"}
    return {table: [tuple(r) for r in db.every(shop.con, f"SELECT * FROM {table} WHERE {clause}", shop.ws_id)] for table, clause in where.items()}


# --- a company never sees another one ---------------------------------------------------------------------------------------


def test_no_address_shows_or_changes_another_company(app: Flask) -> None:
    other, mine = Visitor(app).sign_up("Other"), Visitor(app).sign_up("Mine")
    ids = filled(other)
    before = everything_of(other.shop)
    numbered = 0
    for method in ("GET", "POST"):
        for endpoint, path in addresses(app, ids, method):
            if "<int:" not in str(next(r for r in app.url_map.iter_rules() if r.endpoint == endpoint)):
                continue
            numbered += 1
            answer = mine.get(path) if method == "GET" else mine.post(path, follow=False, confirm="x", text="x", amount="5", price="5", name="x", day="2026-12-01", status="dropped", role="viewer", number="x", supplier="x")
            assert answer.status_code == 404, (method, path, answer.status_code, answer.text[:300])
    assert numbered >= 40
    assert everything_of(other.shop) == before


def test_numbers_of_another_company_inside_a_form(app: Flask) -> None:
    other, mine = Visitor(app).sign_up("Other"), Visitor(app).sign_up("Mine")
    theirs, ours = filled(other), filled(mine)
    before = everything_of(other.shop)
    open_finding = theirs["finding_id"]
    agreed = db.add(other.con, "agreed_prices", item_id=theirs["item_id"], price=1_000_000, valid_from="2026-01-01", note="", created_at="2026-01-01")
    before = everything_of(other.shop)
    for path, fields in [
        ("/app/payments", {"invoice": theirs["invoice_id"]}), ("/app/disputes/new", {"finding": open_finding}), (f"/app/disputes/{ours['dispute_id']}/credit", {"credit": theirs["invoice_id"]}),
        (f"/app/disputes/{ours['dispute_id']}/undo", {"event": db.value(other.con, "SELECT MAX(id) FROM dispute_events WHERE dispute_id = ?", theirs["dispute_id"])}),
        (f"/app/items/{ours['item_id']}/drop", {"agreed": agreed}), (f"/app/items/{ours['item_id']}/merge", {"other": theirs["item_id"]}), (f"/app/suppliers/{ours['supplier_id']}/merge", {"other": theirs["supplier_id"]}),
        ("/app/invoices/new", {"document": theirs["document_id"], "supplier": "Somebody", "number": "X-9", "issue_date": "2026-12-01", "line_name": "x", "line_quantity": "1", "line_price": "2"}),
    ]:
        answer = mine.post(path, follow=False, **fields)
        assert answer.status_code < 500, (path, answer.status_code)
        assert everything_of(other.shop) == before, path
    for path in (f"/app/disputes/new?supplier={theirs['supplier_id']}&finding={open_finding}", f"/app/invoices/new?document={theirs['document_id']}"):
        assert mine.get(path).status_code == 404, path
    page = mine.get(f"/app/invoices?supplier={theirs['supplier_id']}")
    assert page.status_code == 404 or "No invoice" in page.text


def test_the_api_of_a_company_reads_only_this_company(app: Flask) -> None:
    other, mine = Visitor(app).sign_up("Other"), Visitor(app).sign_up("Mine")
    ids = filled(other)
    token = accounts.new_token(mine.con, _pro(mine.shop), mine.shop.user_id, "mine")
    head = {"Authorization": f"Bearer {token}"}
    assert mine.web.get("/api/v1/invoices", headers=head).json["total"] == 0
    assert mine.web.get("/api/v1/disputes", headers=head).json["disputes"] == []
    assert mine.web.get(f"/api/v1/invoices/{ids['invoice_id']}", headers=head).status_code == 404


# --- who may do what --------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("role", ["viewer", "member"])
def test_every_action_needs_its_role(app: Flask, camille: Visitor, role: str) -> None:
    ids = filled(camille)
    link = accounts.invite(camille.con, camille.shop.ws, camille.shop.user_id, "guest@example.org", role)
    guest = Visitor(app)
    guest.post(f"/join/{link}", name="Guest", password="another good phrase")
    before = everything_of(camille.shop)
    refused = Counter()
    for endpoint, path in addresses(app, ids, "POST"):
        if endpoint in PEOPLE or (role == "member" and endpoint not in OWNERS):
            continue
        answer = guest.post(path, follow=False)
        assert answer.status_code == 403, (path, answer.status_code)
        refused[endpoint] += 1
    assert set(refused) >= OWNERS
    assert everything_of(camille.shop) == before
    for _, path in addresses(app, ids, "GET"):
        assert guest.get(path).status_code in (200, 403, 404), path  # 404: a page that needs a choice first
    assert guest.get("/app").status_code == guest.get(f"/app/invoices/{ids['invoice_id']}").status_code == 200


def test_a_visitor_is_sent_to_the_sign_in_page(app: Flask, camille: Visitor) -> None:
    ids = filled(camille)
    nobody = Visitor(app)
    for method in ("GET", "POST"):
        for _, path in addresses(app, ids, method):
            answer = nobody.get(path) if method == "GET" else nobody.post(path, follow=False)
            assert answer.status_code in (302, 303) and "/sign-in" in answer.location, (method, path, answer.status_code)
    assert nobody.get("/app/invoices", headers={"Accept": "application/json"}).status_code == 401


def test_a_form_without_its_token_is_refused(app: Flask, camille: Visitor) -> None:
    ids = filled(camille)
    before = everything_of(camille.shop)
    for _, path in [*addresses(app, ids, "POST"), ("sign_out", "/sign-out")]:
        assert camille.web.post(path, data={}).status_code == 403, path
        assert camille.web.post(path, data={"csrf": "x" * 43}).status_code == 403, path
        assert camille.post(path, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403, path
        assert camille.post(path, headers={"Origin": "https://evil.example"}).status_code == 403, path
    assert everything_of(camille.shop) == before


def test_the_last_owner_stays(app: Flask, camille: Visitor) -> None:
    _pro(camille.shop)
    answer = camille.post(f"/app/settings/team/{camille.shop.user_id}", role="viewer")
    assert "owner" in answer.text and camille.shop.ws["role"] == "owner"


# --- every page opens, and is written correctly ----------------------------------------------------------------------------


ALONE = {"input", "img", "br", "hr", "link", "meta", "col", "path", "circle", "line", "rect"}
BLOCKS = {"form", "div", "ul", "ol", "dl", "table", "section", "article", "header", "h1", "h2", "h3", "p", "pre", "details", "fieldset", "nav", "hr"}


class Page(HTMLParser):
    """What a page must never have: code in the page itself, fields without a name, buttons without words."""

    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=True)
        self.problems, self.ids, self.fields, self.labels, self.links, self.open, self.words = [], Counter(), [], set(), [], [], {}
        self.feed(text)
        self.problems += [f"id used twice: {name}" for name, count in self.ids.items() if count > 1]
        self.problems += [f"field without a label: {f}" for f in self.fields if f.get("id") not in self.labels and not f.get("aria-label") and not f.get("wrapped")]
        self.problems += [f"label for nothing: {name}" for name in self.labels - set(self.ids)]
        self.problems += [f"no words: {tag}" for tag, words in self.words.values() if not words.strip()]

    def handle_starttag(self, tag: str, attrs: list) -> None:
        a = dict(attrs)
        for name in a:
            if name == "style" or name.startswith("on"):
                self.problems.append(f"{name} inside <{tag}>")
        around = [t for t, _ in self.open]
        if "p" in around and tag in BLOCKS or tag == "form" and "form" in around or tag in ("a", "button") and {"a", "button"} & set(around):
            self.problems.append(f"<{tag}> inside {around[-3:]}")
        if tag == "li" and around[-1:] not in (["ul"], ["ol"]) or tag in ("td", "th") and around[-1:] != ["tr"] or tag in ("dt", "dd") and around[-1:] != ["dl"]:
            self.problems.append(f"<{tag}> alone inside {around[-3:]}")
        if tag == "style" or (tag == "script" and not a.get("src")):
            self.problems.append(f"<{tag}> inside the page")
        if tag == "img" and "alt" not in a:
            self.problems.append("picture without words")
        if "id" in a:
            self.ids[a["id"]] += 1
        if tag == "label" and "for" in a:
            self.labels.add(a["for"])
        if tag in ("input", "select", "textarea") and a.get("type") not in ("hidden", "submit") and a.get("aria-hidden") != "true":
            self.fields.append({**a, "wrapped": any(t == "label" for t, _ in self.open)})
        if tag == "a" and a.get("href"):
            self.links.append(html.unescape(a["href"]))
        if tag not in ALONE:
            self.open.append((tag, len(self.words)))
            if tag in ("a", "button", "summary", "h1", "h2", "th", "option", "label"):
                self.words[len(self.words)] = (tag, a.get("aria-label", "") or ("x" if tag == "th" else ""))

    def handle_data(self, data: str) -> None:
        for tag, number in self.open:
            if tag in ("a", "button", "summary", "h1", "h2", "option", "label") and number in self.words:
                self.words[number] = (tag, self.words[number][1] + data)

    def handle_endtag(self, tag: str) -> None:
        if tag in ALONE:
            return
        for k in range(len(self.open) - 1, -1, -1):
            if self.open[k][0] == tag:
                self.problems += [f"<{t}> never closed before </{tag}>" for t, _ in self.open[k + 1 :]]
                del self.open[k:]
                break
        else:
            self.problems.append(f"</{tag}> closes nothing")


BAD_WORDS = ("Undefined", ">None<", "Decimal(", "{{", "{%", "&lt;", " nan", "0E-")


@pytest.mark.parametrize("language", ["en", "fr"])
def test_every_page_opens_and_is_well_written(app: Flask, language: str) -> None:
    """Follow every link of the site and of the demonstration."""
    visitor = Visitor(app, language)
    shapes: Counter[str] = Counter()
    opened, routes = set(), app.url_map.bind("localhost")

    def crawl(queue: list[str]) -> None:
        seen = set()
        while queue:
            path = queue.pop(0)
            shape = re.sub(r"\d+", "N", path)
            if path in seen or shapes[shape] >= 6 or path.startswith(("/language", "/static")):
                continue
            seen.add(path)
            shapes[shape] += 1
            answer = visitor.get(path, follow_redirects=True)
            assert answer.status_code == 200, (path, answer.status_code)
            opened.add(routes.match(path.split("?")[0])[0])
            if "html" not in answer.content_type:
                continue
            assert f'<html lang="{language}"' in answer.text, path
            for word in BAD_WORDS:
                assert word not in answer.text, (path, word)
            page = Page(answer.text)
            assert not page.problems, (path, page.problems)
            queue += [url.split("#")[0] for url in page.links if url.startswith("/")]

    prefix = "/fr" if language == "fr" else ""
    crawl([f"{prefix}{p}" for p in ("/", "/pricing", "/compare", "/compare?sample=1", "/privacy", "/terms", "/security", "/developers")] + ["/sign-up", "/sign-in", "/forgot"])
    visitor.post("/demo", lang=language)
    crawl(["/app", *(f"/app/invoices?state={s}" for s in ("hold", "check", "disputed", "ok", "void")), "/app/invoices/new"])
    others = {"health", "robots", "sitemap", "static", "change_language", "confirm_email", "reset_password", "join", "no_company", "dispute_file", "api_invoices", "api_invoice", "api_disputes", "api_file",
              "file_state", "files_waiting"}
    assert {r.endpoint for r in app.url_map.iter_rules() if "GET" in r.methods} - opened <= others


def test_headers_protect_every_page(camille: Visitor) -> None:
    for path in ("/", "/app", "/sign-in", "/nothing", "/api/v1/invoices"):
        answer = camille.get(path)
        policy = answer.headers["Content-Security-Policy"]
        assert "default-src 'none'" in policy and "unsafe" not in policy and answer.headers["X-Content-Type-Options"] == "nosniff" and answer.headers["X-Frame-Options"] == "DENY", path
    assert camille.get("/app").headers["Cache-Control"] == "no-store"
    cookie = camille.web.get_cookie("owb")
    assert cookie.http_only and cookie.same_site == "Lax"


def test_secure_cookie_behind_https(tmp_path: object) -> None:
    from owedback.config import from_environment
    from owedback.web import create_app

    visitor = Visitor(create_app(from_environment(tmp_path / "x", url="https://owedback.example")))
    visitor.web.post("/sign-up", data={"company": "X", "email": "x@example.org", "password": "correct horse battery"}, base_url="https://owedback.example")
    cookie = visitor.web.get_cookie("owb", domain="owedback.example")
    assert cookie.secure
    assert "max-age" in visitor.web.get("/", base_url="https://owedback.example").headers["Strict-Transport-Security"]


# --- the whole story, in the pages ------------------------------------------------------------------------------------------


def test_a_pile_of_photos_is_confirmed_page_after_page(camille: Visitor) -> None:
    from test_books import photo

    piles = [photo(camille.shop, f"{letter}-1", "2026-10-05", name=name) for letter, name in (("A", "Moulin Bleu"), ("B", "Cave du Midi"), ("C", "Verger des Pins"))]
    yes = lambda invoice: camille.post(f"/app/problems/{camille.shop.findings(invoice)['reading']['id']}/accept", follow=False).headers["Location"]  # noqa: E731
    assert yes(piles[0]) == f"/app/invoices/{piles[1]}" and "2 invoices left to confirm: here is the first one." in camille.get(f"/app/invoices/{piles[1]}").text
    assert yes(piles[1]) == f"/app/invoices/{piles[2]}" and "1 invoice left to confirm: here it is." in camille.get(f"/app/invoices/{piles[2]}").text
    assert yes(piles[2]) == "/app/invoices" and "left to confirm" not in camille.get("/app/invoices").text



def test_from_the_invoice_to_the_credit_note(camille: Visitor) -> None:
    camille.post("/app/invoices", files=file(A))
    page = camille.post("/app/invoices", files=file(B))
    assert "€18.00 to claim" in page.text and "Price went up" in page.text
    shop = camille.shop
    finding = db.value(shop.con, "SELECT id FROM findings WHERE code = 'price_up'")
    supplier = db.value(shop.con, "SELECT id FROM suppliers")
    choice = camille.get(f"/app/disputes/new?supplier={supplier}&finding={finding}")
    assert "Prepare the message" in choice.text
    page = camille.post("/app/disputes/new", finding=finding)
    assert "First message" in page.text and "€18.00" in page.text
    page = camille.post("/app/disputes/1/words", language="fr", payment="hold")
    assert "Bonjour" in page.text and "avoir" in page.text
    page = camille.post("/app/disputes/1/sent", email="compta@moulin.example", text="Bonjour, voici le détail.", language="fr", day="2026-12-01")
    assert "Waiting for an answer" in page.text and "Bonjour, voici le détail." in page.text
    assert db.value(shop.con, "SELECT email FROM suppliers") == "compta@moulin.example"
    page = camille.post("/app/invoices", files=file(csv_invoice("AV-1", "2026-12-05", ("FL25", "Avoir F-2", 1, "18.00"), kind="credit"), "credit.csv"))
    assert "This credit note" in page.text
    credit = db.value(shop.con, "SELECT id FROM invoices WHERE kind = 'credit'")
    if db.value(shop.con, "SELECT dispute_id FROM invoices WHERE id = ?", credit) is None:
        camille.post("/app/disputes/1/credit", credit=credit)
    page = camille.get("/app/disputes/1")
    assert "Recovered" in page.text and "€18.00" in page.text
    assert db.value(shop.con, "SELECT status FROM disputes") == "recovered"
    assert "€18.00" in camille.get("/app").text


def test_several_files_and_bad_ones(camille: Visitor) -> None:
    session = camille.session()
    answer = camille.web.post("/app/invoices", data={"csrf": session["csrf"], "files": [file(A), file(b"", "empty.pdf"), file(b"PK\x03\x04", "x.docx"), file(A, "again.csv")]}, headers={"Accept": "application/json"})
    first, empty, office, again = answer.json["results"]
    assert first["invoices"][0]["number"] == "F-1" and not first["error"]
    assert "empty" in empty["error"] and "Word or Excel" in office["error"] and office["type_url"]
    assert again["again"]
    page = camille.get("/app")
    assert "Files that could not be read" in page.text and "x.docx" in page.text


def test_an_unreadable_file_is_typed_in(camille: Visitor) -> None:
    camille.post("/app/invoices", files=file(b"PK\x03\x04", "x.docx"))
    document = db.value(camille.con, "SELECT id FROM documents")
    page = camille.get(f"/app/invoices/new?document={document}")
    assert "x.docx" in page.text
    fields = {"document": document, "supplier": "Garage du Pont", "number": "G-7", "issue_date": "2026-12-01", "currency": "EUR", "line_name": "Oil change", "line_quantity": "two", "line_price": "40"} | dict.fromkeys(("line_sku", "line_unit", "line_discount", "line_net"), "")
    wrong = camille.post("/app/invoices/new", **fields)
    assert wrong.status_code == 422 and 'value="Oil change"' in wrong.text and 'value="G-7"' in wrong.text
    assert camille.post("/app/invoices/new", **{**fields, "line_quantity": "900000000", "line_price": "900000000"}).status_code == 422
    good = camille.post("/app/invoices/new", **{**fields, "line_quantity": "2"})
    assert good.status_code == 200 and "€80.00" in good.text and "Typed in" in good.text
    assert "x.docx" not in camille.get("/app").text


def test_a_file_is_never_executed_by_the_browser(camille: Visitor) -> None:
    evil = b"<html><script>alert(1)</script></html>"
    camille.post("/app/invoices", files=file(evil, "page.html"))
    document = db.value(camille.con, "SELECT id FROM documents")
    answer = camille.get(f"/app/files/{document}")
    assert answer.data == evil and answer.headers["Content-Disposition"].startswith("attachment")
    assert answer.content_type == "application/octet-stream" and "sandbox" in answer.headers["Content-Security-Policy"]
    camille.post("/app/invoices", files=file(csv_invoice("<script>x</script>", "2026-12-01", ("<b>A</b>", "<img src=x onerror=alert(1)>", 1, "5"), supplier="<i>Evil</i>")))
    for path in ("/app", "/app/invoices", "/app/invoices/1", "/app/suppliers", "/app/suppliers/1", "/app/items/1", "/app/prices", "/app/payments"):
        assert not re.search(r"<script>x|<img src=x|<b>A|<i>Evil", camille.get(path).text), path


def test_the_free_plan_stops_at_ten_invoices(camille: Visitor) -> None:
    for k in range(10):
        assert "Refused" not in camille.post("/app/invoices", files=file(csv_invoice(f"N-{k}", "2026-12-01", ("A", "Thing", 1, "5")))).text
    page = camille.post("/app/invoices", files=file(csv_invoice("N-11", "2026-12-01", ("A", "Thing", 1, "5"))))
    assert "10 invoices" in page.text and db.value(camille.con, "SELECT COUNT(*) FROM invoices") == 10
    assert "Your plan" in camille.post("/app/settings/team", email="x@example.org", role="member").text


def test_the_export_holds_everything_and_no_formula(camille: Visitor) -> None:
    camille.post("/app/invoices", files=file(csv_invoice("=1+1", "2026-12-01", ("A", "@SUM(A1)", 1, "5"), supplier="+Evil"), "first.csv"))
    answer = camille.get("/app/settings/export.zip")
    archive = zipfile.ZipFile(io.BytesIO(answer.data))
    assert archive.testzip() is None
    names = archive.namelist()
    assert {"invoices.csv", "lines.csv"} <= set(names) and any(n.endswith("first.csv") for n in names)
    text = archive.read("invoices.csv").decode("utf-8-sig") + archive.read("lines.csv").decode("utf-8-sig")
    assert "'=1+1" in text and "'@SUM" in text and "'+Evil" in text


def test_the_payment_list_writes_only_trusted_accounts(camille: Visitor) -> None:
    one, two = "FR7630006000011234567890189", "DE89370400440532013000"
    for number, day, account in (("P-1", "2026-10-01", one), ("P-2", "2026-11-01", two), ("P-3", "2026-12-01", one)):
        camille.post("/app/invoices", files=file(csv_invoice(number, day, ("A", "Thing", 1, "5"), iban=account)))
    lines = lambda: {r.split(",")[2]: r.strip().split(",")[-1] for r in camille.get("/app/payments.csv").data.decode("utf-8-sig").splitlines()[1:]}  # noqa: E731
    assert lines() == {"P-1": one, "P-3": one}  # P-2 shows an account nobody confirmed: it is not in the list
    camille.post(f"/app/problems/{db.value(camille.con, 'SELECT id FROM findings WHERE code = ?', 'iban_changed')}/accept")
    assert lines() == {"P-1": one, "P-2": two, "P-3": one}


# --- accounts -----------------------------------------------------------------------------------------------------------------


def test_sign_in_and_its_limits(app: Flask, camille: Visitor) -> None:
    somebody = Visitor(app)
    for _ in range(10):
        assert somebody.post("/sign-in", email="camille@example.org", password="wrong password").status_code == 422
    stopped = somebody.post("/sign-in", email="camille@example.org", password="correct horse battery")
    assert stopped.status_code == 422 and "Too many" in stopped.text
    camille.con.execute("DELETE FROM hits")
    inside = somebody.post("/sign-in", email=" Camille@Example.org ", password="correct horse battery", next="/app/payments")
    assert "Payments" in inside.text and inside.request.path == "/app/payments"


@pytest.mark.parametrize("target", ["//evil.example", "https://evil.example/x", "/\\evil.example", "javascript:alert(1)", "/a\r\nSet-Cookie: x=1"])
def test_no_jump_to_another_site(app: Flask, camille: Visitor, target: str) -> None:
    answer = Visitor(app).post("/sign-in", follow=False, email="camille@example.org", password="correct horse battery", next=target)
    assert answer.location == "/app"
    assert "evil" not in camille.get("/language/fr", query_string={"next": target}).location


def test_password_by_e_mail(app: Flask, camille: Visitor, monkeypatch: pytest.MonkeyPatch) -> None:
    from dataclasses import replace

    from owedback import mailer

    sent = []
    monkeypatch.setattr(mailer, "send", lambda config, to, subject, body: sent.append((to, subject, body)) or True)
    app.config["OWEDBACK"] = replace(app.config["OWEDBACK"], smtp_host="mail.example", mail_from="Owedback <no-reply@owedback.example>")
    visitor = Visitor(app)
    known, unknown = visitor.post("/forgot", email="camille@example.org"), visitor.post("/forgot", email="nobody@example.org")
    assert known.text.replace("camille", "") == unknown.text.replace("nobody", "") and len(sent) == 1
    link = re.search(r"/reset/\S+", sent[0][2])[0]
    assert "at least" in visitor.post(link, password="short").text
    assert "Your password was changed" in visitor.post(link, password="a brand new phrase").text
    assert camille.get("/app").status_code == 302  # every older session was closed
    assert "no longer valid" in Visitor(app).get(link).text
    assert Visitor(app).post("/sign-in", email="camille@example.org", password="correct horse battery").status_code == 422


def test_an_invited_person_joins_only_this_company(app: Flask, camille: Visitor) -> None:
    _pro(camille.shop)
    page = camille.post("/app/settings/team", email="Alex@Example.org", role="member")
    link = html.unescape(re.search(r'value="(http[^"]+/join/[^"]+)"', page.text)[1])
    alex = Visitor(app)
    page = alex.post(link.removeprefix("http://localhost"), name="Alex", password="another good phrase")
    assert "Camille Ltd" in page.text
    assert alex.shop.ws["role"] == "member"
    assert Visitor(app).get(link.removeprefix("http://localhost")).status_code == 422  # the link worked once
    camille.post(f"/app/settings/team/{alex.shop.user_id}", role="")
    assert alex.get("/app").location.endswith("/welcome")


def test_deleting_the_account_removes_rows_and_files(app: Flask, camille: Visitor) -> None:
    camille.post("/app/invoices", files=file(A))
    folder = app.config["OWEDBACK"].files / str(camille.shop.ws_id)
    assert any(p.is_file() for p in folder.rglob("*"))
    con = camille.con
    assert "e-mail address" in camille.post("/app/settings/delete-account", confirm="somebody else").text
    camille.post("/app/settings/delete-account", confirm="camille@example.org")
    left = {t["name"]: db.value(con, f"SELECT COUNT(*) FROM {t['name']}") for t in db.every(con, "SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {t: n for t, n in left.items() if n and t not in ("hits", "meta")} == {} and not folder.exists()


def test_the_demonstration_is_private_and_temporary(app: Flask) -> None:
    one, two = Visitor(app), Visitor(app)
    assert "do not exist" in one.post("/demo", lang="en").text
    two.post("/demo", lang="fr")
    assert one.shop.ws_id != two.shop.ws_id and two.shop.ws["name"] == samples.BUYER["fr"][0]
    con, root = one.con, app.config["OWEDBACK"].files
    folder = root / str(one.shop.ws_id)
    con.execute("UPDATE workspaces SET expires_at = '2020-01-01T00:00:00Z' WHERE id = ?", (one.shop.ws_id,))
    assert accounts.tidy(con, root) == 1 and not folder.exists() and one.get("/app").status_code == 302 and two.get("/app").status_code == 200


# --- the comparison without an account ---------------------------------------------------------------------------------------


def test_free_comparison(app: Flask) -> None:
    visitor = Visitor(app)
    before, after = samples.pair("en")
    for one, two in ((samples.pdf(after), samples.ubl(before)), (samples.ubl(before), samples.pdf(after))):
        page = visitor.post("/compare", one=file(one, "a"), two=file(two, "b"))
        assert page.status_code == 200 and "€34.25 to claim" in page.text
    assert db.value(visitor.con, "SELECT COUNT(*) FROM documents") == 0  # nothing is kept
    wrong = visitor.post("/compare", one=file(b"hello, you", "a.txt"), two=file(b"%PDF-1.4 broken", "b.pdf"))
    assert wrong.status_code == 422 and "not an invoice format" in wrong.text and "damaged" in wrong.text
    other = csv_invoice("Z-1", "2026-12-01", ("Q", "Paper", 1, "5"), supplier="Papeterie Unique")
    assert "come from two suppliers" in visitor.post("/compare", one=file(A), two=file(other)).text
    assert visitor.post("/compare").status_code == 422


def test_the_link_to_the_demonstration_keeps_the_language_of_the_visitor(app):
    french, english = Visitor(app, "fr-FR,fr;q=0.9"), Visitor(app, "en-GB")
    assert french.get("/?demo").headers["Location"].endswith("/fr/?demo=") and french.get("/fr/?demo").status_code == 200
    assert english.get("/?demo").status_code == 200 and french.get("/?ref=x").status_code == 200
