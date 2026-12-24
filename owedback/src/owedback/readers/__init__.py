"""One entry point: bytes in, invoices out."""

from __future__ import annotations

from ..model import Invoice, ReadError, possible
from . import cii, fatturapa, ubl
from .xmlsafe import name, parse

MAX_FILE = 15 * 1024 * 1024
_XML = {
    "Invoice": ubl.read,
    "CreditNote": ubl.read,
    "CrossIndustryInvoice": cii.read,
    "CrossIndustryDocument": cii.read,
    "FatturaElettronica": fatturapa.read,
}


def kind_of(data: bytes, filename: str = "") -> str:
    """What the file really is, from its first bytes. The name only helps for text."""
    head = data[:1024].lstrip(b"\xef\xbb\xbf \t\r\n")
    if data[:1024].find(b"%PDF-") >= 0:
        return "pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[4:8] == b"ftyp" and data[8:12] in (b"heic", b"heix", b"hevc", b"heim", b"heis", b"mif1", b"msf1"):
        return "heic"
    if head.startswith(b"<") or data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return "xml"
    if data.startswith(b"0\x80") or data.startswith(b"0\x82") or filename.lower().endswith(".p7m"):
        return "p7m"
    if data.startswith((b"PK\x03\x04", b"\xd0\xcf\x11\xe0")):
        return "office"
    if b"\x00" not in data[:4096] and any(mark in head.partition(b"\n")[0] for mark in (b",", b";", b"\t", b"|")):
        return "csv"
    return "unknown"


def read_xml(data: bytes) -> list[Invoice]:
    root = parse(data)
    reader = _XML.get(name(root))
    if reader is None:
        raise ReadError("unknown_format", name(root)[:60])
    return reader(root)


def page_count(data: bytes) -> int:
    from .pdf import page_count as count

    return count(data)


def read(data: bytes, filename: str = "", own: tuple[str, ...] = ()) -> list[Invoice]:
    """Read a file. Raises ReadError with a code the interface can explain. `own`: names and VAT numbers of the receiver."""
    try:
        found = _read(data, filename, own)
    except ArithmeticError:  # numbers too long to be multiplied
        raise ReadError("impossible") from None
    if not all(map(possible, found)):
        raise ReadError("impossible")
    return found


def _read(data: bytes, filename: str, own: tuple[str, ...]) -> list[Invoice]:
    if not data:
        raise ReadError("empty")
    if len(data) > MAX_FILE:
        raise ReadError("too_large")
    kind = kind_of(data, filename)
    if kind == "xml":
        return read_xml(data)
    if kind == "pdf":
        from .pdf import read as read_pdf

        return read_pdf(data, own=own)
    if kind == "csv":
        from .csvfile import read as read_csv

        try:
            return read_csv(data)
        except ReadError as problem:
            # Any sentence with a comma looks like a table: without one single column we know, it is just a text
            if problem.code == "csv_columns" and problem.detail.count(",") == 4 and not filename.lower().endswith((".csv", ".tsv")):
                raise ReadError("unknown_format") from None
            raise
    raise ReadError({"p7m": "signed_p7m", "office": "office_file", "png": "picture", "jpeg": "picture", "webp": "picture", "heic": "heic_picture"}.get(kind, "unknown_format"))
