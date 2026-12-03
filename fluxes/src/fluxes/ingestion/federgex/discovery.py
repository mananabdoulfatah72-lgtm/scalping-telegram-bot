"""Schema discovery over REAL FederGEX responses (entry point of Phase 2).

Input: bodies exactly as received. Output: an inventory of every JSON path actually present
(types, presence rate, numeric ranges, change rate between consecutive responses), where the
candidate names of the field registry were found - as keys or as string values - or not
found, and every field the registry does not know.

It proposes NO mapping: a human writes the versioned raw->canonical mapping from this report.
Reports contain values from your FederGEX data: they go under reports/ (git-ignored) and must
not be shared publicly (FederGEX data are not to be redistributed).

Path notation: ``$`` root, ``.key`` or ``["odd key"]`` for object members, ``[]`` for array
items, ``{*}`` for objects whose keys are all numeric (e.g. keyed by strike) and numerous
(collapsed, so that 400 strikes give one path, not 400).
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Final

from fluxes.core.canonical import sha256_hex
from fluxes.core.errors import ContractViolationError
from fluxes.core.time import parse_iso8601_to_ns, suggest_epoch_unit
from fluxes.ingestion.federgex.field_registry import (
    EXPECTED_FIELDS,
    KNOWN_LIMITATIONS,
    ExpectedField,
    normalize_name,
)

_SIMPLE_KEY: Final = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_NUMERIC_KEY: Final = re.compile(r"^-?\d+(?:\.\d+)?$")
COLLAPSE_MIN_KEYS: Final = 8
MAX_SAMPLE_STRINGS: Final = 5
MAX_STRING_LEN: Final = 40


class NonFinite:
    """A NaN / Infinity token: accepted by Python's json module but NOT valid JSON."""

    __slots__ = ("token",)

    def __init__(self, token: str) -> None:
        self.token = token

    def __repr__(self) -> str:
        return f"NonFinite({self.token})"


@dataclass(frozen=True, slots=True)
class ParsedPayload:
    value: Any
    ok: bool
    error: str | None = None
    duplicate_keys: tuple[str, ...] = ()
    nonfinite_tokens: int = 0


def parse_payload(body: bytes) -> ParsedPayload:
    """Parse without hiding anything: duplicate keys and NaN/Infinity tokens are reported."""
    if not body.strip():
        return ParsedPayload(None, ok=False, error="empty body")
    if body.startswith(b"\xef\xbb\xbf"):
        return ParsedPayload(None, ok=False, error="UTF-8 byte-order mark before the JSON text")
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError as exc:
        return ParsedPayload(None, ok=False, error=f"not UTF-8 ({exc.reason} at byte {exc.start})")
    duplicates: list[str] = []
    nonfinite: list[str] = []

    def pairs_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        for key, value in pairs:
            if key in obj:
                duplicates.append(key)
            obj[key] = value
        return obj

    def constant_hook(token: str) -> NonFinite:
        nonfinite.append(token)
        return NonFinite(token)

    try:
        value = json.loads(text, object_pairs_hook=pairs_hook, parse_constant=constant_hook)
    except json.JSONDecodeError as exc:
        return ParsedPayload(
            None, ok=False, error=f"invalid JSON: {exc.msg} (line {exc.lineno}, column {exc.colno})"
        )
    except RecursionError:
        return ParsedPayload(None, ok=False, error="JSON nesting too deep")
    return ParsedPayload(value, ok=True, duplicate_keys=tuple(duplicates), nonfinite_tokens=len(nonfinite))


def json_type(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float" if math.isfinite(value) else "nonfinite"
    if isinstance(value, str):
        return "str"
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "array"
    if isinstance(value, NonFinite):
        return "nonfinite"
    raise ContractViolationError(f"unexpected parsed JSON value type {type(value).__name__}")


def _member(path: str, key: str) -> str:
    return f"{path}.{key}" if _SIMPLE_KEY.match(key) else f"{path}[{json.dumps(key, ensure_ascii=False)}]"


def _collect(value: Any, path: str, leaf: str | None, out: dict[str, tuple[str | None, list[Any]]]) -> None:
    out.setdefault(path, (leaf, []))[1].append(value)
    if isinstance(value, dict):
        keys = list(value)
        if len(keys) >= COLLAPSE_MIN_KEYS and all(_NUMERIC_KEY.match(k) for k in keys):
            for item in value.values():
                _collect(item, f"{path}{{*}}", None, out)
        else:
            for key, item in value.items():
                _collect(item, _member(path, key), key, out)
    elif isinstance(value, list):
        for item in value:
            _collect(item, f"{path}[]", None, out)


def _is_number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


def _looks_iso(value: str) -> bool:
    try:
        parse_iso8601_to_ns(value)
    except ContractViolationError:
        return False
    return True


@dataclass
class _PathAcc:
    leaf: str | None
    types: Counter[str] = field(default_factory=Counter)
    payloads: int = 0
    occurrences: int = 0
    num_min: float | None = None
    num_max: float | None = None
    epoch_units: Counter[str] = field(default_factory=Counter)
    iso_values: int = 0
    samples: set[str] = field(default_factory=set)
    distinct_strings: set[str] = field(default_factory=set)
    array_len_min: int | None = None
    array_len_max: int | None = None
    comparisons: int = 0
    changes: int = 0

    def add(self, values: list[Any]) -> None:
        self.payloads += 1
        self.occurrences += len(values)
        for value in values:
            self.types[json_type(value)] += 1
            if _is_number(value):
                self.num_min = value if self.num_min is None else min(self.num_min, value)
                self.num_max = value if self.num_max is None else max(self.num_max, value)
                if isinstance(value, int):
                    unit = suggest_epoch_unit(value)
                    if unit is not None:
                        self.epoch_units[unit.value] += 1
            elif isinstance(value, str) and len(value) <= MAX_STRING_LEN:
                if len(self.distinct_strings) <= 1000:
                    self.distinct_strings.add(value)
                if len(self.samples) < MAX_SAMPLE_STRINGS:
                    self.samples.add(value)
                if _looks_iso(value):
                    self.iso_values += 1
            elif isinstance(value, list):
                length = len(value)
                self.array_len_min = length if self.array_len_min is None else min(self.array_len_min, length)
                self.array_len_max = length if self.array_len_max is None else max(self.array_len_max, length)


@dataclass(frozen=True, slots=True)
class PathSummary:
    path: str
    leaf: str | None
    types: dict[str, int]
    payloads_present: int
    occurrences: int
    num_min: float | None
    num_max: float | None
    epoch_unit_hint: str | None
    """Unit an integer would have IF it were an epoch timestamp (magnitude only; confirm!)."""
    iso_timestamp_values: int
    sample_strings: tuple[str, ...]
    array_len_min: int | None
    array_len_max: int | None
    changed_between_payloads: int | None
    """For single-valued paths outside arrays: how many consecutive responses changed it."""
    comparisons: int


@dataclass(frozen=True, slots=True)
class FieldMatch:
    name: str
    group: str
    verification: str
    key_paths_exact: tuple[str, ...]
    key_paths_normalized: tuple[str, ...]
    value_paths: tuple[str, ...]
    """Paths where the name appears as a short string VALUE (name/value structures)."""

    @property
    def found(self) -> bool:
        return bool(self.key_paths_exact or self.key_paths_normalized or self.value_paths)


@dataclass(frozen=True, slots=True)
class SchemaReport:
    label: str
    payloads_total: int
    payloads_parsed: int
    distinct_bodies: int
    parse_errors: tuple[str, ...]
    duplicate_keys: tuple[str, ...]
    nonfinite_tokens: int
    top_level_types: dict[str, int]
    paths: tuple[PathSummary, ...]
    matches: tuple[FieldMatch, ...]
    unexpected: tuple[str, ...]
    limitations: tuple[str, ...] = KNOWN_LIMITATIONS


def _single_scalar_path(path: str) -> bool:
    return "[]" not in path and "{*}" not in path


def discover(
    bodies: Sequence[bytes], *, label: str, registry: Sequence[ExpectedField] = EXPECTED_FIELDS
) -> SchemaReport:
    accs: dict[str, _PathAcc] = {}
    errors: list[str] = []
    duplicate_keys: Counter[str] = Counter()
    nonfinite = 0
    top_types: Counter[str] = Counter()
    previous: dict[str, Any] | None = None
    parsed_count = 0
    for index, body in enumerate(bodies):
        parsed = parse_payload(body)
        if not parsed.ok:
            errors.append(f"#{index + 1}: {parsed.error}")
            previous = None
            continue
        parsed_count += 1
        duplicate_keys.update(parsed.duplicate_keys)
        nonfinite += parsed.nonfinite_tokens
        top_types[json_type(parsed.value)] += 1
        collected: dict[str, tuple[str | None, list[Any]]] = {}
        _collect(parsed.value, "$", None, collected)
        current: dict[str, Any] = {}
        for path, (leaf, values) in collected.items():
            acc = accs.setdefault(path, _PathAcc(leaf))
            acc.add(values)
            if (
                _single_scalar_path(path)
                and len(values) == 1
                and json_type(values[0]) not in ("object", "array")
            ):
                current[path] = values[0]
                if previous is not None and path in previous:
                    acc.comparisons += 1
                    if previous[path] != values[0] or json_type(previous[path]) != json_type(values[0]):
                        acc.changes += 1
        previous = current

    summaries = tuple(_summarize(path, acc) for path, acc in sorted(accs.items()))
    matches = tuple(_match(expected, accs) for expected in registry)
    known = {expected.normalized for expected in registry}
    unexpected = tuple(
        path
        for path, acc in sorted(accs.items())
        if acc.leaf is not None and normalize_name(acc.leaf) not in known
    )
    return SchemaReport(
        label=label,
        payloads_total=len(bodies),
        payloads_parsed=parsed_count,
        distinct_bodies=len({sha256_hex(body) for body in bodies}),
        parse_errors=tuple(errors),
        duplicate_keys=tuple(sorted(duplicate_keys)),
        nonfinite_tokens=nonfinite,
        top_level_types=dict(top_types),
        paths=summaries,
        matches=matches,
        unexpected=unexpected,
    )


def _summarize(path: str, acc: _PathAcc) -> PathSummary:
    hint = acc.epoch_units.most_common(1)[0][0] if acc.epoch_units else None
    if hint is not None and acc.epoch_units[hint] != acc.types.get("int", 0):
        hint = None  # only when EVERY integer at this path has the magnitude of the same unit
    return PathSummary(
        path=path,
        leaf=acc.leaf,
        types=dict(acc.types),
        payloads_present=acc.payloads,
        occurrences=acc.occurrences,
        num_min=acc.num_min,
        num_max=acc.num_max,
        epoch_unit_hint=hint,
        iso_timestamp_values=acc.iso_values,
        sample_strings=tuple(sorted(acc.samples)),
        array_len_min=acc.array_len_min,
        array_len_max=acc.array_len_max,
        changed_between_payloads=acc.changes if _single_scalar_path(path) and acc.comparisons else None,
        comparisons=acc.comparisons,
    )


def _match(expected: ExpectedField, accs: dict[str, _PathAcc]) -> FieldMatch:
    exact: list[str] = []
    normalized: list[str] = []
    values: list[str] = []
    for path, acc in sorted(accs.items()):
        if acc.leaf == expected.name:
            exact.append(path)
        elif acc.leaf is not None and normalize_name(acc.leaf) == expected.normalized:
            normalized.append(path)
        if any(normalize_name(text) == expected.normalized for text in acc.distinct_strings):
            values.append(path)
    return FieldMatch(
        name=expected.name,
        group=expected.group.value,
        verification=expected.verification.value,
        key_paths_exact=tuple(exact),
        key_paths_normalized=tuple(normalized),
        value_paths=tuple(values),
    )


# ------------------------------------------------------------------------------------ rendering


def _md(text: object) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def _num(value: float | None) -> str:
    return "" if value is None else repr(value)


def render_markdown(report: SchemaReport) -> str:
    """Human report in French (the user's language)."""
    lines = [
        f"# Découverte du schéma FederGEX - {report.label}",
        "",
        "> Rapport généré à partir de réponses RÉELLES. Il contient vos données FederGEX :",
        "> ne pas le publier ni le committer. Aucun champ n'est validé par ce rapport ;",
        "> le mapping versionné est écrit ensuite, à la main, à partir de ce relevé.",
        "",
        "## Réponses analysées",
        "",
        f"- Réponses : {report.payloads_total} ; JSON lisible : {report.payloads_parsed} ; "
        f"corps distincts : {report.distinct_bodies}",
        f"- Type racine : {report.top_level_types}",
    ]
    if report.distinct_bodies < report.payloads_total:
        lines.append(
            "- ATTENTION : des réponses sont identiques octet pour octet ; une requête ne "
            "garantit pas une information nouvelle."
        )
    lines += [f"- Erreur de lecture {err}" for err in report.parse_errors]
    if report.duplicate_keys:
        lines.append(f"- ATTENTION : clés en double dans un même objet : {list(report.duplicate_keys)}")
    if report.nonfinite_tokens:
        lines.append(f"- ATTENTION : {report.nonfinite_tokens} jeton(s) NaN/Infinity (JSON non standard)")
    lines += [
        "",
        "## Champs attendus (cahier des charges §3.1)",
        "",
        "| Nom | Groupe | Statut d'origine | Trouvé comme clé | Nom voisin (à confirmer) "
        "| Trouvé comme valeur |",
        "|---|---|---|---|---|---|",
    ]
    for m in report.matches:
        lines.append(
            f"| {_md(m.name)} | {m.group} | {m.verification} | {_md(', '.join(m.key_paths_exact) or '-')} | "
            f"{_md(', '.join(m.key_paths_normalized) or '-')} | {_md(', '.join(m.value_paths) or '-')} |"
        )
    missing = [m.name for m in report.matches if not m.found]
    lines += [
        "",
        f"Non trouvés dans ces {report.payloads_parsed} réponse(s) (=> UNAVAILABLE tant que non observés) : "
        f"{', '.join(missing) if missing else 'aucun'}",
        "",
        "## Champs présents mais absents du cahier des charges",
        "",
    ]
    lines += [f"- `{_md(path)}`" for path in report.unexpected] or ["- aucun"]
    lines += [
        "",
        "## Inventaire complet des chemins",
        "",
        "| Chemin | Types | Présent dans | Occurrences | Min | Max | Unité si horodatage | ISO-8601 | "
        "Exemples | Longueur tableau | Changements |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for p in report.paths:
        changes = (
            "" if p.changed_between_payloads is None else f"{p.changed_between_payloads}/{p.comparisons}"
        )
        lengths = "" if p.array_len_min is None else f"{p.array_len_min}-{p.array_len_max}"
        lines.append(
            f"| `{_md(p.path)}` | {_md(p.types)} | {p.payloads_present}/{report.payloads_parsed} "
            f"| {p.occurrences} | {_num(p.num_min)} | {_num(p.num_max)} | {p.epoch_unit_hint or ''} "
            f"| {p.iso_timestamp_values or ''} | {_md(', '.join(p.sample_strings))} | {lengths} | {changes} |"
        )
    lines += ["", "## Limites analytiques FederGEX (à garder visibles)", ""]
    lines += [f"- {limit}" for limit in report.limitations]
    return "\n".join(lines) + "\n"
