import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ConflictError, NotFoundError
from app.models import (
    Booking,
    Complaint,
    ComplaintStatus,
    CustomerProfile,
    NotificationType,
    ProviderProfile,
    User,
)
from app.services import admin_log_service, booking_service


def own(booking: Booking, user: User) -> list[Complaint]:
    """What this person sent about the booking. They must not see the other side's."""
    return [complaint for complaint in booking.complaints if complaint.raised_by == user.id]


def can_complain(booking: Booking, user: User) -> bool:
    return all(complaint.status != ComplaintStatus.OPEN for complaint in own(booking, user))


def other_side(complaint: Complaint) -> User:
    """The person that the complaint is about."""
    booking = complaint.booking
    if complaint.raised_by == booking.customer.user_id:
        return booking.provider.user
    return booking.customer.user


def create(db: Session, user: User, booking_id: uuid.UUID, description: str) -> Booking:
    # Locked, so the same complaint sent twice at once is saved once.
    booking = booking_service.lock_own(db, user, booking_id)
    if not can_complain(booking, user):
        raise ConflictError("You have already reported a problem with this booking")
    db.add(Complaint(booking_id=booking.id, raised_by=user.id, description=description))
    db.commit()
    return booking_service.get(db, user, booking.id)


def _with_people(query):
    booking = joinedload(Complaint.booking)
    return query.options(
        joinedload(Complaint.raised_by_user).options(
            joinedload(User.customer_profile), joinedload(User.provider_profile)
        ),
        booking.joinedload(Booking.category),
        booking.joinedload(Booking.customer).joinedload(CustomerProfile.user),
        booking.joinedload(Booking.provider).joinedload(ProviderProfile.user),
    )


def list_page(
    db: Session, status: ComplaintStatus, limit: int, offset: int
) -> tuple[list[Complaint], int]:
    query = select(Complaint).where(Complaint.status == status)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    order = Complaint.created_at if status == ComplaintStatus.OPEN else Complaint.handled_at.desc()
    rows = db.scalars(
        _with_people(query).order_by(order, Complaint.id).limit(limit).offset(offset)
    ).all()
    return list(rows), total


def answer(
    db: Session, admin: User, complaint_id: uuid.UUID, status: ComplaintStatus, text: str
) -> Complaint:
    # Locked, so two admins cannot both answer it.
    complaint = db.scalar(select(Complaint).where(Complaint.id == complaint_id).with_for_update())
    if complaint is None:
        raise NotFoundError("Complaint not found")
    if complaint.status != ComplaintStatus.OPEN:
        raise ConflictError("This complaint has already been answered")
    complaint.status = status
    complaint.answer = text
    complaint.handled_by = admin.id
    complaint.handled_at = datetime.now(UTC)
    admin_log_service.record(
        db, admin, f"complaint.{status.value}", Complaint.__tablename__, complaint.id
    )
    booking_service.notify_person(
        db,
        complaint.booking,
        complaint.raised_by,
        NotificationType.COMPLAINT_ANSWERED,
        admin,
    )
    db.commit()
    return complaint
