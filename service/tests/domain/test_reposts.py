from datetime import date

from career_os.bridge.readers import ScanHistoryRow
from career_os.domain.reposts import repost_counts

NOW = date(2026, 11, 10)


def row(url, first_seen, *, company="Acme Example", fp="fp1", key="", status="added") -> ScanHistoryRow:
    return ScanHistoryRow(
        url=url,
        first_seen=first_seen,
        portal="greenhouse",
        title="AI Engineer",
        company=company,
        status=status,
        location="",
        fingerprint=fp,
        posted_at="",
        trust_score="",
        trust_flags="",
        normalized_company=company.lower(),
        requisition_id="",
        language="",
        listing_key=key,
    )


def test_second_and_third_url_count_earlier_ones() -> None:
    rows = [row("u1", "2026-09-01"), row("u2", "2026-10-01"), row("u3", "2026-11-01")]
    assert repost_counts(rows, NOW) == {"u2": 1, "u3": 2}


def test_same_day_urls_are_concurrent_not_reposts() -> None:
    assert repost_counts([row("u1", "2026-11-01"), row("u2", "2026-11-01")], NOW) == {}


def test_outside_the_window_is_ignored() -> None:
    rows = [row("u1", "2026-05-01"), row("u2", "2026-11-01")]
    assert repost_counts(rows, NOW) == {}
    assert repost_counts(rows, NOW, window_days=365) == {"u2": 1}


def test_other_company_or_fingerprint_is_a_different_posting() -> None:
    rows = [
        row("u1", "2026-10-01"),
        row("u2", "2026-11-01", company="Other Example"),
        row("u3", "2026-11-02", fp="x"),
    ]
    assert repost_counts(rows, NOW) == {}


def test_listing_key_used_when_there_is_no_fingerprint() -> None:
    rows = [row("u1", "2026-10-01", fp="", key="k"), row("u2", "2026-11-01", fp="", key="k")]
    assert repost_counts(rows, NOW) == {"u2": 1}


def test_only_added_rows_count_and_the_same_url_is_not_a_repost() -> None:
    rows = [row("u1", "2026-10-01", status="skipped_title"), row("u2", "2026-11-01"), row("u2", "2026-11-05")]
    assert repost_counts(rows, NOW) == {}
