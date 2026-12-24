"""A trial with the real invoices of a business. They stay on this computer, their owner answers, then everything is erased but one line without any name.

The rule was written before the first trial, in JOURNAL.md: fewer than ENOUGH conclusive trials out of TRIALS, and the project stops.
"""

from __future__ import annotations

import csv
import sqlite3
from decimal import Decimal
from pathlib import Path

from . import accounts, db, summary
from .books import PICTURES, Refused
from .config import Config
from .dates import now, today
from .model import EXACT, VERIFIED
from .money import ZERO, plain

TRIALS, ENOUGH = 10, 3
DAYS = 30  # the business was promised that its invoices are erased before
NOBODY = "trial@trial.invalid"
# What the owner can say of a problem. Only the first answer counts as a mistake that was found
ANSWERS = {"real": "A mistake, to claim", "known": "I knew", "news": "I had not noticed", "false": "False alarm"}
BUSINESSES = {
    "bakery": "Bakery", "restaurant": "Restaurant", "bar": "Café or bar", "grocery": "Grocery or food shop", "hotel": "Hotel", "shop": "Other shop", "beauty": "Hairdresser or beauty",
    "garage": "Garage", "building": "Building trade", "office": "Office or practice", "other": "Other",
}
PAYS = {"yes": "Yes", "unsure": "Does not know", "no": "No"}
COLUMNS = (
    "day", "business", "files", "unread", "pictures", "pictures_alone", "invoices", "invoices_alone", "suppliers", "months", "problems", "real", "news", "known", "false", "unanswered", "told",
    "amount_real", "amount_news", "currency", "pays", "price",
)


def company(con: sqlite3.Connection, locale: str) -> tuple[int, int]:
    """The person of this folder and the trial in progress, or an empty company for the next one."""
    row = db.one(con, "SELECT m.user_id, m.workspace_id FROM members m JOIN workspaces w ON w.id = m.workspace_id WHERE w.plan = 'trial' ORDER BY w.id LIMIT 1")
    if row:
        return row["user_id"], row["workspace_id"]
    with db.write(con):
        # no password opens this account: only the link shown by the command does
        user_id = db.value(con, "SELECT id FROM users WHERE email = ?", NOBODY) or db.add(con, "users", email=NOBODY, password="", locale=locale, created_at=now())  # noqa: S106
        return user_id, _empty(con, user_id)


def _empty(con: sqlite3.Connection, user_id: int) -> int:
    return accounts.new_company(con, user_id, "", plan="trial", plan_status="given")


def answer(con: sqlite3.Connection, ws: sqlite3.Row, given: dict[int, str]) -> int:
    """Keep what the owner says, for every invoice of the problem. Gives the number of problems still without an answer."""
    left = 0
    with db.write(con):
        for problem in _found(summary.build(con, ws, decided=True)):
            said = next((given[k] for k in problem.ids if given.get(k) in ANSWERS), problem.verdict)
            if said:
                con.execute(f"UPDATE findings SET verdict = ? WHERE id IN ({', '.join('?' * len(problem.ids))})", (said, *problem.ids))
            left += not said
    return left


def _found(page: summary.Summary) -> list[summary.Problem]:
    """What Owedback found alone. A problem typed by a person proves nothing about it."""
    return [*page.proven, *page.asked]


def measure(con: sqlite3.Connection, ws: sqlite3.Row, business: str, pays: str, price: Decimal | None) -> dict[str, str]:
    """The line that stays: counts and amounts. No name, no number of invoice, no supplier, no item."""
    count = lambda what, where, *more: db.value(con, f"SELECT COUNT({what}) FROM {where}", ws["id"], *more)  # noqa: E731, S608 - written here
    pictures = f"documents d WHERE d.workspace_id = ? AND d.page_of IS NULL AND (d.kind = 'picture' OR d.step != '' OR d.error IN ({', '.join('?' * len(PICTURES))}))"
    page = summary.build(con, ws, decided=True)
    found = _found(page)
    said = lambda verdict: [p for p in found if p.verdict == verdict]  # noqa: E731
    worth = lambda verdict: plain(sum((p.amount for p in said(verdict) if p.currency == ws["currency"]), ZERO), 2)  # noqa: E731
    line = {
        "day": today().isoformat(), "business": business, "files": count("*", "documents WHERE workspace_id = ?"), "unread": count("*", "documents WHERE workspace_id = ? AND status != 'read'"),
        "pictures": count("*", pictures, *PICTURES),
        "pictures_alone": count("*", f"{pictures} AND EXISTS (SELECT 1 FROM invoices i WHERE i.document_id = d.id AND i.reading = ? AND i.source = 'scan')", *PICTURES, VERIFIED),
        "invoices": count("*", "invoices WHERE workspace_id = ? AND void = 0"), "invoices_alone": count("*", "invoices WHERE workspace_id = ? AND void = 0 AND reading IN (?, ?)", EXACT, VERIFIED),
        "suppliers": count("DISTINCT supplier_id", "invoices WHERE workspace_id = ? AND void = 0"), "months": count("DISTINCT substr(issue_date, 1, 7)", "invoices WHERE workspace_id = ? AND void = 0"),
        "problems": len(found), **{verdict: len(said(verdict)) for verdict in ANSWERS}, "unanswered": len(said("")), "told": len(page.told),
        "amount_real": worth("real"), "amount_news": worth("news"), "currency": ws["currency"], "pays": pays, "price": plain(price, 2) if price is not None else "",
    }
    return {name: str(line[name]) for name in COLUMNS}


def conclusive(line: dict[str, str]) -> bool:
    """The owner recognises a mistake that Owedback found, or says yes to paying."""
    return int(line.get("real") or 0) > 0 or line.get("pays") == "yes"


def save(path: Path, line: dict[str, str]) -> None:
    fresh = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("a", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, COLUMNS)
            if fresh:
                writer.writeheader()
            writer.writerow(line)
    except PermissionError:  # Windows, while a spreadsheet shows it
        raise Refused("file_in_use", file=path.name) from None


def past(path: Path) -> list[dict[str, str]]:
    """The lines of the trials already done, the oldest first."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as file:
        return [{name: row.get(name) or "" for name in COLUMNS} for row in csv.DictReader(file)]


def erase(con: sqlite3.Connection, config: Config, ws: sqlite3.Row, user_id: int) -> bool:
    """The business leaves this computer: its rows, its files, and the pages SQLite would keep. False when something could not go."""
    accounts.delete_company(con, ws["id"], config.files)
    with db.write(con):
        _empty(con, user_id)
    try:
        con.execute("VACUUM")
        busy = con.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]
    except sqlite3.OperationalError:
        busy = 1
    return not busy and not (config.files / str(ws["id"])).exists()
