"""Palettes de couleurs et contrôle de contraste (WCAG 2.1, niveau AA)."""

from __future__ import annotations

import re
from dataclasses import dataclass

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


@dataclass(frozen=True)
class Theme:
    principale: str
    accent: str


THEMES: dict[str, Theme] = {
    "ardoise": Theme("#1E3A5F", "#F2A93B"),
    "brique": Theme("#8C2F1B", "#F2C14E"),
    "foret": Theme("#1F4D3A", "#E9B949"),
    "ocean": Theme("#0F4C81", "#FFB347"),
    "prune": Theme("#4B2142", "#F4A259"),
    "graphite": Theme("#2B2D31", "#F0B429"),
}


def _rgb(hex_: str) -> tuple[int, int, int]:
    h = hex_.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _hex(rgb: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{max(0, min(255, round(c))):02X}" for c in rgb)


def melange(a: str, b: str, part_b: float) -> str:
    """Mélange deux couleurs : part_b = 0 donne a, 1 donne b."""
    ra, rb = _rgb(a), _rgb(b)
    return _hex(tuple(x + (y - x) * part_b for x, y in zip(ra, rb, strict=True)))


def luminance(hex_: str) -> float:
    def canal(c: int) -> float:
        s = c / 255
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = (canal(c) for c in _rgb(hex_))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    clair, sombre = max(la, lb), min(la, lb)
    return (clair + 0.05) / (sombre + 0.05)


def texte_sur(fond: str) -> str:
    """Couleur de texte (presque noir ou blanc) la plus lisible sur un fond."""
    return "#16181D" if contraste(fond, "#16181D") >= contraste(fond, "#FFFFFF") else "#FFFFFF"


def variables(principale: str, accent: str) -> dict[str, str]:
    """Variables CSS dérivées d'une couleur principale et d'une couleur d'accent."""
    return {
        "c": principale,
        "c-fonce": melange(principale, "#000000", 0.28),
        "c-clair": melange(principale, "#FFFFFF", 0.92),
        "c-texte": texte_sur(principale),
        "a": accent,
        "a-texte": texte_sur(accent),
    }
