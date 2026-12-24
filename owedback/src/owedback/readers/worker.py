"""Opens a file in a separate process, so that a hostile one can neither freeze nor fill the server.

A PDF comes on standard input and leaves as JSON on standard output: the text of each page and the attached XML files.
With the word « picture », a photo comes in and leaves as a JPEG ready for the AI.
"""

from __future__ import annotations

import base64
import io
import json
import logging
import sys

MAX_PAGES = 40
MAX_TEXT = 600_000
SIDE = 2200  # pixels: more is reduced by the AI anyway


def extract(data: bytes) -> dict:
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted and not reader.decrypt(""):
            return {"error": "locked_pdf"}
        attached = []
        for title, blobs in _attachments(reader):
            for blob in blobs[:3]:
                if title.lower().endswith(".xml") and len(blob) <= 15 * 1024 * 1024:
                    attached.append({"name": title, "data": base64.b64encode(blob).decode("ascii")})
        pages, size = [], 0
        for page in reader.pages[:MAX_PAGES]:
            pages.append(_text(page)[: MAX_TEXT - size])
            size += len(pages[-1])
            if size >= MAX_TEXT:
                break
        return {"pages": pages, "page_count": len(reader.pages), "xml": attached[:5]}
    except (PyPdfError, ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError, ArithmeticError, OSError) as error:
        return {"error": "broken_pdf", "detail": type(error).__name__}


def _attachments(reader: object) -> list[tuple[str, list[bytes]]]:
    try:
        return [(str(k), list(v)) for k, v in reader.attachments.items()]  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001 - a broken attachment list must not hide a readable page
        return []


def _text(page: object) -> str:
    for mode in ({"extraction_mode": "layout"}, {}):
        try:
            text = page.extract_text(**mode)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001, S112 - fall back to the plain mode, then to nothing
            continue
        if text.strip():
            clean = text.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
            return clean.replace("\u00a0", " ").replace("\u202f", " ").replace("\t", "  ")
    return ""


def picture(data: bytes) -> bytes:
    """The photo turned the right way up, reduced, and without what a phone hides in it (place, device)."""
    import warnings

    from PIL import Image, ImageOps

    Image.MAX_IMAGE_PIXELS = 120_000_000
    warnings.simplefilter("error", Image.DecompressionBombWarning)
    with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as image:
        image.thumbnail((SIDE, SIDE))
        upright = ImageOps.exif_transpose(image).convert("RGBA")
    page = Image.new("RGB", upright.size, "white")
    page.paste(upright, mask=upright.getchannel("A"))
    out = io.BytesIO()
    page.save(out, "JPEG", quality=90)
    return out.getvalue()


def main() -> None:
    if sys.platform != "win32":
        import resource

        limit = 1024 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
        resource.setrlimit(resource.RLIMIT_CPU, (25, 30))
    data = sys.stdin.buffer.read()
    if sys.argv[1:] == ["picture"]:
        sys.stdout.buffer.write(picture(data))
    else:
        sys.stdout.write(json.dumps(extract(data)))


if __name__ == "__main__":
    main()
