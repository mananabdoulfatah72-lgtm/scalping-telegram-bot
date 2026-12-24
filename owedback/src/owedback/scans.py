"""Scans and photos wait here for the one who reads them, so that nobody waits in front of a page.

This computer reads them first: nothing leaves it and nothing is paid. The AI, when there is one and the company accepts it, only sees what could not be proven.
"""

from __future__ import annotations

import logging
import sqlite3
import threading

from . import books, db, disputes
from .config import Config
from .model import ReadError
from .readers import scan

log = logging.getLogger("owedback.scans")
HANDS = {books.HERE: 1, books.BY_AI: 2}  # files read at the same time: one is enough to keep a computer busy
PAUSES = (20, 60, 300, 600)  # seconds before asking again when the AI does not answer
NOTHING, DONE, SILENT = "nothing", "done", "silent"
_new = {step: threading.Event() for step in HANDS}


def eyes(config: Config, ws: sqlite3.Row) -> tuple[str, ...]:
    """Who can read a scan of this company, in this order."""
    return ((books.HERE,) if config.scanner else ()) + ((books.BY_AI,) if ai_on(config, ws) else ())


def ai_on(config: Config, ws: sqlite3.Row) -> bool:
    """This installation has the AI and this company accepts that it reads its scans."""
    return bool(config.ai and ws["ai"] and not ws["is_demo"])


def announce() -> None:
    """A file has just started to wait."""
    for event in _new.values():
        event.set()


def resume(config: Config) -> None:
    """Files left in the middle by a stop of the server wait again. So do those nobody could read, now that this computer can."""
    con = db.connect(config.database)
    try:
        # a file that stops this computer twice is not tried a third time
        con.execute("UPDATE documents SET status = 'failed', error = 'slow_scan' WHERE status = 'reading' AND step = 'here' AND tries > 0")
        con.execute("UPDATE documents SET status = 'waiting', tries = tries + (step = 'here') WHERE status = 'reading'")
        if config.scanner:
            con.execute(
                "UPDATE documents SET status = 'waiting', step = 'here', error = '', tries = 0 WHERE status = 'failed' AND error IN ('picture', 'scanned_pdf') "
                "AND CAST(detail AS INTEGER) <= ?", (scan.MAX_PAGES,)
            )
    finally:
        con.close()


def read_next(config: Config, step: str = "") -> str:
    """Read one waiting file: DONE, SILENT when the AI did not answer, NOTHING when no file waits. `step`: only the files that wait for this reader."""
    con = db.connect(config.database)
    try:
        with db.write(con):
            # The company with the fewest files being read goes first, so that a large batch never holds up the others
            file = db.one(
                con, "SELECT * FROM documents d WHERE status = 'waiting' AND ? IN ('', step) "
                "ORDER BY tries, (SELECT COUNT(*) FROM documents o WHERE o.workspace_id = d.workspace_id AND o.status = 'reading'), id LIMIT 1", step,
            )
            if file is None:
                return NOTHING
            db.change(con, "documents", file["id"], status="reading")
        ws = db.one(con, "SELECT * FROM workspaces WHERE id = ?", file["workspace_id"])
        assert ws is not None
        by_ai, ai = file["step"] == books.BY_AI, ai_on(config, ws)
        try:
            if by_ai and not ai or not by_ai and not config.scanner:  # switched off while the file was waiting
                raise ReadError("picture" if file["kind"] == "picture" else "scanned_pdf")
            data = books.file_path(config.files, ws["id"], file["sha256"]).read_bytes()
            ids = books.read_later(con, ws, file["id"], _read(config, ws, file, data), ai)
            disputes.match_credits(con, ws, file["uploaded_by"], ids)
        except ReadError as problem:
            return SILENT if books.not_read(con, ws, file["id"], problem.code, ai) else _passed(by_ai)
        except Exception:  # whatever happens, the file must leave the queue
            log.exception("reading a scan failed")
            books.not_read(con, ws, file["id"], "ai_failed" if by_ai else "scan_unreadable", ai)
        return _passed(by_ai)
    finally:
        con.close()


def _read(config: Config, ws: sqlite3.Row, file: sqlite3.Row, data: bytes) -> list:
    own = books.own_names(ws)
    if file["step"] == books.BY_AI:
        from .readers import ai

        return ai.read(config, data, file["kind"], own)
    return scan.read(data, file["kind"], own, int(file["detail"] or 1))


def _passed(by_ai: bool) -> str:
    if not by_ai:  # the AI may be next
        _new[books.BY_AI].set()
    return DONE


class Reader(threading.Thread):
    """Empties the queue while the server is up."""

    def __init__(self, config: Config, step: str) -> None:
        super().__init__(daemon=True, name=f"owedback-scans-{step}")
        self.config, self.step, self.stop = config, step, threading.Event()

    def run(self) -> None:
        silences = 0
        while not self.stop.is_set():
            _new[self.step].clear()
            try:
                outcome = read_next(self.config, self.step)
            except Exception:  # a locked database must never stop the queue
                log.exception("queue of scans")
                outcome = NOTHING
            silences = silences + 1 if outcome == SILENT else 0
            if outcome == SILENT:
                self.stop.wait(PAUSES[min(silences, len(PAUSES)) - 1])
            elif outcome == NOTHING:
                _new[self.step].wait(15)


def start(config: Config) -> list[Reader]:
    """The readers this installation has."""
    readers = [Reader(config, step) for step, ready in ((books.HERE, config.scanner), (books.BY_AI, config.ai)) if ready for _ in range(HANDS[step])]
    if readers:
        resume(config)
    for reader in readers:
        reader.start()
    return readers
