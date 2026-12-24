"""Recognising the same item, the same supplier and the same pack from one invoice to the next."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal
from difflib import SequenceMatcher

from .model import Line
from .money import parse_number

_LEGAL = re.compile(
    r"\b(?:sarl|sasu|sas|sa|eurl|snc|sci|gmbh|co kg|kg|ag|ug|ohg|ltd|limited|llc|inc|corp|plc|llp|bv|b v|nv|n v|bvba|srl|s r l|spa|s p a|sl|s l|slu|oy|ab|aps|as|pty)\b"
)
_PERIOD = re.compile(
    r"\b(?:\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}-\d{2}(?:-\d{2})?|\d{1,2}[./]\d{4}|20\d\d|q[1-4]|t[1-4]"
    r"|jan(?:uary|vier|uar|uari)?|feb(?:ruary|ruar|ruari)?|f[ée]v(?:rier)?|mar(?:ch|s)?|m[äa]rz|maart|apr(?:il)?|avr(?:il)?|mai|may|mei|june?|juni?|juin|july?|juli|juil(?:let)?"
    r"|aug(?:ust|ustus)?|ao[uû]t|sept?(?:ember|embre)?|o[ck]t(?:ober|obre)?|nov(?:ember|embre)?|d[eé][cz](?:ember|embre)?)\b",
    re.IGNORECASE,
)
_UNITS = {
    "kg": ("g", Decimal(1000)), "g": ("g", Decimal(1)), "gr": ("g", Decimal(1)), "mg": ("g", Decimal("0.001")), "lb": ("g", Decimal("453.59237")),
    "lbs": ("g", Decimal("453.59237")), "oz": ("g", Decimal("28.349523")), "l": ("ml", Decimal(1000)), "lt": ("ml", Decimal(1000)), "ltr": ("ml", Decimal(1000)),
    "litre": ("ml", Decimal(1000)), "litres": ("ml", Decimal(1000)), "liter": ("ml", Decimal(1000)), "liters": ("ml", Decimal(1000)),
    "cl": ("ml", Decimal(10)), "dl": ("ml", Decimal(100)), "ml": ("ml", Decimal(1)), "pcs": ("piece", Decimal(1)), "pc": ("piece", Decimal(1)),
    "pieces": ("piece", Decimal(1)), "pièces": ("piece", Decimal(1)), "pièce": ("piece", Decimal(1)), "stk": ("piece", Decimal(1)), "stück": ("piece", Decimal(1)),
    "st": ("piece", Decimal(1)), "stuks": ("piece", Decimal(1)), "ct": ("piece", Decimal(1)), "count": ("piece", Decimal(1)), "sheets": ("piece", Decimal(1)),
    "feuilles": ("piece", Decimal(1)), "units": ("piece", Decimal(1)), "unités": ("piece", Decimal(1)),
}
_WORDS = "|".join(sorted(_UNITS, key=len, reverse=True))
_PACK = re.compile(rf"(?i)(?<![\w.,])(?:(?P<count>\d{{1,4}})\s*[x×*]\s*)?(?P<size>\d+(?:[.,]\d+)?)\s*(?P<unit>{_WORDS})\b(?!\s*/)(?:\s*[x×*]\s*(?P<after>\d{{1,4}})\b)?")
_BOX = re.compile(r"(?i)\b(?:box|pack|case|carton|lot|boîte|boite|paquet|sachet|karton|packung|doos|caja|scatola)\s*(?:of|de|von|van|à|x|da)?\s*(?P<count>\d{1,5})\b(?!\s*(?:[x×]|kg|g\b|gr\b|ml|cl|l\b|mm|cm|m\b))")

# UN/ECE unit codes seen on e-invoices, in plain words
UNIT_NAMES = {
    "C62": "", "H87": "", "EA": "", "XPP": "", "NAR": "", "PCE": "", "KGM": "kg", "GRM": "g", "LTR": "l", "MLT": "ml", "CLT": "cl", "MTR": "m", "MTK": "m²", "MTQ": "m³",
    "CMT": "cm", "MMT": "mm", "TNE": "t", "HUR": "h", "DAY": "d", "MON": "month", "ANN": "year", "WEE": "week", "KWH": "kWh", "MWH": "MWh", "SET": "set", "PR": "pair",
    "BX": "box", "XBX": "box", "CT": "carton", "XCT": "carton", "PK": "pack", "XPK": "pack", "BO": "bottle", "XBO": "bottle", "CS": "case", "XCS": "case", "BG": "bag",
    "XBG": "bag", "RO": "roll", "XRO": "roll", "KMT": "km", "MIN": "min", "LS": "", "ZZ": "", "E48": "", "P1": "%", "DZN": "dozen", "CEN": "100", "MIL": "1000", "PF": "pallet",
}


def plain(text: str) -> str:
    """Lower case, no accents, single spaces: only what identifies."""
    raw = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", raw).strip()


def company(name: str) -> str:
    """A company name without its legal form."""
    text = plain(name)
    return re.sub(r"\s+", " ", _LEGAL.sub(" ", text)).strip() or text


def tax_id(text: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def reference(text: str) -> str:
    """An invoice or item number without spaces, dashes and leading zeros: « INV-00042 » is « inv 42 »."""
    return " ".join(part.lstrip("0") or "0" for part in re.findall(r"[a-z]+|\d+", plain(text)))


def unit_name(code: str) -> str:
    return UNIT_NAMES.get(code.upper(), code.lower() if len(code) <= 12 else code[:12])


@dataclass(frozen=True, slots=True)
class Pack:
    """What one unit sold contains: 12 x 700 g is 8 400 g."""

    size: Decimal
    unit: str
    text: str


def pack(description: str) -> Pack | None:
    """The content announced in the description. None when nothing clear is written, or when several contents are."""
    found = []
    for m in _PACK.finditer(description):
        size = parse_number(m["size"], "," if "," in m["size"] else ".")
        base, factor = _UNITS[m["unit"].lower()]
        if size:
            count = Decimal(m["count"] or 1) * Decimal(m["after"] or 1)
            found.append(Pack(size * factor * count, base, m.group().strip()))
    if not found:
        found = [Pack(Decimal(m["count"]), "piece", m.group().strip()) for m in _BOX.finditer(description) if int(m["count"]) > 1]
    if len({(p.size, p.unit) for p in found}) != 1:
        return None
    return found[0]


def without_pack(description: str) -> str:
    return _BOX.sub(" ", _PACK.sub(" ", description))


def keys(line: Line) -> list[str]:
    """Everything that can identify the item at this supplier, the surest first."""
    found = []
    if line.sku and plain(line.sku):
        found.append("s:" + plain(line.sku).replace(" ", ""))
    if line.gtin and re.fullmatch(r"\d{8,14}", line.gtin):
        found.append("g:" + line.gtin.lstrip("0"))
    words = plain(_PERIOD.sub(" ", line.description))
    if words:
        found.append("d:" + words[:160])
    return found


def name_key(description: str) -> str:
    """The name without its pack: links « Passata 700 g » and « Passata 680 g »."""
    return "n:" + plain(_PERIOD.sub(" ", without_pack(description)))[:160]


_BLUR = str.maketrans("oqilzsbg", "00112589")


def blurred(text: str) -> str:
    """What is left of a text for tired eyes: O and 0, l and 1, S and 5 look the same, and spaces are not seen."""
    return plain(text).replace(" ", "").replace("rn", "m").replace("vv", "w").translate(_BLUR)


def alike(a: str, b: str) -> float:
    """0 to 1: how much two item names say the same thing, whatever the word order."""
    x, y = sorted(plain(a).split()), sorted(plain(b).split())
    if not x or not y:
        return 0.0
    numbers = {w for w in x if any(c.isdigit() for c in w)} ^ {w for w in y if any(c.isdigit() for c in w)}
    ratio = SequenceMatcher(None, " ".join(x), " ".join(y)).ratio()
    return ratio * (0.6 if numbers else 1.0)


def same_company(a: str, b: str) -> bool:
    x, y = company(a), company(b)
    if not x or not y:
        return False
    return x == y or plain(a).replace(" ", "") == plain(b).replace(" ", "") or x.replace(" ", "") == y.replace(" ", "") or SequenceMatcher(None, x, y).ratio() >= 0.93
