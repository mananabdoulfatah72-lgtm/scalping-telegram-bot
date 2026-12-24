"""The page that sums a company up, and the trials with real invoices: what they count, what they keep, what they erase."""

from __future__ import annotations

import re
import subprocess
import sys
import urllib.error
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from http.client import HTTPConnection
from http.cookiejar import CookieJar
from pathlib import Path

import practice
import pytest
from conftest import Shop, Visitor, csv_invoice
from test_books import FLOUR, GOOD, OTHER, YEAST, confirm, photo
from test_scans import send
from test_web import BAD_WORDS, Page

from owedback import accounts, books, db, scans, summary, trial
from owedback.config import Config, from_environment
from owedback.money import ZERO, show_money
from owedback.money import parse_number as D
from owedback.web import create_app

KEY = "the-key-of-the-link"


def total(shop: Shop, rows: list[summary.Problem]) -> object:
    return summary.total(rows, "EUR")["EUR"]


# --- the summary -------------------------------------------------------------------------------------------------------------


def test_one_problem_is_told_once_with_its_amounts_added_up(shop: Shop) -> None:
    shop.invoice("F-1", "2026-09-05", (*FLOUR, 10, 18.00), (*YEAST, 2, 9.00))
    shop.invoice("F-2", "2026-10-05", (*FLOUR, 10, 19.80), (*YEAST, 2, 9.00))
    shop.invoice("F-3", "2026-11-05", (*FLOUR, 20, 20.00), (*YEAST, 2, 9.90))
    page = summary.build(shop.con, shop.ws)
    assert [(p.item, p.amount, [n for _, n, _ in p.invoices]) for p in page.problems] == [(FLOUR[1], D("58"), ["F-2", "F-3"]), (YEAST[1], D("1.8"), ["F-3"])]
    assert D(page.problems[0].facts["new"]) == D("20"), "the words are those of the last invoice"
    assert (page.invoices, page.suppliers, str(page.first), str(page.last), page.bought) == (3, 1, "2026-09-05", "2026-11-05", {"EUR": D("833.8")})
    assert page.proven == [] == page.told and total(shop, page.asked) == D("59.8")
    assert [(h.name, h.yearly) for h in page.rises] == [(FLOUR[1], D("80")), (YEAST[1], D("5.4"))], "what the change costs to buy as much again"


def test_a_mistake_a_question_and_a_report_are_three_things(shop: Shop) -> None:
    shop.receive(csv_invoice("F-1", "2026-09-05", (*FLOUR, 10, 18.00), iban=GOOD))
    wrong = csv_invoice("F-2", "2026-10-05", (*FLOUR, 10, 18.00), iban=OTHER).decode().replace("Unit price,", "Unit price,Net amount,").replace(",10,KGM,18.0,", ",10,KGM,18.0,200.00,")
    second = shop.receive(wrong.encode(), "wrong.csv").invoice_ids[0]
    assert "line_math" in shop.findings(second), shop.findings(second).keys()
    books.report(shop.con, shop.ws, shop.user_id, second, "damaged", 1, part=D("2"))
    page = summary.build(shop.con, shop.ws)
    assert [p.code for p in page.proven] == ["line_math"] and total(shop, page.proven) == D("20")
    assert {p.code for p in page.asked} == {"iban_changed"} and total(shop, page.asked) == ZERO
    assert [p.code for p in page.told] == ["damaged"]


def test_a_second_copy_says_one_thing_and_buys_nothing(shop: Shop) -> None:
    shop.invoice("F-1", "2026-09-05", (*FLOUR, 10, 18.00))
    shop.invoice("F-2", "2026-10-05", (*FLOUR, 10, 19.80))
    copy = shop.receive(csv_invoice("F-2", "2026-10-05", (*FLOUR, 10, 19.80)) + b"\n", "again.csv").invoice_ids[0]
    assert "duplicate_number" in shop.findings(copy)
    page = summary.build(shop.con, shop.ws)
    assert (page.invoices, page.bought) == (2, {"EUR": D("378")}) and sorted(p.code for p in page.problems) == ["duplicate_number", "price_up"]
    books.set_aside(shop.con, shop.ws, shop.user_id, copy, True)
    assert [p.code for p in summary.build(shop.con, shop.ws).problems] == ["price_up"]


def test_nothing_is_said_of_a_page_nobody_confirmed(shop: Shop) -> None:
    shop.invoice("F-1", "2026-09-05", (*FLOUR, 10, 18.00), supplier="Moulin Bleu SARL", vat="FR40303265045")
    waiting = photo(shop, "F-2", "2026-10-05", "19.80", other_copy="F-7")
    page = summary.build(shop.con, shop.ws)
    assert (page.invoices, page.bought, page.problems, page.rises) == (1, {"EUR": D("180")}, [], []) and [r["number"] for r in page.unsure] == ["F-2"]
    confirm(shop, waiting)
    page = summary.build(shop.con, shop.ws)
    assert (page.invoices, page.bought, page.unsure) == (2, {"EUR": D("378")}, []) and [(p.code, p.amount) for p in page.asked] == [("price_up", D("18"))]


def test_a_wrong_total_shows_what_paying_it_costs(shop: Shop) -> None:
    invoice = shop.invoice("F-1", "2026-09-05", (*FLOUR, 10, 18.00))
    data = db.value(shop.con, "SELECT data FROM invoices WHERE id = ?", invoice)
    shop.con.execute("UPDATE invoices SET data = json_set(data, '$.net_total', '180.00', '$.vat_total', '9.90', '$.gross_total', '199.90') WHERE id = ?", (invoice,))
    assert data != db.value(shop.con, "SELECT data FROM invoices WHERE id = ?", invoice)
    books.recheck(shop.con, shop.ws, invoice)
    assert shop.findings(invoice)["gross_math"]["amount"] is None, "it is never claimed as a price: a corrected invoice is asked for"
    page = summary.build(shop.con, shop.ws)
    assert [(p.code, p.amount) for p in page.proven] == [("gross_math", D("10"))]


def test_a_company_sees_its_last_twelve_months_and_no_question(camille: Visitor) -> None:
    empty = camille.get("/app/summary").text
    assert "no invoice has been checked" in empty and "Finish the trial" not in empty and 'type="radio"' not in empty
    send(camille, csv_invoice("F-1", "2026-10-05", (*FLOUR, 10, 18.00)), "a.csv")
    send(camille, csv_invoice("F-2", "2026-11-05", (*FLOUR, 10, 19.80)), "b.csv")
    for number, price in (("O-1", 7.00), ("O-2", 9.00)):  # a rise of seven years ago
        send(camille, csv_invoice(number, f"2019-11-0{number[-1]}", (*YEAST, 10, price)), f"{number}.csv")
    page = camille.get("/app/summary").text
    assert "€18.00" in page and "F-2" in page and "O-2" not in page and YEAST[1] not in page and "2 invoices" in page
    assert 'href="/app/summary"' in camille.get("/app").text


# --- the trial ---------------------------------------------------------------------------------------------------------------


@pytest.fixture
def config(tmp_path: Path, request: pytest.FixtureRequest) -> Config:
    if "owner" in request.fixturenames:
        return from_environment(tmp_path / "data" / "trial", url="http://localhost", scanner=False, trial=KEY, signup=False)
    return from_environment(tmp_path / "data", url="http://localhost", scanner=False)


@pytest.fixture
def owner(app) -> Visitor:
    """The person who runs the command, once its link is open."""
    visitor = Visitor(app)
    assert "Trials with real businesses" in visitor.get(f"/trial/{KEY}", follow_redirects=True).text
    return visitor


def start(visitor: Visitor, **changes: object) -> str:
    given = {"name": "Boulangerie du Port", "vat_ids": "", "country": "FR", "currency": "EUR", "agreed": "1"} | changes
    return visitor.post("/app/trial", **{k: v for k, v in given.items() if v is not None}).text


def deliver(visitor: Visitor) -> None:
    """Three months of one supplier: a price that rises, the same invoice twice, a file that is not an invoice."""
    for number, day, price in (("F-1", "2026-10-05", 18.00), ("F-2", "2026-11-05", 19.80), ("F-3", "2026-12-05", 19.80)):
        assert not send(visitor, csv_invoice(number, day, (*FLOUR, 10, price)), f"{number}.csv")["error"]
    send(visitor, csv_invoice("F-3", "2026-12-05", (*FLOUR, 10, 19.80)) + b"\n", "again.csv")
    assert send(visitor, b"no invoice in there", "notes.txt")["error"]


def questions(text: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r'type="radio" name="(p\d+)"', text)))


def test_only_the_link_opens_a_trial(owner: Visitor) -> None:
    stranger = Visitor(owner.app)
    assert stranger.get("/trial/another-key").status_code == 404 and stranger.get("/app").headers["Location"].startswith("/sign-in")
    for password in ("", "trial", "correct horse battery"):
        answer = stranger.post("/sign-in", email=trial.NOBODY, password=password)
        assert answer.status_code < 500 and stranger.session() is None
    assert "Boulangerie" not in stranger.get("/sign-up").text and stranger.post("/sign-up", company="X", email="x@example.org", password="correct horse battery").status_code < 500
    assert db.value(owner.con, "SELECT COUNT(*) FROM users") == 1


def test_a_trial_needs_a_name_and_a_written_agreement(owner: Visitor) -> None:
    for path in ("/app", "/app/summary", "/app/invoices", "/app/suppliers", "/app/settings"):
        assert owner.get(path).headers["Location"] == "/app/trial", path
    assert "Give the name" in start(owner, name=" ") or "name" in start(owner, name=" ").lower()
    refused = start(owner, agreed=None)
    assert "agreed" in refused.lower() and db.value(owner.con, "SELECT name FROM workspaces") == ""
    page = start(owner)
    assert "Trial with real invoices" in page and "Add your first invoices" in page and db.value(owner.con, "SELECT name FROM workspaces") == "Boulangerie du Port"
    assert "In progress: Boulangerie du Port" in owner.get("/app/trial").text
    start(owner, name="Another one")
    assert db.value(owner.con, "SELECT name FROM workspaces") == "Boulangerie du Port", "one trial at a time"


def test_what_a_file_says_changes_when_an_older_invoice_arrives(owner: Visitor) -> None:
    """A folder is often read from December to October: the list asks each file again once all of them are there."""
    start(owner)
    newer = send(owner, csv_invoice("F-2", "2026-12-05", (*FLOUR, 10, 19.80)), "december.csv")
    assert newer["invoices"][0]["problems"] == []
    send(owner, csv_invoice("F-1", "2026-10-05", (*FLOUR, 10, 18.00)), "october.csv")
    now = owner.get(newer["state_url"]).json["invoices"][0]
    assert (now["problems"], now["claim"]) == (["Price went up"], "€18.00")


def test_a_price_list_counts_for_the_invoices_already_there(owner: Visitor) -> None:
    """In a trial every invoice belongs to the past: a price written without a day is compared with all of them."""
    start(owner)
    deliver(owner)
    item = db.value(owner.con, "SELECT id FROM items")
    page = owner.get(f"/app/items/{item}").text
    assert 'name="from" type="date" value=""' in page and "the past ones too" in page
    assert "Above the agreed price" not in owner.get("/app/summary").text
    owner.post(f"/app/items/{item}/agree", price="17.00", **{"from": ""})
    found = db.every(owner.con, "SELECT DISTINCT i.number FROM findings f JOIN invoices i ON i.id = f.invoice_id WHERE f.code = 'price_over_agreed' ORDER BY i.number")
    assert [row["number"] for row in found][:3] == ["F-1", "F-2", "F-3"], "the first invoice too"
    assert "Above the agreed price" in owner.get("/app/summary").text


def test_the_agreement_is_printed_before_the_first_invoice(owner: Visitor) -> None:
    assert owner.get("/app/trial").text.count('href="/app/trial/agreement"') == 2
    page = owner.get("/app/trial/agreement").text
    assert "Agreement for a free trial" in page and f"{trial.DAYS} days at most" in page and "article 28" in page and "data-print" in page
    start(owner)
    assert "Boulangerie du Port</span>" in owner.get("/app/trial/agreement").text


def test_the_agreement_only_exists_where_a_trial_runs(camille: Visitor) -> None:
    assert camille.get("/app/trial/agreement").status_code == 404 and camille.get("/app/trial").status_code == 404


def test_the_day_to_erase_everything_is_always_in_sight(owner: Visitor, config: Config) -> None:
    start(owner)
    assert "To erase by" in owner.get("/app").text
    owner.con.execute("UPDATE workspaces SET expires_at = '2026-01-31T08:00:00Z'")
    page = owner.get("/app/trial/agreement").text
    assert re.search(r"It should have been erased on [^<]*2026", page) and "To erase by" not in page
    accounts.tidy(owner.con, config.files)
    assert db.value(owner.con, "SELECT name FROM workspaces") == "Boulangerie du Port", "a person erases it, once the answers are saved"


def test_the_owner_answers_then_one_line_stays_and_nothing_else(owner: Visitor, config: Config) -> None:
    start(owner)
    deliver(owner)
    page = owner.get("/app/summary").text
    asked = questions(page)
    assert len(asked) == 2 and "2 answers missing" in page and "Finish the trial" in page
    first = owner.post("/app/summary", headers={"Accept": "application/json"}, **{asked[0]: "real"}).json
    assert first == {"left": 1, "text": "1 answer missing"}
    assert owner.post("/app/summary", headers={"Accept": "application/json"}, **{asked[1]: "nonsense", "p999": "real", "px": "real"}).json["left"] == 1
    page = owner.post("/app/summary", **{asked[0]: "real", asked[1]: "known"}).text
    assert "Every problem has its answer." in page and page.count(" checked>") == 2
    refused = owner.post("/app/trial/finish", business="castle", pays="yes").text
    assert "Choose the kind of business" in refused and not (config.data.parent / "trials.csv").exists()

    done = owner.post("/app/trial/finish", business="bakery", pays="unsure", price="12.50").text
    assert "The result is saved" in done and "1 trial done out of 10" in done and "1 conclusive trial" in done and "Boulangerie" not in done
    line, = trial.past(config.data.parent / "trials.csv")
    assert line | {"day": ""} == {
        "day": "", "business": "bakery", "files": "5", "unread": "1", "pictures": "0", "pictures_alone": "0", "invoices": "4", "invoices_alone": "4", "suppliers": "1", "months": "3",
        "problems": "2", "real": "1", "news": "0", "known": "1", "false": "0", "unanswered": "0", "told": "0", "amount_real": "198.00", "amount_news": "0.00", "currency": "EUR",
        "pays": "unsure", "price": "12.50",
    }, "the costliest problem was asked first: the second copy"
    for table in ("invoices", "documents", "suppliers", "findings", "lines", "items"):
        assert db.value(owner.con, f"SELECT COUNT(*) FROM {table}") == 0, table
    left = {path.name: path.read_bytes() for path in config.data.parent.rglob("*") if path.is_file()}
    assert set(left) <= {"trials.csv", "owedback.db", "owedback.db-wal", "owedback.db-shm", "secret.key"}
    for name, data in left.items():
        for word in (b"Boulangerie", b"Moulin", b"Farine", b"F-1", b"F-3", b"notes.txt"):
            assert word not in data, (name, word)
    assert "Trial with real invoices" in start(owner, name="Cave du Midi"), "the next trial can start"


def test_a_false_start_leaves_no_line(owner: Visitor, config: Config) -> None:
    start(owner)
    deliver(owner)
    assert "Everything about this business is erased" in owner.post("/app/trial/erase").text
    assert not (config.data.parent / "trials.csv").exists() and db.value(owner.con, "SELECT COUNT(*) FROM invoices") == 0 and not list(config.files.glob("*/*"))


def test_nothing_is_erased_when_the_line_cannot_be_written(owner: Visitor, config: Config, monkeypatch: pytest.MonkeyPatch) -> None:
    start(owner)
    deliver(owner)
    real = Path.open

    def busy(self: Path, *args: object, **more: object) -> object:
        if self.name == "trials.csv":
            raise PermissionError
        return real(self, *args, **more)

    monkeypatch.setattr(Path, "open", busy)
    assert "trials.csv is open in another program" in owner.post("/app/trial/finish", business="bakery", pays="yes").text
    assert db.value(owner.con, "SELECT COUNT(*) FROM invoices") == 4


def test_what_cannot_be_erased_is_said(owner: Visitor, monkeypatch: pytest.MonkeyPatch) -> None:
    start(owner)
    deliver(owner)
    monkeypatch.setattr("shutil.rmtree", lambda *args, **more: None)
    assert "Something could not be erased" in owner.post("/app/trial/erase").text


@pytest.mark.parametrize(("good", "said"), [(2, "The rule says to stop here."), (3, "The rule says to go on.")])
def test_the_rule_written_before_the_first_trial(owner: Visitor, config: Config, good: int, said: str) -> None:
    empty = dict.fromkeys(trial.COLUMNS, "0") | {"day": "2026-12-24", "business": "garage", "currency": "EUR", "pays": "no", "price": ""}
    book = config.data.parent / "trials.csv"
    for k in range(trial.TRIALS):
        trial.save(book, empty | ({"real": "1"} if k < good - 1 else {"pays": "yes"} if k == good - 1 else {"news": "2", "known": "4"}))
        if k == trial.TRIALS - 2:
            assert "The rule says" not in owner.get("/app/trial").text
    page = owner.get("/app/trial").text
    assert said in page and f"{good} conclusive trials" in page and "10 trials done out of 10" in page


def test_without_the_command_there_is_no_trial(camille: Visitor) -> None:
    for path in ("/trial/x", "/trial/", "/app/trial"):
        assert camille.get(path).status_code == 404, path
    for path in ("/app/trial", "/app/trial/finish", "/app/trial/erase"):
        assert camille.post(path).status_code == 404, path
    assert camille.post("/app/summary").status_code == 405


@pytest.mark.parametrize("language", ["en", "fr"])
def test_the_pages_of_a_trial_are_well_written(owner: Visitor, language: str) -> None:
    owner.headers = {"Accept-Language": language}
    owner.con.execute("UPDATE users SET locale = ?", (language,))
    seen = [owner.get("/app/trial").text]
    start(owner)
    deliver(owner)
    seen += [owner.get(path).text for path in ("/app/trial", "/app/summary", "/app/settings", "/app")]
    seen.append(owner.post("/app/trial/finish", business="bakery", pays="yes", price="19").text)
    for text in seen:
        assert not Page(text).problems and not [word for word in BAD_WORDS if word in text]
        assert f'<html lang="{language}"' in text


# --- the command -------------------------------------------------------------------------------------------------------------


def test_the_real_command_opens_by_its_link_and_goes_on_where_it_was(tmp_path: Path) -> None:
    from test_tools import free_port

    @contextmanager
    def run(port: int) -> Iterator[str]:
        """The program until it gives its link: from there on, a browser that comes before the pages are ready waits for them."""
        program = subprocess.Popen(
            [sys.executable, "-m", "owedback", "--data", str(tmp_path), "trial", "--port", str(port), "--no-browser"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True
        )
        try:
            yield next(found[0] for line in program.stdout if (found := re.search(r"http://127\.0\.0\.1:\d+/trial/\S+", line)))
        finally:
            program.terminate()
            program.wait(10)
            program.stdout.close()

    def visit(link: str, page: str = "") -> str:
        browser = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
        with browser.open(link, timeout=30) as answer:
            text = answer.read().decode()
        if page:
            with browser.open(link.split("/trial/")[0] + page, timeout=30) as answer:
                text = answer.read().decode()
        return text

    port = free_port()
    kept = HTTPConnection("127.0.0.1", port, timeout=30)  # what a browser does: its connection stays open while the program stops and starts again
    with run(port) as link:
        assert "/app/trial" in visit(link)
        kept.request("GET", "/health")
        assert kept.getresponse().read()
    con = db.connect(tmp_path / "trial" / "owedback.db")
    con.execute("UPDATE workspaces SET name = 'Boulangerie du Port'")
    con.close()
    with run(port) as again:
        assert again != link and "Boulangerie du Port" in visit(again, "/app/trial")
        with pytest.raises(urllib.error.HTTPError, match="404"):
            visit(link)
    kept.close()


def test_a_file_given_by_the_page_keeps_its_name_out_of_the_line(owner: Visitor, config: Config) -> None:
    """The columns are chosen one by one: a new one must not carry a name by accident."""
    start(owner, name="Boulangerie du Port")
    send(owner, csv_invoice("F-1", "2026-10-05", (*FLOUR, 10, 18.00)), "Boulangerie du Port octobre.csv")
    owner.post("/app/trial/finish", business="other", pays="no", price="")
    text = (config.data.parent / "trials.csv").read_text(encoding="utf-8")
    head, line = text.splitlines()
    assert head.split(",") == list(trial.COLUMNS) and re.fullmatch(r"\d{4}-\d\d-\d\d,other,[\d.,]+,EUR,no,", line), line


def test_the_practice_files_hold_the_mistakes_their_page_announces(tmp_path: Path) -> None:
    """Every file of `exercice`, photos included, goes through the real reader: what LISEZ-MOI.md tells to find is found."""
    config = from_environment(tmp_path / "trial", url="http://localhost", trial=KEY, signup=False)
    owner = Visitor(create_app(config))
    owner.get(f"/trial/{KEY}", follow_redirects=True)
    start(owner, name="Boulangerie du Quai")
    files = [path for path in sorted(practice.FOLDER.iterdir()) if path.suffix in (".pdf", ".jpg")]
    for path in files:
        assert not send(owner, path.read_bytes(), path.name)["error"], path.name
    while scans.read_next(config) == scans.DONE:
        pass
    ws = owner.shop.ws
    page = summary.build(owner.con, ws)
    assert (len(files), page.invoices, [row["number"] for row in page.unsure], page.failed) == (12, 9, ["CS-2612-055"], [])
    confirm(owner.shop, page.unsure[0]["id"])
    page = summary.build(owner.con, ws)
    assert [(p.code, p.amount) for p in page.proven] == [("gross_math", D("22.2"))]
    asked = {"duplicate_number": "284.6", "price_up": "18", "new_charge": "9.5", "discount_lost": "9.2", "pack_shrunk": "6.15"}
    assert {p.code: p.amount for p in page.asked} == {code: D(amount) for code, amount in asked.items()}
    told = (practice.FOLDER / "LISEZ-MOI.md").read_text(encoding="utf-8")
    whole = db.one(owner.con, "SELECT gross_total FROM invoices WHERE number = 'TA-2612-730'")["gross_total"]
    for amount in (D("22.2"), *map(D, asked.values()), D(whole) / 1_000_000):
        assert show_money(amount, "EUR", "fr").replace("\u202f", " ").replace("\u00a0", " ") in told, amount
