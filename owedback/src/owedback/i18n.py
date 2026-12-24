"""The interface in several languages. The English text is the key; a language is one file."""

from __future__ import annotations

from .i18n_fr import FR

LOCALES = {"en": "English", "fr": "Français"}
_WORDS = {"fr": FR}


def translate(text: str, locale: str = "en", **values: object) -> str:
    found = _WORDS.get(locale, {}).get(text, text)
    return found.format(**values) if values else found


def plural(one: str, many: str, count: int, locale: str = "en", **values: object) -> str:
    """French counts 0 as singular, English does not."""
    single = count < 2 if locale == "fr" else count == 1
    return translate(one if single else many, locale, n=count, **values)


def best(header: str) -> str:
    """The language the browser prefers among those we speak."""
    wanted = []
    for part in header.lower().split(","):
        code, _, weight = part.partition(";")
        try:
            wanted.append((float(weight.partition("=")[2] or 1), code.strip()[:2]))
        except ValueError:
            continue
    return next((code for _, code in sorted(wanted, key=lambda w: -w[0]) if code in LOCALES), "en")
