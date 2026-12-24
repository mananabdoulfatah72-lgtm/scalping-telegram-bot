"""A small PDF writer for the sample invoices: text, lines and colours, with the fonts every reader has."""

from __future__ import annotations

import zlib

_WIDTHS = {
    " ": 278, "!": 278, '"': 355, "#": 556, "$": 556, "%": 889, "&": 667, "'": 191, "(": 333, ")": 333, "*": 389, "+": 584, ",": 278, "-": 333, ".": 278, "/": 278, ":": 278, ";": 278,
    "?": 556, "@": 1015, "A": 667, "B": 667, "C": 722, "D": 722, "E": 667, "F": 611, "G": 778, "H": 722, "I": 278, "J": 500, "K": 667, "L": 556, "M": 833, "N": 722, "O": 778, "P": 667,
    "Q": 778, "R": 722, "S": 667, "T": 611, "U": 722, "V": 667, "W": 944, "X": 667, "Y": 667, "Z": 611, "a": 556, "b": 556, "c": 500, "d": 556, "e": 556, "f": 278, "g": 556, "h": 556,
    "i": 222, "j": 222, "k": 500, "l": 222, "m": 833, "n": 556, "o": 556, "p": 556, "q": 556, "r": 333, "s": 500, "t": 278, "u": 556, "v": 500, "w": 722, "x": 500, "y": 500, "z": 500,
}


def width(text: str, size: float) -> float:
    return sum(_WIDTHS.get(c, 556) for c in text) * size / 1000


class Page:
    """One A4 page, measured in points from the top left corner."""

    def __init__(self) -> None:
        self.parts: list[bytes] = []

    def text(self, x: float, y: float, text: str, size: float = 9.5, bold: bool = False, grey: float = 0.12) -> None:
        raw = text.encode("cp1252", "replace").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
        self.parts.append(b"BT %.2f g /F%d %.2f Tf %.2f %.2f Td (%b) Tj ET" % (grey, 2 if bold else 1, size, x, 842 - y, raw))

    def right(self, x: float, y: float, text: str, size: float = 9.5, bold: bool = False, grey: float = 0.12) -> None:
        self.text(x - width(text, size) * (1.05 if bold else 1), y, text, size, bold, grey)

    def line(self, x1: float, y1: float, x2: float, y2: float, thick: float = 0.6, grey: float = 0.75) -> None:
        self.parts.append(b"%.2f G %.2f w %.2f %.2f m %.2f %.2f l S" % (grey, thick, x1, 842 - y1, x2, 842 - y2))

    def box(self, x: float, y: float, wide: float, high: float, colour: tuple[float, float, float]) -> None:
        self.parts.append(b"q %.3f %.3f %.3f rg %.2f %.2f %.2f %.2f re f Q" % (*colour, x, 842 - y - high, wide, high))


def build(pages: list[Page], title: str) -> bytes:
    names = title.encode("cp1252", "replace").replace(b"(", b"[").replace(b")", b"]")
    kids = b" ".join(b"%d 0 R" % (5 + 2 * k) for k in range(len(pages)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [%b] /Count %d >>" % (kids, len(pages)),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
    ]
    for k, page in enumerate(pages):
        data = zlib.compress(b"\n".join(page.parts))
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents %d 0 R >>" % (6 + 2 * k)
        )
        objects.append(b"<< /Length %d /Filter /FlateDecode >>\nstream\n%b\nendstream" % (len(data), data))
    objects.append(b"<< /Title (%b) /Producer (Owedback) >>" % names)
    out, places = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"), []
    for number, body in enumerate(objects, 1):
        places.append(len(out))
        out += b"%d 0 obj\n%b\nendobj\n" % (number, body)
    start = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % place for place in places)
    out += b"trailer\n<< /Size %d /Root 1 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, len(objects), start)
    return bytes(out)
