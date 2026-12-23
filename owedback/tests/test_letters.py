"""Every message, in every language."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal as D

import pytest

from owedback import codes, letters

FACTS = {
    "old": "18", "new": "19.8", "percent": "10.0", "number": "F-1", "date": "2026-10-08", "steps": "3", "discount": "2.5", "before": "12x700g", "after": "12x680g", "billed": "20",
    "expected": "18", "printed": "20", "data": "18", "buyer": "Autre SA", "vat_id": "FR00", "days": "15", "usual": "30", "most": "12", "part": "2", "what": "Frais de gazole", "line": "1",
}


def test_languages_have_the_same_texts_and_the_same_blanks():
    base = letters._TEXT["en"]
    for language, words in letters._TEXT.items():
        assert words.keys() == base.keys(), language
        for key, text in base.items():
            assert set(re.findall(r"\{(\w+)\}", text)) == set(re.findall(r"\{(\w+)\}", words[key])), (language, key)


@pytest.mark.parametrize("language", letters.LANGUAGES)
def test_every_problem_can_be_written(language):
    for code in codes.CLAIMABLE:
        facts = {**FACTS, **({"old": "KGM", "new": "C62"} if code == "unit_changed" else {})}
        issue = letters.Issue(code, "F-2", date(2026, 11, 8), "EUR", "Farine", D(10), "KGM", D(18), facts)
        text = letters.sentence(issue, language)
        assert "{" not in text and "  " not in text and len(text) > 20, (code, text)
        if codes.PROBLEMS[code].group == "price":
            assert "18,00" in text or "18.00" in text


def test_dates_and_amounts_follow_each_language():
    issue = letters.Issue("price_up", "F-2", date(2026, 11, 1), "EUR", "Farine", D(10), "", D(18), FACTS)
    body = {x: letters.claim([issue], x, date(2027, 1, 8), "Camille", "OWB-1", "hold").body for x in letters.LANGUAGES}
    assert "du 1er novembre 2026" in body["fr"] and "19,80\u00a0€" in body["fr"] and "10\u00a0unités" in body["fr"]
    assert "dell'8 ottobre 2026" in body["it"] and "entro l'8 gennaio 2027" in body["it"]
    assert "vom 8. Oktober 2026" in body["de"] and "del 8 de octubre de 2026" in body["es"] and "€\u00a019,80" in body["nl"]
    assert all("Camille" in text and "OWB-1" in text for text in body.values())
