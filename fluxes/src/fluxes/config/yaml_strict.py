"""Strict YAML loading.

PyYAML silently keeps the LAST value of a duplicated key ({"a": 1, "a": 2} -> {"a": 2}).
In a risk policy that would hide a typing mistake, so duplicates are refused here.
Only ``SafeLoader`` is used: no arbitrary Python object construction.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from fluxes.core.errors import ConfigurationError


class _StrictSafeLoader(yaml.SafeLoader):
    pass


def _construct_mapping(
    loader: _StrictSafeLoader, node: yaml.MappingNode, deep: bool = False
) -> dict[Any, Any]:
    loader.flatten_mapping(node)
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            mark = key_node.start_mark
            raise ConfigurationError(
                f"duplicate YAML key {key!r} at line {mark.line + 1}, column {mark.column + 1}"
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_StrictSafeLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping)


def load_yaml_text(text: str, origin: str = "<string>") -> Any:
    try:
        return yaml.load(text, Loader=_StrictSafeLoader)  # noqa: S506 - strict subclass of SafeLoader
    except ConfigurationError as exc:
        raise ConfigurationError(f"{origin}: {exc}") from exc
    except yaml.YAMLError as exc:
        raise ConfigurationError(f"{origin}: invalid YAML: {exc}") from exc


def load_yaml_file(path: Path) -> Any:
    if not path.is_file():
        raise ConfigurationError(f"configuration file not found: {path}")
    return load_yaml_text(path.read_text(encoding="utf-8"), origin=str(path))
