"""Files in, invoices out: public samples written by others, then our own, then broken and hostile ones."""

from __future__ import annotations

import io
from dataclasses import replace
from datetime import date
from decimal import Decimal as D

import pytest
from conftest import SAMPLES, csv_invoice
from pypdf import PdfReader, PdfWriter

from owedback import demo, explain, readers, samples
from owedback.model import EXACT, TO_CONFIRM, VERIFIED, ReadError
from owedback.readers import pdf as pdf_reader


@pytest.mark.parametrize(
    ("name", "source", "kind", "number", "day", "seller", "net", "vat", "gross", "payable", "first"),
    [
        ("EN16931_Einfach.ubl.xml", "ubl", "invoice", "471102", date(2018, 3, 5), "Lieferant GmbH", "473", "56.87", "529.87", "529.87", ("Trennblätter A4", "20", "9.9", "198")),
        ("EN16931_Gutschrift.ubl.xml", "ubl", "invoice", "471102", date(2018, 3, 5), "Lieferant GmbH", "473", "56.87", "529.87", "529.87", ("Trennblätter A4", "20", "9.9", "198")),
        ("EN16931_Rabatte.ubl.xml", "ubl", "invoice", "471102", date(2018, 6, 5), "Lieferant GmbH", "193.77", "21.3", "215.07", "165.07", ("Kunstrasen grün 3m breit", "3", "3.3333", "10")),
        ("EN16931_Einfach.cii.xml", "cii", "invoice", "471102", date(2018, 3, 5), "Lieferant GmbH", "473", "56.87", "529.87", "529.87", ("Trennblätter A4", "20", "9.9", "198")),
        ("EN16931_Rabatte.cii.xml", "cii", "invoice", "471102", date(2018, 6, 5), "Lieferant GmbH", "193.77", "21.30", "215.07", "165.07", ("Kunstrasen grün 3m breit", "3", "3.3333", "10")),
        ("IT01234567890_FPR01.xml", "fatturapa", "invoice", "123", date(2014, 12, 18), "SOCIETA' ALPHA SRL", "5", "1.10", "6.10", "6.10", ("DESCRIZIONE DELLA FORNITURA", "5", "1", "5")),
        ("Avoir_FR_type381_BASIC.pdf", "facturx", "credit", "AV-2017-0005", date(2017, 11, 16), "Au bon moulin", "218.48", "14.99", "233.47", "233.47", ("Nougat de l'Abbaye 250g", "5", "4.10", "20.48")),
        ("zugferd_2p1_EN16931_AbweichenderZahlungsempf.pdf", "facturx", "invoice", "471102", date(2018, 3, 5), "Lieferant GmbH", "473", "56.87", "529.87", "529.87", ("Trennblätter A4", "20", "9.9", "198")),
    ],
)
def test_public_samples_are_read_exactly(name: str, source: str, kind: str, number: str, day: date, seller: str, net: str, vat: str, gross: str, payable: str, first: tuple) -> None:
    (invoice,) = readers.read((SAMPLES / name).read_bytes(), name)
    assert (invoice.source, invoice.reading, invoice.kind, invoice.number, invoice.issue_date, invoice.seller.name, invoice.currency) == (source, EXACT, kind, number, day, seller, "EUR")
    assert (invoice.net_total, invoice.vat_total, invoice.gross_total, invoice.payable) == (D(net), D(vat), D(gross), D(payable))
    line = invoice.lines[0]
    assert (line.description, line.quantity, line.unit_price, line.net) == (first[0], D(first[1]), D(first[2]), D(first[3]))


def test_discounts_and_charges_of_a_public_sample() -> None:
    for name in ("EN16931_Rabatte.ubl.xml", "EN16931_Rabatte.cii.xml"):
        (invoice,) = readers.read((SAMPLES / name).read_bytes(), name)
        assert [(c.amount, c.reason) for c in invoice.charges] == [(D("5.80"), "Versandkosten")]
        assert sorted(a.amount for a in invoice.allowances) == [D("1.00"), D("13.73")]


@pytest.mark.parametrize("language", ["en", "fr"])
def test_our_own_invoices_read_the_same_from_paper_and_from_xml(language: str) -> None:
    """The demonstration goes through the same reader as real files: every figure must come back."""
    seen = 0
    for key, sample, _ in demo._history(language):
        if seen and seen % 3:  # one in three is enough: each PDF opens a process
            seen += 1
            continue
        seen += 1
        (printed,), (sent,) = readers.read(samples.pdf(sample), "a.pdf"), readers.read(samples.ubl(sample), "a.xml")
        assert sent.reading == EXACT
        assert printed.reading == (TO_CONFIRM if sample.printed_total else VERIFIED), (key, printed.doubts)
        for invoice in (printed, sent):
            assert (invoice.number, invoice.issue_date, invoice.seller.name, invoice.seller.vat_id) == (sample.number, sample.day, sample.supplier, sample.vat_id), key
            assert [(x.description, x.quantity, x.net) for x in invoice.lines] == [(s.name, s.quantity, s.amount) for s in sample.sales], key
            assert invoice.net_total == sample.totals[0]


def test_a_page_whose_sums_are_wrong_is_never_called_proven() -> None:
    before, _ = samples.pair("en")
    for total in (before.totals[2] + 1, before.totals[2] - D("0.10"), before.totals[2] * 10):
        (invoice,) = readers.read(samples.pdf(replace(before, printed_total=total)), "x.pdf")
        assert invoice.reading == TO_CONFIRM and invoice.doubts


def test_a_line_that_does_not_multiply_is_shown_to_a_person_unless_two_others_prove_the_columns() -> None:
    def page(*lines: str) -> list[str]:
        return ["Taxi Mitte GmbH\nInvoice no. TX-471102   Date 2026-10-30\n Pos  Description        Price     Qty      Amount\n" + "\n".join(lines)]

    ends = "Net total                          {}\nVAT 7 %                            {}\nTotal EUR                          {}"
    one = pdf_reader.read_text(page(" 1   Base fare           3.90     1 pcs     3.90", " 2   City ride           2.00     6 pcs    13.00", ends.format("16.90", "1.18", "18.08")))
    assert (one.reading, one.doubts, one.gross_total) == (TO_CONFIRM, ["line_math:2"], D("18.08"))  # the first column is a line number, not a quantity
    rows = [" 1   Base fare           3.90     2 pcs     7.80", " 2   Night fare          5.00     3 pcs    15.00", " 3   City ride           2.00     6 pcs    13.00"]
    two = pdf_reader.read_text(page(*rows, ends.format("35.80", "2.51", "38.31")))
    assert (two.reading, two.doubts) == (VERIFIED, []) and (two.lines[2].quantity, two.lines[2].unit_price, two.lines[2].net) == (6, 2, 13)


@pytest.mark.parametrize(
    ("data", "name", "code"),
    [
        (b"", "a.pdf", "empty"), (b"x" * (readers.MAX_FILE + 1), "a.pdf", "too_large"), (b"0\x82\x01\x02", "a.xml.p7m", "signed_p7m"), (b"PK\x03\x04rest", "a.docx", "office_file"),
        (b"\xd0\xcf\x11\xe0rest", "a.xls", "office_file"), (b"\x89PNG\r\n\x1a\nrest", "a.png", "picture"), (b"\xff\xd8\xff\xe0", "a.jpg", "picture"), (b"RIFF\x00\x00\x00\x00WEBP", "a.webp", "picture"),
        (b"\x00\x01\x02", "a.bin", "unknown_format"), (b"Dear friend, how are you?", "a.txt", "unknown_format"), (b"<html><body>hi</body></html>", "a.html", "unknown_format"),
        (b"<Invoice><unclosed>", "a.xml", "broken_xml"), (b"%PDF-1.7\nnothing", "a.pdf", "broken_pdf"), (b"a,b\n1,2\n", "a.csv", "csv_columns"),
        (b"supplier,invoice number,description,quantity,price\n", "a.csv", "no_invoice"),
    ],
)
def test_other_files_are_refused_with_a_reason(data: bytes, name: str, code: str) -> None:
    with pytest.raises(ReadError) as problem:
        readers.read(data, name)
    assert problem.value.code == code
    for locale in ("en", "fr"):
        text = explain.file_error(code, problem.value.detail, locale)
        assert text and "{" not in text


def test_hostile_xml_is_refused(tmp_path: object) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("the secret")
    for doctype in (f'<!DOCTYPE x [<!ENTITY e SYSTEM "file://{secret}">]>', '<!DOCTYPE x [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;">]>', '<!DOCTYPE x SYSTEM "http://127.0.0.1:1/x.dtd">'):
        with pytest.raises(ReadError) as problem:
            readers.read(f'<?xml version="1.0"?>{doctype}<Invoice>&e;</Invoice>'.encode(), "a.xml")
        assert problem.value.code == "doctype_refused"
    with pytest.raises(ReadError):  # the same, hidden in another encoding
        readers.read('<?xml version="1.0" encoding="utf-16"?><!DOCTYPE x [<!ENTITY e "z">]><Invoice>&e;</Invoice>'.encode("utf-16"), "a.xml")
    with pytest.raises(ReadError):
        readers.read(b"<a>" * 100_000, "a.xml")


def test_locked_scanned_and_slow_pdf(monkeypatch: pytest.MonkeyPatch) -> None:
    before, _ = samples.pair("en")
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(samples.pdf(before))))
    writer.encrypt("secret", algorithm="RC4-128")
    locked = io.BytesIO()
    writer.write(locked)
    blank, page = io.BytesIO(), PdfWriter()
    page.add_blank_page(300, 300)
    page.write(blank)
    for data, code in ((locked.getvalue(), "locked_pdf"), (blank.getvalue(), "scanned_pdf")):
        with pytest.raises(ReadError) as problem:
            readers.read(data, "a.pdf")
        assert problem.value.code == code
    monkeypatch.setattr(pdf_reader, "TIME_LIMIT", 0.001)
    with pytest.raises(ReadError) as problem:
        readers.read(samples.pdf(before), "a.pdf")
    assert problem.value.code == "slow_pdf"


def test_csv_in_the_shapes_people_have() -> None:
    french = "Fournisseur;N° facture;Date facture;Désignation;Quantité;Prix unitaire HT;Taux TVA\nCafé Élan;F-12;03/11/2026;Café moulu 1 kg;12;1 234,50;5,5\nCafé Élan;F-12;03/11/2026;Filtres;2;3,90;20\n"
    for encoding in ("utf-8", "utf-8-sig", "cp1252"):
        (invoice,) = readers.read(french.encode(encoding), "export.csv")
        assert (invoice.seller.name, invoice.number, invoice.issue_date) == ("Café Élan", "F-12", date(2026, 11, 3))
        assert [(x.description, x.quantity, x.unit_price, x.net) for x in invoice.lines] == [("Café moulu 1 kg", D(12), D("1234.50"), D("14814.00")), ("Filtres", D(2), D("3.90"), D("7.80"))]
        assert invoice.net_total == D("14821.80")
    tabbed = "Vendor\tInvoice Number\tItem\tQty\tRate\nAcme\t7\tBolts\t4\t2.50\nAcme\t8\tBolts\t1\t2.75\n"
    assert [(i.number, i.net_total) for i in readers.read(tabbed.encode(), "export.txt")] == [("7", D("10.00")), ("8", D("2.75"))]
    (credit,) = readers.read(csv_invoice("C-1", "2026-12-01", ("A", "Thing", -2, "5")), "a.csv")
    assert credit.kind == "credit" and credit.net_total == D("10.00") and credit.lines[0].quantity == D(2)


def test_the_name_of_a_file_does_not_decide() -> None:
    before, _ = samples.pair("en")
    assert readers.read(samples.pdf(before), "scan.jpg")[0].source == "pdf"
    assert readers.read(samples.ubl(before), "invoice.pdf")[0].source == "ubl"
