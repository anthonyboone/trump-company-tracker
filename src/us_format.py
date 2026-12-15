"""US display formats for the site and report (American English, US Eastern).

Display only: stored dates in the dataset stay ISO ``YYYY-MM-DD`` and every
calculation (today, last 7 / 30 days) still uses the same dates as before.
"""
from __future__ import annotations

import datetime as dt

try:  # Python 3.9+; Windows also needs the ``tzdata`` package for this.
    from zoneinfo import ZoneInfo

    EASTERN = ZoneInfo("America/New_York")
except Exception:  # noqa: BLE001 - fall back to UTC rather than fail the build
    EASTERN = None


def us_date(value) -> str:
    """``2026-12-14`` (or a date) -> ``Dec 14, 2026``. Unparseable text is returned as-is."""
    if isinstance(value, dt.datetime):
        value = value.date()
    if not isinstance(value, dt.date):
        s = str(value or "")
        try:
            value = dt.date.fromisoformat(s[:10])
        except ValueError:
            return s
    return f"{value:%b} {value.day}, {value.year}"


def us_month(value) -> str:
    """``2026-12`` -> ``December 2026``. Unparseable text is returned as-is."""
    s = str(value or "")
    try:
        d = dt.date.fromisoformat(s[:7] + "-01")
    except ValueError:
        return s
    return f"{d:%B} {d.year}"


def now_eastern(now: dt.datetime | None = None) -> dt.datetime:
    """The given (or current) moment in US Eastern time, UTC if tz data is missing."""
    now = now or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=dt.timezone.utc)
    return now.astimezone(EASTERN) if EASTERN else now.astimezone(dt.timezone.utc)


def us_timestamp(now: dt.datetime | None = None) -> str:
    """``Dec 14, 2026, 11:23 PM ET`` (``UTC`` if tz data is missing)."""
    t = now_eastern(now)
    hour = t.hour % 12 or 12
    zone = "ET" if EASTERN else "UTC"
    return f"{us_date(t)}, {hour}:{t:%M} {'AM' if t.hour < 12 else 'PM'} {zone}"
