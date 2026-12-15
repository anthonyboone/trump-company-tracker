"""Dates are calendar days in US Eastern time (America/New_York)."""
import datetime as dt

from src import fetch_truth_social as ts
from src.build_site import build_html
from src.models import Mention
from src.us_format import eastern_date

# Post 116565066757116256 was posted 2026-05-13 03:09:25 UTC, i.e. 11:09 PM
# Eastern (daylight time) on May 12.
POST = "https://truthsocial.com/@realDonaldTrump/116565066757116256"


def test_eastern_date_follows_daylight_saving():
    assert eastern_date("2026-12-15T04:30:00.000Z") == "2026-12-14"  # EST, UTC-5
    assert eastern_date("2026-12-15T05:30:00Z") == "2026-12-15"
    assert eastern_date("2026-07-15T03:59:00+00:00") == "2026-07-14"  # EDT, UTC-4
    assert eastern_date("2026-07-15T04:00:00+00:00") == "2026-07-15"
    assert eastern_date("2026-07-15T03:59:00") == "2026-07-14"  # no zone = UTC
    assert eastern_date("garbage") == "garbage"[:10]


def test_new_posts_get_their_eastern_date():
    src = ts.post_to_source({"id": "1", "content": "<p>Buy a Dell.</p>",
                             "created_at": "2026-12-15T02:00:00.000Z"})
    assert src["date"] == "2026-12-14"
    assert src["title"] == "Truth Social post (2026-12-14)"


def _old_record(**kw):
    base = dict(date="2026-05-13", normalized_company_name="NVIDIA Corporation",
                exact_quote="Nvidia is great.", source_url=POST,
                source_type="social_media",
                source_title="Truth Social post (2026-05-13)",
                summary_en="On 2026-05-13, Trump made a positive reference to NVIDIA.")
    base.update(kw)
    m = Mention(**base)
    m.ensure_id()
    return m


def test_migration_moves_utc_dated_posts_once():
    m = _old_record()
    other = Mention(date="2026-05-13", normalized_company_name="Apple Inc.",
                    exact_quote="Apple too.", source_type="white_house",
                    notes=f"Also reported by: Truth Social post (2026-05-13) ({POST})")
    other.ensure_id()
    old_id, other_id = m.id, other.id

    assert ts.migrate_to_eastern_dates([m, other]) == 1
    assert m.date == "2026-05-12"
    assert m.source_title == "Truth Social post (2026-05-12)"
    assert m.summary_en.startswith("On 2026-05-12, Trump")
    assert m.id != old_id
    assert other.date == "2026-05-13" and other.id == other_id
    assert other.notes == f"Also reported by: Truth Social post (2026-05-12) ({POST})"

    # Running it again changes nothing.
    assert ts.migrate_to_eastern_dates([m, other]) == 0
    assert m.date == "2026-05-12"


def test_migration_leaves_other_records_alone():
    same_day = _old_record(  # 2026-12-08 11:30 UTC is 6:30 AM Eastern, same day
        date="2026-12-08",
        source_url="https://truthsocial.com/@realDonaldTrump/117750459401151560")
    news = _old_record(source_url="https://www.cnn.com/2024/12/02/x/index.html")
    hand_dated = _old_record(date="2026-05-12")  # already Eastern
    before = [(r.date, r.id) for r in (same_day, news, hand_dated)]
    assert ts.migrate_to_eastern_dates([same_day, news, hand_dated]) == 0
    assert [(r.date, r.id) for r in (same_day, news, hand_dated)] == before


def test_site_counts_today_by_eastern_date():
    # 03:00 UTC on Dec 15 is 10 PM Eastern on Dec 14, so Dec 14 is "today".
    late = dt.datetime(2026, 12, 15, 3, 0, tzinfo=dt.timezone.utc)
    m = Mention(date="2026-12-14", normalized_company_name="Dell Technologies Inc.",
                exact_quote="Go out and buy a Dell.", source_type="social_media",
                theme_tags=["consumer"])
    html = build_html([m], generated_at=late)
    assert "Today" in html and "Latest mentions" not in html
