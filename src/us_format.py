"""US formats for the site, report and dataset (American English, US Eastern).

Stored dates stay ISO ``YYYY-MM-DD``. They are calendar days in US Eastern time
(America/New_York, so daylight saving is followed), and "today" / last 7 / last
30 days are counted from the Eastern date of the run.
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


def eastern_date(timestamp: str) -> str:
    """ISO timestamp (``2026-12-15T02:30:00.000Z``) -> its US Eastern date ``2026-12-14``.

    A timestamp without a zone is taken as UTC. Unparseable text falls back to
    its first ten characters, which is what the pipeline stored before.
    """
    s = str(timestamp or "").strip()
    try:
        t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return s[:10]
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    return now_eastern(t).date().isoformat()
