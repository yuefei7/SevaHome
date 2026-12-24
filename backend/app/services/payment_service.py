import secrets
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError
from app.models import (
    Booking,
    BookingStatus,
    Payment,
    PaymentMethod,
    PaymentStatus,
    Role,
    User,
)
from app.services import booking_service

_NOT_PAYABLE = "This booking cannot be paid for now. Reload it to see where it is"


def available_methods(booking: Booking, role: Role) -> list[PaymentMethod]:
    """How this person can pay for the booking now. Empty if they cannot."""
    if role != Role.CUSTOMER or booking.status != BookingStatus.ACCEPTED:
        return []
    if get_settings().test_payments:
        return [PaymentMethod.CASH, PaymentMethod.TEST]
    return [PaymentMethod.CASH]


def initiate(db: Session, user: User, booking_id: uuid.UUID, method: PaymentMethod) -> Payment:
    """Choose cash, which confirms the booking, or begin an online payment, which
    confirms it only once the payment has gone through."""
    booking = booking_service.lock_own(db, user, booking_id)
    if method not in available_methods(booking, user.role):
        raise ConflictError(_NOT_PAYABLE)

    booking_service.close_payments(booking)  # an online payment that was never finished
    db.flush()
    payment = Payment(
        booking_id=booking.id,
        method=method,
        amount_paisa=booking.price_paisa,
        gateway_ref=None
        if method == PaymentMethod.CASH
        else f"TEST-{secrets.token_hex(6).upper()}",
    )
    db.add(payment)
    if method == PaymentMethod.CASH:
        booking_service.set_status(db, booking, BookingStatus.CONFIRMED, user)
    db.commit()
    return payment


def finish_test(db: Session, user: User, payment_id: uuid.UUID, succeed: bool) -> Payment:
    """Stand in for a payment company's answer. With a real one, the server would ask
    the company here and never take the browser's word for it."""
    booking_id = db.scalar(select(Payment.booking_id).where(Payment.id == payment_id))
    if booking_id is None:
        raise NotFoundError("Payment not found")
    booking = booking_service.lock_own(db, user, booking_id)
    payment = next(payment for payment in booking.payments if payment.id == payment_id)
    if (
        payment.status != PaymentStatus.PENDING
        or payment.method not in available_methods(booking, user.role)
        or payment.method != PaymentMethod.TEST
    ):
        raise ConflictError("This payment is no longer open. Go back to the booking")

    if succeed:
        payment.status = PaymentStatus.PAID
        payment.verified_at = datetime.now(UTC)
        booking_service.set_status(db, booking, BookingStatus.CONFIRMED, user)
    else:
        payment.status = PaymentStatus.FAILED
    db.commit()
    return payment


def list_page(
    db: Session, status: PaymentStatus | None, limit: int, offset: int
) -> tuple[list[Payment], int]:
    """Everyone's payments for the admin, latest first."""
    query = select(Payment)
    if status is not None:
        query = query.where(Payment.status == status)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    booking = joinedload(Payment.booking)
    rows = db.scalars(
        query.options(
            booking.joinedload(Booking.customer),
            booking.joinedload(Booking.provider),
            booking.joinedload(Booking.category),
        )
        .order_by(Payment.created_at.desc(), Payment.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return list(rows), total
