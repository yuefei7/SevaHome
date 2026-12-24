"""Times are stored in UTC, but working hours and dates mean the clock in Nepal."""

from datetime import UTC, date, datetime, time, timedelta, timezone

# Nepal has no daylight saving time, so a fixed offset needs no time zone files.
NEPAL = timezone(timedelta(hours=5, minutes=45))


def nepal_date(moment: datetime) -> date:
    return moment.astimezone(NEPAL).date()


def nepal_datetime(day: date, clock: time) -> datetime:
    """The moment, in UTC, when clocks in Nepal show this date and time."""
    return datetime.combine(day, clock, NEPAL).astimezone(UTC)
