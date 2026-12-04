"""Texts FLUXES prints: a share is never rounded up to 100 % nor down to 0 %."""

from __future__ import annotations

import pytest

from fluxes.core.text import percent


@pytest.mark.parametrize(
    ("part", "whole", "expected"),
    [
        (3350, 3351, "99.97 %"),
        (1, 3351, "0.03 %"),
        (999_999, 1_000_000, "99.9999 %"),
        (1, 1_000_000, "0.0001 %"),
        (5, 5, "100 %"),
        (0, 5, "0 %"),
        (1, 2, "50.0 %"),
        (2, 3, "66.7 %"),
        (0, 0, "-"),
    ],
)
def test_percent_is_exact_at_both_ends(part: int, whole: int, expected: str) -> None:
    assert percent(part, whole) == expected
