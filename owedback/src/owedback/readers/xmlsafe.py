"""XML from strangers: no document type, no entities, bounded size and depth."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET  # noqa: S405 - the guard below refuses every DOCTYPE and entity
from datetime import date
from decimal import Decimal

from ..model import ReadError
from ..money import decimal

MAX_XML = 20 * 1024 * 1024
MAX_NODES = 400_000


def parse(data: bytes) -> ET.Element:
    if len(data) > MAX_XML:
        raise ReadError("too_large")
    builder = _Guard()
    parser = ET.XMLParser(target=builder)  # noqa: S314
    try:
        parser.feed(data)
        parser.close()
    except ReadError:
        raise
    except (ET.ParseError, ValueError, LookupError) as error:
        raise ReadError("broken_xml", str(error)[:120]) from None
    if builder.root is None:
        raise ReadError("broken_xml")
    return builder.root


class _Guard:
    """Tree builder that stops at the first document type declaration, or when the tree grows too large."""

    def __init__(self) -> None:
        self.tree = ET.TreeBuilder()
        self.root: ET.Element | None = None
        self.count = 0
        self.depth = 0

    def doctype(self, name: str, public: str | None, system: str | None) -> None:
        raise ReadError("doctype_refused")

    def start(self, tag: str, attributes: dict[str, str]) -> ET.Element:
        self.count += 1
        self.depth += 1
        if self.count > MAX_NODES or self.depth > 60:
            raise ReadError("too_large")
        return self.tree.start(tag, attributes)

    def end(self, tag: str) -> ET.Element:
        self.depth -= 1
        return self.tree.end(tag)

    def data(self, text: str) -> None:
        self.tree.data(text)

    def close(self) -> ET.Element | None:
        self.root = self.tree.close()
        return self.root


def name(element: ET.Element) -> str:
    return element.tag.rpartition("}")[2]


def find(element: ET.Element | None, *paths: str) -> ET.Element | None:
    """First element found among `paths`, whatever the namespace: « Party/PartyName/Name »."""
    if element is None:
        return None
    for path in paths:
        found = element.find("/".join("{*}" + step for step in path.split("/")))
        if found is not None:
            return found
    return None


def every(element: ET.Element | None, *paths: str) -> list[ET.Element]:
    if element is None:
        return []
    for path in paths:
        found = element.findall("/".join("{*}" + step for step in path.split("/")))
        if found:
            return found
    return []


def text(element: ET.Element | None, *paths: str) -> str:
    for path in paths:
        found = find(element, path)
        if found is not None and found.text and found.text.strip():
            return re.sub(r"\s+", " ", found.text).strip()[:2000]
    return ""


def number(element: ET.Element | None, *paths: str) -> Decimal | None:
    return decimal(text(element, *paths))


def day(value: str) -> date | None:
    """ISO date, with or without time, or the compact form 20261223."""
    raw = value.strip()
    if re.fullmatch(r"\d{8}", raw):
        raw = f"{raw[:4]}-{raw[4:6]}-{raw[6:]}"
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


def iban(value: str) -> str:
    raw = re.sub(r"[^A-Za-z0-9]", "", value).upper()
    return raw if re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{10,30}", raw) else ""


def address(element: ET.Element | None, scheme: str) -> str:
    """Electronic address with its scheme: « 0088:7300010000001 »."""
    if element is None or not element.text or not element.text.strip():
        return ""
    code = (element.get(scheme) or "").strip()
    value = re.sub(r"\s+", "", element.text)[:80]
    return f"{code}:{value}" if re.fullmatch(r"[A-Z0-9]{2,6}", code) else ""
