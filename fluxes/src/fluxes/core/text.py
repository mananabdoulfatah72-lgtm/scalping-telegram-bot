"""Small helpers for the texts FLUXES prints."""

from __future__ import annotations


def percent(part: int, whole: int) -> str:
    """Share of ``whole``, as a percentage that never reads 100 % (or 0 %) unless it is exactly that:
    3350 of 3351 is shown 99.97 %, not 100.0 %. Returns "-" when there is nothing to count."""
    if whole <= 0:
        return "-"
    if part == whole:
        return "100 %"
    if part == 0:
        return "0 %"
    value = 100.0 * part / whole
    for decimals in range(1, 10):
        text = f"{value:.{decimals}f}"
        if 0.0 < float(text) < 100.0:
            return f"{text} %"
    return f"{value:.10f} %"


def magnitude(value: float) -> str:
    """A provider magnitude (GEX, DEX...) in a short form: 1.23 G, -45.6 M, 7.8 k, 0.12."""
    size = abs(value)
    for limit, suffix in ((1e9, " G"), (1e6, " M"), (1e3, " k")):
        if size >= limit:
            return f"{value / limit:.2f}{suffix}"
    if size and size < 0.01:
        return f"{value:.2e}"
    return f"{value:.2f}"


def signed(value: float, text: str) -> str:
    """``text`` (the formatted size of ``value``) with an explicit + for a positive value."""
    return f"+{text}" if value > 0 else text
