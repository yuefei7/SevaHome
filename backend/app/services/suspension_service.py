import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, InvalidFieldError, NotFoundError
from app.models import Role, User
from app.services import admin_log_service, auth_service, booking_service


def _lock(db: Session, user_id: uuid.UUID) -> User:
    user = db.scalar(
        select(User)
        .where(User.id == user_id)
        # Rows that point to this user can still be added, such as the history of a booking
        # that is changing now. A full lock could make the two wait for each other.
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )
    if user is None:
        raise NotFoundError("User not found")
    return user


def suspend(
    db: Session, admin: User, user_id: uuid.UUID, reason: str
) -> tuple[User, list[uuid.UUID]]:
    """Return the user and the ids of the sessions that this ended."""
    user = _lock(db, user_id)
    if user.role == Role.ADMIN:
        # Otherwise the last administrator could lock everyone out.
        raise ConflictError("Administrators cannot be suspended")
    if len(reason) < 5:
        raise InvalidFieldError("reason", "Write down why you are suspending this account")
    if not user.is_active:
        raise ConflictError("This account is already suspended")
    user.is_active = False
    db.flush()
    ended = auth_service.end_all_sessions(db, user)
    cancelled = booking_service.cancel_for_suspension(db, admin, user)
    admin_log_service.record(
        db,
        admin,
        "user.suspend",
        User.__tablename__,
        user.id,
        reason=reason,
        cancelled_bookings=cancelled,
    )
    db.commit()
    return user, ended


def reactivate(db: Session, admin: User, user_id: uuid.UUID) -> User:
    user = _lock(db, user_id)
    if user.is_active:
        raise ConflictError("This account is not suspended")
    user.is_active = True
    admin_log_service.record(db, admin, "user.reactivate", User.__tablename__, user.id)
    db.commit()
    return user
