"""Scans and photos read on this computer: the two networks for real on a few pages, then what is believed of a copied page, and who reads it next."""

from __future__ import annotations

import io
import math
import re
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import numpy as np
import pypdfium2
import pytest
from conftest import Visitor
from flask import Flask
from PIL import Image, ImageFilter
from servers import Claude
from test_scans import document, page, pages_used, picture, send

from owedback import books, db, samples, scans
from owedback.config import Config, from_environment
from owedback.matching import blurred
from owedback.model import Invoice, ReadError
from owedback.readers import ai, ocr, read, scan
from owedback.web import create_app

DEEDS = """Moulin SA                                             Invoice F-204
12 rue du Port, 13002 Marseille                       Date 5 November 2026
VAT FR40303265045                                     Due 5 December 2026

Bill to
Camille Ltd

SKU      Description                 Quantity   Unit price    Amount
FT55     Farine T55 25 kg                  40        18.00    720.00
BD10     Beurre doux 10 kg                 10         7.20     72.00

                                     Net total                 792.00
                                     VAT 5.5 %                  43.56
                                     Total EUR                 835.56

Bank account IBAN FR76 3000 6000 0112 3456 7890 189
"""


@pytest.fixture
def config(tmp_path: Path) -> Config:
    return from_environment(tmp_path / "data", url="http://localhost", scanner=True)


def printed(sample: samples.Sample) -> Image.Image:
    """The page of an invented invoice, as a scanner sees it: a picture without any text."""
    return pypdfium2.PdfDocument(samples.pdf(sample))[0].render(scale=200 / 72).to_pil().convert("RGB")


def copies(*pages: tuple[str, str] | str) -> list[Invoice]:
    """What is believed of these pages. One text: both copies are the same."""
    return scan.believe([p if isinstance(p, tuple) else (p, p) for p in pages], ("Camille Ltd",))


# --- with the real networks -------------------------------------------------------------------------------------------------


def test_a_pile_of_scans_is_read_here_and_takes_part_in_the_checks(camille: Visitor, config: Config) -> None:
    first, second = samples.pair()
    sheets, out = [printed(first), printed(second)], io.BytesIO()
    sheets[0].save(out, "PDF", save_all=True, append_images=sheets[1:], resolution=200, quality=80)
    sent = send(camille, out.getvalue())
    assert sent["waiting"] and "Being read" in camille.get("/app").text
    assert scans.read_next(config) == scans.DONE and scans.read_next(config) == scans.NOTHING
    done = camille.get(sent["state_url"]).json
    assert not done["waiting"] and done["error"] == "" and [i["number"] for i in done["invoices"]] == [first.number, second.number]
    rows = db.every(camille.con, "SELECT * FROM invoices ORDER BY id")
    assert [(r["source"], r["reading"], r["issue_date"]) for r in rows] == [("scan", "verified", first.day.isoformat()), ("scan", "verified", second.day.isoformat())]
    typed = Visitor(camille.app).sign_up("Dominique")  # the same two invoices, received as files with text
    for sample in (first, second):
        send(typed, samples.pdf(sample), "invoice.pdf")
    twins = db.every(camille.con, "SELECT * FROM invoices WHERE workspace_id = ? ORDER BY id", typed.shop.ws_id)
    for mine, twin in zip(rows, twins, strict=True):
        assert (mine["net_total"], mine["gross_total"], mine["due_date"]) == (twin["net_total"], twin["gross_total"], twin["due_date"])
        assert {f: v["amount"] for f, v in camille.shop.findings(mine["id"]).items()} == {f: v["amount"] for f, v in camille.shop.findings(twin["id"]).items()}
    assert camille.shop.findings(rows[1]["id"]) and pages_used(camille) == 0
    shown = camille.get(done["invoices"][1]["url"]).text
    assert "The sums prove the amounts copied from the picture" in shown and "Scan or photo" in shown


@pytest.mark.parametrize("turn", [183, 88])
def test_a_photo_can_be_upside_down_or_lie_on_its_side(turn: int) -> None:
    """Taken by hand in a kitchen: crooked, a little blurred, in poor light, on a dark table."""
    sample = samples.pair()[0]
    photo = printed(sample).filter(ImageFilter.GaussianBlur(0.8)).rotate(turn, Image.Resampling.BICUBIC, expand=True, fillcolor=(70, 55, 45))
    light = np.linspace(0.55, 1.0, photo.width)[None, :, None]
    noisy = np.asarray(photo, np.float32) * light + np.random.default_rng(7).normal(0, 5, (photo.height, photo.width, 1))
    out = io.BytesIO()
    Image.fromarray(noisy.clip(0, 255).astype(np.uint8)).save(out, "JPEG", quality=70)
    (invoice,) = scan.believe(scan.copy(out.getvalue(), "picture"))
    assert (invoice.source, invoice.reading, invoice.doubts) == ("scan", "verified", [])
    assert (invoice.number, invoice.issue_date) == (sample.number, sample.day) and len(invoice.lines) == len(sample.sales)


def test_a_picture_without_an_invoice_and_a_damaged_one() -> None:
    assert scan.believe(scan.copy(picture(), "picture")) == []
    with pytest.raises(ReadError, match="broken_picture"):
        scan.copy(picture()[:400], "picture")


def test_a_reader_that_takes_too_long_is_stopped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(scan, "START", 0.05)
    monkeypatch.setattr(scan, "PER_PAGE", 0)
    with pytest.raises(ReadError, match="slow_scan"):
        scan.copy(picture(), "picture")


# --- what is believed of a copied page ------------------------------------------------------------------------------------------


def test_two_copies_that_agree_are_believed() -> None:
    (invoice,) = copies(DEEDS)
    assert (invoice.reading, invoice.doubts, invoice.source, invoice.seller.name, invoice.seller.vat_id) == ("verified", [], "scan", "Moulin SA", "FR40303265045")
    assert (invoice.number, invoice.issue_date, invoice.due_date, invoice.gross_total) == ("F-204", date(2026, 11, 5), date(2026, 12, 5), Decimal("835.56"))
    assert invoice.ibans == ["FR7630006000011234567890189"] and [line.sku for line in invoice.lines] == ["FT55", "BD10"]


@pytest.mark.parametrize(("old", "new", "doubt"), [
    ("Invoice F-204", "Invoice F-264", "unsure_number"), ("Date 5 November", "Date 6 November", "unsure_issue_date"), ("Due 5 December", "Due 8 December", "unsure_due_date"),
    ("Moulin SA", "Moutin SA", "unsure_supplier"),
])
def test_what_the_sums_do_not_prove_needs_both_copies(old: str, new: str, doubt: str) -> None:
    for pair in ((DEEDS, DEEDS.replace(old, new)), (DEEDS.replace(old, new), DEEDS)):
        (invoice,) = copies(pair)
        assert (invoice.reading, invoice.doubts) == ("to_confirm", [doubt])


def test_an_account_a_tax_number_and_a_code_misread() -> None:
    (invoice,) = copies(DEEDS.replace("7890 189", "7890 188"))
    assert invoice.ibans == [] and invoice.doubts == ["unsure_bank_account"]  # its own control digits say that it is wrong
    (invoice,) = copies((DEEDS, DEEDS.replace("FR40303265045", "FR40303265046").replace("BD10 ", "8D10 ")))
    assert (invoice.reading, invoice.seller.vat_id, [line.sku for line in invoice.lines]) == ("verified", "", ["FT55", ""])  # left empty rather than wrong
    nobody = DEEDS.replace("Moulin SA", "         ").replace("12 rue du Port, 13002 Marseille", " " * 31).replace("VAT FR", "TVA FR")
    assert [(i.seller.name, i.seller.vat_id, i.doubts) for i in copies(nobody)] == [("", "FR40303265045", ["no_supplier"])]
    guess = DEEDS.replace("Moulin SA", "Le Moulin").replace("VAT FR40303265045", "Open every day   ")
    assert copies(guess)[0].doubts == ["unsure_supplier"] and copies(DEEDS.replace("Moulin SA", "Le Moulin"))[0].doubts == []


def test_a_wrong_digit_in_an_amount_is_never_proven() -> None:
    wrong = DEEDS.replace("720.00", "729.00")
    (invoice,) = copies(wrong)
    assert (invoice.reading, invoice.doubts) == ("to_confirm", ["sum_mismatch"])
    (invoice,) = copies((wrong, DEEDS))  # the other copy is proven: it is the one that is kept
    assert (invoice.reading, invoice.gross_total) == ("verified", Decimal("835.56"))


def test_one_long_invoice_or_a_pile_of_them() -> None:
    head, foot = DEEDS.split("BD10", 1)
    (whole,) = copies(head, "BD10" + foot)
    assert (whole.reading, len(whole.lines)) == ("verified", 2)
    pile = copies(DEEDS, DEEDS.replace("F-204", "F-231"), head.replace("F-204", "F-240"), "BD10" + foot)
    assert [(i.number, i.reading, len(i.lines)) for i in pile] == [("F-204", "verified", 2), ("F-231", "verified", 2), ("F-240", "verified", 2)]


def test_the_share_capital_is_not_an_amount_to_pay() -> None:
    (invoice,) = copies(DEEDS.replace("43.56", "48.56") + "\nMoulin SA au capital de 750 000,00 €   RCS Marseille 303 265 045\n")
    assert (invoice.reading, invoice.gross_total) == ("to_confirm", Decimal("835.56"))


# --- the page as rows of text --------------------------------------------------------------------------------------------------


def zones(*rows: tuple[int, list[tuple[int, str]]], slope: float = 0.0) -> list[ocr.Zone]:
    """Pieces of writing with letters of 10 pixels, on a page 1000 pixels wide."""
    return [ocr.Zone(x + 5 * len(text), y + slope * (x + 5 * len(text)), 10 * len(text) + 12, 20, math.atan(slope), text, 1.0) for y, cells in rows for x, text in cells]


def test_rows_and_columns_keep_their_place() -> None:
    table = (100, [(50, "Item"), (500, "Qty"), (800, "Amount")]), (140, [(50, "Farine T55 25 kg"), (520, "4"), (820, "72.00")]), (180, [(50, "Beurre doux 10 kg"), (520, "1"), (830, "7.20")])
    flat = ocr.layout(zones(*table), (1000, 1400))
    assert [re.split(r"\s{2,}", line.strip()) for line in flat.splitlines()] == [["Item", "Qty", "Amount"], ["Farine T55 25 kg", "4", "72.00"], ["Beurre doux 10 kg", "1", "7.20"]]
    for slope in (0.09, -0.09):  # a page held crooked: the end of a row is three rows lower than its beginning
        assert [line.split() for line in ocr.layout(zones(*table, slope=slope), (1000, 1400)).splitlines()] == [line.split() for line in flat.splitlines()]
    assert ocr.layout([], (1000, 1400)) == ""


def test_an_amount_printed_half_a_line_lower_goes_back_to_its_row() -> None:
    page_ = zones((100, [(50, "Tomates cerises"), (500, "4"), (600, "2.50")]), (114, [(820, "10.00")]), (150, [(50, "Total net"), (820, "10.00")]))
    assert [line.split() for line in ocr.layout(page_, (1000, 1400)).splitlines()] == [["Tomates", "cerises", "4", "2.50", "10.00"], ["Total", "net", "10.00"]]


@pytest.mark.parametrize(("text", "gaps", "read"), [
    ("12kg", [2, 5, 2], "12 kg"), ("40sac18.00", [2, 5, 2, 2, 12, 2, 2, 2, 2], "40 sac  18.00"), ("T55", [2, 2], "T55"), ("Farine", [2, 2, 2, 2, 2], "Farine"), ("2026", [2, 3, 2], "2026"),
])
def test_forgotten_spaces_come_back(text: str, gaps: list[int], read: str) -> None:
    places = [0.0]
    for gap in gaps:
        places.append(places[-1] + gap)
    assert ocr._spaced(list(text), places) == read


def test_the_smallest_rectangle_around_a_tilted_line() -> None:
    angle = math.radians(12)
    corners = [(100 + u * math.cos(angle) - v * math.sin(angle), 80 + u * math.sin(angle) + v * math.cos(angle)) for u in (-60, 60) for v in (-7, 7)]
    assert ocr.smallest([*corners, (100.0, 80.0)]) == pytest.approx((100, 80, 120, 14, angle), abs=1e-3)
    spots = np.zeros((200, 300))
    spots[40:52, 30:150], spots[90:100, 200:280], spots[150:152, 10:12] = 0.9, 0.9, 0.9
    found = sorted(ocr.rectangles(spots))
    assert [(round(x), round(y)) for x, y, *_ in found] == [(90, 46), (240, 95)]  # and the speck of dust is left out


@pytest.mark.parametrize(("tilt", "slant", "bend"), [(2.4, 0, 0), (-6, 0, 0), (-1.1, 0, 0), (0, 0.16, 0), (3, -0.22, 0), (0, 0, 0.05), (2, 0, -0.05)])
def test_rows_stay_rows_on_paper_seen_from_the_side(tilt: float, slant: float, bend: float) -> None:
    """Tilted, slanted or curved. Only the descriptions are long enough to say how much a row goes down, not always well, and they all stand on the left:
    the amounts are far away on the right."""
    width, height = 1140, 1565
    for seed in range(12):
        dice, zones, written = np.random.default_rng(seed), [], []
        for k in range(38):
            cells = [(60, 44, f"{1000 + 7 * k}"), (240, 150, f"Article {k} en carton"), (640, 24, f"{k % 9 + 1}"), (800, 60, f"{k + 3},40"), (1040, 70, f"{11 * k + 5},20")]
            written.append(" ".join(text for *_, text in cells))
            up = 110 + 34 * k - height / 2
            for x, long, text in cells:
                far = x / width - 0.5
                y = height / 2 + up * (1 + slant * far) + width * (math.tan(math.radians(tilt)) * far + bend * far * far)
                angle = 0 if k % 4 == 0 else math.atan(slant * up / width + math.tan(math.radians(tilt)) + 2 * bend * far) + dice.normal(0, 1.5 / long)
                zones.append(ocr.Zone(x, y + dice.normal(0, 0.8), long, 30, angle, text, 1.0))
        assert [" ".join(line.split()) for line in ocr.layout(zones, (width, height)).splitlines()] == written


# --- who reads, and who reads next ------------------------------------------------------------------------------------------------


@pytest.fixture
def here(monkeypatch: pytest.MonkeyPatch) -> Callable[..., None]:
    """This computer reads what the test decides."""

    def answers(*texts: str) -> None:
        waiting = list(texts)

        def copy(data: bytes, kind: str, pages: int = 1, threads: int = 2) -> scan.Copies:
            text = waiting.pop(0) if len(waiting) > 1 else waiting[0]
            if len(text) < 20:
                raise ReadError(text)
            return [(text, text)]

        monkeypatch.setattr(scan, "copy", copy)

    answers(DEEDS)
    return answers


@pytest.fixture
def both(config: Config, monkeypatch: pytest.MonkeyPatch) -> Iterator[Config]:
    """An installation that reads scans, and has the AI for the others."""
    monkeypatch.setattr(ai, "RETRIES", 0)
    with Claude() as claude:
        claude.pages = [page()]
        yield replace(config, **claude.settings)


@pytest.fixture
def robin(both: Config) -> Visitor:
    return Visitor(create_app(both)).sign_up("Robin")


UNPROVEN = DEEDS.replace("43.56", "48.56")


def test_the_ai_never_sees_what_is_proven_here(robin: Visitor, both: Config, here: Callable) -> None:
    send(robin, picture())
    assert scans.read_next(both, books.BY_AI) == scans.NOTHING and scans.read_next(both, books.HERE) == scans.DONE and scans.read_next(both) == scans.NOTHING
    assert (document(robin)["status"], document(robin)["reader"], pages_used(robin)) == ("read", "scan", 0)


def test_the_ai_has_a_look_at_what_is_not_proven(robin: Visitor, both: Config, here: Callable) -> None:
    here(UNPROVEN)
    sent = send(robin, picture())
    assert scans.read_next(both) == scans.DONE
    row = db.one(robin.con, "SELECT * FROM invoices")
    assert (row["reading"], row["source"], document(robin)["status"], document(robin)["step"], pages_used(robin)) == ("to_confirm", "scan", "waiting", "ai", 1)
    assert "The AI is reading it" in robin.get(f"/app/invoices/{row['id']}").text and robin.get(sent["state_url"]).json["waiting"]
    assert scans.read_next(both) == scans.DONE and scans.read_next(both) == scans.NOTHING
    row = db.one(robin.con, "SELECT * FROM invoices")
    assert (row["reading"], row["source"], document(robin)["reader"], db.value(robin.con, "SELECT invoices FROM usage")) == ("verified", "ai", "ai", 1)


def test_the_ai_gets_what_this_computer_cannot_read_at_all(robin: Visitor, both: Config, here: Callable) -> None:
    for problem, colour in (("scan_unreadable", "white"), ("slow_scan", "ivory")):
        here(problem)
        sent = send(robin, picture(colour=colour))
        assert scans.read_next(both) == scans.DONE and robin.get(sent["state_url"]).json["waiting"]
        assert scans.read_next(both) == scans.DONE and document(robin)["status"] == "read"
    here("broken_picture")
    sent = send(robin, picture(colour="beige"))
    assert scans.read_next(both) == scans.DONE and scans.read_next(both) == scans.NOTHING and "damaged" in robin.get(sent["state_url"]).json["error"]
    assert pages_used(robin) == 2


def test_without_pages_left_the_first_reading_waits_for_a_person(robin: Visitor, both: Config, here: Callable) -> None:
    robin.con.execute("INSERT INTO usage (workspace_id, month, ai_pages) VALUES (?, ?, 5)", (robin.shop.ws_id, books.month_of()))
    here(UNPROVEN)
    sent = send(robin, picture())
    assert scans.read_next(both) == scans.DONE and scans.read_next(both) == scans.NOTHING
    (found,) = robin.get(sent["state_url"]).json["invoices"]
    shown = robin.get(found["url"]).text
    assert document(robin)["status"] == "read" and pages_used(robin) == 5 and "The numbers are right" in shown and "Let the AI read it" in shown


def test_a_company_that_refuses_the_ai_keeps_this_reader(robin: Visitor, both: Config, here: Callable) -> None:
    robin.con.execute("UPDATE workspaces SET ai = 0")
    here(UNPROVEN)
    send(robin, picture())
    assert scans.read_next(both) == scans.DONE and scans.read_next(both) == scans.NOTHING and pages_used(robin) == 0
    here("scan_unreadable")
    sent = send(robin, picture(colour="ivory"))
    assert scans.read_next(both) == scans.DONE
    answer = robin.get(sent["state_url"]).json
    assert "Take it again from above" in answer["error"] and answer["type_url"] and scans.read_next(both) == scans.NOTHING


def test_a_demonstration_reads_scans_too(app: Flask, config: Config, here: Callable) -> None:
    visitor = Visitor(app)
    visitor.post("/demo")
    assert send(visitor, picture())["waiting"] and scans.read_next(config) == scans.DONE and document(visitor)["status"] == "read"


def test_a_file_that_stops_the_computer_is_tried_twice(camille: Visitor, config: Config, here: Callable) -> None:
    send(camille, picture())
    for left in ("waiting", "failed"):
        camille.con.execute("UPDATE documents SET status = 'reading'")  # the computer stopped in the middle
        scans.resume(config)
        assert document(camille)["status"] == left
    assert document(camille)["error"] == "slow_scan" and "could not finish" in camille.get("/app").text


def test_what_waited_for_a_reader_is_read_once_there_is_one(camille: Visitor, config: Config, here: Callable) -> None:
    camille.app.config["OWEDBACK"] = replace(config, scanner=False)
    assert "not installed here" in send(camille, picture())["error"] and "not installed here" in send(camille, picture("PDF"))["error"]
    camille.app.config["OWEDBACK"] = config
    scans.resume(config)
    assert [scans.read_next(config) for _ in range(3)] == [scans.DONE, scans.DONE, scans.NOTHING]
    assert [d["status"] for d in db.every(camille.con, "SELECT status FROM documents")] == ["read", "read"]


def test_a_very_long_scan_is_refused_at_once(camille: Visitor, here: Callable) -> None:
    sent = send(camille, picture("PDF", (60, 80), scan.MAX_PAGES + 1))
    assert "40 pages at most" in sent["error"] and not sent["waiting"]


def test_a_letter_taken_for_another_does_not_hide_a_price_rise(camille: Visitor, config: Config, here: Callable) -> None:
    dearer = DEEDS.replace("F-204", "F-231").replace("5 November", "3 December").replace("5 December", "2 January").replace("Due 2 January 2026", "Due 2 January 2027")
    dearer = dearer.replace("Beurre doux 10 kg ", "Beurre d0ux 1O kg ").replace("BD10 ", "8D10 ").replace(" 7.20     72.00", " 7.90     79.00").replace("792.00", "799.00").replace("43.56", "43.95").replace("835.56", "842.95")
    here(DEEDS, dearer)
    for colour in ("white", "ivory"):
        send(camille, picture(colour=colour))
        scans.read_next(config)
    last = db.one(camille.con, "SELECT * FROM invoices ORDER BY id DESC")
    assert last["reading"] == "verified" and camille.shop.findings(last["id"])["price_up"]["amount"] == 7_000_000
    assert db.value(camille.con, "SELECT COUNT(*) FROM items") == 2


def test_two_items_that_only_look_alike_are_not_mixed() -> None:
    assert blurred("Leergutpfand 20 x 0,5l") == blurred("Leergutpfand 20 x 0,51") and blurred("Vis M6 x 50") != blurred("Vis M6 x 60") and blurred("Café 1 kg") != blurred("Café 2 kg")


def test_the_free_comparison_says_where_scans_are_read(app: Flask, here: Callable) -> None:
    visitor = Visitor(app)
    answer = visitor.post("/compare", one=(io.BytesIO(picture()), "a.jpg"), two=(io.BytesIO(picture(colour="ivory")), "b.jpg"))
    assert answer.status_code == 422 and answer.text.count("once you have an account") == 2


def test_the_pages_say_who_reads_scans(camille: Visitor, robin: Visitor) -> None:
    for path in ("/pricing", "/", "/privacy", "/developers"):
        mine, theirs = camille.get(path).text, robin.get(path).text
        assert ("Anthropic" in mine) is False and "{" not in re.sub(r"(?s)<(script|style|pre|code).*?</\1>", "", mine + theirs)
    assert "Difficult pages read by AI" in robin.get("/pricing").text and "Difficult pages" not in camille.get("/pricing").text and "Scans and photos" in camille.get("/pricing").text
    assert "small neural networks" in camille.get("/").text and "larger AI" in robin.get("/").text and "could not prove" in robin.get("/app/settings").text


def test_a_wrong_total_does_not_send_a_person_after_a_missing_line() -> None:
    """The lines give the printed total before VAT: only the last sum is wrong, and the page says so."""
    lines = [samples.Sale("CR-24", "Entretien", Decimal(1), Decimal("180.00")), samples.Sale("JP-02", "Joint", Decimal(2), Decimal("34.50"))]
    right = samples.Sample(*samples.seller("cold", "fr"), "CS-055", date(2026, 12, 11), lines, "fr")
    for sample, doubts in ((right, []), (replace(right, printed_total=Decimal("321.00")), ["total_mismatch"])):
        (invoice,) = read(samples.pdf(sample), "invoice.pdf")
        assert (invoice.net_total, invoice.gross_total, invoice.doubts) == (Decimal(249), sample.totals[2], doubts)
