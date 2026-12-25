"""eSewa's sandbox, where payments look real and no money moves.

The browser takes the customer to eSewa with a signed form. What it brings back is never
trusted: this server asks eSewa itself whether the payment went through.
"""

import base64
import hashlib
import hmac
import logging
import secrets
import threading
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import StrEnum

import httpx

from app.core.errors import UnavailableError

logger = logging.getLogger(__name__)

# eSewa publishes these test values for everyone (developer.esewa.com.np/pages/Epay-V2),
# so they are no secret. Real ones must come from environment variables instead.
FORM_URL = "https://rc-epay.esewa.com.np/api/epay/main/v2/form"
STATUS_URL = "https://rc.esewa.com.np/api/epay/transaction/status/"
PRODUCT_CODE = "EPAYTEST"
SECRET_KEY = "8gBm/:&EnhH.1/q"

# Sites that the payment form may lead to, for the Content-Security-Policy.
FORM_HOSTS = ("https://rc-epay.esewa.com.np", "https://rc.esewa.com.np")

# Requests that wait for eSewa hold one of the site's few database turns, so a slow eSewa
# must not be able to take them all.
_calls = threading.BoundedSemaphore(4)
_UNREACHABLE = "We could not reach eSewa to check your payment. Please try again in a moment"


class Answer(StrEnum):
    PAID = "paid"
    NOT_PAID = "not_paid"
    WAITING = "waiting"  # not finished, or eSewa is not sure yet


@dataclass(frozen=True)
class Form:
    """What the browser posts to eSewa."""

    url: str
    fields: dict[str, str]


def new_reference() -> str:
    # Everyone who tests with eSewa shares one product code, so this must be unique
    # beyond this site. eSewa allows letters, digits and hyphens.
    return f"SEWA-{secrets.token_hex(10).upper()}"


def _rupees(paisa: int) -> str:
    return str(paisa // 100) if paisa % 100 == 0 else f"{paisa // 100}.{paisa % 100:02}"


def _sign(message: str) -> str:
    digest = hmac.new(SECRET_KEY.encode(), message.encode(), hashlib.sha256).digest()
    return base64.b64encode(digest).decode()


def payment_form(reference: str, amount_paisa: int, return_url: str) -> Form:
    total = _rupees(amount_paisa)
    signed = {"total_amount": total, "transaction_uuid": reference, "product_code": PRODUCT_CODE}
    return Form(
        FORM_URL,
        {
            "amount": total,
            "tax_amount": "0",
            "product_service_charge": "0",
            "product_delivery_charge": "0",
            **signed,
            "success_url": return_url,
            "failure_url": return_url,
            "signed_field_names": ",".join(signed),
            "signature": _sign(",".join(f"{name}={value}" for name, value in signed.items())),
        },
    )


def _matches(body: dict, reference: str, amount_paisa: int) -> bool:
    try:
        # eSewa writes larger amounts like "1,000.0".
        amount = Decimal(str(body.get("total_amount")).replace(",", ""))
    except InvalidOperation:
        return False
    return (
        body.get("transaction_uuid") == reference
        and body.get("product_code") == PRODUCT_CODE
        and amount * 100 == amount_paisa
    )


def ask(reference: str, amount_paisa: int) -> Answer:
    """Ask eSewa what became of a payment."""
    if not _calls.acquire(blocking=False):
        raise UnavailableError(_UNREACHABLE)
    try:
        response = httpx.get(
            STATUS_URL,
            params={
                "product_code": PRODUCT_CODE,
                "total_amount": _rupees(amount_paisa),
                "transaction_uuid": reference,
            },
            timeout=8,
        )
        body = response.json()
    except (httpx.HTTPError, ValueError) as error:
        logger.error("Could not ask eSewa about %s: %r", reference, error)
        raise UnavailableError(_UNREACHABLE) from error
    finally:
        _calls.release()

    status = body.get("status") if isinstance(body, dict) else None
    if response.is_error or not isinstance(status, str):
        logger.error("eSewa gave no status for %s: %s", reference, response.text[:500])
        raise UnavailableError(_UNREACHABLE)
    if status == "COMPLETE":
        if _matches(body, reference, amount_paisa):
            return Answer.PAID
        logger.error("eSewa's answer does not match payment %s: %s", reference, response.text[:500])
        return Answer.WAITING
    if status in ("NOT_FOUND", "CANCELED", "FULL_REFUND"):
        return Answer.NOT_PAID
    return Answer.WAITING  # PENDING, AMBIGUOUS or PARTIAL_REFUND
