"""Outbound email: rendering, masking and the one transport.

Two rules the rest of the code relies on:

* A raw token and a full address never enter a log line. `send_email` logs the
  masked recipient and the subject; everything else lives in the message body.
* Importing this module never fails because of configuration. A missing SMTP
  host raises inside `send_email`, so a dev shell and the test suite can import
  the API without a mail server, and a misconfigured production deploy fails at
  the first send instead of at boot.

Markdown is rendered with `escape=True` only: campaign bodies are operator
input, and raw HTML in an email is a vector, not a feature.
"""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import mistune
from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.config import settings

logger = logging.getLogger("techradar.email")

PRODUCT_NAME = "TECH RADAR"
TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates" / "email"

_env = Environment(
    loader=FileSystemLoader(str(TEMPLATE_DIR)),
    autoescape=select_autoescape(("html", "xml")),
    trim_blocks=True,
    lstrip_blocks=True,
)

# `escape=True` is the whole safety story for operator Markdown: `<script>` and
# `<iframe>` reach the reader as text.
_markdown = mistune.create_markdown(escape=True)


def mask_email(email: str | None) -> str:
    """`reader@example.com` -> `r***@example.com`.

    Admin screens and logs show this instead of the address. A one-character
    local part still yields `x***`, and a value without `@` collapses to `***`
    so a malformed row cannot leak through un-masked.
    """
    if not email:
        return ""
    local, sep, domain = email.strip().partition("@")
    if not sep or not domain:
        return "***"
    return f"{local[:1]}***@{domain}"


def render_markdown(markdown_text: str) -> str:
    return _markdown(markdown_text or "")


def render(template_name: str, /, **context: Any) -> str:
    defaults: dict[str, Any] = {
        "product_name": PRODUCT_NAME,
        "contact_email": settings.email_reply_to,
        "site_url": settings.public_base_url.rstrip("/"),
        "subject": "",
        "preheader": "",
        "body_html": "",
        "body_text": "",
        "preferences_url": "",
        "unsubscribe_url": "",
        "confirm_url": "",
        "subscriber_email_masked": "",
        "ttl_days": max(1, settings.subscription_confirm_ttl_hours // 24),
    }
    defaults.update(context)
    return _env.get_template(template_name).render(**defaults)


def bulk_headers(unsubscribe_url: str) -> dict[str, str]:
    """Headers every subscription email must carry, per RFC 8058.

    Only for post-signup mail (welcome/weekly/campaign). The confirmation email
    is transactional and deliberately omits them.
    """
    return {
        "List-Unsubscribe": f"<{unsubscribe_url}>, <mailto:{settings.unsubscribe_mailbox}>",
        "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
        "Precedence": "bulk",
    }


def send_email(
    *,
    to: str,
    subject: str,
    html: str,
    text: str,
    headers: dict[str, str] | None = None,
) -> None:
    """Deliver one message. Synchronous, so it belongs in a Celery task."""
    provider = (settings.email_provider or "console").strip().lower()

    if provider == "console":
        logger.info("email (console) to=%s subject=%s", mask_email(to), subject)
        return

    if provider != "smtp":
        raise RuntimeError(f"unknown EMAIL_PROVIDER: {provider!r}")

    if not settings.smtp_host:
        raise RuntimeError("EMAIL_PROVIDER=smtp requires SMTP_HOST")

    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = to
    message["Subject"] = subject
    message["Reply-To"] = settings.email_reply_to
    for name, value in (headers or {}).items():
        message[name] = value
    message.set_content(text)
    message.add_alternative(html, subtype="html")

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_starttls:
            smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(message)

    logger.info("email sent to=%s subject=%s", mask_email(to), subject)
