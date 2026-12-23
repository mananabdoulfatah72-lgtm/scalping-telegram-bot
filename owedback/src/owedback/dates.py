"""Dates written the way each reader expects, and working days."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

_MONTHS = {
    "en": "January February March April May June July August September October November December",
    "fr": "janvier février mars avril mai juin juillet août septembre octobre novembre décembre",
    "de": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember",
    "nl": "januari februari maart april mei juni juli augustus september oktober november december",
    "es": "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre",
    "it": "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre",
}
_SHORT = {
    "en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec",
    "fr": "janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.",
}


def now() -> str:
    """The moment, in UTC, as stored in the database."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def today() -> date:
    return datetime.now(UTC).date()


def later(**span: float) -> str:
    return (datetime.now(UTC) + timedelta(**span)).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(text: str | None) -> date | None:
    """A stored date, or the start of a stored moment."""
    try:
        return date.fromisoformat(text[:10]) if text else None
    except ValueError:
        return None


def show_day(day: date | str | None, locale: str = "en", short: bool = False) -> str:
    """« 5 November 2026 », « 5. November 2026 », « 5 de noviembre de 2026 »; short: « 5 Nov 2026 »."""
    if isinstance(day, str):
        day = parse(day)
    if day is None:
        return "–"
    if short and locale in _SHORT:
        return f"{day.day}\u00a0{_SHORT[locale].split()[day.month - 1]}\u00a0{day.year}"
    month = _MONTHS.get(locale, _MONTHS["en"]).split()[day.month - 1]
    if locale == "de":
        return f"{day.day}. {month} {day.year}"
    if locale == "es":
        return f"{day.day} de {month} de {day.year}"
    first = "1er" if locale == "fr" and day.day == 1 else str(day.day)
    return f"{first} {month} {day.year}"


def working_days(start: date, count: int) -> date:
    """The date after `count` working days, Monday to Friday."""
    day = start
    while count > 0:
        day += timedelta(days=1)
        if day.weekday() < 5:
            count -= 1
    return day


def months_back(day: date, count: int) -> date:
    """The same day `count` months earlier, or the last day of that month."""
    year, month = day.year, day.month - count
    while month < 1:
        year, month = year - 1, month + 12
    for last in (day.day, 30, 29, 28):
        try:
            return date(year, month, last)
        except ValueError:
            continue
    return date(year, month, 28)
