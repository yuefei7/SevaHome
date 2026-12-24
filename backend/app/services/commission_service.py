"""Sewa Home's share of what workers earn.

A worker keeps everything from their first finished jobs. After those, part of each
price goes to Sewa Home. The customer pays the same either way.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import (
    Booking,
    BookingStatus,
    PaymentMethod,
    PaymentStatus,
    ProviderProfile,
    User,
)
from app.services import admin_log_service, provider_service

FREE_JOBS = 3
RATE_PERCENT = 10

_finished = Booking.status == BookingStatus.COMPLETED
_unpaid = Booking.commission_paid_at.is_(None) & (Booking.commission_paisa > 0)
_owed_sum = func.coalesce(func.sum(Booking.commission_paisa).filter(_unpaid), 0)


def record(db: Session, booking: Booking) -> None:
    """Set the commission of a job that is being finished, in the caller's transaction.
    It is saved with the booking, so a later change of rate does not alter it."""
    # Two jobs of one worker cannot both be counted as the last free one.
    provider_service.lock_profile(db, booking.provider)
    before = db.scalar(
        select(func.count()).where(
            Booking.provider_id == booking.provider_id, _finished, Booking.id != booking.id
        )
    )
    if before < FREE_JOBS:
        booking.commission_paisa = 0
        return
    booking.commission_paisa = (booking.price_paisa * RATE_PERCENT + 50) // 100
    if any(
        payment.method != PaymentMethod.CASH and payment.status == PaymentStatus.PAID
        for payment in booking.payments
    ):
        # Sewa Home already holds an online payment and keeps its share from it. Cash
        # goes to the worker, who then owes the share.
        booking.commission_paid_at = datetime.now(UTC)


@dataclass(frozen=True)
class WorkerCommission:
    provider: ProviderProfile
    finished_jobs: int
    total_paisa: int
    owed_paisa: int


def for_provider(db: Session, provider: ProviderProfile) -> WorkerCommission:
    totals = db.execute(
        select(func.count(), func.coalesce(func.sum(Booking.commission_paisa), 0), _owed_sum).where(
            Booking.provider_id == provider.id, _finished
        )
    ).one()
    return WorkerCommission(provider, *totals)


def list_page(db: Session, limit: int, offset: int) -> tuple[list[WorkerCommission], int]:
    """Every worker who has finished a job, with those who owe the most first."""
    total = db.scalar(select(func.count(Booking.provider_id.distinct())).where(_finished))
    rows = db.execute(
        select(ProviderProfile, func.count(), func.sum(Booking.commission_paisa), _owed_sum)
        .join(Booking, Booking.provider_id == ProviderProfile.id)
        .where(_finished)
        .group_by(ProviderProfile.id)
        .order_by(_owed_sum.desc(), ProviderProfile.full_name, ProviderProfile.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return [WorkerCommission(*row) for row in rows], total


def mark_paid(
    db: Session, admin: User, provider_id: uuid.UUID, amount_paisa: int
) -> WorkerCommission:
    """Record that a worker has paid what they owe. The amount is what the admin saw, so
    a job finished in the meantime is not marked as paid too."""
    provider = db.get(ProviderProfile, provider_id)
    if provider is None:
        raise NotFoundError("Worker not found")
    owed = db.scalars(
        select(Booking)
        .where(Booking.provider_id == provider_id, _finished, _unpaid)
        .order_by(Booking.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    if not owed or sum(booking.commission_paisa for booking in owed) != amount_paisa:
        raise ConflictError("The amount owed has changed. Reload the page and check it again")
    now = datetime.now(UTC)
    for booking in owed:
        booking.commission_paid_at = now
    admin_log_service.record(
        db,
        admin,
        "commission.paid",
        ProviderProfile.__tablename__,
        provider_id,
        amount_paisa=amount_paisa,
    )
    db.commit()
    return for_provider(db, provider)


def totals(db: Session) -> tuple[int, int, int]:
    """For all finished jobs: their price, the commission, and the part still owed."""
    return tuple(
        db.execute(
            select(
                func.coalesce(func.sum(Booking.price_paisa), 0),
                func.coalesce(func.sum(Booking.commission_paisa), 0),
                _owed_sum,
            ).where(_finished)
        ).one()
    )
