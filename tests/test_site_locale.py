"""The site and report are in American English with US formats."""
import datetime as dt
import re

from src.build_site import build_html
from src.generate_report import build_report
from src.models import Mention
from src.trades import load_trades
from src.us_format import us_date, us_month, us_timestamp

CJK = re.compile(r"[　-〿一-鿿＀-￯]")


def _mentions():
    return [
        Mention(date="2026-12-14", normalized_company_name="Dell Technologies Inc.",
                ticker_if_public="DELL", exact_quote="Go out and buy a Dell.",
                exact_quote_zh="出去买一台戴尔。", summary_zh="中文摘要",
                source_type="social_media", sentiment_toward_company="positive",
                policy_angle="buy_american", theme_tags=["consumer"],
                investment_relevance_score=4, confidence_score=5,
                source_url="https://example.com/a"),
        Mention(date="2026-11-02", normalized_company_name="Intel Corporation",
                ticker_if_public="INTC", exact_quote="Intel is doing great.",
                source_type="white_house", sentiment_toward_company="mixed",
                policy_angle="unknown", theme_tags=["semiconductor"],
                investment_relevance_score=5, confidence_score=4),
    ]


def test_us_date_formats():
    assert us_date("2026-12-14") == "Dec 14, 2026"
    assert us_date(dt.date(2026, 3, 2)) == "Mar 2, 2026"
    assert us_date("not a date") == "not a date"
    assert us_month("2026-02") == "February 2026"


def test_us_timestamp_is_eastern():
    # 04:23 UTC on Dec 15 is 11:23 PM EST on Dec 14.
    t = dt.datetime(2026, 12, 15, 4, 23, tzinfo=dt.timezone.utc)
    assert us_timestamp(t) == "Dec 14, 2026, 11:23 PM ET"
    # Daylight saving: 16:23 UTC on Jul 4 is 12:23 PM EDT.
    t = dt.datetime(2026, 7, 4, 16, 23, tzinfo=dt.timezone.utc)
    assert us_timestamp(t) == "Jul 4, 2026, 12:23 PM ET"


def test_site_is_american_english():
    html = build_html(_mentions(), run_date=dt.date(2026, 12, 15),
                      trades=load_trades(),
                      generated_at=dt.datetime(2026, 12, 15, 4, 23, tzinfo=dt.timezone.utc))
    assert '<html lang="en-US">' in html
    assert "<title>Trump Company Mention Tracker</title>" in html
    assert "Updated Dec 14, 2026, 11:23 PM ET" in html
    assert "Dec 14, 2026" in html and "Positive" in html and "Buy American" in html
    assert not CJK.findall(html), CJK.findall(html)[:10]


def test_report_is_american_english():
    text = build_report(_mentions(), today=dt.date(2026, 12, 15))
    assert text.startswith("# Trump Company Mention Tracker — Research Report")
    assert "Company summaries" in text and "Dec 14, 2026" in text
    assert not CJK.findall(text), CJK.findall(text)[:10]
