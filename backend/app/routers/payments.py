import uuid

from fastapi import APIRouter, Request, status

from app.core.rate_limit import PAYMENT_LIMIT, by_session, limiter
from app.dependencies.auth import CustomerUser
from app.dependencies.database import DbSession
from app.schemas.payment import PaymentOut, PaymentRequest, PaymentStarted, TestPaymentResult
from app.services import payment_service

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("/{booking_id}/initiate", status_code=status.HTTP_201_CREATED)
@limiter.limit(PAYMENT_LIMIT, key_func=by_session)
def initiate_payment(
    request: Request, booking_id: uuid.UUID, data: PaymentRequest, user: CustomerUser, db: DbSession
) -> PaymentStarted:
    """Choose how to pay for an accepted booking. Cash confirms the booking at once. A
    test payment confirms it when `/payments/test/{payment_id}/finish` says it went through.
    For eSewa, post `form` from the browser, then call `/payments/esewa/{payment_id}/check`."""
    payment = payment_service.initiate(db, user, booking_id, data.method)
    return PaymentStarted(
        **PaymentOut.model_validate(payment).model_dump(),
        form=payment_service.gateway_form(payment),
    )


@router.post("/esewa/{payment_id}/check")
@limiter.limit(PAYMENT_LIMIT, key_func=by_session)
def check_esewa_payment(
    request: Request, payment_id: uuid.UUID, user: CustomerUser, db: DbSession
) -> PaymentOut:
    """Ask eSewa whether a payment went through, and confirm the booking if it did. Can be
    called again while the payment is `pending`."""
    return PaymentOut.model_validate(payment_service.check_esewa(db, user, payment_id))


@router.post("/test/{payment_id}/finish")
def finish_test_payment(
    payment_id: uuid.UUID, data: TestPaymentResult, user: CustomerUser, db: DbSession
) -> PaymentOut:
    """End a pretend payment, as if a payment company had answered. No money moves."""
    return PaymentOut.model_validate(
        payment_service.finish_test(db, user, payment_id, data.succeed)
    )
