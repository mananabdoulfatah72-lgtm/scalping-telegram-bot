"""An invoice photographed page after page: put together when something proves it, by a person otherwise, and never by mistake."""

from __future__ import annotations

import io
import re
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pypdfium2
import pytest
from conftest import Visitor
from servers import Claude
from test_scans import page as answer_of_the_ai
from test_scans import pages_used, picture, send

from owedback import books, db, pdfwrite, scans, together, trial
from owedback.config import Config, from_environment
from owedback.model import load
from owedback.readers import ai, scan
from owedback.readers.pdf import Signs, read_text, signs
from owedback.web import create_app

GOODS = [
    ("FT55", "Farine T55 25 kg", 40, "18.00"), ("BD10", "Beurre doux 10 kg", 10, "7.20"), ("SC25", "Sucre cristal 25 kg", 12, "21.50"), ("LE05", "Levure 500 g", 30, "3.10"),
    ("SF10", "Sel fin 10 kg", 8, "6.40"), ("CN05", "Chocolat noir 5 kg", 6, "48.90"), ("MF03", "Miel toutes fleurs 3 kg", 4, "27.35"),
]
HEAD = """{seller:<54}Invoice {number}
12 rue du Port, 13002 Marseille                       Date 5 November 2026
VAT {vat:<50}Due 5 December 2026

Bill to
Camille Ltd
"""
COLUMNS = "SKU      Description                 Quantity   Unit price    Amount"


def sheets(
    *cut: int, number: str = "F-310", seller: str = "Moulin SA", vat: str = "FR40303265045", first: int = 0, again: bool = True, carry: bool = False, marks: bool = False, ends: bool = True
) -> list[str]:
    """The pages of an invented invoice. `cut`: how many lines on each; `again`: the number stands on every page; `carry`: what a page comes to is written at its foot."""
    pages, total, done = [], Decimal(0), first
    for k, size in enumerate(cut, 1):
        rows = [HEAD.format(seller=seller, number=number, vat=vat)] if k == 1 else [f"{seller:<54}Invoice {number}", ""] if again else []
        rows.append(COLUMNS)
        if carry and k > 1:
            rows.append(f"{'Brought forward':>54}{total:>12.2f}")
        for sku, name, quantity, price in (GOODS * 3)[done : done + size]:
            net = quantity * Decimal(price)
            total += net
            rows.append(f"{sku:<9}{name:<28}{quantity:>8}{price:>13}{net:>10.2f}")
        done += size
        if carry and k < len(cut):
            rows.append(f"{'Carried forward':>54}{total:>12.2f}")
        if k == len(cut) and ends:
            tax = (total * Decimal("0.055")).quantize(Decimal("0.01"))
            rows += ["", *(f"{label:>50}{value:>16.2f}" for label, value in (("Net total", total), ("VAT 5.5 %", tax), ("Total EUR", total + tax)))]
        if marks:
            rows += ["", f"{f'Page {k}/{len(cut)}':>66}"]
        pages.append("\n".join(rows))
    return pages


def total_of(count: int, first: int = 0) -> Decimal:
    net = sum((quantity * Decimal(price) for _, _, quantity, price in (GOODS * 3)[first : first + count]), Decimal(0))
    return net + (net * Decimal("0.055")).quantize(Decimal("0.01"))


@pytest.fixture
def config(tmp_path: Path) -> Config:
    return from_environment(tmp_path / "data", url="http://localhost", scanner=True)


@pytest.fixture
def shoot(monkeypatch: pytest.MonkeyPatch) -> Callable[..., list[dict]]:
    """Photos of these pages are sent, then read here: what the networks copy is decided by the test."""
    written: dict[bytes, str] = {}
    monkeypatch.setattr(scan, "copy", lambda data, kind, pages=1, threads=2: [(written[data], written[data])])

    def photos(visitor: Visitor, *texts: str, read: bool = True) -> list[dict]:
        sent = []
        for text in texts:
            photo = picture("PNG", (40, 30), colour=f"#{len(written) + 1:06x}")
            written[photo] = text
            sent.append(send(visitor, photo, f"photo-{len(written)}.png"))
            assert not read or scans.read_next(visitor.app.config["OWEDBACK"], books.HERE) == scans.DONE
        return sent

    return photos


def entered(visitor: Visitor) -> list[tuple]:
    """Each invoice: its number, whether it is proven, its lines, its total and the photos it was read on."""
    con, found = visitor.con, []
    for row in db.every(con, "SELECT * FROM invoices ORDER BY id"):
        invoice = load(row["data"])
        photos = [int(re.sub(r"\D", "", file["filename"])) for file in books.pages_of(con, row["document_id"])]
        found.append((invoice.number, invoice.reading, len(invoice.lines), invoice.gross_total, photos))
    return found


# --- without asking -----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("order", [(0, 1), (1, 0)])
@pytest.mark.parametrize("again", [True, False])
def test_two_photos_make_one_invoice(camille: Visitor, shoot: Callable, order: tuple[int, int], again: bool) -> None:
    """Whatever comes first, and even when nothing on the second page says which invoice it belongs to."""
    pages = sheets(3, 4, again=again)
    sent = shoot(camille, *(pages[k] for k in order))
    assert entered(camille) == [("F-310", "verified", 7, total_of(7), [order.index(0) + 1, order.index(1) + 1])]
    for photo in sent:
        state = camille.get(photo["state_url"]).json
        assert (state["joined"], len(state["invoices"]), state["error"], state["waiting"]) == ("2 pages put together", 1, "", False)
    shown = camille.get(state["invoices"][0]["url"]).text
    assert "2 pages put together" in shown and shown.index("Page 1") < shown.index("Page 2") and shown.count("Download the original file") == 2 and "Is a page missing?" not in shown
    assert db.value(camille.con, "SELECT invoices FROM usage") == 1 and db.value(camille.con, "SELECT COUNT(*) FROM documents WHERE copies != ''") == 0
    assert send(camille, picture("PNG", (40, 30), colour="#000002"), "again.png")["again"]


@pytest.mark.parametrize("order", [(0, 1, 2), (2, 1, 0), (0, 2, 1), (1, 2, 0)])
@pytest.mark.parametrize("look", [{"carry": True, "again": False}, {"marks": True}])
def test_three_pages_in_any_order(camille: Visitor, shoot: Callable, order: tuple[int, ...], look: dict) -> None:
    pages = sheets(3, 3, 1, **look)
    shoot(camille, *(pages[k] for k in order))
    assert entered(camille) == [("F-310", "verified", 7, total_of(7), [order.index(k) + 1 for k in range(3)])]


def test_the_totals_alone_on_the_last_page(camille: Visitor, shoot: Callable) -> None:
    shoot(camille, *sheets(5, 0, again=False))
    assert entered(camille) == [("F-310", "verified", 5, total_of(5), [1, 2])]


def test_a_pile_of_mixed_invoices(camille: Visitor, shoot: Callable) -> None:
    one = sheets(3, 2)
    two = sheets(2, 2, 1, number="B-77", seller="Laiterie du Val", vat="FR61954506077", first=2, again=False, carry=True)
    alone = sheets(2, number="K-5", seller="Caves Martin", vat="FR83404833048", first=5)
    shoot(camille, two[2], one[1], alone[0], two[0], one[0], two[1])
    assert sorted(entered(camille)) == [("B-77", "verified", 5, total_of(5, 2), [4, 6, 1]), ("F-310", "verified", 5, total_of(5), [5, 2]), ("K-5", "verified", 2, total_of(2, 5), [3])]
    assert db.value(camille.con, "SELECT COUNT(*) FROM findings WHERE code LIKE 'duplicate%'") == 0


def test_the_same_number_is_enough_when_a_line_was_misread(camille: Visitor, shoot: Callable) -> None:
    """One invoice to check, instead of two halves and a false alarm."""
    first, second = sheets(3, 4)
    shoot(camille, first, second.replace("293.40", "298.40"))
    ((number, reading, lines, _, photos),) = entered(camille)
    assert (number, reading, lines, photos) == ("F-310", "to_confirm", 7, [1, 2]) and db.value(camille.con, "SELECT COUNT(*) FROM findings WHERE code LIKE 'duplicate%'") == 0


# --- never by mistake -----------------------------------------------------------------------------------------------------------


def test_two_photos_of_the_same_page_stay_apart(camille: Visitor, shoot: Callable) -> None:
    first, _ = sheets(3, 4)
    shoot(camille, first, first.replace("Farine T55", "Farlne T55"))
    assert [photos for *_, photos in entered(camille)] == [[1], [2]]


def test_pages_that_do_not_belong_together_stay_apart(camille: Visitor, shoot: Callable) -> None:
    mine, theirs = sheets(3, 4, marks=True), sheets(2, 2, 1, number="B-77", seller="Laiterie du Val", vat="FR61954506077", first=1, marks=True)
    shoot(camille, mine[0], theirs[1], theirs[2])
    assert [photos for *_, photos in entered(camille)] == [[1], [2, 3]]


def test_what_a_person_checked_is_never_touched(camille: Visitor, shoot: Callable) -> None:
    first, second = sheets(3, 4)
    shoot(camille, first)
    before = camille.shop.findings(1)["reading"]["id"]
    camille.post(f"/app/problems/{before}/accept")
    shoot(camille, second)
    assert [(reading, photos) for _, reading, _, _, photos in entered(camille)] == [("confirmed", [1]), ("to_confirm", [2])]
    assert db.value(camille.con, "SELECT copies FROM documents WHERE id = 1") == ""


def test_a_decision_taken_during_the_reading_wins(camille: Visitor, config: Config, shoot: Callable, monkeypatch: pytest.MonkeyPatch) -> None:
    first, second = sheets(3, 4)
    shoot(camille, first)
    shoot(camille, second, read=False)
    find = together.find

    def slow(*args: object) -> object:
        group = find(*args)
        camille.post(f"/app/problems/{camille.shop.findings(1)['reading']['id']}/accept")
        return group

    monkeypatch.setattr(together, "find", slow)
    assert scans.read_next(config) == scans.DONE
    assert [(reading, photos) for _, reading, _, _, photos in entered(camille)] == [("confirmed", [1]), ("to_confirm", [2])]


# --- by hand -------------------------------------------------------------------------------------------------------------------


def test_a_person_adds_a_page_then_takes_it_back(camille: Visitor, config: Config, shoot: Callable) -> None:
    first, second = sheets(3, 4, again=False)
    shoot(camille, first, second.replace("293.40", "298.40"))  # nothing says that they go together
    assert [photos for *_, photos in entered(camille)] == [[1], [2]]
    shown = camille.get("/app/invoices/1").text
    assert "Is a page missing?" in shown and "photo-2.png" in shown
    waiting = camille.post("/app/invoices/1/pages", document=2).text
    assert "Its pages are being read together" in waiting and "data-watch" in waiting and scans.read_next(config) == scans.DONE
    ((_, reading, lines, _, photos),) = entered(camille)
    assert (reading, lines, photos, db.value(camille.con, "SELECT invoices FROM usage")) == ("to_confirm", 7, [1, 2], 1)
    shown = camille.get("/app/invoices/1").text
    assert "Separate the pages" in shown and "2 pages put together" in shown
    assert "read again on its own" in camille.post("/app/invoices/1/separate").text
    assert [scans.read_next(config) for _ in range(3)] == [scans.DONE, scans.DONE, scans.NOTHING]
    assert [photos for *_, photos in entered(camille)] == [[1], [2]] and db.value(camille.con, "SELECT invoices FROM usage") == 2


def test_pages_separated_by_hand_are_not_put_together_again(camille: Visitor, config: Config, shoot: Callable) -> None:
    shoot(camille, *sheets(3, 4))
    camille.post("/app/invoices/1/separate")
    while scans.read_next(config) != scans.NOTHING:
        pass
    assert [photos for *_, photos in entered(camille)] == [[1], [2]]


def test_a_photo_that_could_not_be_read_alone_can_be_a_page(camille: Visitor, config: Config, shoot: Callable) -> None:
    shoot(camille, sheets(3, 4)[0], "Thank you for your order")
    assert db.value(camille.con, "SELECT status FROM documents WHERE id = 2") == "failed" and "could not be read" in camille.get("/app/invoices/1").text
    camille.post("/app/invoices/1/pages", document=2)
    assert scans.read_next(config) == scans.DONE and [photos for *_, photos in entered(camille)] == [[1, 2]]


@pytest.mark.parametrize("wrong", [1, 3, 99])
def test_only_an_open_photo_can_be_added(camille: Visitor, shoot: Callable, wrong: int) -> None:
    """Not the page itself, not the photo of an invoice that is proven, not a file that does not exist."""
    shoot(camille, sheets(3, 4)[0], sheets(2, number="K-5", seller="Caves Martin", vat="FR83404833048", first=5)[0], *sheets(4, number="Z-9", first=1))
    before = entered(camille)
    assert "already decided" in camille.post("/app/invoices/1/pages", document=wrong).text and entered(camille) == before


def test_another_company_never_sees_these_pages(camille: Visitor, shoot: Callable) -> None:
    first, second = sheets(3, 4)
    shoot(camille, first)
    other = Visitor(camille.app).sign_up("Dominique")
    shoot(other, second)
    assert [photos for *_, photos in entered(camille)] == [[1], [2]]
    assert "photo-1.png" not in other.get("/app/invoices/2").text and "already decided" in other.post("/app/invoices/2/pages", document=1).text
    assert other.post("/app/invoices/1/separate").status_code == 404


# --- what follows ----------------------------------------------------------------------------------------------------------------


def test_every_page_leaves_with_the_invoice(camille: Visitor, config: Config, shoot: Callable) -> None:
    shoot(camille, *sheets(3, 4))
    with zipfile.ZipFile(io.BytesIO(camille.get("/app/settings/export.zip").data)) as kept:
        assert {"files/photo-1.png", "files/photo-2.png"} <= {re.sub(r"files/\d+[-_ ]", "files/", name) for name in kept.namelist()}
    stored = [f for f in config.files.rglob("*") if f.is_file()]
    assert len(stored) == 2
    camille.post("/app/files/2/delete")  # a page alone: nothing happens
    assert [photos for *_, photos in entered(camille)] == [[1, 2]]
    camille.post("/app/files/1/delete")
    assert entered(camille) == [] and db.value(camille.con, "SELECT COUNT(*) FROM documents") == 0 and not any(f.exists() for f in stored)


def test_a_trial_counts_invoices_not_photos(camille: Visitor, shoot: Callable) -> None:
    shoot(camille, *sheets(3, 4), *sheets(2, number="K-5", seller="Caves Martin", vat="FR83404833048", first=5))
    line = trial.measure(camille.con, camille.shop.ws, "bakery", "yes", None)
    assert (line["files"], line["pictures"], line["pictures_alone"], line["invoices"]) == ("3", "2", "2", "2")


def test_in_french(app: object, shoot: Callable) -> None:
    visitor = Visitor(app, "fr").sign_up("Camille")
    shoot(visitor, sheets(3, 4, marks=True)[0])
    shown = visitor.get("/app/invoices/1").text
    assert "a d’autres pages, et elles ne sont pas là" in shown and "Ajoutez la photo de l’autre page" in shown and "n’ont pas été trouvés" not in shown
    shoot(visitor, sheets(3, 4, marks=True)[1])
    shown = visitor.get("/app/invoices/1").text
    assert "2 pages réunies" in shown and "Séparer les pages" in shown and "Voir les pages d’origine" in shown


# --- with the AI -------------------------------------------------------------------------------------------------------------------


@pytest.fixture
def both(config: Config, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Config, Claude]]:
    monkeypatch.setattr(ai, "RETRIES", 0)
    with Claude() as claude:
        claude.pages = [answer_of_the_ai()]
        yield replace(config, **claude.settings), claude


def test_the_ai_waits_for_the_next_photo_and_gives_its_pages_back(both: tuple[Config, Claude], shoot: Callable) -> None:
    config, claude = both
    robin = Visitor(create_app(config)).sign_up("Robin")
    first, second = sheets(3, 4, again=False)
    shoot(robin, first)
    assert pages_used(robin) == 1 and db.value(robin.con, "SELECT step FROM documents") == "ai"  # its turn would come now
    shoot(robin, second, read=False)
    assert scans.read_next(config, books.BY_AI) == scans.NOTHING  # but the next photo can be the other page
    assert scans.read_next(config, books.HERE) == scans.DONE and scans.read_next(config) == scans.NOTHING
    assert entered(robin)[0][1:] == ("verified", 7, total_of(7), [1, 2]) and pages_used(robin) == 0 and claude.asked == []


def test_a_page_that_is_missing_is_not_sent_to_the_ai(both: tuple[Config, Claude], shoot: Callable) -> None:
    config, _ = both
    robin = Visitor(create_app(config)).sign_up("Robin")
    shoot(robin, sheets(3, 4, carry=True)[0])
    assert scans.read_next(config) == scans.NOTHING and pages_used(robin) == 0 and "has other pages" in robin.get("/app/invoices/1").text


def test_the_ai_reads_the_pages_of_an_invoice_in_one_go(both: tuple[Config, Claude], shoot: Callable) -> None:
    config, claude = both
    robin = Visitor(create_app(config)).sign_up("Robin")
    first, second = sheets(3, 4)
    shoot(robin, second.replace("293.40", "298.40"), first)
    assert pages_used(robin) == 2 and scans.read_next(config) == scans.DONE
    ((_, asked),) = claude.asked
    *photos, task = asked["messages"][0]["content"]
    assert [block["type"] for block in photos] == ["image", "image"] and "pages of one invoice" in task["text"]
    assert [(reading, photos) for _, reading, _, _, photos in entered(robin)] == [("verified", [2, 1])]


# --- what a page says of its place --------------------------------------------------------------------------------------------------


def test_what_a_page_says_of_its_place() -> None:
    first, second, third = sheets(3, 3, 1, carry=True, marks=True)
    assert signs(first) == Signs(1, 3, None, Decimal("1050.00"), False) and signs(second) == Signs(2, 3, Decimal("1050.00"), Decimal("1487.60"), False)
    assert signs(third) == Signs(3, 3, Decimal("1487.60"), None, True) and signs(sheets(2)[0]) == Signs(total=True)


@pytest.mark.parametrize("words", ["À reporter", "Report", "Report page précédente", "Total à reporter", "Übertrag", "Carried forward", "A riportare", "Suma y sigue", "Balance brought forward"])
def test_an_amount_carried_is_neither_a_total_nor_a_charge(words: str) -> None:
    pages = [page.replace("Carried forward", words.rjust(15)).replace("Brought forward", words.rjust(15)) for page in sheets(3, 4, carry=True)]
    whole = read_text(pages)
    assert (whole.reading, whole.gross_total, len(whole.lines), whole.charges) == ("verified", total_of(7), 7, [])
    alone = [read_text([page]) for page in pages]
    assert all("pages_missing" in invoice.doubts and not invoice.charges for invoice in alone) and alone[0].gross_total is None and alone[1].gross_total == total_of(7)


def test_a_pdf_that_lacks_a_page_says_so() -> None:
    whole = read_text(sheets(3, 4, marks=True))
    assert whole.doubts == [] and read_text(sheets(3, 4, marks=True)[1:]).doubts[0] == "pages_missing" and "pages_missing" not in read_text(sheets(3, 4)[1:]).doubts


# --- with the real networks ---------------------------------------------------------------------------------------------------------


def test_two_real_photos(camille: Visitor, config: Config) -> None:
    sheet_of = []
    for text in sheets(3, 4, again=False):
        sheet = pdfwrite.Page()
        for k, row in enumerate(text.splitlines()):
            for cell in re.finditer(r"\S+(?: \S+)*", row):
                sheet.text(40 + 7.2 * cell.start(), 70 + 17 * k, cell.group(), 10)
        sheet_of.append(sheet)
    document = pypdfium2.PdfDocument(pdfwrite.build(sheet_of, "F-310"))
    for k in (1, 0):
        out = io.BytesIO()
        document[k].render(scale=150 / 72).to_pil().convert("RGB").rotate(2 - 3 * k, expand=True, fillcolor=(70, 55, 45)).save(out, "JPEG", quality=75)
        send(camille, out.getvalue(), f"photo-{2 - k}.jpg")
        assert scans.read_next(config) == scans.DONE
    assert entered(camille) == [("F-310", "verified", 7, total_of(7), [2, 1])]
