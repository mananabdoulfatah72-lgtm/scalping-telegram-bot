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
