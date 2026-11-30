"""Time helpers. Timestamps are stored as UTC ISO strings (sortable); "today" is computed in
the shop's local timezone (IST by default)."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from .errors import bad_request

UTC = timezone.utc
FMT = "%Y-%m-%dT%H:%M:%SZ"


def utcnow() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


def iso(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime(FMT)


def parse_iso(value: str) -> datetime:
    return datetime.strptime(value, FMT).replace(tzinfo=UTC)


def to_local(value: str, tz: timezone) -> datetime:
    return parse_iso(value).astimezone(tz)


def local_today(tz: timezone, now: datetime | None = None) -> date:
    return (now or utcnow()).astimezone(tz).date()


def day_bounds(d: date, tz: timezone) -> tuple[str, str]:
    """[start, end) of a local calendar day as UTC ISO strings."""
    start = datetime.combine(d, time.min, tzinfo=tz)
    return iso(start), iso(start + timedelta(days=1))


def range_bounds(d_from: date | None, d_to: date | None, tz: timezone) -> tuple[str | None, str | None]:
    start = day_bounds(d_from, tz)[0] if d_from else None
    end = day_bounds(d_to, tz)[1] if d_to else None
    return start, end


def parse_date(value: str | None, field: str = "date") -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise bad_request("Use the format YYYY-MM-DD.", fields={field: "Use the format YYYY-MM-DD."})


def parse_occurred_at(value: str | None, tz: timezone, now: datetime | None = None) -> str:
    """Accepts None (=now), 'YYYY-MM-DD', 'YYYY-MM-DDTHH:MM[:SS]' (shop-local) or a full ISO value."""
    now = now or utcnow()
    if not value:
        return iso(now)
    value = value.strip()
    try:
        if len(value) == 10:
            d = date.fromisoformat(value)
            if d == local_today(tz, now):
                dt = now
            else:
                dt = datetime.combine(d, time(12, 0), tzinfo=tz)
        else:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=tz)
    except ValueError:
        raise bad_request("Enter a valid date and time.", fields={"occurred_at": "Enter a valid date and time."})
    if dt > now + timedelta(minutes=5):
        raise bad_request("The date can't be in the future.", fields={"occurred_at": "The date can't be in the future."})
    if dt.year < 2000:
        raise bad_request("Enter a valid date and time.", fields={"occurred_at": "Enter a valid date and time."})
    return iso(dt)
