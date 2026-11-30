"""
Minimal SMTP delivery for password-recovery emails.

The API only reports ``email_sent: true`` when this module actually handed the
message to a configured SMTP server. If SMTP is not configured, or delivery
raises, the caller must report the failure truthfully.
"""

import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from typing import Optional, Tuple

logger = logging.getLogger("geopulse.email")


def is_smtp_configured() -> bool:
    return bool(os.getenv("SMTP_HOST", "").strip() and os.getenv("SMTP_USER", "").strip())


def _smtp_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def send_password_reset_email(
    to_email: str,
    reset_token: str,
    reset_url_base: Optional[str] = None,
) -> Tuple[bool, Optional[str]]:
    """
    Send a password-reset message.

    Returns ``(sent, error)``. ``sent`` is True only after ``sendmail`` returns
    without raising.
    """
    if not is_smtp_configured():
        return False, "SMTP is not configured"

    host = os.getenv("SMTP_HOST", "").strip()
    try:
        port = int(os.getenv("SMTP_PORT", "587"))
    except ValueError:
        return False, "SMTP_PORT is not an integer"

    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "")
    sender = os.getenv("SMTP_FROM", user).strip() or user
    use_tls = _smtp_bool("SMTP_USE_TLS", True)
    use_ssl = _smtp_bool("SMTP_USE_SSL", False)
    base = (reset_url_base or os.getenv("PASSWORD_RESET_URL_BASE", "https://api.geopulse.app/reset-password")).strip()
    separator = "&" if "?" in base else "?"
    reset_url = f"{base}{separator}token={reset_token}"

    message = EmailMessage()
    message["Subject"] = "GeoPulse password reset"
    message["From"] = sender
    message["To"] = to_email
    message.set_content(
        "A password reset was requested for your GeoPulse account.\n\n"
        f"Open this link within 60 minutes to choose a new password:\n{reset_url}\n\n"
        "If you did not request this, you can ignore this message; your current password remains valid.\n"
    )

    try:
        if use_ssl:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(host, port, timeout=20, context=context) as server:
                if user:
                    server.login(user, password)
                server.send_message(message)
        else:
            with smtplib.SMTP(host, port, timeout=20) as server:
                if use_tls:
                    context = ssl.create_default_context()
                    server.starttls(context=context)
                if user:
                    server.login(user, password)
                server.send_message(message)
    except Exception as exc:
        logger.error("Password reset email delivery failed: %s", exc)
        return False, str(exc)

    return True, None
