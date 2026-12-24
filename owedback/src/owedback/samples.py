"""Sample invoices of companies that do not exist. They go through the same reader and the same checks as real ones."""

from __future__ import annotations

import xml.etree.ElementTree as ET  # noqa: S405 - writes only
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal as D

from .dates import months_back, show_day, today
from .money import cents, show_money, show_number
from .pdfwrite import Page, build

BUYER = {"en": ("Harbour Street Bakery (sample)", "12 Harbour Street"), "fr": ("Boulangerie du Quai (exemple)", "12 quai du Port")}
BUYER_VAT = "FR00999999999"


@dataclass(slots=True)
class Sale:
    sku: str
    name: str
    quantity: D
    price: D
    unit: str = "C62"
    discount: D = D(0)  # percent
    net: D | None = None  # only to print a wrong multiplication
    vat: D = D(20)

    @property
    def amount(self) -> D:
        return self.net if self.net is not None else cents(self.quantity * self.price * (100 - self.discount) / 100)


@dataclass(slots=True)
class Sample:
    supplier: str
    vat_id: str
    number: str
    day: date
    sales: list[Sale]
    language: str = "en"
    iban: str = ""
    credit: bool = False
    about: str = ""
    days: int = 30
    email: str = ""
    printed_total: D | None = None  # only to print a total that does not match
    totals: tuple[D, D, D] = field(init=False)

    def __post_init__(self) -> None:
        net = sum((s.amount for s in self.sales), D(0))
        vat = sum((cents(sum((s.amount for s in self.sales if s.vat == rate), D(0)) * rate / 100) for rate in {s.vat for s in self.sales}), D(0))
        self.totals = (net, vat, self.printed_total or net + vat)


_WORDS = {
    "en": {
        "invoice": "Invoice", "credit": "Credit note", "number": "No.", "date": "Date", "due": "Due date", "to": "Billed to", "sku": "Item", "name": "Description", "qty": "Quantity",
        "price": "Unit price", "disc": "Discount", "net": "Amount", "sub": "Subtotal excl. VAT", "vat": "VAT", "total": "Total incl. VAT", "pay": "Payment to", "sample": "Sample document. These companies do not exist.",
    },
    "fr": {
        "invoice": "Facture", "credit": "Avoir", "number": "N°", "date": "Date", "due": "Échéance", "to": "Facturé à", "sku": "Article", "name": "Désignation", "qty": "Quantité",
        "price": "Prix unitaire", "disc": "Remise", "net": "Montant", "sub": "Total HT", "vat": "TVA", "total": "Total TTC", "pay": "Paiement sur", "sample": "Document d'exemple. Ces entreprises n'existent pas.",
    },
}


def pdf(sample: Sample) -> bytes:
    """A printed invoice, as most suppliers still send them."""
    words, lang, page = _WORDS[sample.language], sample.language, Page()
    money = lambda v, unit=False: show_money(v, "EUR", lang, unit).replace("\u202f", " ").replace("\u2212", "-")  # noqa: E731
    page.box(0, 0, 595, 8, (0.16, 0.27, 0.36))
    page.text(48, 62, sample.supplier, 16, True)
    page.text(48, 78, f"{words['vat']} {sample.vat_id}", 8.5, grey=0.4)
    page.right(547, 62, f"{words['credit' if sample.credit else 'invoice']} {words['number']} {sample.number}", 13, True)
    page.right(547, 80, f"{words['date']}: {show_day(sample.day, lang)}")
    if not sample.credit:
        page.right(547, 94, f"{words['due']}: {show_day(sample.day + timedelta(days=sample.days), lang)}")
    page.text(48, 118, words["to"], 8.5, grey=0.4)
    for k, text in enumerate((*BUYER[lang], f"{words['vat']} {BUYER_VAT}")):
        page.text(48, 132 + 13 * k, text)
    if sample.about:
        page.text(48, 184, sample.about)
    discounts = any(s.discount for s in sample.sales)
    top = 210
    for x, name in ((48, "sku"), (112, "name")):
        page.text(x, top, words[name], 8.5, True, 0.35)
    for x, name in ((345, "qty"), (420, "price"), *(((478, "disc"),) if discounts else ()), (547, "net")):
        page.right(x, top, words[name], 8.5, True, 0.35)
    page.line(48, top + 6, 547, top + 6, 0.9, 0.4)
    y = top + 22
    for sale in sample.sales:
        page.text(48, y, sale.sku, 9)
        page.text(112, y, sale.name)
        page.right(345, y, show_number(sale.quantity, lang, 0, 3).replace("\u202f", " "))
        page.right(420, y, money(sale.price, True))
        if sale.discount:
            page.right(478, y, f"{show_number(sale.discount, lang)} %")
        page.right(547, y, money(sale.amount))
        page.line(48, y + 7, 547, y + 7, 0.4, 0.86)
        y += 20
    net, _, gross = sample.totals
    y += 14
    page.text(360, y, words["sub"])
    page.right(547, y, money(net))
    for rate in sorted({s.vat for s in sample.sales}):
        base = sum((s.amount for s in sample.sales if s.vat == rate), D(0))
        y += 16
        page.text(360, y, f"{words['vat']} {show_number(rate, lang)} %")
        page.right(547, y, money(cents(base * rate / 100)))
    y += 20
    page.line(360, y - 13, 547, y - 13, 0.9, 0.4)
    page.text(360, y, words["total"], 10.5, True)
    page.right(547, y, money(gross), 10.5, True)
    if sample.iban:
        page.text(48, y + 40, f"{words['pay']}: {sample.iban}", 9)
    page.text(48, 806, words["sample"], 8, grey=0.45)
    return build([page], f"{sample.supplier} {sample.number}")


_UBL = "urn:oasis:names:specification:ubl:schema:xsd:"


def ubl(sample: Sample) -> bytes:
    """The same thing as an electronic invoice (Peppol BIS Billing 3 shape)."""
    kind = "CreditNote" if sample.credit else "Invoice"
    root = ET.Element(kind, {"xmlns": f"{_UBL}{kind}-2", "xmlns:cac": f"{_UBL}CommonAggregateComponents-2", "xmlns:cbc": f"{_UBL}CommonBasicComponents-2"})

    def put(parent: ET.Element, path: str, value: object = None, **attributes: str) -> ET.Element:
        for step in path.split("/")[:-1]:
            parent = ET.SubElement(parent, f"cac:{step}")
        last = path.split("/")[-1]
        element = ET.SubElement(parent, f"cac:{last}" if value is None else f"cbc:{last}", attributes)
        if value is not None:
            element.text = str(value)
        return element

    def party(name: str, title: str, vat_id: str, email: str) -> None:
        holder = put(put(root, name), "Party")
        put(holder, "EndpointID", vat_id, schemeID="9957")
        put(holder, "PartyName/Name", title)
        put(holder, "PostalAddress/Country/IdentificationCode", vat_id[:2])
        scheme = put(holder, "PartyTaxScheme")
        put(scheme, "CompanyID", vat_id)
        put(scheme, "TaxScheme/ID", "VAT")
        put(holder, "PartyLegalEntity/RegistrationName", title)
        if email:
            put(holder, "Contact/ElectronicMail", email)

    put(root, "CustomizationID", "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0")
    put(root, "ProfileID", "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0")
    put(root, "ID", sample.number)
    put(root, "IssueDate", sample.day)
    if not sample.credit:
        put(root, "DueDate", sample.day + timedelta(days=sample.days))
    put(root, f"{kind}TypeCode", 381 if sample.credit else 380)
    put(root, "Note", " ".join(filter(None, [_WORDS[sample.language]["sample"], sample.about])))
    put(root, "DocumentCurrencyCode", "EUR")
    party("AccountingSupplierParty", sample.supplier, sample.vat_id, sample.email)
    party("AccountingCustomerParty", BUYER[sample.language][0], BUYER_VAT, "")
    if sample.iban:
        means = put(root, "PaymentMeans")
        put(means, "PaymentMeansCode", 30)
        put(means, "PayeeFinancialAccount/ID", sample.iban.replace(" ", ""))
    net, vat, gross = sample.totals
    taxes = put(root, "TaxTotal")
    put(taxes, "TaxAmount", vat, currencyID="EUR")
    for rate in sorted({s.vat for s in sample.sales}):
        base = sum((s.amount for s in sample.sales if s.vat == rate), D(0))
        part = put(taxes, "TaxSubtotal")
        put(part, "TaxableAmount", base, currencyID="EUR")
        put(part, "TaxAmount", cents(base * rate / 100), currencyID="EUR")
        category = put(part, "TaxCategory")
        put(category, "ID", "S")
        put(category, "Percent", rate)
        put(category, "TaxScheme/ID", "VAT")
    sums = put(root, "LegalMonetaryTotal")
    for name, value in (("LineExtensionAmount", net), ("TaxExclusiveAmount", net), ("TaxInclusiveAmount", gross), ("PayableAmount", gross)):
        put(sums, name, value, currencyID="EUR")
    for position, sale in enumerate(sample.sales, 1):
        line = put(root, f"{kind}Line")
        put(line, "ID", position)
        put(line, "CreditedQuantity" if sample.credit else "InvoicedQuantity", sale.quantity, unitCode=sale.unit)
        put(line, "LineExtensionAmount", sale.amount, currencyID="EUR")
        if sale.discount:
            less = put(line, "AllowanceCharge")
            put(less, "ChargeIndicator", "false")
            put(less, "AllowanceChargeReason", _WORDS[sample.language]["disc"])
            put(less, "Amount", cents(sale.quantity * sale.price) - sale.amount, currencyID="EUR")
        item = put(line, "Item")
        put(item, "Name", sale.name)
        put(item, "SellersItemIdentification/ID", sale.sku)
        tax = put(item, "ClassifiedTaxCategory")
        put(tax, "ID", "S")
        put(tax, "Percent", sale.vat)
        put(tax, "TaxScheme/ID", "VAT")
        put(line, "Price/PriceAmount", sale.price, currencyID="EUR")
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


_NAMES = {
    "flour": ("Bread flour T55 25 kg", "Farine de blé T55 25 kg"), "butter": ("Butter 82% 10 kg", "Beurre doux 82 % 10 kg"), "passata": ("Tomato passata 12x{size}g", "Passata de tomates 12x{size}g"),
    "yeast": ("Fresh yeast 1 kg", "Levure fraîche 1 kg"), "fuel": ("Fuel surcharge", "Participation gazole"), "sugar": ("Caster sugar 25 kg", "Sucre en poudre 25 kg"),
    "cola": ("Cola 33cl x24", "Cola 33cl x24"), "juice": ("Orange juice 6 x 1 L", "Jus d'orange 6 x 1 L"), "water": ("Still water 50cl x24", "Eau plate 50cl x24"),
    "bags": ("Paper bags, box of 1000", "Sachets papier, carton de 1000"), "boxes": ("Cake boxes, pack of 100", "Boîtes à gâteau, lot de 100"), "film": ("Food film 300 m", "Film alimentaire 300 m"),
    "power": ("Electricity, fixed monthly plan", "Électricité, forfait mensuel"), "service": ("Cold room maintenance", "Entretien de la chambre froide"),
    "green": ("Environment fee", "Participation environnement"), "seal": ("Door seal, 2 m", "Joint de porte, 2 m"),
}
_SELLERS = {  # invented, with VAT numbers no country gives
    "mill": ("Northfield Mill (sample)", "Moulin de Nordval (exemple)", "FR00999999901"), "drinks": ("Halden Drinks (sample)", "Boissons Haldène (exemple)", "FR00999999902"),
    "pack": ("Brisk Packaging (sample)", "Emballages Briskel (exemple)", "FR00999999903"), "power": ("Lumen Power (sample)", "Énergie Lumenval (exemple)", "FR00999999904"),
    "cold": ("Coldwell Service (sample)", "Froid Valgivre (exemple)", "FR00999999905"),
}
FOOD = D("5.5")


def name(key: str, language: str, **values: object) -> str:
    return _NAMES[key][language == "fr"].format(**values)


def seller(key: str, language: str) -> tuple[str, str]:
    """Its name and its VAT number."""
    english, french, vat_id = _SELLERS[key]
    return french if language == "fr" else english, vat_id


def month(count: int, day: int = 5) -> date:
    """The given day of the month, `count` months ago."""
    return months_back(today().replace(day=1), count).replace(day=day)


def pair(language: str = "en") -> tuple[Sample, Sample]:
    """Two invoices of the same supplier, one month apart: the free comparison and the front page use them."""
    say = lambda key, **values: name(key, language, **values)  # noqa: E731
    before = Sample(
        *seller("mill", language), f"NM-{month(2):%y%m}-041", month(2),
        [Sale("FL25", say("flour"), D(10), D("18.00"), vat=FOOD), Sale("BT10", say("butter"), D(3), D("71.50"), vat=FOOD), Sale("PS12", say("passata", size=700), D(5), D("14.40"), vat=FOOD),
         Sale("YS01", say("yeast"), D(4), D("6.20"), vat=FOOD)],
        language,
    )
    after = Sample(
        *seller("mill", language), f"NM-{month(1):%y%m}-107", month(1),
        [Sale("FL25", say("flour"), D(10), D("19.80"), vat=FOOD), Sale("BT10", say("butter"), D(3), D("71.50"), vat=FOOD), Sale("PS12", say("passata", size=640), D(5), D("14.40"), vat=FOOD),
         Sale("YS01", say("yeast"), D(4), D("6.20"), net=D("28.40"), vat=FOOD), Sale("FUEL", say("fuel"), D(1), D("6.50"))],
        language,
    )
    return before, after
