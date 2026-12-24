"""E-mails to the people who use Owedback. Nothing is ever sent to a supplier from here."""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage

from .config import Config

log = logging.getLogger("owedback.mail")


def send(config: Config, to: str, subject: str, body: str) -> bool:
    """False when e-mail is not configured or the server refused it."""
    if not config.mail or to.endswith(".invalid"):
        return False
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = config.mail_from, to, " ".join(subject.split())
    message["Auto-Submitted"] = "auto-generated"
    message.set_content(body)
    try:
        if config.smtp_port == 465:
            server: smtplib.SMTP = smtplib.SMTP_SSL(config.smtp_host, 465, timeout=20, context=ssl.create_default_context())
        else:
            server = smtplib.SMTP(config.smtp_host, config.smtp_port, timeout=20)
        with server:
            if config.smtp_port != 465 and server.has_extn("starttls") is False:
                server.ehlo()
            if config.smtp_port != 465 and server.has_extn("starttls"):
                server.starttls(context=ssl.create_default_context())
                server.ehlo()
            if config.smtp_user:
                server.login(config.smtp_user, config.smtp_password)
            server.send_message(message)
    except (OSError, smtplib.SMTPException) as problem:
        log.warning("e-mail not sent: %s", type(problem).__name__)
        return False
    return True
