import logging
import os
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage

UNAVAILABLE = "Recovery email is unavailable on this server. Ask the Food Bridge operator for a private reset link."
logger = logging.getLogger("foodbridge.auth")


@dataclass(frozen=True)
class MailSettings:
    host: str
    sender: str
    port: int
    starttls: bool
    username: str
    password: str = field(repr=False)


def mail_settings() -> MailSettings | None:
    host = os.getenv("FB_SMTP_HOST", "").strip()
    sender = os.getenv("FB_SMTP_FROM", "").strip()
    username = os.getenv("FB_SMTP_USER", "").strip()
    password = os.getenv("FB_SMTP_PASSWORD", "")
    tls_mode = os.getenv("FB_SMTP_STARTTLS", "1")
    try:
        port = int(os.getenv("FB_SMTP_PORT", "587"))
    except ValueError:
        return None
    if not host or not sender or not 1 <= port <= 65535 or tls_mode not in {"0", "1"}:
        return None
    if bool(username) != bool(password):
        return None
    starttls = tls_mode == "1"
    if not starttls and (username or host.lower() not in {"localhost", "127.0.0.1", "::1"}):
        return None
    if host.lower() == "smtp.gmail.com" and not username:
        return None
    return MailSettings(host, sender, port, starttls, username, password)


def send_recovery(settings: MailSettings, address: str, link: str):
    try:
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = settings.sender, address, "Reset your Food Bridge password"
        message.set_content(f"Open this one-time link within 30 minutes: {link}\nIgnore this message if you did not request it.")
        with smtplib.SMTP(settings.host, settings.port, timeout=10) as smtp:
            if settings.starttls:
                smtp.starttls(context=ssl.create_default_context())
            if settings.username:
                smtp.login(settings.username, settings.password)
            smtp.send_message(message)
    except smtplib.SMTPAuthenticationError:
        logger.warning("Password recovery SMTP authentication failed. Check the sender credentials.")
    except smtplib.SMTPRecipientsRefused:
        logger.warning("The SMTP relay rejected a password recovery recipient.")
    except (OSError, ValueError):
        logger.warning("Password recovery delivery failed. Check the SMTP connection and configuration.")
