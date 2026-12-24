"""What runs without anybody: cleaning, and one short e-mail on working days when something waits for a decision."""

from __future__ import annotations

import logging
import sqlite3
import threading
from datetime import UTC, datetime

from . import accounts, db, disputes, mailer, stats
from .config import Config
from .dates import show_day, today
from .i18n import plural, translate
from .money import from_micros, show_money

log = logging.getLogger("owedback.jobs")
_HOUR = 6  # UTC


def run(config: Config, clock: datetime | None = None, at_once: bool = False) -> int:
    """Everything that is due now. Safe to call as often as wanted: a company never gets two e-mails the same day."""
    clock = clock or datetime.now(UTC)
    con = db.connect(config.database)
    try:
        accounts.tidy(con, config.files)
        if config.mail and (at_once or clock.weekday() < 5 and clock.hour >= _HOUR):
            return digests(con, config)
        return 0
    finally:
        con.close()


def digests(con: sqlite3.Connection, config: Config) -> int:
    """At most one e-mail a day and per company, only when there is something to do, only to confirmed addresses."""
    sent, day = 0, today().isoformat()
    for ws in db.every(con, "SELECT * FROM workspaces WHERE is_demo = 0 AND (digest_on IS NULL OR digest_on < ?)", day):
        due = disputes.due(con, ws["id"])
        states = stats.states(con, ws["id"])
        db.change(con, "workspaces", ws["id"], digest_on=day)
        if not due and not states["hold"]:
            continue
        for person in db.every(
            con, "SELECT u.* FROM users u JOIN members m ON m.user_id = u.id WHERE m.workspace_id = ? AND m.role != 'viewer' AND u.digest = 1 AND u.verified_at IS NOT NULL", ws["id"]
        ):
            subject, body = digest(config, ws, person["locale"], due, states)
            sent += mailer.send(config, person["email"], subject, body)
    return sent


def digest(config: Config, ws: sqlite3.Row, locale: str, due: list[sqlite3.Row], states: dict[str, int]) -> tuple[str, str]:
    say = lambda text, **values: translate(text, locale, **values)  # noqa: E731
    parts = []
    if due:
        parts.append(plural("{n} supplier to chase today:", "{n} suppliers to chase today:", len(due), locale))
        for row in due[:12]:
            left = show_money(disputes.missing(row), row["currency"], locale)
            parts.append(f"- {row['supplier']}, {left}, {disputes.code_of(row)} ({say('sent on {day}', day=show_day(row['sent_on'], locale))})\n  {config.url}/app/disputes/{row['id']}")
    if states["hold"]:
        parts.append(plural("{n} invoice not to pay yet:", "{n} invoices not to pay yet:", states["hold"], locale) + f"\n  {config.url}/app/invoices?state=hold")
    if states["check"]:
        parts.append(plural("{n} invoice to check:", "{n} invoices to check:", states["check"], locale) + f"\n  {config.url}/app/invoices?state=check")
    parts.append(say("To stop this message: {url}", url=f"{config.url}/app/settings/account"))
    total = sum((disputes.missing(r) for r in due if r["currency"] == ws["currency"]), from_micros(0))
    subject = say("{company}: {amount} to chase today", company=ws["name"], amount=show_money(total, ws["currency"], locale)) if total else say("{company}: invoices to check", company=ws["name"])
    return subject, "\n\n".join(parts) + "\n"


class Clock(threading.Thread):
    """Runs the jobs every hour while the server is up."""

    def __init__(self, config: Config) -> None:
        super().__init__(daemon=True, name="owedback-jobs")
        self.config, self.stop = config, threading.Event()

    def run(self) -> None:
        while not self.stop.wait(3600 if getattr(self, "started_once", False) else 20):
            self.started_once = True
            try:
                run(self.config)
            except Exception:  # a failed job must never stop the server
                log.exception("job failed")
