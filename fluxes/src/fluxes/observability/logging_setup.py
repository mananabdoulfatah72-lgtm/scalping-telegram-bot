"""Structured logging: JSON lines to a rotating file + readable console, both redacted.

One FLUXES process per log file: on Windows a rotating file held open by two processes
cannot be renamed.
"""

from __future__ import annotations

import json
import logging
import logging.handlers
import time
from pathlib import Path
from typing import Any, Final

from fluxes.core.canonical import to_jsonable
from fluxes.core.errors import ContractViolationError
from fluxes.core.time import format_ns_iso
from fluxes.observability.redaction import redact

_HANDLER_TAG: Final = "_fluxes_handler"
_STANDARD_ATTRS: Final = frozenset(
    logging.LogRecord("x", logging.INFO, "x", 0, "x", None, None).__dict__.keys()
    | {"message", "asctime", "created_ns"}
)

_previous_factory = logging.getLogRecordFactory()


def _record_factory(*args: Any, **kwargs: Any) -> logging.LogRecord:
    record = _previous_factory(*args, **kwargs)
    record.created_ns = time.time_ns()  # LogRecord has no ns timestamp of its own
    return record


def _json_safe(value: Any) -> Any:
    try:
        return to_jsonable(value)
    except ContractViolationError:
        return repr(value)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        created_ns = getattr(record, "created_ns", None) or int(record.created * 1_000_000_000)
        payload: dict[str, Any] = {
            "ts": format_ns_iso(created_ns),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "where": f"{record.module}:{record.funcName}:{record.lineno}",
            "thread": record.threadName,
        }
        extras = {k: _json_safe(v) for k, v in record.__dict__.items() if k not in _STANDARD_ATTRS}
        if extras:
            payload["extra"] = extras
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return redact(json.dumps(payload, ensure_ascii=False, default=repr))


class ConsoleFormatter(logging.Formatter):
    def __init__(self) -> None:
        super().__init__("%(asctime)s %(levelname)-7s %(name)s - %(message)s")

    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


def configure_logging(
    log_dir: Path,
    *,
    level: str = "INFO",
    json_file: str = "fluxes.jsonl",
    max_bytes: int = 50 * 1024 * 1024,
    backup_count: int = 20,
    console: bool = True,
) -> Path:
    """Configure the root logger (idempotent: previous FLUXES handlers are replaced)."""
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.setLogRecordFactory(_record_factory)
    root = logging.getLogger()
    for handler in list(root.handlers):
        if getattr(handler, _HANDLER_TAG, False):
            root.removeHandler(handler)
            handler.close()
    path = log_dir / json_file
    file_handler = logging.handlers.RotatingFileHandler(
        path, maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8"
    )
    file_handler.setFormatter(JsonFormatter())
    setattr(file_handler, _HANDLER_TAG, True)
    root.addHandler(file_handler)
    if console:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(ConsoleFormatter())
        setattr(stream_handler, _HANDLER_TAG, True)
        root.addHandler(stream_handler)
    root.setLevel(level)
    return path
