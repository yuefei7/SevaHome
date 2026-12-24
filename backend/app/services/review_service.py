import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ConflictError, NotFoundError
from app.models import Booking, NotificationType, ProviderProfile, Review, Role, User
from app.services import admin_log_service, booking_service, provider_service


def can_review(booking: Booking, role: Role) -> bool:
    return (
        role == Role.CUSTOMER
        and booking.customer_confirmed_at is not None
        and booking.review is None
    )


def _update_rating(db: Session, provider: ProviderProfile) -> None:
    """Work out the provider's rating again from the reviews people can see. The caller
    holds the lock on the provider, so two reviews at once are both counted."""
    db.flush()
    provider.rating_avg, provider.rating_count = db.execute(
        select(func.round(func.avg(Review.rating), 2), func.count()).where(
            Review.provider_id == provider.id, Review.is_hidden.is_(False)
        )
    ).one()


def create(db: Session, user: User, booking_id: uuid.UUID, *, rating: int, comment: str) -> Booking:
    booking = booking_service.lock_own(db, user, booking_id)
    if booking.review is not None:
        raise ConflictError("You have already reviewed this booking")
    if not can_review(booking, user.role):
        raise ConflictError("You can leave a review once you have confirmed the work is done")
    provider_service.lock_profile(db, booking.provider)
    db.add(
        Review(
            booking_id=booking.id,
            customer_id=booking.customer_id,
            provider_id=booking.provider_id,
            rating=rating,
            comment=comment,
        )
    )
    _update_rating(db, booking.provider)
    booking_service.announce(db, booking, NotificationType.REVIEW_RECEIVED, user)
    db.commit()
    return booking_service.get(db, user, booking.id)


def _with_names(query):
    booking = joinedload(Review.booking)
    return query.options(
        booking.joinedload(Booking.category),
        joinedload(Review.customer),
        joinedload(Review.provider),
    )


def _page(db: Session, query, limit: int, offset: int) -> tuple[list[Review], int]:
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(
        _with_names(query).order_by(Review.created_at.desc(), Review.id).limit(limit).offset(offset)
    ).all()
    return list(rows), total


def list_for_provider(
    db: Session, provider_id: uuid.UUID, limit: int, offset: int
) -> tuple[list[Review], int]:
    """What anyone can read about a provider, latest first."""
    provider = provider_service.get_visible(db, provider_id)
    query = select(Review).where(Review.provider_id == provider.id, Review.is_hidden.is_(False))
    return _page(db, query, limit, offset)


def list_all(
    db: Session, is_hidden: bool | None, limit: int, offset: int
) -> tuple[list[Review], int]:
    query = select(Review)
    if is_hidden is not None:
        query = query.where(Review.is_hidden.is_(is_hidden))
    return _page(db, query, limit, offset)


def set_hidden(db: Session, admin: User, review_id: uuid.UUID, is_hidden: bool) -> Review:
    review = db.scalar(_with_names(select(Review).where(Review.id == review_id)))
    if review is None:
        raise NotFoundError("Review not found")
    provider_service.lock_profile(db, review.provider)
    db.refresh(review, ["is_hidden"])
    if review.is_hidden != is_hidden:
        review.is_hidden = is_hidden
        _update_rating(db, review.provider)
        action = "review.hide" if is_hidden else "review.show"
        admin_log_service.record(db, admin, action, Review.__tablename__, review.id)
    db.commit()
    return review
