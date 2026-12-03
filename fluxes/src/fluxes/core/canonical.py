"""Canonical JSON and hashing, used for audit chains, manifests and configuration hashes.

The same logical object always produces the same bytes (sorted keys, no whitespace, UTF-8),
so hashes are reproducible across runs and machines.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from fluxes.core.errors import ContractViolationError


def to_jsonable(obj: Any) -> Any:
    """Convert dataclasses, enums, Decimals, tuples and sets into plain JSON values."""
    if isinstance(obj, Enum):
        return obj.value
    if obj is None or isinstance(obj, (bool, int, str)):
        return obj
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ContractViolationError("NaN/inf cannot be serialised canonically")
        return obj
    if isinstance(obj, Decimal):
        if not obj.is_finite():
            raise ContractViolationError("non-finite Decimal cannot be serialised canonically")
        return str(obj)
    if isinstance(obj, datetime):
        if obj.tzinfo is None or obj.utcoffset() is None:
            raise ContractViolationError("naive datetime cannot be serialised canonically")
        return obj.isoformat()
    if isinstance(obj, date):
        return obj.isoformat()
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: to_jsonable(getattr(obj, f.name)) for f in dataclasses.fields(obj)}
    if isinstance(obj, Mapping):
        out: dict[str, Any] = {}
        for key, value in obj.items():
            if not isinstance(key, str):
                raise ContractViolationError(f"mapping keys must be strings, got {type(key).__name__}")
            out[str(key.value if isinstance(key, Enum) else key)] = to_jsonable(value)
        return out
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(item) for item in obj]
    if isinstance(obj, (set, frozenset)):
        items = [to_jsonable(item) for item in obj]
        return sorted(items, key=lambda item: json.dumps(item, sort_keys=True))
    raise ContractViolationError(f"type {type(obj).__name__} is not canonically serialisable")


def canonical_json(obj: Any) -> str:
    return json.dumps(
        to_jsonable(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def sha256_hex(data: bytes | str) -> str:
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(raw).hexdigest()


def canonical_hash(obj: Any) -> str:
    return sha256_hex(canonical_json(obj))
