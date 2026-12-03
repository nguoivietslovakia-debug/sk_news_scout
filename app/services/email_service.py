"""SMTP e-mail sending and signed one-click review links.

Audit 2026-12 (editor request): every alert and every draft that waits for a
human goes to e-mail, and the editor can approve or reject it with one click.

Security of the links:
- each link carries an HMAC-SHA256 signature (key derived from JWT_SECRET)
  over article id + action + expiry, valid EMAIL_ACTION_TTL_HOURS (default 72 h);
- opening the link only SHOWS a confirmation page; the change happens after
  pressing the button (POST). Mail scanners and link previews (Outlook Safe
  Links, Gmail) open links automatically and must not approve anything.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import smtplib
from email.utils import formatdate, make_msgid
import time
from email.message import EmailMessage
from typing import Literal, Optional

from loguru import logger

from app.config.settings import settings

EmailAction = Literal["approve", "reject"]


def _key() -> bytes:
    return hashlib.sha256(f"email-actions:{settings.jwt_secret}".encode("utf-8")).digest()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def make_action_token(article_id: str, action: EmailAction, now: Optional[float] = None) -> str:
    """Return a signed, expiring token for one action on one article."""
    expires = int((now or time.time()) + settings.email_action_ttl_hours * 3600)
    payload = f"{article_id}|{action}|{expires}".encode("utf-8")
    signature = hmac.new(_key(), payload, hashlib.sha256).digest()[:20]
    return f"{_b64(payload)}.{_b64(signature)}"


def read_action_token(token: str, now: Optional[float] = None) -> tuple[str, EmailAction]:
    """Validate a token and return (article_id, action); raise ValueError when invalid or expired."""
    try:
        payload_part, signature_part = token.split(".", 1)
        payload = _unb64(payload_part)
        signature = _unb64(signature_part)
    except Exception as exc:
        raise ValueError("Neplatný odkaz.") from exc
    expected = hmac.new(_key(), payload, hashlib.sha256).digest()[:20]
    if not hmac.compare_digest(signature, expected):
        raise ValueError("Neplatný odkaz.")
    article_id, action, expires = payload.decode("utf-8").split("|")
    if int(expires) < (now or time.time()):
        raise ValueError("Platnosť odkazu vypršala. Otvorte článok v admine.")
    if action not in ("approve", "reject"):
        raise ValueError("Neplatný odkaz.")
    return article_id, action  # type: ignore[return-value]


def action_url(article_id: str, action: EmailAction) -> str:
    """Public URL of the confirmation page for an e-mail action."""
    return f"{settings.public_base_url.rstrip('/')}/api/v1/email-actions/{make_action_token(article_id, action)}"


def admin_url(article_id: str) -> str:
    """Admin editor URL of an article."""
    return f"{settings.admin_base_url.rstrip('/')}/review/{article_id}"


def email_configured() -> bool:
    """True when SMTP and at least one recipient are configured."""
    return bool(settings.smtp_host and settings.notify_emails and (settings.mail_from or settings.smtp_user))


def _send_sync(subject: str, text: str, html: Optional[str]) -> None:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.mail_from or settings.smtp_user or ""
    message["To"] = ", ".join(settings.notify_emails)
    # Without Date / Message-ID some receiving filters silently drop the message.
    message["Date"] = formatdate(localtime=True)
    sender_domain = (message["From"].rsplit("@", 1)[-1] or "localhost").strip(">")
    message["Message-ID"] = make_msgid(domain=sender_domain)
    message.set_content(text)
    if html:
        message.add_alternative(html, subtype="html")
    if settings.smtp_ssl:
        with smtplib.SMTP_SSL(settings.smtp_host or "", settings.smtp_port, timeout=20) as server:
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password or "")
            server.send_message(message)
    else:
        with smtplib.SMTP(settings.smtp_host or "", settings.smtp_port, timeout=20) as server:
            server.starttls()
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password or "")
            server.send_message(message)


async def send_email(subject: str, text: str, html: Optional[str] = None) -> bool:
    """Send an e-mail to NOTIFY_EMAILS; never raises."""
    if not email_configured():
        logger.info("E-mail not configured; skipped: {}", subject)
        return False
    try:
        await asyncio.to_thread(_send_sync, subject, text, html)
        logger.info("E-mail sent to {}: {}", ", ".join(settings.notify_emails), subject)
        return True
    except Exception as exc:  # notifications must never break the crawl
        logger.warning("E-mail sending failed: {}", type(exc).__name__)
        return False
