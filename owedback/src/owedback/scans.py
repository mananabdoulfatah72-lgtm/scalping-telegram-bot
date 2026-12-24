"""Scans and photos wait here for the AI, so that nobody waits in front of a page."""

from __future__ import annotations

import logging
import threading

from . import books, db, disputes
from .config import Config
from .model import ReadError

log = logging.getLogger("owedback.scans")
HANDS = 2  # files read at the same time
PAUSES = (20, 60, 300, 600)  # seconds before asking again when the AI does not answer
NOTHING, DONE, SILENT = "nothing", "done", "silent"
_new = threading.Event()


def announce() -> None:
    """A file has just started to wait."""
    _new.set()


def resume(config: Config) -> None:
    """Files left in the middle by a stop of the server wait again."""
    con = db.connect(config.database)
    try:
        con.execute("UPDATE documents SET status = 'waiting' WHERE status = 'reading'")
    finally:
        con.close()


def read_next(config: Config) -> str:
    """Read one waiting file: DONE, SILENT when the AI did not answer, NOTHING when no file waits."""
    con = db.connect(config.database)
    try:
        with db.write(con):
            # The company with the fewest files being read goes first, so that a large batch never holds up the others
            file = db.one(
                con, "SELECT * FROM documents d WHERE status = 'waiting' "
                "ORDER BY tries, (SELECT COUNT(*) FROM documents o WHERE o.workspace_id = d.workspace_id AND o.status = 'reading'), id LIMIT 1"
            )
            if file is None:
                return NOTHING
            db.change(con, "documents", file["id"], status="reading")
        ws = db.one(con, "SELECT * FROM workspaces WHERE id = ?", file["workspace_id"])
        assert ws is not None
        try:
            if not ws["ai"]:  # switched off while the file was waiting
                raise ReadError("picture" if file["kind"] == "picture" else "scanned_pdf")
            from .readers import ai

            data = books.file_path(config.files, ws["id"], file["sha256"]).read_bytes()
            ids = books.read_by_ai(con, ws, file["id"], ai.read(config, data, file["kind"], books.own_names(ws)))
            disputes.match_credits(con, ws, file["uploaded_by"], ids)
        except ReadError as problem:
            return SILENT if books.not_read_by_ai(con, ws, file["id"], problem.code) else DONE
        except Exception:  # whatever happens, the file must leave the queue
            log.exception("reading by AI failed")
            books.not_read_by_ai(con, ws, file["id"], "ai_failed")
        return DONE
    finally:
        con.close()


class Reader(threading.Thread):
    """Empties the queue while the server is up."""

    def __init__(self, config: Config) -> None:
        super().__init__(daemon=True, name="owedback-scans")
        self.config, self.stop = config, threading.Event()

    def run(self) -> None:
        silences = 0
        while not self.stop.is_set():
            _new.clear()
            try:
                outcome = read_next(self.config)
            except Exception:  # a locked database must never stop the queue
                log.exception("queue of scans")
                outcome = NOTHING
            silences = silences + 1 if outcome == SILENT else 0
            if outcome == SILENT:
                self.stop.wait(PAUSES[min(silences, len(PAUSES)) - 1])
            elif outcome == NOTHING:
                _new.wait(15)
