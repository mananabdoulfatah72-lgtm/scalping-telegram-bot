"""Compression helpers. zstd uses the Python 3.14 standard library (``compression.zstd``);
there is no silent fallback: asking for an unavailable codec is a configuration error."""

from __future__ import annotations

import gzip
import hashlib
import importlib
import shutil
from pathlib import Path
from typing import IO, Final, Literal, cast

from fluxes.core.errors import ConfigurationError

Codec = Literal["zstd", "gzip", "none"]
SUFFIX: Final[dict[str, str]] = {"zstd": ".zst", "gzip": ".gz", "none": ""}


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


def compress_file(src: Path, dst: Path, codec: Codec) -> None:
    """Compress ``src`` into ``dst`` (written to a temporary name, then atomically renamed)."""
    tmp = dst.with_name(dst.name + ".tmp")
    with src.open("rb") as fin:
        if codec == "zstd":
            zstd = importlib.import_module("compression.zstd")
            with zstd.open(tmp, "wb", level=10) as fout:
                shutil.copyfileobj(fin, fout)
        elif codec == "gzip":
            with gzip.open(tmp, "wb", compresslevel=6) as fout:
                shutil.copyfileobj(fin, fout)
        else:
            with tmp.open("wb") as fout:
                shutil.copyfileobj(fin, fout)
    tmp.replace(dst)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()
