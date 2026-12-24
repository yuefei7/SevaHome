from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import DateTime, Interval, cast, column, exists, false, func, literal, select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Session

from app.core.errors import InvalidFieldError
from app.models import ACTIVE_STATUSES, AvailabilityRule, Booking, ProviderProfile
from app.schemas.availability import SlotOut, WorkingDay
from app.utils.nepal_time import nepal_date, nepal_datetime

HOUR = timedelta(hours=1)
MAX_HOURS = 12
MAX_DAYS_AHEAD = 60


def replace(db: Session, profile: ProviderProfile, days: list[WorkingDay]) -> None:
    if len({day.weekday for day in days}) != len(days):
        raise InvalidFieldError("days", "Each weekday can be listed only once")
    # Locked, so two saves at once cannot both add the same weekday.
    db.refresh(profile, with_for_update=True)
    rules = {rule.weekday: rule for rule in profile.availability}
    for day in days:
        rule = rules.pop(day.weekday, None)
        if rule is None:
            profile.availability.append(AvailabilityRule(**day.model_dump()))
        else:
            rule.start_time, rule.end_time = day.start_time, day.end_time
    for rule in rules.values():
        profile.availability.remove(rule)
    db.commit()
    db.refresh(profile, ["availability"])


def _can_be_booked(day: date) -> bool:
    today = nepal_date(datetime.now(UTC))
    return today <= day <= today + timedelta(days=MAX_DAYS_AHEAD)


def free_slots(db: Session, provider: ProviderProfile, day: date) -> list[SlotOut]:
    """Every hour on this date when a booking can start, with the longest it can be."""
    rule = next((rule for rule in provider.availability if rule.weekday == day.weekday()), None)
    if rule is None or not _can_be_booked(day):
        return []

    opens, closes = nepal_datetime(day, rule.start_time), nepal_datetime(day, rule.end_time)
    taken = db.scalars(
        select(Booking.slot).where(
            Booking.provider_id == provider.id,
            Booking.status.in_(ACTIVE_STATUSES),
            Booking.slot.overlaps(Range(opens, closes)),
        )
    ).all()

    now = datetime.now(UTC)
    slots = []
    free_hours = 0
    # Backwards, so each hour knows how many free hours follow it.
    start = closes - HOUR
    while start >= opens and start > now:
        busy = any(slot.lower < start + HOUR and slot.upper > start for slot in taken)
        free_hours = 0 if busy else free_hours + 1
        if free_hours:
            slots.append(SlotOut(start=start, max_hours=min(free_hours, MAX_HOURS)))
        start -= HOUR
    return slots[::-1]


def has_free_hour(day: date):
    """SQL condition on provider_profiles: free_slots would return something."""
    if not _can_be_booked(day):
        return false()
    midnight = literal(nepal_datetime(day, time()))
    hours = (
        func.generate_series(
            midnight + cast(AvailabilityRule.start_time, Interval),
            midnight + cast(AvailabilityRule.end_time, Interval) - HOUR,
            HOUR,
        )
        .table_valued(column("start", DateTime(timezone=True)))
        .render_derived()
    )
    hour = hours.c.start
    taken = exists().where(
        Booking.provider_id == ProviderProfile.id,
        Booking.status.in_(ACTIVE_STATUSES),
        Booking.slot.overlaps(func.tstzrange(hour, hour + HOUR)),
    )
    return (
        select(1)
        .select_from(AvailabilityRule)
        .join(hours, hour > func.now())
        .where(
            AvailabilityRule.provider_id == ProviderProfile.id,
            AvailabilityRule.weekday == day.weekday(),
            ~taken.correlate(ProviderProfile, hours),
        )
        .correlate(ProviderProfile)
        .exists()
    )
