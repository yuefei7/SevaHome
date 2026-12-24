import logging

import httpx

from app.core.config import get_settings
from app.core.errors import UnavailableError

logger = logging.getLogger(__name__)

BREVO_URL = "https://api.brevo.com/v3/smtp/email"


def require_email() -> None:
    """Stop with a clear message if this server has no way to send email."""
    settings = get_settings()
    if not settings.log_emails and not (settings.brevo_api_key and settings.email_from):
        logger.error("Cannot send email: set BREVO_API_KEY and EMAIL_FROM")
        raise UnavailableError("We cannot send emails at the moment. Please try again later")


def send(to: str, subject: str, text: str, html: str) -> None:
    """Send one email. Runs after the response, so a failure can only be logged."""
    settings = get_settings()
    if settings.log_emails:
        logger.warning("Email to %s: %s\n%s", to, subject, text)
        return
    try:
        response = httpx.post(
            BREVO_URL,
            headers={"api-key": settings.brevo_api_key},
            json={
                "sender": {"name": "Sewa Home", "email": settings.email_from},
                "to": [{"email": to}],
                "subject": subject,
                "textContent": text,
                "htmlContent": html,
            },
            timeout=15,
        )
    except httpx.HTTPError as error:
        logger.error("Could not reach Brevo to send an email: %r", error)
        return
    if response.is_error:
        # Brevo explains the reason here, such as a wrong key or an unverified sender.
        logger.error("Brevo refused an email: %s %s", response.status_code, response.text[:500])
