"""Invoice lines in a CSV file: an export from the accounting software, one row per line."""

from __future__ import annotations

import csv
import io
import re
import unicodedata
from collections import OrderedDict
from datetime import date

from ..model import TO_CONFIRM, VERIFIED, Invoice, Line, Party, ReadError
from ..money import ZERO, cents, decimal_mark, parse_number
from .pdf import find_dates
from .xmlsafe import iban

MAX_ROWS = 50_000
_NAMES = {
    "supplier": "supplier vendor contactname contact fournisseur lieferant leverancier proveedor fornitore seller name vendorname suppliername nomfournisseur",
    "vat_id": "vatid vatnumber suppliervat tva numerotva ntva ustid btwnummer partitaiva nif taxnumber",
    "number": "invoicenumber invoiceno invoice billnumber billno numero numerofacture nfacture facture rechnungsnummer factuurnummer numerofactura numerofattura reference docnumber documentnumber",
    "date": "invoicedate date billdate datefacture datedefacture rechnungsdatum factuurdatum fecha data issuedate",
    "due": "duedate echeance datedecheance dateecheance falligkeitsdatum vervaldatum vencimiento scadenza",
    "sku": "sku itemcode inventoryitemcode code codearticle article articlecode refarticle ref artikelnummer artikel codice codigo productcode partnumber itemnumber",
    "description": "description designation libelle item itemname product produit productname bezeichnung omschrijving descripcion descrizione lineitemname",
    "quantity": "quantity qty quantite qte menge aantal cantidad quantita lineitemquantity",
    "unit": "unit unite uom einheit eenheid unidad unita",
    "price": "unitprice unitamount price prix prixunitaire prixunitaireht pu puht einzelpreis stukprijs preciounitario prezzounitario rate cost unitcost lineitemunitcost",
    "net": "lineamount amount montant montantht totalht netamount nettobetrag bedrag importe importo lineitemamount nettotal linetotal subtotal total",
    "vat_rate": "vatrate taxrate tauxtva tva% mwst btw% iva% vat%",
    "currency": "currency devise wahrung valuta moneda currencycode",
    "kind": "type documenttype typedocument kind",
    "iban": "iban supplieriban bankaccount",
}
_LOOKUP = {alias: field for field, aliases in _NAMES.items() for alias in aliases.split()}


def _plain(text: str) -> str:
    raw = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9%]", "", raw)


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def read(data: bytes) -> list[Invoice]:
    text = _decode(data)
    head = text[:8192]
    try:
        dialect: type[csv.Dialect] | csv.Dialect = csv.Sniffer().sniff(head, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
        dialect.delimiter = ";" if head.count(";") > head.count(",") else ","
    rows = csv.reader(io.StringIO(text), dialect)
    try:
        header = next(rows)
    except (StopIteration, csv.Error):
        raise ReadError("empty") from None
    fields = [_LOOKUP.get(_plain(cell)) for cell in header]
    seen = set(fields) - {None}
    missing = [f for f in ("supplier", "number", "description", "quantity") if f not in seen]
    if missing or not seen & {"price", "net"}:
        missing += ["price"] * (not seen & {"price", "net"})
        raise ReadError("csv_columns", ", ".join(missing))
    grouped: OrderedDict[tuple[str, str], list[dict[str, str]]] = OrderedDict()
    try:
        for count, row in enumerate(rows):
            if count >= MAX_ROWS:
                raise ReadError("too_large")
            record: dict[str, str] = {}
            for field, cell in zip(fields, row, strict=False):
                if field and cell.strip() and field not in record:
                    record[field] = cell.strip()
            if record.get("number") and record.get("supplier"):
                grouped.setdefault((record["supplier"], record["number"]), []).append(record)
    except csv.Error as error:
        raise ReadError("broken_csv", str(error)[:80]) from None
    if not grouped:
        raise ReadError("no_invoice")
    mark = decimal_mark([r.get(f, "") for records in grouped.values() for r in records for f in ("price", "net", "quantity")])
    return [_invoice(supplier, number, records, mark) for (supplier, number), records in grouped.items()]


def _day(text: str, currency: str) -> date | None:
    found = find_dates(text, currency)
    return found[0][1] if found else None


def _invoice(supplier: str, number: str, records: list[dict[str, str]], mark: str | None) -> Invoice:
    first = records[0]
    currency = (first.get("currency") or "EUR").upper()[:3]
    invoice = Invoice(
        number=number,
        currency=currency,
        issue_date=_day(first.get("date", ""), currency),
        due_date=_day(first.get("due", ""), currency),
        seller=Party(name=supplier, vat_id=re.sub(r"[\s.\-]", "", first.get("vat_id", "")).upper()),
        source="csv",
        reading=VERIFIED,
    )
    account = iban(first.get("iban", ""))
    if account:
        invoice.ibans.append(account)
    vat = ZERO
    for position, record in enumerate(records, 1):
        quantity = parse_number(record.get("quantity"), mark)
        price = parse_number(record.get("price"), mark)
        net = parse_number(record.get("net"), mark)
        if net is None and quantity is not None and price is not None:
            net = cents(quantity * price, currency)
        rate = parse_number(record.get("vat_rate"), mark)
        invoice.lines.append(
            Line(
                position=position,
                description=record.get("description", "")[:300],
                quantity=quantity,
                unit=record.get("unit", "")[:20],
                unit_price=price if price is not None else (net / quantity if net is not None and quantity else None),
                net=net,
                vat_rate=rate,
                sku=record.get("sku", "")[:60],
            )
        )
        vat += cents((net or ZERO) * (rate or ZERO) / 100, currency)
        if net is None:
            invoice.reading, invoice.doubts = TO_CONFIRM, ["line_without_amount"]
    total = sum((line.net or ZERO for line in invoice.lines), ZERO)
    kind = first.get("kind", "").lower()
    if total < 0 or re.search(r"credit|avoir|gutschrift|refund", kind):
        invoice.kind = "credit"
        for line in invoice.lines:
            line.net = abs(line.net) if line.net is not None else None
            line.quantity = abs(line.quantity) if line.quantity is not None else None
        total, vat = abs(total), abs(vat)
    invoice.lines_total = invoice.net_total = total
    invoice.vat_total = vat
    invoice.gross_total = invoice.payable = total + vat
    return invoice
