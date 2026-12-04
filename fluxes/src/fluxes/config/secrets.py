"""Secrets come ONLY from environment variables (optionally loaded from a git-ignored .env).

Values are wrapped in ``SecretStr`` (printed as '**********') and registered with the log
redaction filter as soon as they are loaded.

FLUXES holds NO trading credential (directive of 2026-12-04): Apex/Rithmic data reach FLUXES
through Quantower, which keeps the connection; the user name and password of the trading account
are never read, asked for or stored by FLUXES.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Final

from pydantic import SecretStr

from fluxes.core.errors import SecretMissingError

ENV_NAMES: Final = {
    "federgex_api_key": "FLUXES_FEDERGEX_API_KEY",
}


def _read(environ: Mapping[str, str], name: str) -> SecretStr | None:
    value = environ.get(name, "").strip()
    return SecretStr(value) if value else None


@dataclass(frozen=True, slots=True)
class Secrets:
    federgex_api_key: SecretStr | None = None

    @classmethod
    def from_environment(cls, environ: Mapping[str, str]) -> Secrets:
        return cls(**{field: _read(environ, env) for field, env in ENV_NAMES.items()})

    def presence(self) -> dict[str, bool]:
        """Which secrets are set - never their values."""
        return {ENV_NAMES[field]: getattr(self, field) is not None for field in ENV_NAMES}

    def require(self, field: str) -> str:
        if field not in ENV_NAMES:
            raise KeyError(field)
        secret: SecretStr | None = getattr(self, field)
        if secret is None:
            raise SecretMissingError(
                f"{ENV_NAMES[field]} is empty. Put it in the .env file of the project "
                "(never in a chat, a YAML file or a commit)."
            )
        return secret.get_secret_value()

    def values(self) -> Iterator[str]:
        for field in ENV_NAMES:
            secret: SecretStr | None = getattr(self, field)
            if secret is not None:
                yield secret.get_secret_value()
