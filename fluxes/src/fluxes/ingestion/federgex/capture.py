"""Archive every FederGEX HTTP response byte for byte, classified, before any interpretation.

Streams (spec 3.1 « enregistrement séparé des snapshots incomplets ou invalides »):

* ``<TICKER>``             HTTP 200 and parseable JSON (structure NOT validated yet: Phase 2);
* ``<TICKER>.invalid``     HTTP 200 but empty, not UTF-8 or not JSON;
* ``<TICKER>.http-error``  any other HTTP status (429, 5xx, 4xx...).

A response identical byte for byte to the previous valid one of the same channel is flagged
``duplicate_of_previous``: one request does not guarantee new market information.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum

from fluxes.core.canonical import sha256_hex
from fluxes.core.enums import DataMode, Source
from fluxes.core.ids import IdSequence
from fluxes.ingestion.federgex.client import FetchResult
from fluxes.ingestion.federgex.discovery import parse_payload
from fluxes.storage.raw_archive import RawArchiveWriter, RawRecord


class Classification(StrEnum):
    SNAPSHOT = "SNAPSHOT"
    INVALID = "INVALID"
    HTTP_ERROR = "HTTP_ERROR"


_SUFFIX = {
    Classification.SNAPSHOT: "",
    Classification.INVALID: ".invalid",
    Classification.HTTP_ERROR: ".http-error",
}


def stream_name(ticker: str, classification: Classification) -> str:
    return f"{ticker}{_SUFFIX[classification]}"


@dataclass(frozen=True, slots=True)
class CapturedResponse:
    ticker: str
    classification: Classification
    status_code: int
    record_ref: str
    body_sha256: str
    duplicate_of_previous: bool
    parse_error: str | None


class SnapshotCapture:
    """Callable used as the client's ``on_response`` hook."""

    def __init__(
        self,
        writer: RawArchiveWriter,
        *,
        ids: IdSequence,
        data_mode: DataMode = DataMode.LIVE,
        keep_bodies: bool = False,
    ) -> None:
        self._writer = writer
        self._ids = ids
        self._mode = data_mode
        self._keep = keep_bodies
        self._last_sha: dict[str, str] = {}
        self.captured: list[CapturedResponse] = []
        self.bodies: defaultdict[str, list[bytes]] = defaultdict(list)
        """Valid snapshot bodies per channel, kept in memory only if ``keep_bodies`` (discovery)."""

    def __call__(self, result: FetchResult) -> CapturedResponse:
        parse_error: str | None = None
        duplicate_keys: tuple[str, ...] = ()
        nonfinite = 0
        if result.status_code != 200:
            classification = Classification.HTTP_ERROR
        else:
            parsed = parse_payload(result.body)
            if parsed.ok:
                classification = Classification.SNAPSHOT
                duplicate_keys, nonfinite = parsed.duplicate_keys, parsed.nonfinite_tokens
            else:
                classification, parse_error = Classification.INVALID, parsed.error
        sha = sha256_hex(result.body)
        duplicate = classification is Classification.SNAPSHOT and self._last_sha.get(result.ticker) == sha
        if classification is Classification.SNAPSHOT:
            self._last_sha[result.ticker] = sha
            if self._keep:
                self.bodies[result.ticker].append(result.body)
        meta = {
            "ticker": result.ticker,
            "classification": classification.value,
            "http_status": result.status_code,
            "attempt": result.attempt,
            "content_type": result.content_type,
            "ts_sent_ns": result.ts_sent_ns,
            "elapsed_ns": result.elapsed_ns,
            "duplicate_of_previous": duplicate,
            "parse_error": parse_error,
            "duplicate_json_keys": list(duplicate_keys),
            "nonstandard_json_tokens": nonfinite,
            "response_headers": dict(result.headers),
        }
        ref = self._writer.append(
            RawRecord(
                record_id=self._ids.next(),
                source=Source.FEDERGEX,
                stream=stream_name(result.ticker, classification),
                data_mode=self._mode,
                ts_recv_ns=result.ts_recv_ns,
                ts_recv_mono_ns=result.ts_recv_mono_ns,
                body=result.body,
                meta=meta,
            )
        )
        captured = CapturedResponse(
            ticker=result.ticker,
            classification=classification,
            status_code=result.status_code,
            record_ref=ref,
            body_sha256=sha,
            duplicate_of_previous=duplicate,
            parse_error=parse_error,
        )
        self.captured.append(captured)
        return captured
