from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from fluxes.observability.logging_setup import configure_logging
from fluxes.observability.redaction import REDACTED, clear_registered_secrets, redact, register_secret

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def _clean_registry() -> Iterator[None]:
    clear_registered_secrets()
    yield
    clear_registered_secrets()


@pytest.mark.parametrize(
    ("text", "leak"),
    [
        ("GET https://api.example.test/v1/SPX?apikey=abc123XYZ&x=1", "abc123XYZ"),
        ("headers={'Authorization': 'Bearer eyJhbGciOi.secret'}", "eyJhbGciOi.secret"),
        ('{"api_key": "k-998877"}', "k-998877"),
        ("password=hunter2 user=me", "hunter2"),
        ("X-API-Key: qwerty-555", "qwerty-555"),
    ],
)
def test_pattern_redaction(text: str, leak: str) -> None:
    out = redact(text)
    assert leak not in out
    assert REDACTED in out


def test_registered_secret_redacted_anywhere() -> None:
    register_secret("plain-secret-in-prose")
    assert redact("the value plain-secret-in-prose leaked") == f"the value {REDACTED} leaked"


def test_log_files_never_contain_secrets(tmp_path: Path) -> None:
    secret = "sk-live-0123456789"
    register_secret(secret)
    path = configure_logging(tmp_path, level="DEBUG", console=False)
    log = logging.getLogger("fluxes.test")
    log.info("connecting with key %s", secret, extra={"url": f"https://h.test/x?apikey={secret}"})
    try:
        raise RuntimeError(f"401 for key {secret}")
    except RuntimeError:
        log.exception("request failed")
    for handler in logging.getLogger().handlers:
        handler.flush()
    content = path.read_text(encoding="utf-8")
    assert secret not in content
    lines = [json.loads(line) for line in content.splitlines()]
    assert lines[0]["msg"] == f"connecting with key {REDACTED}"
    assert lines[0]["ts"].endswith("Z")
    assert "url" in lines[0]["extra"]
    assert "RuntimeError" in lines[1]["exc"]


def test_configure_logging_is_idempotent(tmp_path: Path) -> None:
    configure_logging(tmp_path, console=False)
    configure_logging(tmp_path, console=False)
    tagged = [h for h in logging.getLogger().handlers if getattr(h, "_fluxes_handler", False)]
    assert len(tagged) == 1
    for handler in tagged:
        logging.getLogger().removeHandler(handler)
        handler.close()
