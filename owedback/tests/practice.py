"""Draws the invented invoices of the folder `exercice`: a trial can be practised from end to end before the first real one.

uv run --extra scans python tests/practice.py
"""

from __future__ import annotations

import io
from datetime import date, timedelta
from decimal import Decimal as D
from pathlib import Path

from owedback import samples
from owedback.money import cents, show_money
from owedback.pdfwrite import Page, build
from owedback.samples import FOOD, Sale, Sample, name, seller

FOLDER = Path(__file__).parent.parent / "exercice"
WHOLESALER = ("Épicerie en gros Talmeray (exemple)", "FR00999999906")
SHELF = (
    ("1003", "Sel fin de mer 10 kg", 2, "7.90"), ("1010", "Sucre glace 10 kg", 3, "14.60"), ("1017", "Chocolat noir 5 kg", 2, "48.50"), ("1024", "Pépites de chocolat 6 kg", 1, "52.80"),
    ("1031", "Poudre d'amandes 5 kg", 2, "46.20"), ("1038", "Noisettes entières 1 kg", 4, "13.90"), ("1045", "Raisins secs 5 kg", 2, "17.40"), ("1052", "Miel toutes fleurs 3 kg", 1, "24.70"),
    ("1059", "Confiture d'abricot 5 kg", 3, "15.80"), ("1066", "Crème liquide 6 x 1 L", 4, "25.20"), ("1073", "Lait entier 6 x 1 L", 8, "6.90"), ("1080", "Oeufs calibre M x 180", 4, "31.50"),
    ("1087", "Emmental râpé 2,5 kg", 3, "19.90"), ("1094", "Jambon cuit 4 kg", 2, "28.40"), ("1101", "Huile de tournesol 10 L", 2, "22.60"), ("1108", "Gélatine en feuilles 1 kg", 1, "29.30"),
    ("1115", "Vanille en gousses x 25", 1, "34.00"), ("1122", "Pommes surgelées 10 kg", 2, "21.70"), ("1129", "Framboises surgelées 1 kg", 6, "8.80"), ("1136", "Cassonade 1 kg x 10", 2, "18.30"),
    ("1143", "Cacao en poudre 1 kg", 3, "16.40"), ("1150", "Praliné 5 kg", 1, "57.90"), ("1157", "Fondant blanc 7 kg", 2, "20.50"), ("1164", "Nappage neutre 8 kg", 1, "27.60"),
    ("1171", "Café en grains 1 kg", 5, "14.90"), ("1178", "Sucre cristal 25 kg", 4, "26.80"), ("1185", "Semoule fine 5 kg", 2, "8.40"), ("1192", "Fécule de maïs 5 kg", 2, "11.20"),
)


def invoices() -> dict[str, Sample]:
    """Three months of a bakery, with the mistakes that LISEZ-MOI.md tells to look for."""
    say, found = lambda key, **values: name(key, "fr", **values), {}  # noqa: E731
    for month, label in ((10, "octobre"), (11, "novembre"), (12, "decembre")):
        last = month == 12
        mill = [
            Sale("FL25", say("flour"), D(10), D("19.80") if last else D("18.00"), vat=FOOD), Sale("BT10", say("butter"), D(3), D("68.00"), vat=FOOD),
            Sale("PS12", say("passata", size=640 if last else 700), D(5), D("14.40"), vat=FOOD), Sale("YS01", say("yeast"), D(4), D("6.20"), vat=FOOD),
        ]
        found[f"moulin-{label}"] = Sample(*seller("mill", "fr"), f"NM-26{month}-041", date(2026, month, 5), mill, "fr")
        pack = [Sale("BG1K", say("bags"), D(4), D("46.00"), discount=D(5) if last else D(10)), Sale("CB10", say("boxes"), D(6), D("21.50")), Sale("FF30", say("film"), D(3), D("9.80"))]
        if last:
            pack.append(Sale("ENV", say("green"), D(1), D("9.50")))
        found[f"emballages-{label}"] = Sample(*seller("pack", "fr"), f"BP-26{month}-117", date(2026, month, 7), pack, "fr")
        if not last:
            drinks = [Sale("CO33", say("cola"), D(12), D("14.10"), vat=FOOD), Sale("WA50", say("water"), D(10), D("6.90"), vat=FOOD), Sale("OJ06", say("juice"), D(4), D("11.60"), vat=FOOD)]
            found[f"boissons-{label}"] = Sample(*seller("drinks", "fr"), f"HD-26{month}-388", date(2026, month, 9), drinks, "fr")
    cold = [Sale("CR-24", say("service"), D(1), D("180.00")), Sale("SEAL", say("seal"), D(2), D("34.50"))]
    found["froid-decembre"] = Sample(*seller("cold", "fr"), "CS-2612-055", date(2026, 12, 11), cold, "fr", printed_total=D("321.00"))
    return found


def long_invoice(first: int = 20) -> bytes:
    """An invoice of two pages, with the amount carried from one to the other."""
    pages, total, rows = [], D(0), [(sku, title, D(count), D(price)) for sku, title, count, price in SHELF]
    money = lambda value: show_money(value, "EUR", "fr").replace("\u202f", " ")  # noqa: E731
    for number, part in enumerate((rows[:first], rows[first:]), 1):
        page = Page()
        page.text(48, 62, WHOLESALER[0], 15, True)
        page.text(48, 78, f"TVA {WHOLESALER[1]}", 8.5, grey=0.4)
        page.right(547, 62, "Facture N° TA-2612-730", 13, True)
        page.right(547, 80, "Date : 14/12/2026")
        page.right(547, 94, f"Échéance : {date(2026, 12, 14) + timedelta(days=30):%d/%m/%Y}")
        page.right(547, 806, f"Page {number}/2", 8.5)
        page.text(48, 806, "Document d'exemple. Ces entreprises n'existent pas.", 8, grey=0.45)
        if number == 1:
            for k, text in enumerate(("Facturé à", *samples.BUYER["fr"])):
                page.text(48, 118 + 13 * k, text)
        top = 190
        for x, title in ((48, "Article"), (112, "Désignation")):
            page.text(x, top, title, 8.5, True)
        for x, title in ((345, "Quantité"), (440, "Prix unitaire"), (547, "Montant")):
            page.right(x, top, title, 8.5, True)
        page.line(48, top + 6, 547, top + 6, 0.9, 0.4)
        y = top + 24
        if total:
            page.text(112, y, "Report page précédente")
            page.right(547, y, money(total))
            y += 24
        for sku, title, count, price in part:
            page.text(48, y, sku)
            page.text(112, y, title)
            page.right(345, y, str(count))
            page.right(440, y, money(price))
            page.right(547, y, money(count * price))
            total += count * price
            y += 24
        if number == 1:
            page.right(440, y + 6, "À reporter", bold=True)
            page.right(547, y + 6, money(total), bold=True)
        pages.append(page)
    tax = cents(total * FOOD / 100)
    for k, (title, value) in enumerate((("Total HT", total), ("TVA 5,5 %", tax), ("Total TTC", total + tax))):
        pages[-1].text(360, y + 18 + 18 * k, title, bold=k == 2)
        pages[-1].right(547, y + 18 + 18 * k, money(value), bold=k == 2)
    return build(pages, "Facture TA-2612-730")


def photos(pdf: bytes, tilt: float) -> list[bytes]:
    """The pages as a phone sees them: a little turned, a little soft, on a table."""
    import pypdfium2
    from PIL import Image, ImageFilter

    out = []
    for k, page in enumerate(pypdfium2.PdfDocument(pdf)):
        sheet = page.render(scale=165 / 72).to_pil().convert("RGB").filter(ImageFilter.GaussianBlur(0.7))
        turned = sheet.rotate(tilt * (-1) ** k, Image.Resampling.BICUBIC, expand=True, fillcolor=(96, 78, 62))
        table = Image.new("RGB", (turned.width + 120, turned.height + 120), (96, 78, 62))
        table.paste(turned, (60, 60))
        table.save(buffer := io.BytesIO(), "JPEG", quality=68)
        out.append(buffer.getvalue())
    return out


def main() -> None:
    FOLDER.mkdir(exist_ok=True)
    made = {key: samples.pdf(sample) for key, sample in invoices().items()}
    files = {f"{key}.pdf": data for key, data in made.items() if key not in ("emballages-decembre", "froid-decembre")}
    files["boissons-novembre-par-courrier.jpg"] = photos(made["boissons-novembre"], 1.4)[0]
    files["emballages-decembre.jpg"] = photos(made["emballages-decembre"], -1.1)[0]
    files["froid-decembre.jpg"] = photos(made["froid-decembre"], 0.8)[0]
    files |= {f"grossiste-decembre-page-{k}.jpg": data for k, data in enumerate(photos(long_invoice(), 1.2), 1)}
    for title, data in files.items():
        (FOLDER / title).write_bytes(data)
    print(f"{len(files)} files, {sum(map(len, files.values())) // 1024} KB: {FOLDER}")


if __name__ == "__main__":
    main()
