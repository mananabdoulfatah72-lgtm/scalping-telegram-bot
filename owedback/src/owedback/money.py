"""Exact decimal amounts: reading numbers written in any European or English style, storing and showing them."""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

ZERO = Decimal(0)
CENT = Decimal("0.01")
MILLION = Decimal(1_000_000)
LIMIT = Decimal(10) ** 11  # nothing on an invoice is that large: it is a barcode or a phone number, and the database could not add it up
NO_DECIMALS = {"JPY", "KRW", "CLP", "ISK", "VND", "XOF", "XAF", "XPF", "DJF", "PYG", "UGX", "RWF", "GNF", "KMF", "BIF", "VUV"}
THREE_DECIMALS = {"BHD", "IQD", "JOD", "KWD", "LYD", "OMR", "TND"}
SYMBOLS = {"EUR": "€", "GBP": "£", "USD": "$", "JPY": "¥", "INR": "₹", "NGN": "₦", "ILS": "₪", "VND": "₫", "KRW": "₩"}

_SPACES = re.compile("[\\s\u00a0\u202f\u2009\u2007'\u2019`\u00b4]")
_NUMBER = re.compile(r"^[+-]?\d[\d.,]*$|^[+-]?[.,]\d+$")


def digits(currency: str) -> int:
    """How many decimals this currency uses."""
    code = (currency or "").upper()
    return 0 if code in NO_DECIMALS else 3 if code in THREE_DECIMALS else 2


def coin_of(currency: str) -> Decimal:
    """The smallest amount of this currency: 0.01, 1 for the yen."""
    return Decimal(1).scaleb(-digits(currency))


def cents(value: Decimal, currency: str = "EUR") -> Decimal:
    """Round to the smallest coin of the currency, halves away from zero."""
    return value.quantize(coin_of(currency), rounding=ROUND_HALF_UP)


def decimal(text: object) -> Decimal | None:
    """Read a machine-written decimal (e-invoice, JSON): a dot, no thousands separator."""
    if text is None:
        return None
    raw = str(text).strip()
    if not raw or len(raw) > 40:
        return None
    try:
        value = Decimal(raw)
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def parse_number(text: object, mark: str | None = None) -> Decimal | None:
    """Read a human-written number: « 1 234,56 », « 1,234.56 », « 1.234,56- », « (12.50) », « € 3 ». A number beyond the limit is not an amount.

    `mark` is the decimal mark of the document when it is known; it settles cases such as « 1,234 ».
    """
    if text is None:
        return None
    raw = str(text).strip()
    if not raw or len(raw) > 40:
        return None
    negative = raw.startswith("(") and raw.endswith(")")
    raw = _SPACES.sub("", raw.strip("()"))
    raw = re.sub(r"(?i)^(?:[a-z]{3}|[€$£¥₹₦₪₫₩]|chf|kr\.?|zł)+(?=[+\-.,\d])|(?:[a-z]{3}|[€$£¥₹₦₪₫₩%]|kr\.?|zł)+$", "", raw)
    raw = raw.replace("\u2212", "-").replace("\u2013", "-")
    if raw.endswith("-"):
        negative, raw = True, raw[:-1]
    if raw.startswith("-"):
        negative, raw = True, raw[1:]
    raw = raw.removeprefix("+")
    if not _NUMBER.match(raw):
        return None
    comma, dot = raw.rfind(","), raw.rfind(".")
    if comma >= 0 and dot >= 0:
        point = "," if comma > dot else "."
    elif comma >= 0 or dot >= 0:
        sign = "," if comma >= 0 else "."
        after = len(raw) - max(comma, dot) - 1
        if raw.count(sign) > 1:
            point = "." if sign == "," else ","
        elif after == 3 and raw.split(sign)[0] not in ("", "0") and len(raw.split(sign)[0]) <= 3:
            point = mark or ("." if sign == "," else ".")
        else:
            point = sign
    else:
        point = "."
    other = "," if point == "." else "."
    whole = raw.replace(other, "")
    if whole.count(point) > 1:
        return None
    grouped = raw.split(point)[0].split(other)
    if len(grouped) > 1 and (any(len(g) != 3 for g in grouped[1:]) or not 1 <= len(grouped[0]) <= 3):
        return None
    if other in raw.partition(point)[2]:
        return None
    try:
        value = Decimal(whole.replace(point, ".") if point == "," else whole)
    except InvalidOperation:
        return None
    if value >= LIMIT:
        return None
    return -value if negative else value


def decimal_mark(texts: list[str]) -> str | None:
    """Guess the decimal mark of a document from the numbers it prints. None when nothing settles it."""
    votes = {",": 0, ".": 0}
    for text in texts:
        raw = _SPACES.sub("", text)
        for found in re.findall(r"\d[\d.,]*\d", raw):
            last = max(found.rfind(","), found.rfind("."))
            if last < 0:
                continue
            both = "," in found and "." in found
            if both or len(found) - last - 1 in (1, 2, 4):
                votes[found[last]] += 2 if both else 1
    if votes[","] == votes["."]:
        return None
    return max(votes, key=lambda k: votes[k])


def micros(value: Decimal | None) -> int | None:
    """Exact integer storage, in millionths."""
    return None if value is None else int((value * MILLION).to_integral_value(rounding=ROUND_HALF_UP))


def from_micros(value: int | None) -> Decimal | None:
    if value is None:
        return None
    number = Decimal(value) / MILLION
    return number.normalize() if number != number.to_integral_value() else number.quantize(Decimal(1))


def plain(value: Decimal | None, least: int = 0) -> str:
    """Dot-decimal text without useless zeros, for CSV files and the API."""
    if value is None:
        return ""
    text = f"{value.normalize():f}"
    whole, _, rest = text.partition(".")
    rest = rest.ljust(least, "0")
    return f"{whole}.{rest}" if rest else whole


_MARKS = {"en": (",", "."), "fr": ("\u202f", ","), "de": (".", ","), "nl": (".", ","), "es": (".", ","), "it": (".", ",")}


def show_number(value: Decimal | None, locale: str = "en", least: int = 0, most: int = 4) -> str:
    """Write a number the way the reader expects."""
    if value is None:
        return "–"
    rounded = value.quantize(Decimal(1).scaleb(-most), rounding=ROUND_HALF_UP) if most >= 0 else value
    whole, _, rest = f"{abs(rounded):f}".partition(".")
    rest = rest.rstrip("0").ljust(least, "0")
    groups = []
    while len(whole) > 3:
        whole, group = whole[:-3], whole[-3:]
        groups.insert(0, group)
    space, point = _MARKS.get(locale, _MARKS["en"])
    text = space.join([whole, *groups]) + (point + rest if rest else "")
    return ("\u2212" if rounded < 0 else "") + text


def show_money(value: Decimal | None, currency: str = "EUR", locale: str = "en", unit_price: bool = False) -> str:
    """Amount with its currency. Unit prices keep up to four decimals."""
    if value is None:
        return "–"
    least = digits(currency)
    text = show_number(value if unit_price else cents(value, currency), locale, least, max(4, least) if unit_price else least)
    symbol = SYMBOLS.get(currency.upper(), currency.upper())
    if locale in ("fr", "de", "es", "it"):
        return f"{text}\u00a0{symbol}"
    if len(symbol) > 1 or locale == "nl":
        return f"{symbol}\u00a0{text}"
    return f"\u2212{symbol}{text[1:]}" if text.startswith("\u2212") else f"{symbol}{text}"


def show_percent(value: Decimal | None, locale: str = "en", signed: bool = False) -> str:
    if value is None:
        return "–"
    text = show_number(value, locale, 0, 1 if abs(value) < 100 else 0)
    return ("+" if signed and value > 0 else "") + text + ("\u00a0%" if locale in ("fr", "de", "es") else "%")
