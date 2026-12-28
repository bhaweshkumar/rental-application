"""Pure helpers for follow-up tasks (Phase 26). The clock is always a parameter."""
from datetime import date, datetime, timedelta, timezone

UPCOMING_DAYS = 14


def to_naive_utc(value: datetime) -> datetime:
    """D14: accept only offset-aware instants; store naive UTC."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("must include Z or a UTC offset")
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def iso_z(value: datetime | None) -> str | None:
    return None if value is None else value.strftime("%Y-%m-%dT%H:%M:%SZ")


def group_for(due_on: date | None, snoozed_until: datetime | None, today: date, now: datetime) -> str | None:
    """Group of an OPEN task: snoozed beats date; undated and far-future tasks have no group."""
    if snoozed_until is not None and snoozed_until > now:
        return "snoozed"
    if due_on is None:
        return None
    if due_on < today:
        return "overdue"
    if due_on == today:
        return "due_today"
    if due_on <= today + timedelta(days=UPCOMING_DAYS):
        return "upcoming"
    return None
