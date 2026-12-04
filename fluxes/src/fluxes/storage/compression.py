"""Compression helpers. zstd uses the Python 3.14 standard library (``compression.zstd``);
there is no silent fallback: asking for an unavailable codec is a configuration error."""

from __future__ import annotations

import gzip
import hashlib
import importlib
from pathlib import Path
from typing import IO, Final, Literal, cast

from fluxes.core.errors import ConfigurationError

Codec = Literal["zstd", "gzip", "none"]
SUFFIX: Final[dict[str, str]] = {"zstd": ".zst", "gzip": ".gz", "none": ""}
_CHUNK: Final = 1 << 20


def zstd_available() -> bool:
    try:
        importlib.import_module("compression.zstd")
    except ImportError:
        return False
    return True


def require_codec(codec: str) -> Codec:
    if codec not in SUFFIX:
        raise ConfigurationError(f"unknown compression codec {codec!r}")
    if codec == "zstd" and not zstd_available():
        raise ConfigurationError(
            "zstd needs Python 3.14 (compression.zstd); use Python 3.14 or set compression_on_seal: gzip"
        )
    return codec  # type: ignore[return-value]


def open_read(path: Path) -> IO[bytes]:
    """Open a possibly compressed file for binary reading, chosen by its suffix."""
    if path.suffix == ".zst":
        zstd = importlib.import_module("compression.zstd")
        handle: IO[bytes] = zstd.open(path, "rb")
        return handle
    if path.suffix == ".gz":
        return cast(IO[bytes], gzip.open(path, "rb"))
    return path.open("rb")


def _open_write(path: Path, codec: Codec) -> IO[bytes]:
    if codec == "zstd":
        zstd = importlib.import_module("compression.zstd")
        handle: IO[bytes] = zstd.open(path, "wb", level=10)
        return handle
    if codec == "gzip":
        return cast(IO[bytes], gzip.open(path, "wb", compresslevel=6))
    return path.open("wb")


def compress_file(src: Path, dst: Path, codec: Codec) -> str:
    """Compress ``src`` into ``dst`` (written to a temporary name, then atomically renamed).
    Returns the SHA-256 of the bytes read from ``src``, so they are checked in the same pass."""
    tmp = dst.with_name(dst.name + ".tmp")
    digest = hashlib.sha256()
    with src.open("rb") as fin, _open_write(tmp, codec) as fout:
        for chunk in iter(lambda: fin.read(_CHUNK), b""):
            digest.update(chunk)
            fout.write(chunk)
    tmp.replace(dst)
    return digest.hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()
