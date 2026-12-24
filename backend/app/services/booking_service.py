import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from sqlalchemy import and_, func, or_, select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.errors import ConflictError, InvalidFieldError, NotFoundError
from app.models import (
    ACTIVE_STATUSES,
    Booking,
    BookingStatus,
    BookingStatusHistory,
    Conversation,
    CustomerProfile,
    NotificationType,
    Payment,
    PaymentMethod,
    PaymentStatus,
    ProviderProfile,
    Role,
    User,
)
from app.services import (
    address_service,
    availability_service,
    commission_service,
    notification_service,
    provider_service,
)
from app.utils.nepal_time import nepal_date
from app.websocket.events import EventType, push

ANSWER_WITHIN = timedelta(hours=24)
CUSTOMER_CANCELS_BEFORE = timedelta(hours=2)
START_EARLY = timedelta(minutes=30)

_SLOT_TAKEN = "That time is no longer free. Please choose another"


class BookingAction(StrEnum):
    ACCEPT = "accept"
    REJECT = "reject"
    START = "start"
    COMPLETE = "complete"
    CASH_RECEIVED = "cash-received"
    CONFIRM = "confirm"  # the customer agrees that the work was done
    CANCEL = "cancel"


@dataclass(frozen=True)
class _Rule:
    allowed: dict[Role, tuple[BookingStatus, ...]]
    to: BookingStatus | None  # None if the status stays the same


# Everything a person can do that needs no more than a reason. Paying, which confirms a
# booking, is in payment_service. Any other change of status is refused.
_S = BookingStatus
_RULES = {
    BookingAction.ACCEPT: _Rule({Role.PROVIDER: (_S.PENDING,)}, _S.ACCEPTED),
    BookingAction.REJECT: _Rule({Role.PROVIDER: (_S.PENDING,)}, _S.REJECTED),
    BookingAction.START: _Rule({Role.PROVIDER: (_S.CONFIRMED,)}, _S.IN_PROGRESS),
    BookingAction.COMPLETE: _Rule({Role.PROVIDER: (_S.IN_PROGRESS,)}, _S.COMPLETED),
    BookingAction.CASH_RECEIVED: _Rule({Role.PROVIDER: (_S.IN_PROGRESS, _S.COMPLETED)}, None),
    BookingAction.CONFIRM: _Rule({Role.CUSTOMER: (_S.COMPLETED,)}, None),
    BookingAction.CANCEL: _Rule(
        {
            Role.CUSTOMER: (_S.PENDING, _S.ACCEPTED, _S.CONFIRMED),
            Role.PROVIDER: (_S.ACCEPTED, _S.CONFIRMED),
        },
        _S.CANCELLED,
    ),
}


def _cash_owed(booking: Booking) -> Payment | None:
    return next(
        (
            payment
            for payment in booking.payments
            if payment.method == PaymentMethod.CASH and payment.status == PaymentStatus.PENDING
        ),
        None,
    )


def current_payment(booking: Booking) -> Payment | None:
    """The payment to show with the booking: the cash still to be paid, or the payment
    that was made. Failed and unfinished tries are left out."""
    made = (PaymentStatus.PAID, PaymentStatus.REFUNDED)
    paid = next((payment for payment in booking.payments if payment.status in made), None)
    return paid or _cash_owed(booking)


def close_payments(booking: Booking) -> None:
    """End what is waiting and give back what was paid."""
    for payment in booking.payments:
        if payment.status == PaymentStatus.PENDING:
            payment.status = PaymentStatus.CANCELLED
        elif payment.status == PaymentStatus.PAID:
            # Only test payments can be paid before the work, so no money is owed.
            payment.status = PaymentStatus.REFUNDED


def _problem(booking: Booking, role: Role, action: BookingAction) -> str | None:
    """Why this person cannot do this now, or None if they can."""
    if booking.status not in _RULES[action].allowed.get(role, ()):
        return "This booking has changed or does not allow that. Reload it to see where it is now"
    now = datetime.now(UTC)
    if action == BookingAction.CONFIRM and booking.customer_confirmed_at:
        return "You have already confirmed this work"
    if action == BookingAction.CASH_RECEIVED and _cash_owed(booking) is None:
        return "There is no cash payment waiting for this booking"
    if action == BookingAction.START and now < booking.slot.lower - START_EARLY:
        return "You can start this job from 30 minutes before its time"
    if (
        action == BookingAction.CANCEL
        and role == Role.CUSTOMER
        and now > booking.slot.lower - CUSTOMER_CANCELS_BEFORE
    ):
        return "Bookings can be cancelled up to 2 hours before they start"
    return None


def available_actions(booking: Booking, role: Role) -> list[BookingAction]:
    return [action for action in BookingAction if _problem(booking, role, action) is None]


_NOTIFICATIONS = {
    _S.ACCEPTED: NotificationType.BOOKING_ACCEPTED,
    _S.REJECTED: NotificationType.BOOKING_REJECTED,
    _S.CONFIRMED: NotificationType.BOOKING_CONFIRMED,
    _S.IN_PROGRESS: NotificationType.BOOKING_STARTED,
    _S.COMPLETED: NotificationType.BOOKING_COMPLETED,
    _S.CANCELLED: NotificationType.BOOKING_CANCELLED,
}


def _notify(db: Session, booking: Booking, type: NotificationType, by: User | None) -> None:
    """Tell everyone in the booking except the person who made the change."""
    customer, provider = booking.customer, booking.provider
    for person, other in ((customer, provider), (provider, customer)):
        if by is None or person.user_id != by.id:
            notification_service.add(
                db,
                person.user_id,
                type,
                booking_id=booking.id,
                service=booking.category.name,
                start=booking.slot.lower.astimezone(UTC),
                other_name=other.full_name,
                by=by.role if by else None,
            )


def _push_change(db: Session, booking: Booking) -> None:
    """Have both sides' open pages load the booking again."""
    push(
        db,
        (booking.customer.user_id, booking.provider.user_id),
        EventType.BOOKING_STATUS_CHANGED,
        booking_id=booking.id,
        status=booking.status,
    )


def announce(db: Session, booking: Booking, type: NotificationType, by: User) -> None:
    """Tell the other side about a change that leaves the status as it is."""
    _notify(db, booking, type, by)
    _push_change(db, booking)


def set_status(
    db: Session, booking: Booking, to: BookingStatus, user: User | None, reason: str = ""
) -> None:
    """Change the status, record it and tell the other side, in the caller's transaction."""
    db.add(
        BookingStatusHistory(
            booking_id=booking.id,
            from_status=booking.status,
            to_status=to,
            changed_by=user.id if user else None,
            reason=reason,
        )
    )
    booking.status = to
    if to == BookingStatus.CANCELLED:
        close_payments(booking)
    _notify(db, booking, _NOTIFICATIONS[to], user)
    _push_change(db, booking)


def cancel_overdue(db: Session) -> None:
    """Cancel requests that nobody answered in time, and accepted bookings whose start
    came before the customer chose how to pay.

    Called before bookings are read or made, so no background job is needed. That
    matters on a free host, which puts the app to sleep.
    """
    now = datetime.now(UTC)
    started = func.lower(Booking.slot) <= now
    overdue = db.scalars(
        select(Booking)
        .where(
            or_(
                and_(
                    Booking.status == BookingStatus.PENDING,
                    or_(Booking.created_at <= now - ANSWER_WITHIN, started),
                ),
                and_(Booking.status == BookingStatus.ACCEPTED, started),
            )
        )
        .with_for_update(skip_locked=True)
        .execution_options(populate_existing=True)
    ).all()
    for booking in overdue:
        reason = (
            "The worker did not answer in time"
            if booking.status == BookingStatus.PENDING
            else "No payment method was chosen before the start time"
        )
        set_status(db, booking, BookingStatus.CANCELLED, None, reason)
    db.commit()


def create(
    db: Session,
    user: User,
    *,
    provider_id: uuid.UUID,
    category_id: uuid.UUID,
    address_id: uuid.UUID,
    start: datetime,
    hours: int,
    care_notes: str,
) -> Booking:
    cancel_overdue(db)
    customer = user.customer_profile
    address = address_service.get_saved(db, customer, address_id)
    provider = provider_service.get_visible(db, provider_id)
    # Requests for one provider take turns here. The exclusion constraint would stop a
    # double booking anyway, but two inserts waiting on each other could deadlock.
    provider_service.lock_profile(db, provider)

    offered = next(
        (s for s in provider.services if s.category_id == category_id and s.is_bookable),
        None,
    )
    if offered is None:
        raise ConflictError("This worker no longer offers that service")
    if offered.category.is_care_service and len(care_notes) < 10:
        raise InvalidFieldError(
            "care_notes", "Tell the worker about the care needed and who to call in an emergency"
        )
    if care_notes and not offered.category.is_care_service:
        raise InvalidFieldError("care_notes", "Care details are only for care services")

    try:
        day = nepal_date(start)
    except OverflowError:
        raise ConflictError(_SLOT_TAKEN) from None
    slots = availability_service.free_slots(db, provider, day)
    if not any(slot.start == start and hours <= slot.max_hours for slot in slots):
        raise ConflictError(_SLOT_TAKEN)

    booking = Booking(
        customer_id=customer.id,
        provider_id=provider.id,
        category_id=category_id,
        address_id=address.id,
        slot=Range(start, start + timedelta(hours=hours)),
        hours=hours,
        price_paisa=offered.hourly_rate_paisa * hours,
        care_notes=care_notes,
    )
    db.add(booking)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if exc.orig.diag.constraint_name != "ex_bookings_no_overlap":
            raise
        raise ConflictError(_SLOT_TAKEN) from exc
    db.add(
        BookingStatusHistory(
            booking_id=booking.id, to_status=BookingStatus.PENDING, changed_by=user.id
        )
    )
    db.add(Conversation(booking_id=booking.id))
    _notify(db, booking, NotificationType.BOOKING_REQUESTED, user)
    push(db, [provider.user_id], EventType.BOOKING_CREATED, booking_id=booking.id)
    db.commit()
    return get(db, user, booking.id)


def _own_bookings(user: User):
    """The bookings this person is part of. Everyone else's do not exist for them."""
    if user.role == Role.CUSTOMER:
        return select(Booking).where(Booking.customer_id == user.customer_profile.id)
    return select(Booking).where(Booking.provider_id == user.provider_profile.id)


def _with_people(query):
    return query.options(
        joinedload(Booking.customer).joinedload(CustomerProfile.user),
        joinedload(Booking.provider).joinedload(ProviderProfile.user),
        joinedload(Booking.category),
        joinedload(Booking.address),
        joinedload(Booking.review),
        selectinload(Booking.payments),
    )


def list_page(
    db: Session, user: User, is_open: bool | None, limit: int, offset: int
) -> tuple[list[Booking], int]:
    """Open bookings come soonest first, others latest first. Finished work stays open
    for the customer until they confirm it."""
    cancel_overdue(db)
    query = _own_bookings(user)
    is_customer = user.role == Role.CUSTOMER
    still_open = Booking.is_open if is_customer else Booking.status.in_(ACTIVE_STATUSES)
    if is_open is not None:
        query = query.where(still_open if is_open else ~still_open)

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    start = func.lower(Booking.slot)
    bookings = db.scalars(
        _with_people(query)
        .order_by(start if is_open else start.desc(), Booking.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return list(bookings), total


def get(db: Session, user: User, booking_id: uuid.UUID) -> Booking:
    cancel_overdue(db)
    booking = db.scalar(
        _with_people(_own_bookings(user))
        .where(Booking.id == booking_id)
        .options(
            selectinload(Booking.history).joinedload(BookingStatusHistory.changed_by_user),
            joinedload(Booking.conversation),
        )
        .execution_options(populate_existing=True)
    )
    if booking is None:
        raise NotFoundError("Booking not found")
    return booking


def lock_own(db: Session, user: User, booking_id: uuid.UUID) -> Booking:
    """Find a booking to change. Locked, so two changes at once cannot both start from
    the same status."""
    cancel_overdue(db)
    booking = db.scalar(
        _own_bookings(user)
        .where(Booking.id == booking_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if booking is None:
        raise NotFoundError("Booking not found")
    return booking


def act(
    db: Session, user: User, booking_id: uuid.UUID, action: BookingAction, reason: str
) -> Booking:
    booking = lock_own(db, user, booking_id)
    if problem := _problem(booking, user.role, action):
        raise ConflictError(problem)
    if action not in (BookingAction.REJECT, BookingAction.CANCEL):
        reason = ""
    elif action == BookingAction.CANCEL and user.role == Role.PROVIDER and len(reason) < 5:
        raise InvalidFieldError("reason", "Tell the customer why you are cancelling")

    if action == BookingAction.CONFIRM:
        booking.customer_confirmed_at = datetime.now(UTC)
        announce(db, booking, NotificationType.WORK_CONFIRMED, user)
    elif action == BookingAction.CASH_RECEIVED:
        payment = _cash_owed(booking)
        payment.status = PaymentStatus.PAID
        payment.verified_at = datetime.now(UTC)
        announce(db, booking, NotificationType.PAYMENT_RECEIVED, user)
    else:
        if action == BookingAction.COMPLETE:
            commission_service.record(db, booking)
        set_status(db, booking, _RULES[action].to, user, reason)
    db.commit()
    return get(db, user, booking.id)
