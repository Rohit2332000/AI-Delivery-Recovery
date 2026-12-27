
from datetime import date, datetime, time, timedelta, timezone


def utc_now() -> datetime:
    """Return the current UTC datetime."""
    return datetime.now(timezone.utc)


def to_utc(value: datetime) -> datetime:
    """Convert a datetime to UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def start_of_day(value: date) -> datetime:
    """Return midnight UTC for the given date."""
    return datetime.combine(value, time.min, tzinfo=timezone.utc)


def end_of_day(value: date) -> datetime:
    """Return the final microsecond of the given date in UTC."""
    return datetime.combine(value, time.max, tzinfo=timezone.utc)


def add_days(value: date, days: int) -> date:
    """Add calendar days to a date."""
    return value + timedelta(days=days)


def is_date_in_range(
    value: date,
    start: date,
    end: date,
) -> bool:
    """Check whether a date falls within an inclusive range."""
    return start <= value <= end
