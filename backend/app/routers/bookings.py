import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.dependencies.auth import CustomerOrProvider, CustomerUser
from app.dependencies.database import DbSession
from app.models import Booking, BookingStatus, Role, User
from app.schemas.booking import (
    ActionRequest,
    BookingCreate,
    BookingDetailOut,
    BookingOut,
    BookingPage,
    StatusChangeOut,
)
from app.schemas.complaint import ComplaintOut
from app.schemas.customer import AddressOut
from app.schemas.payment import PaymentOut
from app.schemas.review import ReviewCreate, ReviewOut
from app.schemas.service import CategoryOut
from app.services import booking_service, complaint_service, payment_service, review_service
from app.services.booking_service import BookingAction

router = APIRouter(prefix="/bookings", tags=["Bookings"])

# From the provider's yes until the work is done, the two sides need to reach each other.
_CONTACT_STATUSES = (BookingStatus.ACCEPTED, BookingStatus.CONFIRMED, BookingStatus.IN_PROGRESS)


def _to_out(booking: Booking, user: User) -> BookingOut:
    is_customer = user.role == Role.CUSTOMER
    in_contact = booking.status in _CONTACT_STATUSES
    other = booking.provider if is_customer else booking.customer
    sees_private = is_customer or in_contact
    payment = booking_service.current_payment(booking)
    unfinished = payment_service.unfinished(booking, user.role)
    return BookingOut(
        id=booking.id,
        status=booking.status,
        category=CategoryOut.model_validate(booking.category),
        start=booking.slot.lower,
        end=booking.slot.upper,
        hours=booking.hours,
        price_paisa=booking.price_paisa,
        provider_id=booking.provider_id,
        provider_name=booking.provider.full_name,
        customer_name=booking.customer.full_name,
        district=booking.address.district,
        address=AddressOut.model_validate(booking.address) if sees_private else None,
        care_notes=booking.care_notes if sees_private else None,
        other_phone=other.user.phone if in_contact else None,
        customer_confirmed_at=booking.customer_confirmed_at,
        created_at=booking.created_at,
        actions=booking_service.available_actions(booking, user.role),
        commission_paisa=None if is_customer else booking.commission_paisa,
        payment=PaymentOut.model_validate(payment) if payment else None,
        payment_methods=payment_service.available_methods(booking, user.role),
        unfinished_payment=PaymentOut.model_validate(unfinished) if unfinished else None,
        review=ReviewOut.model_validate(booking.review) if booking.review else None,
        can_review=review_service.can_review(booking, user.role),
    )


def to_detail(booking: Booking, user: User) -> BookingDetailOut:
    return BookingDetailOut(
        **_to_out(booking, user).model_dump(),
        history=[
            StatusChangeOut(
                status=change.to_status,
                at=change.created_at,
                by=change.changed_by_user.role if change.changed_by_user else None,
                reason=change.reason,
            )
            for change in booking.history
        ],
        conversation_id=booking.conversation.id,
        complaints=[ComplaintOut.model_validate(c) for c in complaint_service.own(booking, user)],
        can_complain=complaint_service.can_complain(booking, user),
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_booking(data: BookingCreate, user: CustomerUser, db: DbSession) -> BookingDetailOut:
    """Ask a provider to come at a time they are free. The price is fixed now."""
    return to_detail(booking_service.create(db, user, **data.model_dump()), user)


@router.get("")
def list_bookings(
    user: CustomerOrProvider,
    db: DbSession,
    is_open: Annotated[
        bool | None, Query(alias="open", description="True for bookings still to be done")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> BookingPage:
    """The signed-in person's own bookings."""
    bookings, total = booking_service.list_page(db, user, is_open, limit, offset)
    return BookingPage(items=[_to_out(booking, user) for booking in bookings], total=total)


@router.get("/{booking_id}")
def get_booking(booking_id: uuid.UUID, user: CustomerOrProvider, db: DbSession) -> BookingDetailOut:
    return to_detail(booking_service.get(db, user, booking_id), user)


@router.post("/{booking_id}/review", status_code=status.HTTP_201_CREATED)
def review_booking(
    booking_id: uuid.UUID, data: ReviewCreate, user: CustomerUser, db: DbSession
) -> BookingDetailOut:
    """Rate the work, once for each booking, after confirming that it was done."""
    return to_detail(review_service.create(db, user, booking_id, **data.model_dump()), user)


# Below the review route, so that "review" is not read as an action.
@router.post("/{booking_id}/{action}")
def act_on_booking(
    booking_id: uuid.UUID,
    action: BookingAction,
    user: CustomerOrProvider,
    db: DbSession,
    data: ActionRequest | None = None,
) -> BookingDetailOut:
    """Move a booking on. Its `actions` field lists what the signed-in person can do now."""
    reason = data.reason if data else ""
    return to_detail(booking_service.act(db, user, booking_id, action, reason), user)
