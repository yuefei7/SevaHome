import uuid

from fastapi import APIRouter, status

from app.dependencies.auth import CustomerUser
from app.dependencies.database import DbSession
from app.schemas.payment import PaymentOut, PaymentRequest, TestPaymentResult
from app.services import payment_service

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("/{booking_id}/initiate", status_code=status.HTTP_201_CREATED)
def initiate_payment(
    booking_id: uuid.UUID, data: PaymentRequest, user: CustomerUser, db: DbSession
) -> PaymentOut:
    """Choose how to pay for an accepted booking. Cash confirms the booking at once. A
    test payment confirms it when `/payments/test/{payment_id}/finish` says it went through."""
    return PaymentOut.model_validate(payment_service.initiate(db, user, booking_id, data.method))


@router.post("/test/{payment_id}/finish")
def finish_test_payment(
    payment_id: uuid.UUID, data: TestPaymentResult, user: CustomerUser, db: DbSession
) -> PaymentOut:
    """End a pretend payment, as if a payment company had answered. No money moves."""
    return PaymentOut.model_validate(
        payment_service.finish_test(db, user, payment_id, data.succeed)
    )
