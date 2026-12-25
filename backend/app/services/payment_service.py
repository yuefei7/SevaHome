import secrets
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError, UnavailableError
from app.models import (
    Booking,
    BookingStatus,
    Payment,
    PaymentMethod,
    PaymentStatus,
    Role,
    User,
)
from app.services import booking_service, esewa_service

_NOT_PAYABLE = "This booking cannot be paid for now. Reload it to see where it is"


def available_methods(booking: Booking, role: Role) -> list[PaymentMethod]:
    """How this person can pay for the booking now. Empty if they cannot."""
    if role != Role.CUSTOMER or booking.status != BookingStatus.ACCEPTED:
        return []
    if get_settings().test_payments:
        return [PaymentMethod.CASH, PaymentMethod.ESEWA, PaymentMethod.TEST]
    return [PaymentMethod.CASH]


def unfinished(booking: Booking, role: Role) -> Payment | None:
    """An eSewa payment that this person began and whose result is not known yet."""
    if PaymentMethod.ESEWA not in available_methods(booking, role):
        return None
    return next(
        (
            payment
            for payment in booking.payments
            if payment.method == PaymentMethod.ESEWA and payment.status == PaymentStatus.PENDING
        ),
        None,
    )


def _new_reference(method: PaymentMethod) -> str | None:
    match method:
        case PaymentMethod.CASH:
            return None
        case PaymentMethod.TEST:
            return f"TEST-{secrets.token_hex(6).upper()}"
        case PaymentMethod.ESEWA:
            return esewa_service.new_reference()


def initiate(db: Session, user: User, booking_id: uuid.UUID, method: PaymentMethod) -> Payment:
    """Choose cash, which confirms the booking, or begin an online payment, which
    confirms it only once the payment has gone through."""
    _settle_unfinished(db, user, booking_id)
    booking = booking_service.lock_own(db, user, booking_id)
    if method not in available_methods(booking, user.role):
        raise ConflictError(_NOT_PAYABLE)

    booking_service.close_payments(booking)  # an online payment that was never finished
    db.flush()
    payment = Payment(
        booking_id=booking.id,
        method=method,
        amount_paisa=booking.price_paisa,
        gateway_ref=_new_reference(method),
    )
    db.add(payment)
    if method == PaymentMethod.CASH:
        booking_service.set_status(db, booking, BookingStatus.CONFIRMED, user)
    db.commit()
    return payment


def _settle_unfinished(db: Session, user: User, booking_id: uuid.UUID) -> None:
    """Before someone pays another way, ask whether the eSewa payment they left did go
    through, so they do not pay twice."""
    booking = booking_service.get(db, user, booking_id)
    left = unfinished(booking, user.role)
    if left is None:
        return
    try:
        checked = check_esewa(db, user, left.id)
    except UnavailableError:
        return  # eSewa being down must not stop anyone from paying in cash
    if checked.status == PaymentStatus.PAID:
        raise ConflictError("eSewa has already received your payment. Your booking is confirmed")


def gateway_form(payment: Payment) -> esewa_service.Form | None:
    """The form that takes the customer to eSewa."""
    if payment.method != PaymentMethod.ESEWA:
        return None
    site = get_settings().site_url.rstrip("/")
    return esewa_service.payment_form(
        payment.gateway_ref,
        payment.amount_paisa,
        f"{site}/customer/bookings/{payment.booking_id}/esewa/{payment.id}",
    )


def check_esewa(db: Session, user: User, payment_id: uuid.UUID) -> Payment:
    """Ask eSewa what became of a payment, and act on the answer.

    A try that failed or was replaced can still be paid, in a tab that stayed open. It
    confirms the booking if that still waits for a payment, and is given back if not.
    """
    final = (PaymentStatus.PAID, PaymentStatus.REFUNDED)
    payment = db.scalar(
        select(Payment).where(
            Payment.id == payment_id,
            Payment.method == PaymentMethod.ESEWA,
            Payment.booking.has(Booking.customer_id == user.customer_profile.id),
        )
    )
    if payment is None:
        raise NotFoundError("Payment not found")
    if payment.status in final:
        return payment
    db.commit()  # gives the connection back while eSewa answers
    answer = esewa_service.ask(payment.gateway_ref, payment.amount_paisa)

    booking = booking_service.lock_own(db, user, payment.booking_id)
    db.refresh(payment)
    if payment.status in final:
        return payment
    if answer == esewa_service.Answer.PAID:
        is_open = PaymentMethod.ESEWA in available_methods(booking, user.role)
        if is_open:
            db.refresh(booking, ["payments"])
            booking_service.close_payments(booking)  # a later try that was not paid
            db.flush()
        payment.status = PaymentStatus.PAID if is_open else PaymentStatus.REFUNDED
        payment.verified_at = datetime.now(UTC)
        if is_open:
            booking_service.set_status(db, booking, BookingStatus.CONFIRMED, user)
    elif answer == esewa_service.Answer.NOT_PAID and payment.status == PaymentStatus.PENDING:
        payment.status = PaymentStatus.FAILED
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
