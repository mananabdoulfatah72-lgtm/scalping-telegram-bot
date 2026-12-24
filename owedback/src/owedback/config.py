"""Settings, read from the environment. Without any of them the application runs on this computer only."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from .readers.scan import folder


@dataclass(frozen=True, slots=True)
class Config:
    data: Path
    url: str = "http://127.0.0.1:8080"
    secret: str = field(default="", repr=False)
    signup: bool = True
    proxies: int = 0
    trial: str = field(default="", repr=False)  # the key of the link that opens a trial with real invoices on this computer; empty everywhere else
    # who runs this service: shown on the legal pages, required before opening it to the public
    operator: str = ""
    operator_details: str = ""
    contact: str = ""
    host_details: str = ""
    # e-mail
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = field(default="", repr=False)
    mail_from: str = ""
    # reading of scans: by this computer when that part is installed, then by the AI when it has a key
    scanner: bool = False
    anthropic_key: str = field(default="", repr=False)
    ai_model: str = ""
    ai_url: str = ""
    # subscriptions
    stripe_key: str = field(default="", repr=False)
    stripe_webhook: str = field(default="", repr=False)
    stripe_prices: tuple[tuple[str, str], ...] = ()
    stripe_url: str = "https://api.stripe.com"

    @property
    def database(self) -> Path:
        return self.data / "owedback.db"

    @property
    def files(self) -> Path:
        return self.data / "files"

    @property
    def https(self) -> bool:
        return self.url.startswith("https://")

    @property
    def mail(self) -> bool:
        return bool(self.smtp_host and self.mail_from)

    @property
    def ai(self) -> bool:
        return bool(self.anthropic_key and self.ai_model)

    @property
    def billing(self) -> bool:
        return bool(self.stripe_key and self.stripe_webhook and self.stripe_prices)


def folder_of(data: Path | None = None) -> Path:
    return Path(data or os.environ.get("OWEDBACK_DATA", "data")).resolve()


def from_environment(data: Path | None = None, **more: object) -> Config:
    env = os.environ.get
    data = folder_of(data)
    values: dict[str, object] = {
        "url": env("OWEDBACK_URL", "http://127.0.0.1:8080").rstrip("/"), "secret": env("OWEDBACK_SECRET", ""), "signup": env("OWEDBACK_SIGNUP", "open") != "closed",
        "proxies": int(env("OWEDBACK_PROXIES", "0")), "scanner": env("OWEDBACK_SCANS", "on") != "off" and folder() is not None, "operator": env("OWEDBACK_OPERATOR", ""), "operator_details": env("OWEDBACK_OPERATOR_DETAILS", ""),
        "contact": env("OWEDBACK_CONTACT", ""), "host_details": env("OWEDBACK_HOST_DETAILS", ""), "smtp_host": env("SMTP_HOST", ""), "smtp_port": int(env("SMTP_PORT", "587")),
        "smtp_user": env("SMTP_USER", ""), "smtp_password": env("SMTP_PASSWORD", ""), "mail_from": env("MAIL_FROM", ""), "anthropic_key": env("ANTHROPIC_API_KEY", ""),
        "ai_model": env("OWEDBACK_AI_MODEL", ""), "ai_url": env("ANTHROPIC_BASE_URL", ""), "stripe_key": env("STRIPE_SECRET_KEY", ""), "stripe_webhook": env("STRIPE_WEBHOOK_SECRET", ""),
        "stripe_prices": tuple((plan, price) for plan in ("starter", "pro", "firm") if (price := env(f"STRIPE_PRICE_{plan.upper()}", ""))),
        "stripe_url": env("STRIPE_API_URL", "https://api.stripe.com").rstrip("/"),
    }
    config = {**values, **more}
    if not config["secret"]:
        config["secret"] = _own_secret(data)
    return Config(data=data, **config)  # type: ignore[arg-type]


def _own_secret(data: Path) -> str:
    """A random key, created once and kept next to the database."""
    data.mkdir(parents=True, exist_ok=True)
    path = data / "secret.key"
    if not path.exists():
        part = path.with_suffix(".part")
        part.touch(mode=0o600)
        part.write_text(secrets.token_hex(32))
        part.replace(path)
    return path.read_text().strip()
