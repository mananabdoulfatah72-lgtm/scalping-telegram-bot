"""Secret redaction applied to every formatted log line.

Two layers: (1) exact values of secrets registered at load time; (2) generic patterns for
credentials that could appear without being registered (Authorization headers, api keys in
URLs or key=value text). Redaction runs on the FINAL formatted string, so messages, arguments,
extra fields and exception tracebacks are all covered.
"""

from __future__ import annotations

import re
import threading
from typing import Final

REDACTED: Final = "***REDACTED***"

_lock = threading.Lock()
_secret_values: set[str] = set()

_PATTERNS: Final = (
    # Authorization: Bearer xxx / Authorization=xxx
    re.compile(r"(?i)(authorization[\"']?\s*[:=]\s*[\"']?(?:bearer\s+|basic\s+|token\s+)?)([^\s\"',;&]+)"),
    # api_key=xxx, "apiKey": "xxx", password: xxx, token=xxx, secret=xxx
    re.compile(
        r"(?i)((?:api[_-]?key|apikey|x-api-key|access[_-]?token|token|secret|password|passwd|pwd)"
        r"[\"']?\s*[:=]\s*[\"']?)([^\s\"',;&]+)"
    ),
    # ?key=xxx&... in URLs
    re.compile(r"(?i)([?&](?:key|api[_-]?key|apikey|token|access_token|auth)=)([^&\s\"']+)"),
)


def register_secret(value: str) -> None:
    """Make an exact secret value redactable in every subsequent log line."""
    if value:
        with _lock:
            _secret_values.add(value)


def clear_registered_secrets() -> None:
    """Testing helper."""
    with _lock:
        _secret_values.clear()


def redact(text: str) -> str:
    with _lock:
        values = sorted(_secret_values, key=len, reverse=True)
    for value in values:
        text = text.replace(value, REDACTED)
    for pattern in _PATTERNS:
        text = pattern.sub(lambda m: m.group(1) + REDACTED, text)
    return text
