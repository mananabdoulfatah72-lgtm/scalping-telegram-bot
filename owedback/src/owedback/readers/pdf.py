"""PDF invoices: the attached e-invoice when there is one, otherwise the printed page, proven by its own arithmetic.

A printed line is accepted when quantity x price (minus the discount) gives the printed amount. The whole reading is
« verified » only when the lines also add up to the printed totals. Anything else is « to confirm » and says why.
"""

from __future__ import annotations

import base64
import json
import re
import subprocess  # noqa: S404 - runs our own reader, never the uploaded file
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from itertools import combinations

from ..matching import same_company
from ..model import EXACT, TO_CONFIRM, VERIFIED, Extra, Invoice, Line, ReadError, Tax
from ..money import SYMBOLS, ZERO, cents, decimal_mark, digits, parse_number
from .xmlsafe import iban as clean_iban

CODES = "EUR|GBP|USD|CHF|SEK|NOK|DKK|PLN|CZK|HUF|RON|CAD|AUD|NZD|SGD|AED|MAD|TND|XOF|XAF|DJF|ZAR|INR|JPY|NGN|KES|BRL|MXN"
_MONEY = rf"(?:€|£|\$|¥|₹|₦|zł|kr\.?|(?:{CODES})(?![A-Za-z]))"
_NUMBER = re.compile(
    rf"(?<![\w.,/:#*°-])(?P<open>\()?(?P<sign>[-\u2212\u2013+])?\s?(?P<before>{_MONEY})?\s?(?P<minus>[-\u2212])?"
    r"(?P<value>\d{1,3}(?:[ '\u2019]\d{3})+(?:[.,]\d{1,6})?|\d[\d.,]*\d|\d)(?P<after>-(?!\d))?"
    rf"(?P<unit>\s?(?:%|{_MONEY}))?(?![\w/:°]|[.,-]\d)"
)
_TOTAL_WORDS = re.compile(
    r"(?i)^\W*(?:sous[- ]?total|sub[- ]?total|total|totaux|totale|totaal|gesamt|summe|zwischensumme|netto(?!\w)|nettobetrag|brutto|net\b"
    r"|t\.?v\.?a\b|v\.?a\.?t\b|mwst|ust\b|umsatzsteuer|steuer|btw\b|iva\b|i\.v\.a|gst\b|hst\b|tax\b|taxe|moms\b|montant|amount due|balance"
    r"|due\b|acompte|deposit|à payer|zu zahlen|übertrag|report\b|carried|base\b|imponibile|importe|rechnungsbetrag|endbetrag|solde|paid|payé)"
)
_NET = re.compile(
    r"(?i)total\s*h\.?\s?t|hors\s*taxe|sous[- ]?total|sub[- ]?total|zwischensumme|summe\s*netto|netto(?:betrag|summe|wert)?\b|net\s*(?:total|amount)|total\s*net"
    r"|excl|ex\.?\s*(?:vat|gst|tax)|before\s*tax|taxable|imponibile|base\s*imponible|totaal\s*ex|ohne\s*(?:ust|mwst|umsatz|mehrwert)|sans\s*tva|sin\s*iva"
    r"|zonder\s*btw|warenwert"
)
_VAT = re.compile(r"(?i)\bt\.?v\.?a\b|\bv\.?a\.?t\b|mwst|\bust\b|umsatzsteuer|\bbtw\b|\biva\b|\bgst\b|\bhst\b|\btax(?:es)?\b|\btaxe|\bmoms\b|\bmva\b|steuer")
_GROSS = re.compile(
    r"(?i)t\.?\s?t\.?\s?c|net\s*[àa]\s*payer|[àa]\s*payer|(?:total|amount|balance)\s*due|due\s*payable|grand\s*total|rechnungsbetrag|gesamt|endbetrag|brutto"
    r"|incl|zu\s*zahlen|te\s*betalen|totale|importe\s*total|invoice\s*total|\btotal\b|\btotaal\b|\bpayable\b"
)
_EXTRA = re.compile(
    r"(?i)frais|\bport\b|livraison|transport|shipping|delivery|freight|carriage|postage|handling|surcharge|fuel|versand|fracht|lieferung|verpackung"
    r"|verzend|bezorg|spedizione|trasporto|envío|envio|zuschl|fee\b|éco|eco[- ]|remise|rabat|discount|rebate|sconto|descuento|korting|escompte|skonto|abschl|nachlass"
)
# « À reporter 6 564,72 », « Report page précédente »: what the lines of one page come to. Neither a total nor a charge
_CARRIED = re.compile(
    r"(?i)^\W*(?:(?:total|sous[- ]?total|sub[- ]?total|montant|solde|balance|totale?|zwischensumme|summe|suma)\s+)?"
    r"(?:[àaá]\s*report(?:er|ar)\b|report(?:[ée]e?s?)?\b|(?:carried|brought)\s*(?:forward|over|down)\b|[üu]bertrag\b|a\s*riportare\b|riporto\b|y\s*sigue\b|suma\s*(?:y\s*sigue|anterior)\b)"
)
_PAGE_MARK = re.compile(r"(?i)\b(?:page|seite|p[áa]gina|p[áa]g|blatt|bladzijde)(?![^\W\d_])\W{0,3}(\d{1,2})\s?(?:/|sur|of|von|van|di|de|à)\s?(\d{1,2})(?![\w/])")
_LESS = re.compile(r"(?i)remise|rabat|discount|rebate|sconto|descuento|korting|escompte|skonto|abschl|nachlass|credit|less\b")
_RATES = [Decimal(r) for r in "20 10 5.5 2.1 19 7 21 6 12 9 22 4 5 25 8.1 2.6 3.8 23 13.5 24 14 17 8 3 15 18 16 27 7.5 7.7".split()]
_EXTRA_ROW = re.compile(r"(?i)^\s*(?:abschlag|zuschlag|remise\s|discount\s|rabatt?\s|rechnungsrabatt|sconto\s|descuento\s|korting\s|frais\s+de|shipping|versandkosten|transportkosten)")
_CREDIT = re.compile(r"(?i)\bcredit\s*(?:note|memo|invoice)|\bavoir\b|gutschrift|rechnungskorrektur|stornorechnung|creditnota|creditfactuur|nota\s*de\s*cr[ée]dito|nota\s*di\s*credito|factura\s*rectificativa|note\s*de\s*cr[ée]dit")
_NUMBER_LABEL = re.compile(
    r"(?i)(?:invoice|facture|rechnungs?|factuur|fattura|factura|avoir|credit\s*note|gutschrifts?|bill|beleg|creditnota|nota\s*di\s*credito)\s*[-:]?\s*"
    r"(?:no\.?|n[o°ºr]\.?|n\.|nr\.?|num(?:ber|éro|ero)?\.?|nummer|#|ref\.?|id)?\s*[:#.]?\s*(?P<number>[A-Z0-9][A-Z0-9\-_/.]*\d[A-Z0-9\-_/.]*)"
)
_NUMBER_LABEL_2 = re.compile(r"(?i)(?:\bn[°ºo]|\bnr\.?|\bno\.|number|nummer|numéro|numero|#)\s*[:.]?\s*(?P<number>[A-Z0-9][A-Z0-9\-_/.]*\d[A-Z0-9\-_/.]*)")
_CAPITAL = re.compile(r"(?i)\bcapitale?\b[^\d]{0,24}$|stammkapital|kapitaal")  # « SARL au capital de 10 000 € » is not an amount to pay
_DUE = re.compile(r"(?i)\bdue\b|éch[ée]ance|echeance|fällig|zahlbar|vervaldatum|vervaldag|vencimiento|scadenza|payable\s*(?:by|before|until)|remit\s*until|à\s*régler|avant\s*le")
_ISSUED = re.compile(r"(?i)invoice\s*date|date\s*(?:de\s*)?(?:la\s*)?(?:facture|d['\u2019]?[ée]mission)|rechnungsdatum|beleg-?datum|factuurdatum|fecha|data\s*(?:fattura|documento)|issued|\bdate\b|\bdatum\b|\bdata\b|\ble\b|\bvom\b")
_NOT_ISSUED = re.compile(r"(?i)livraison|delivery|liefer|leistung|commande|order|bestell|auftrag|échéance|due|fällig|période|period|levering")
_MONTHS = {
    name: k
    for k, names in enumerate(
        (
            "january janvier januar januari enero gennaio jan janv ene gen",
            "february février fevrier februar februari febrero febbraio feb févr fevr fev fév",
            "march mars märz maerz maart marzo mar mrz mrt",
            "april avril abril aprile apr avr abr",
            "may mai mei mayo maggio mag",
            "june juin juni junio giugno jun giu",
            "july juillet juli julio luglio jul juil lug",
            "august août aout augustus agosto aug aoû ago",
            "september septembre septiembre settembre sep sept set",
            "october octobre oktober octubre ottobre oct okt ott",
            "november novembre noviembre nov",
            "december décembre decembre dezember diciembre dicembre dec déc dez dic",
        ),
        1,
    )
    for name in names.split()
}
_ISO = re.compile(r"\b(20\d\d)[-/.](\d{1,2})[-/.](\d{1,2})\b")
_NUMERIC = re.compile(r"\b(\d{1,2})\s?([./-])\s?(\d{1,2})\s?\2\s?(20\d\d|\d\d)\b")
_WORDS = re.compile(r"\b(\d{1,2})(?:er|st|nd|rd|th|\.)?\s+(?:de\s+)?([A-Za-zéèûäô]{3,10})\.?,?\s+(?:de\s+)?(20\d\d)\b")
_WORDS_US = re.compile(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d\d)\b")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{2,4}){3,8}(?:\s?[A-Z0-9]{1,3})?\b")
_VAT_ID = re.compile(
    r"\b(?:(?:FR\s?[0-9A-HJ-NP-Z]{2}\s?\d{3}\s?\d{3}\s?\d{3})|(?:DE\s?\d{9})|(?:BE\s?[01]\d{3}[. ]?\d{3}[. ]?\d{3})|(?:NL\s?\d{9}B\d{2})|(?:IT\s?\d{11})"
    r"|(?:ES\s?[A-Z0-9]\d{7}[A-Z0-9])|(?:GB\s?\d{3}\s?\d{4}\s?\d{2})|(?:LU\s?\d{8})|(?:ATU\d{8})|(?:PT\s?\d{9})|(?:IE\s?\d{7}[A-W][A-I]?)|(?:PL\s?\d{10})"
    r"|(?:DK\s?\d{8})|(?:SE\s?\d{12})|(?:FI\s?\d{8})|(?:CHE[- ]?\d{3}\.?\d{3}\.?\d{3}))\b"
)
_LEGAL_FORM = re.compile(
    r"(?i:\b(?:sarl|sas|sasu|eurl|gmbh|e\.k\.|ltd|limited|llc|inc|plc|llp|b\.v\.?|n\.v\.?|bvba|srl|s\.r\.l\.?|s\.p\.a\.?|s\.l\.?|s\.a\.?|aps|a/s|pty|oü|sp\.\s*z\s*o\.o\.)(?=\W|$))"
    r"|\b(?:SA|SNC|AG|KG|UG|BV|NV|SPA|SpA|SL|OY|Oy|AB|AS|SE|SRLS)(?=\W|$)"
)
_BUYER_LABEL = re.compile(
    r"(?i)\b(?:bill(?:ed)?\s*to|invoice\s*to|sold\s*to|ship\s*to|customer|client|factur[ée]e?\s*[àa]|adresse\s*de\s*(?:facturation|livraison)|destinataire|livr[ée]\s*[àa]"
    r"|rechnung\s*an|rechnungsempf|lieferadresse|kunde|käufer|buyer|acheteur|klant|koper|factuur\s*aan|cliente|comprador|destinatario|spett)\b"
)
_ANOTHER_INVOICE = re.compile(
    r"(?i)\b(?:invoice|facture|rechnung|factuur|fattura|factura)s?\s*(?:number|num[ée]ro|nummer|numero|n[°ºo]\.?|nr\.?|no\.?|#)?\s*:?\s*(?P<number>[A-Z]{0,8}[-/_.]?\d[\w\-/.]*)"
)
_NOT_A_NAME = re.compile(
    r"(?i)^(?:tax\s*invoice|invoice|facture|rechnung|factuur|fattura|factura|avoir|credit|gutschrift|page|seite|pagina|date|to:|from:|n[°º]|no\.|nr\b|due|échéance|original|copy|duplicat"
    r"|t\.?v\.?a|vat|ust|btw|iva|siret|siren|tel|t[ée]l|phone|fax|e-?mail|www\.|http|urn\b|gln\b|iban|bic)|@|^\d+[ ,]|^\(|\binvoice\b|\bfacture\b|(?:rechnung(?:en)?|datum)\b"
    r"|^(?:seller|supplier|vendor|vendeur|fournisseur|lieferant|verkäufer|rechnungssteller|leverancier|verkoper|proveedor|vendedor|emisor|fornitore|venditore|cedente)\W*$"
    r"|^(?:nummer|num[ée]ro|number|bestellung|(?:purchase\s*)?order|(?:bon\s*de\s*)?commande|w[äa]hrung|currency|devise|lieferschein|lieferavis|delivery\s*note|bon\s*de\s*livraison|geschäftsprozess|stylesheet.*)\W*$"
    rf"|^(?:{CODES})$"
)
_SALESPERSON = re.compile(r"(?i)^(?:vendeur|verkäufer|verkoper|vendedor|venditore)")  # « Vendeur : Sophie M. » works there
_COLUMN_NAMES = re.compile(
    r"(?i)\b(?:qty|qt[ée]|quantity|quantit[éàa]|menge|anzahl|aantal|cantidad|price|prix|\w*preis|prijs|precio|prezzo|amount|montant|\w*betrag|bedrag|importe|importo|d[ée]signation|description"
    r"|beschreibung|bezeichnung|artikel|article|item|produkt|product|produit)\b"
)
_SELLER_LABEL = re.compile(
    r"(?i)^(?:seller|supplier|vendor|issuer|issued\s*by|sold\s*by|bill(?:ed)?\s*from|from(?=\s*:(?:\s|$))|vendeur|fournisseur|[ée]metteur|[ée]mis\s*par|vendu\s*par|de(?=\s*:(?:\s|$))"
    r"|verkäufer|rechnungssteller|von(?=\s*:(?:\s|$))|leverancier|verkoper|van(?=\s*:(?:\s|$))|proveedor|vendedor|emisor|fornitore|venditore|cedente|emittente)\s*(?:$|:)"
)
_CODE = re.compile(r"^(?=.*\d)[A-Z0-9][A-Z0-9\-./_]{2,24}$|^[A-Z]{2,}[-/][A-Z0-9-]+$")


@dataclass(slots=True)
class Number:
    value: Decimal
    percent: bool
    money: bool
    places: int
    start: int
    end: int


@dataclass(slots=True)
class Row:
    text: str
    numbers: list[Number]
    page: int


TIME_LIMIT = 25  # seconds for one file; a normal invoice takes less than one


def extract(data: bytes) -> dict:
    """Page texts and attached XML, read by a separate process."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        done = subprocess.run(
            [sys.executable, "-m", "owedback.readers.worker"], input=data, capture_output=True, timeout=TIME_LIMIT, check=False, creationflags=flags
        )
    except subprocess.TimeoutExpired:
        raise ReadError("slow_pdf") from None
    if done.returncode != 0 or not done.stdout:
        raise ReadError("broken_pdf")
    result = json.loads(done.stdout)
    if "error" in result:
        raise ReadError(result["error"])
    return result


def page_count(data: bytes) -> int:
    return extract(data).get("page_count") or 1


def read(data: bytes, content: dict | None = None, own: tuple[str, ...] = ()) -> list[Invoice]:
    """`own` holds the names and VAT numbers of the company that receives the invoice: they are never the supplier's."""
    content = content if content is not None else extract(data)
    from . import read_xml

    for item in content.get("xml", []):
        try:
            invoices = read_xml(base64.b64decode(item["data"]))
        except ReadError:
            continue
        for invoice in invoices:
            invoice.source = "facturx"
        if invoices and any(invoice.lines for invoice in invoices):
            _compare(invoices, content.get("pages", []), own)
            return invoices
        if invoices:
            return [_complete(invoices[0], content.get("pages", []), own)]
    pages = content.get("pages", [])
    if sum(len(re.findall(r"\w", page)) for page in pages) < 40:
        raise ReadError("scanned_pdf", str(content.get("page_count") or 1))  # the AI counts by the page
    return [read_text(pages, own)]


def _compare(invoices: list[Invoice], pages: list[str], own: tuple[str, ...]) -> None:
    """The page a person reads and the data a machine reads must say the same total."""
    if len(invoices) != 1 or invoices[0].gross_total is None:
        return
    printed = read_text(pages, own)
    proven = all(doubt.startswith("line_math") for doubt in printed.doubts)  # the totals are, even when a line is not
    if proven and printed.gross_total is not None and abs(abs(printed.gross_total) - abs(invoices[0].gross_total)) > Decimal("0.02"):
        invoices[0].printed_total = abs(printed.gross_total)


def _complete(invoice: Invoice, pages: list[str], own: tuple[str, ...]) -> Invoice:
    """The attached file holds totals only (Factur-X MINIMUM or BASIC WL): take the lines from the page."""
    printed = read_text(pages, own)
    invoice.lines = printed.lines
    total = sum((line.net or ZERO for line in invoice.lines), ZERO)
    known = invoice.lines_total if invoice.lines_total is not None else invoice.net_total
    summed = bool(invoice.lines) and known is not None and abs(total - known) <= Decimal("0.02")
    invoice.doubts = ([] if summed else ["sum_mismatch" if invoice.lines else "no_lines"]) + [d for d in printed.doubts if d.startswith("line_math")]
    invoice.reading = TO_CONFIRM if invoice.doubts else VERIFIED
    return invoice


def read_text(pages: list[str], own: tuple[str, ...] = ()) -> Invoice:
    """Read the printed text of an invoice, keeping only what its own arithmetic supports."""
    whole = "\n".join(pages)
    currency = _currency(whole)
    mark = decimal_mark(whole.splitlines())
    rows = [Row(line.rstrip(), _numbers(line, mark), k) for k, page in enumerate(pages) for line in page.splitlines() if line.strip()]
    credit = bool(_CREDIT.search("\n".join(row.text for row in rows[:25])))
    invoice = Invoice(kind="credit" if credit else "invoice", currency=currency, source="pdf")
    used, guessed = _lines(rows, invoice, mark)
    _totals(rows, used, invoice)
    if invoice.kind == "credit":
        _positive(invoice)
    _header(rows, whole, invoice, own, min(used, default=len(rows)))
    if guessed:
        invoice.reading = TO_CONFIRM
        invoice.doubts += [f"line_math:{position}" for position in guessed[:5]]
    if not adds_up(invoice) and _incomplete(pages):
        invoice.doubts.insert(0, "pages_missing")
    return invoice


# --- the pages of one invoice ---------------------------------------------------------------------------------------------

UNPROVEN = {"no_lines", "sum_mismatch", "total_mismatch", "totals_not_found", "prices_include_vat", "pages_missing"}  # the doubts of sums that prove nothing


@dataclass(frozen=True, slots=True)
class Signs:
    """What a page says of its place in the invoice."""

    place: int = 0  # « Page 2/3 » is 2 of 3; 0 when it is not printed
    last: int = 0
    before: Decimal | None = None  # the amount brought from the page before
    after: Decimal | None = None  # the amount carried to the next page
    total: bool = False  # the VAT and the total are printed on it


def signs(page: str) -> Signs:
    marks = [(int(k), int(n)) for k, n in _PAGE_MARK.findall(page) if 1 <= int(k) <= int(n)]
    place, last = marks[-1] if marks else (0, 0)
    coin = digits(_currency(page))
    mark = decimal_mark(page.splitlines())
    rows = [Row(line.rstrip(), _numbers(line, mark), 0) for line in page.splitlines() if line.strip()]
    first = next((k for k, row in enumerate(rows) if any(n.places == coin and not n.percent and not _CAPITAL.search(row.text[: n.start]) for n in row.numbers)), len(rows))
    carried = {k: [n.value for n in row.numbers if n.places == coin][-1:] for k, row in enumerate(rows) if any(_CARRIED.search(cell) for _, cell in _cells(row.text))}
    after = [amount for k, amounts in carried.items() if k > first for amount in amounts]
    labels = [label for label, _, _, _ in _labelled(rows, set(), coin)]
    total = any(_VAT.search(label) for label in labels) and any(_GROSS.search(label) and not _NET.search(label) for label in labels)
    return Signs(place, last, next(iter(carried.get(first, [])), None), after[-1] if after else None, total)


def _incomplete(pages: list[str]) -> bool:
    """The pages say themselves that others are not here."""
    said = [signs(page) for page in pages]
    return bool(said) and (max(s.last for s in said) > len(pages) or said[0].before is not None or said[-1].after is not None)


def adds_up(invoice: Invoice) -> bool:
    """Its sums are right, even when its number or its supplier were hard to read."""
    return UNPROVEN.isdisjoint(invoice.doubts)


def _currency(text: str) -> str:
    votes: Counter[str] = Counter()
    for code, symbol in SYMBOLS.items():
        votes[code] += text.count(symbol)
    votes.update(re.findall(rf"\b({CODES})\b", text))
    best = votes.most_common(1)
    return best[0][0] if best and best[0][1] else "EUR"


def _numbers(text: str, mark: str | None, grouped: bool = True) -> list[Number]:
    found = []
    for match in _NUMBER.finditer(text):
        raw = match["value"]
        pieces = [(raw, match.start("value"))]
        if not grouped and " " in raw:
            offset, pieces = match.start("value"), []
            for part in raw.split(" "):
                pieces.append((part, offset))
                offset += len(part) + 1
        for part, start in pieces:
            value = parse_number(part, mark)
            if value is None:
                continue
            if match["sign"] in ("-", "\u2212", "\u2013") or match["minus"] or match["after"] or match["open"]:
                value = -value
            tail = (match["unit"] or "").strip() if part == pieces[-1][0] else ""
            point = max(part.rfind(","), part.rfind("."))
            places = len(part) - point - 1 if point >= 0 and parse_number(part, mark) % 1 != 0 or point >= 0 and len(part) - point - 1 != 3 else 0
            found.append(Number(value, tail == "%", bool(match["before"]) or tail not in ("", "%"), places, start, start + len(part)))
    return found


Hit = tuple["Number", "Number", "Number", Decimal, int]  # quantity, price, amount, discount %, price per how many units


def _match(numbers: list[Number], coin: int) -> Hit | None:
    """Quantity, price, amount and discount % such that quantity x price - discount = amount, as printed."""
    values = [n for n in numbers if not n.percent][-9:]
    percents = [n.value for n in numbers if n.percent and 0 < n.value < 100]
    half = Decimal(5).scaleb(-coin - 1) + Decimal("0.0001")
    best: tuple[tuple, Hit] | None = None
    for rank, amount in enumerate(reversed(values[-4:])):
        target = abs(amount.value)
        if target == 0 or not (amount.places == coin or amount.money or amount.places == 0):
            continue
        others = [n for n in values if n is not amount and n.value != 0]
        for quantity, price in ((a, b) for a in others for b in others if a is not b):
            if amount.places != coin and not amount.money and (rank or abs(quantity.value) <= 1 or abs(price.value) <= 1):
                continue
            for discount in (ZERO, *percents):
                gap = abs(abs(quantity.value * price.value) * (1 - discount / 100) - target)
                if gap > half:
                    continue
                order = (
                    rank,
                    discount != 0,
                    price.places < coin and not price.money,
                    quantity.money,
                    quantity.places == coin and price.places != coin,
                    quantity.start > price.start,
                    -quantity.start,
                    gap,
                )
                if best is None or order < best[0]:
                    best = (order, (quantity, price, amount, discount, 1))
    if best is not None:
        return best[1]
    if len(values) >= 2:
        price, amount = values[-2], values[-1]
        if price.value == amount.value and amount.places == coin and price.places >= coin:
            return Number(Decimal(1), False, False, 0, price.start, price.start), price, amount, ZERO, 1
        if amount.places == coin and abs(amount.value) >= 1:
            for base in (100, 1000, 10):
                for quantity, price in ((a, b) for a in values[:-1] for b in values[:-1] if a is not b and b.places >= 2 and a.value and b.value):
                    if abs(abs(quantity.value * price.value) / base - abs(amount.value)) <= half:
                        return quantity, price, amount, ZERO, base
    return None


def _cells(text: str) -> list[tuple[int, str]]:
    return [(m.start(), m.group().strip()) for m in re.finditer(r"\S+(?: \S+)*", text)]


def _is_words(cell: str) -> bool:
    return len(re.findall(r"[^\W\d_]", cell)) >= 2


def _lines(rows: list[Row], invoice: Invoice, mark: str | None) -> tuple[set[int], list[int]]:
    """The rows used, and the positions of the lines a person must look at."""
    coin = digits(invoice.currency)
    found: dict[int, Hit] = {}
    weak: dict[int, Hit] = {}
    for k, row in enumerate(rows):
        if _TOTAL_WORDS.match(row.text) or len(row.numbers) < 2 or _EXTRA_ROW.match(row.text):
            continue
        hit = _match(row.numbers, coin)
        if hit is None and re.search(r"\d \d{3}", row.text):
            hit = _match(_numbers(row.text, mark, grouped=False), coin)
        if hit is not None and _described(rows, k):
            (found if hit[2].places == coin or hit[2].money else weak)[k] = hit
    for k, hit in weak.items():
        if any(abs(hit[2].end - other[2].end) <= 5 for other in found.values()):
            found[k] = hit
    unsure = _aligned(rows, found, coin) if found else set()
    used, guessed = set(found), []
    for k in sorted(found):
        quantity, price, amount, discount, base = found[k]
        line = _line(rows, k, len(invoice.lines) + 1, quantity, price, amount, discount, used)
        line.price_base = Decimal(base)
        invoice.lines.append(line)
        if k in unsure:
            guessed.append(line.position)
    return used, guessed


def _described(rows: list[Row], k: int) -> bool:
    return any(_is_words(cell) for _, cell in _cells(rows[k].text)) or (
        k + 1 < len(rows) and any(_is_words(cell) for _, cell in _cells(rows[k + 1].text)) and not _TOTAL_WORDS.match(rows[k + 1].text)
    )


def _aligned(rows: list[Row], found: dict[int, Hit], coin: int) -> set[int]:
    """Rows built like the others whose multiplication is wrong: the supplier's own mistake, kept as printed.

    One other row is not enough to know the columns (in "1  taxi  3.90  1  3.90" the first 1 may be a line number): such rows are returned,
    and a person looks at them before the supplier is accused.
    """
    shapes: Counter[tuple[int, int, int, int]] = Counter()
    for k, (quantity, price, amount, _, _) in found.items():
        values = [n for n in rows[k].numbers if not n.percent]
        if quantity in values and price in values and amount in values:
            shapes[len(values), values.index(quantity), values.index(price), values.index(amount)] += 1
    if not shapes:
        return set()
    known = {shape[0]: (shape[1:], times) for shape, times in reversed(shapes.most_common())}
    unsure = set()
    last = max(found)
    for k in range(min(found), min(last + 14, len(rows))):
        row = rows[k]
        values = [n for n in row.numbers if not n.percent]
        if _TOTAL_WORDS.match(row.text) or _EXTRA_ROW.match(row.text):
            if k > last:
                break
            continue
        if k in found or len(values) not in known or not any(_is_words(t) for _, t in _cells(row.text)):
            continue
        (a, b, c), times = known[len(values)]
        quantity, price, amount = values[a], values[b], values[c]
        if amount.places == coin and price.places >= coin and quantity.value and price.value:
            found[k] = (quantity, price, amount, ZERO, 1)
            if times < 2:
                unsure.add(k)
    return unsure


def _line(rows: list[Row], k: int, position: int, quantity: Number, price: Number, amount: Number, discount: Decimal, used: set[int]) -> Line:
    row = rows[k]
    words, codes, unit = [], [], ""
    for start, cell in _cells(row.text):
        end = start + len(cell)
        if start <= quantity.start < end and quantity.end > quantity.start:
            tail = row.text[quantity.end : end].strip()
            if tail and len(tail) <= 14 and not re.search(r"\d", tail):
                unit = tail
            cell = row.text[start : quantity.start].strip()
        if start <= price.start < end or start <= amount.start < end:
            cell = row.text[start : min(n.start for n in (price, amount) if start <= n.start < end)].strip(" €£$")
        if _CODE.match(cell) and not words:
            codes.append(cell)
        elif _is_words(cell):
            words.append(cell)
    description = max(words, key=len) if words else ""
    follow = []
    for j in range(k + 1, min(k + 4, len(rows))):
        if j in used or _TOTAL_WORDS.match(rows[j].text) or rows[j].page != row.page:
            break
        extra = " ".join(cell for _, cell in _cells(rows[j].text) if _is_words(cell))
        if extra:
            follow.append(extra)
    if not description and follow:
        description = follow.pop(0)
    lead = re.match(r"^(\d{1,3})[.)]?\s+(?=\D)", description)
    if lead and int(lead[1]) == position:
        description = description[lead.end() :]
    first = re.match(r"^([A-Z0-9][A-Z0-9\-./_]{2,24})\s+(?=\S)", description)
    if not codes and first and re.search(r"\d", first[1]) and re.search(r"[A-Z]", first[1]) or not codes and first and re.fullmatch(r"\d{4,14}", first[1]):
        codes, description = [first[1]], description[first.end() :]
    rates = [n.value for n in row.numbers if n.percent and n.value != discount and 0 <= n.value <= 30]
    net = amount.value
    count = quantity.value
    code = codes[-1] if codes else ""
    return Line(
        position=position,
        description=description[:300],
        quantity=count,
        unit=unit,
        unit_price=price.value * (1 - discount / 100) if discount else price.value,
        list_price=price.value if discount else None,
        net=net,
        vat_rate=rates[-1] if rates else None,
        sku="" if re.fullmatch(r"\d{12,14}", code) else code,
        gtin=code if re.fullmatch(r"\d{12,14}", code) else "",
        note=" ".join(follow)[:300],
    )


def _labelled(rows: list[Row], used: set[int], coin: int) -> list[tuple[str, Decimal, int, str]]:
    """Every amount printed outside the lines, with the words just before it and the whole beginning of its row."""
    found = []
    for k, row in enumerate(rows):
        if k in used:
            continue
        for number in row.numbers:
            if number.percent or not (number.places == coin or number.money):
                continue
            left = [cell for start, cell in _cells(row.text) if start < number.start and _is_words(cell)]
            above = ""
            if not left and k:
                centre = (number.start + number.end) // 2
                cells = [c for s, c in _cells(rows[k - 1].text) if s - 6 <= centre <= s + len(c) + 6 and _is_words(c)]
                above = cells[0] if cells else ""
            label = re.sub(r"[-\u2212(€£$\s]*[\d.,\s]*$", "", left[-1]) if left else above
            if _CAPITAL.search(row.text[: number.start]) or _CARRIED.search(label):
                continue
            found.append((label, number.value, k, row.text[: number.start] if left else above))
    return found


def _totals(rows: list[Row], used: set[int], invoice: Invoice) -> None:
    """Accept the lines only when they lead to the printed net amount, VAT and total."""
    coin = digits(invoice.currency)
    step = Decimal(1).scaleb(-coin)
    labelled = _labelled(rows, used, coin)
    amounts = {abs(value) for _, value, _, _ in labelled}
    size = abs(sum((line.net or ZERO for line in invoice.lines), ZERO))
    nets = [abs(v) for label, v, _, _ in labelled if _NET.search(label)]
    grosses = [abs(v) for label, v, _, _ in labelled if _GROSS.search(label) and not _NET.search(label)]
    vats = [abs(v) for label, v, _, before in labelled if _VAT.search(label) and not _EXTRA.search(before)]
    printed = _printed_taxes(rows, used, step) or _split_taxes(rows, used, coin)
    rates = sorted({n.value for row in rows for n in row.numbers if n.percent and 0 < n.value <= 30} | {t.rate for t in printed if t.rate})
    for net, charges, allowances in _candidates(rows, labelled, size, amounts, nets) if invoice.lines else []:
        proof = _proof(net, amounts, vats, grosses, printed, rates, step)
        if proof is None:
            continue
        vat, gross = proof
        invoice.lines_total, invoice.net_total, invoice.vat_total, invoice.gross_total = size, net, vat, gross
        invoice.charges, invoice.allowances, invoice.payable = charges, allowances, gross
        invoice.reading = VERIFIED
        if printed and abs(sum((t.amount or ZERO for t in printed), ZERO) - vat) <= step * 2:
            invoice.taxes = printed
        elif vat:
            rate = (vat / net * 100).quantize(Decimal("0.1"))
            invoice.taxes = [Tax(net, rate, vat)] if abs(net * rate / 100 - vat) <= step * 2 else []
        return
    invoice.reading = TO_CONFIRM
    small = [v for v in vats if grosses and v < max(grosses) * Decimal("0.25")]
    invoice.net_total = nets[-1] if nets else None
    invoice.vat_total = small[-1] if small else None
    invoice.gross_total = max(grosses) if grosses else (max(amounts) if amounts else None)
    invoice.payable = invoice.gross_total
    invoice.lines_total = size if invoice.lines else None
    if not invoice.lines:
        invoice.doubts = ["no_lines"]
    elif invoice.gross_total is not None and size == invoice.gross_total and small:
        invoice.doubts = ["prices_include_vat"]
    elif grosses and size in nets:
        invoice.doubts = ["total_mismatch"]  # no line is missing: the total itself is wrong, or misread
    else:
        invoice.doubts = ["sum_mismatch" if (nets or grosses) else "totals_not_found"]


def _candidates(rows: list[Row], labelled: list[tuple[str, Decimal, int, str]], size: Decimal, amounts: set[Decimal], nets: list[Decimal]) -> list[tuple[Decimal, list[Extra], list[Extra]]]:
    """Net amounts the lines can lead to: their sum, or their sum with the printed charges and discounts."""
    found: list[tuple[Decimal, list[Extra], list[Extra]]] = [(size, [], [])]
    last: dict[int, tuple[Decimal, str]] = {}
    for _, value, k, before in labelled:
        if value and _EXTRA.search(before) and not _NET.search(before):
            last[k] = (value, before)
    extras = []
    for value, before in list(last.values())[:9]:
        words = [c for _, c in _cells(before) if _is_words(c) and not _VAT.search(c)]
        extras.append((abs(value), bool(_LESS.search(before)) or value < 0, words[-1] if words else ""))
    for count in range(1, min(4, len(extras)) + 1):
        for group in combinations(extras, count):
            net = size + sum((-a if less else a for a, less, _ in group), ZERO)
            if net > 0 and net in amounts and net != size:
                charges = [Extra(a, words) for a, less, words in group if not less]
                allowances = [Extra(a, words) for a, less, words in group if less]
                found.append((net, charges, allowances))
    found[1:] = sorted(found[1:], key=lambda c: c[0] not in nets)
    return found[:40]


def _proof(net: Decimal, amounts: set[Decimal], vats: list[Decimal], grosses: list[Decimal], printed: list[Tax], rates: list[Decimal], step: Decimal) -> tuple[Decimal, Decimal] | None:
    """The VAT and the total, both printed, that agree with this net amount and with a printed VAT rate."""
    if net <= 0:
        return None
    declared = sum((t.amount or ZERO for t in printed), ZERO)
    for gross in sorted(amounts, reverse=True):
        vat = gross - net
        if vat <= 0 or vat > net * Decimal("0.31") or not (gross in grosses or vat in vats):
            continue
        share = vat / net * 100
        if printed and abs(declared - vat) <= step * 2 and (vat in amounts or gross in grosses):
            return vat, gross
        if vat not in amounts:
            continue
        if any(abs(net * rate / 100 - vat) <= step * 2 for rate in rates or _RATES):
            return vat, gross
        if len(rates) > 1 and rates[0] < share < rates[-1] and gross in grosses and vat in vats:
            return vat, gross
    tax = [v for v in vats if step < v <= net * Decimal("0.31")]
    if net in grosses and not tax and not declared:
        return ZERO, net
    return None


def _printed_taxes(rows: list[Row], used: set[int], step: Decimal) -> list[Tax]:
    """The VAT table: base x rate = amount, on one printed row."""
    found: list[Tax] = []
    for k, row in enumerate(rows):
        if k in used or _EXTRA_ROW.match(row.text) or not (_VAT.search(row.text) or any(n.percent for n in row.numbers)):
            continue
        values = [n for n in row.numbers if not n.percent and n.value]
        rates = [n for n in row.numbers if n.value and (n.percent or _VAT.search(row.text)) and 0 < n.value <= 30]
        hit = None
        for rate in rates:
            for base in values:
                for amount in values:
                    if len({id(rate), id(base), id(amount)}) == 3 and abs(base.value) > abs(amount.value) and amount.places >= 2:
                        gap = abs(abs(base.value) * rate.value / 100 - abs(amount.value))
                        if gap <= step and abs(amount.value) > step * 3 and (hit is None or abs(base.value) > (hit.base or ZERO)):
                            hit = Tax(abs(base.value), rate.value, abs(amount.value))
        if hit and not any(t.rate == hit.rate and t.base == hit.base for t in found):
            found.append(hit)
    return found


def _positive(invoice: Invoice) -> None:
    """Credit notes print negative amounts: keep the size, the kind says the direction."""
    if invoice.lines and all((line.net or ZERO) <= 0 for line in invoice.lines):
        for line in invoice.lines:
            line.net = -line.net if line.net else line.net
            line.quantity = abs(line.quantity) if line.quantity else line.quantity
            line.unit_price = abs(line.unit_price) if line.unit_price else line.unit_price


def find_dates(text: str, currency: str = "EUR") -> list[tuple[int, date]]:
    """Dates of a text with their position. 03/04/2026 is read day first, except on US dollar documents."""
    found: list[tuple[int, date]] = []
    numeric = list(_NUMERIC.finditer(text))
    us = any(m[2] == "/" and int(m[3]) > 12 >= int(m[1]) for m in numeric)
    european = any(int(m[1]) > 12 for m in numeric)
    month_first = us or (currency == "USD" and not european and all(m[2] == "/" for m in numeric))
    for m in _ISO.finditer(text):
        _add(found, m.start(), int(m[1]), int(m[2]), int(m[3]))
    for m in numeric:
        a, b, year = int(m[1]), int(m[3]), int(m[4]) + (2000 if len(m[4]) == 2 else 0)
        day, month = (b, a) if month_first and m[2] == "/" else (a, b)
        _add(found, m.start(), year, month, day)
    for m in _WORDS.finditer(text):
        month = _MONTHS.get(m[2].lower())
        if month:
            _add(found, m.start(), int(m[3]), month, int(m[1]))
    for m in _WORDS_US.finditer(text):
        month = _MONTHS.get(m[1].lower())
        if month:
            _add(found, m.start(), int(m[3]), month, int(m[2]))
    return sorted(set(found))


def _add(found: list[tuple[int, date]], where: int, year: int, month: int, day: int) -> None:
    try:
        found.append((where, date(year, month, day)))
    except ValueError:
        return


def _split_taxes(rows: list[Row], used: set[int], coin: int) -> list[Tax]:
    """Several VAT rates, each with its amount and no base: « VAT 5.5 %  28.21 », « VAT 20 %  1.30 »."""
    found: list[Tax] = []
    for k, row in enumerate(rows):
        if k in used or not _VAT.search(row.text) or _NET.search(row.text):
            continue
        rates, amounts = [n for n in row.numbers if n.percent], [n for n in row.numbers if not n.percent and n.places == coin and n.value]
        if len(rates) == 1 and len(amounts) == 1 and 0 < rates[0].value <= 30:
            found.append(Tax(None, rates[0].value, abs(amounts[0].value)))
    return found if len({t.rate for t in found}) == len(found) >= 2 else []


def _header(rows: list[Row], whole: str, invoice: Invoice, own: tuple[str, ...], first_line: int) -> None:
    top = rows[: max(45, len(rows) // 2)]
    issued: list[tuple[int, date]] = []
    for k, row in enumerate(rows):
        for where, found in find_dates(row.text, invoice.currency):
            before = row.text[:where]
            nearest = re.split(r"\s{2,}", before.strip())[-1] if before.strip() else ""
            if _DUE.search(nearest) or (_DUE.search(before) and not _ISSUED.search(nearest)):
                invoice.due_date = invoice.due_date or found
            elif not _NOT_ISSUED.search(nearest) and k < len(top) + 10:
                exact = re.search(r"(?i)invoice\s*date|date\s*(?:de\s*)?(?:la\s*)?facture|rechnungsdatum|beleg-?datum|factuurdatum|issued", nearest)
                named = _NUMBER_LABEL.search(row.text) or re.search(r"(?i)\b(?:invoice|facture|\w*rechnung|factuur|fattura|factura|avoir|gutschrift)\b", before)
                issued.append((0 if exact else 1 if named else 2 if _ISSUED.search(nearest) else 3, found))
    if issued:
        invoice.issue_date = min(issued, key=lambda item: item[0])[1]
    for pattern in (_NUMBER_LABEL, _NUMBER_LABEL_2):
        for row in top:
            for match in pattern.finditer(row.text):
                number = match["number"].strip(".-/")
                if len(re.findall(r"\d", number)) >= 1 and not _ISO.fullmatch(number) and not _NUMERIC.fullmatch(number) and len(number) <= 40:
                    if re.search(r"(?i)tva|vat|ust|siret|siren|client|customer|kunde|order|commande|bestell|phone|tel", row.text[max(0, match.start() - 14) : match.start("number")]):
                        continue
                    invoice.number = number
                    break
            if invoice.number:
                break
        if invoice.number:
            break
    for match in _IBAN.finditer(whole):
        account = _valid_iban(match.group())
        if account and account not in invoice.ibans:
            invoice.ibans.append(account)
    block = _customer(rows[:first_line], 8)
    known = {*own, *(i for k, row in enumerate(rows[:first_line]) for start, cell in _cells(row.text) if (k, start) in block for i in _vat_ids(cell))}
    ids = _vat_ids(whole)
    mine = [i for i in ids if i in known]
    theirs = [i for i in ids if i not in known]
    invoice.seller.vat_id = theirs[0] if theirs else ""
    invoice.buyer.vat_id = mine[0] if mine else theirs[1] if len(theirs) > 1 else ""
    invoice.seller.name = _under_label(rows[:first_line], own) or _seller(rows[: min(first_line, 16)], own)
    if invoice.kind == "credit":
        named = [m["number"].strip(".-/") for m in _ANOTHER_INVOICE.finditer(whole)]
        invoice.refers_to = [n for n in dict.fromkeys(named) if n != invoice.number and not _ISO.fullmatch(n) and not _NUMERIC.fullmatch(n)][:20]
    for missing, value in (("no_supplier", invoice.seller.name), ("no_number", invoice.number), ("no_date", invoice.issue_date)):
        if not value:
            invoice.doubts.append(missing)
            invoice.reading = TO_CONFIRM


def _vat_ids(text: str) -> list[str]:
    return list(dict.fromkeys(re.sub(r"[\s.\-]", "", m.group()).upper() for m in _VAT_ID.finditer(text) if not _valid_iban(m.group())))


def _valid_iban(text: str) -> str:
    raw = re.sub(r"\s", "", text).upper()
    for size in range(len(raw), 14, -1):
        account = clean_iban(raw[:size])
        if account and iban_ok(account):
            return account
    return ""


def iban_ok(account: str) -> bool:
    """The bank's own check digits (ISO 13616)."""
    turned = account[4:] + account[:4]
    return int("".join(str(int(c, 36)) for c in turned)) % 97 == 1


def has_company_form(name: str) -> bool:
    """« Moulin SA », « Global Supplies Ltd. »."""
    return bool(_LEGAL_FORM.search(name))


def _name(cell: str, own: tuple[str, ...]) -> str:
    """The words of this cell when they can be the name of a supplier."""
    text = re.split(r"\s[-|•·●]\s", cell)[0].strip(" ,;|•●□").rpartition(":")[2].strip()
    if re.fullmatch(r"(?:\w ){3,}\w", text):
        text = text.replace(" ", "")  # I N V O I C E
    if not _is_words(text) or len(text) > 60 or any(pattern.search(text) for pattern in (_NOT_A_NAME, _CARRIED, _BUYER_LABEL, _NUMERIC, _ISO)):
        return ""
    return "" if any(same_company(text, name) for name in own) else text


def _under_label(rows: list[Row], own: tuple[str, ...]) -> str:
    """The name beside or below « Seller: », « Émetteur »."""
    for k, row in enumerate(rows):
        cells = _cells(row.text)
        for n, (start, cell) in enumerate(cells):
            label = _SELLER_LABEL.match(cell)
            if not label:
                continue
            beside = _column(row.text[start + label.end() :]) if ":" in cell else []
            if beside and _SALESPERSON.match(cell) and not _LEGAL_FORM.search(beside[0]):
                continue
            end = cells[n + 1][0] - 2 if n + 1 < len(cells) else 10**6
            for text in (*beside[:1], *(text for other in _above_table(rows[k + 1 : k + 7]) for text in _column(other.text, start - 4, end))):
                if name := _name(text, own):
                    return name
    return ""


def _above_table(rows: list[Row]) -> list[Row]:
    """The rows before « Description   Quantity   Price »."""
    return rows[: next((k for k, row in enumerate(rows) if len(_COLUMN_NAMES.findall(row.text)) > 1), None)]


def _column(text: str, left: int = 0, right: int = 10**6) -> list[str]:
    """What starts in this part of the row, cut where more than four spaces separate two words: a justified page leaves up to four."""
    found, inside, last = [], False, -9
    for word in re.finditer(r"\S+", text):
        gap = word.start() - last
        if inside and gap <= 4 and word.start() < right:
            found[-1] += f" {word.group()}"
        else:
            inside = left <= word.start() < right and gap > 1
            if inside:
                found.append(word.group())
        last = word.end()
    if len(found) > 1 and _LEGAL_FORM.search(found[1]) and not _LEGAL_FORM.search(found[0]):
        found[:2] = [" ".join(found[:2])]  # « Moulin          de Nordval SARL »
    return found


def _customer(rows: list[Row], depth: int = 4) -> set[tuple[int, int]]:
    """Where the cells beside and below « Bill to: », « Client » are: who pays is never the supplier."""
    found = set()
    for k, row in enumerate(rows):
        cells = _cells(row.text)
        for n, (start, cell) in enumerate(cells):
            label = _BUYER_LABEL.match(cell)
            if not label:
                continue
            found.add((k, start))
            if cell[label.end() :].strip(" :"):
                continue
            after = cells[n + 1][0] if n + 1 < len(cells) else 10**6
            if ":" in cell:
                found.add((k, after))
            found |= {(j, at) for j, below in enumerate(rows[k + 1 : k + 1 + depth], k + 1) for at, _ in _cells(below.text) if start - 4 <= at < min(after - 2, start + 30)}
    return found


def _seller(rows: list[Row], own: tuple[str, ...]) -> str:
    """Best guess of the supplier's name: a company form above the buyer's address, else the first words of the page."""
    first, buyer, rows = "", False, _above_table(rows)
    customer = _customer(rows)
    for k, row in enumerate(rows):
        buyer = buyer or bool(_BUYER_LABEL.search(row.text))
        for start, cell in _cells(row.text):
            if (k, start) in customer:
                continue
            if _LEGAL_FORM.match(cell) and not re.search(r"\d", row.text[:start]):
                cell = " ".join(row.text[: start + len(cell)].split())  # wide spaces inside the name  # noqa: PLW2901
            text = _name(cell, own)
            if not text:
                continue
            if _LEGAL_FORM.search(text) and not (buyer and first):
                return text
            first = first or (text if text[0].isupper() or text[0].isdigit() else "")
    return first


def settle(invoice: Invoice) -> None:
    """After a manual correction: recompute whether everything adds up."""
    total = sum((line.net or ZERO for line in invoice.lines), ZERO)
    extra = sum((c.amount for c in invoice.charges), ZERO) - sum((a.amount for a in invoice.allowances), ZERO)
    good = invoice.net_total is not None and abs(cents(total + extra, invoice.currency) - invoice.net_total) <= Decimal("0.02")
    invoice.reading = EXACT if invoice.source in ("ubl", "cii", "fatturapa") else VERIFIED if good else TO_CONFIRM
    invoice.doubts = [] if good else ["sum_mismatch"]
