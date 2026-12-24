"""Numbers for the administrator's overview. They are counted when the page opens, which
is quick enough at this size and never out of date."""

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.models import (
    Booking,
    BookingStatus,
    Complaint,
    ComplaintStatus,
    ProviderProfile,
    Review,
    Role,
    ServiceCategory,
    User,
    VerificationStatus,
)
from app.schemas.admin import AnalyticsOut, DayCount, ServiceCount
from app.services import booking_service, commission_service
from app.utils.nepal_time import NEPAL, nepal_date, nepal_datetime

DAYS = 30
TOP_SERVICES = 5


def _count(db: Session, *where) -> int:
    return db.scalar(select(func.count()).where(*where))


def _requests_by_day(db: Session, first: date) -> list[DayCount]:
    day = cast(func.timezone(NEPAL.utcoffset(None), Booking.created_at), Date)
    rows = db.execute(
        select(day, func.count())
        .where(Booking.created_at >= nepal_datetime(first, time()))
        .group_by(day)
    )
    counts = dict(rows.tuples().all())
    days = [first + timedelta(days=n) for n in range(DAYS)]
    return [DayCount(day=day, bookings=counts.get(day, 0)) for day in days]


def _top_services(db: Session, first: date) -> list[ServiceCount]:
    count = func.count()
    rows = db.execute(
        select(ServiceCategory.name, count)
        .join(Booking, Booking.category_id == ServiceCategory.id)
        .where(Booking.created_at >= nepal_datetime(first, time()))
        .group_by(ServiceCategory.id)
        .order_by(count.desc(), ServiceCategory.name)
        .limit(TOP_SERVICES)
    )
    return [ServiceCount(service=name, bookings=n) for name, n in rows]


def summary(db: Session) -> AnalyticsOut:
    booking_service.cancel_overdue(db)
    first = nepal_date(datetime.now(UTC)) - timedelta(days=DAYS - 1)
    by_status = dict(
        db.execute(select(Booking.status, func.count()).group_by(Booking.status)).tuples().all()
    )
    value, commission, owed = commission_service.totals(db)
    rating_avg, rating_count = db.execute(
        select(func.round(func.avg(Review.rating), 2), func.count()).where(
            Review.is_hidden.is_(False)
        )
    ).one()
    id_status = ProviderProfile.verification_status
    return AnalyticsOut(
        customers=_count(db, User.role == Role.CUSTOMER),
        workers=_count(db, User.role == Role.PROVIDER),
        verified_workers=_count(db, id_status == VerificationStatus.APPROVED),
        suspended_users=_count(db, User.is_active.is_(False)),
        ids_waiting=_count(db, id_status == VerificationStatus.PENDING),
        open_complaints=_count(db, Complaint.status == ComplaintStatus.OPEN),
        bookings={status: by_status.get(status, 0) for status in BookingStatus},
        finished_value_paisa=value,
        commission_paisa=commission,
        commission_owed_paisa=owed,
        rating_avg=rating_avg,
        rating_count=rating_count,
        days=_requests_by_day(db, first),
        services=_top_services(db, first),
    )
