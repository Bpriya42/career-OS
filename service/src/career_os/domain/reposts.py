"""Repost detection (PL-D16): the detect-reposts.mjs rule, computed from scan-history rows."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Protocol

from career_os.domain.dedupe import company_key


class HistoryRow(Protocol):
    url: str
    first_seen: str
    company: str
    status: str
    fingerprint: str
    normalized_company: str
    listing_key: str


def _day(text: str) -> date | None:
    try:
        return date.fromisoformat(text.strip()[:10])
    except ValueError:
        return None


def repost_counts(rows: list, now: date, window_days: int = 90) -> dict[str, int]:
    """url → number of distinct earlier URLs with the same (normalized_company, fingerprint or listing_key)
    first seen within window_days. Only `added` rows count, and URLs first seen on the same day were
    listed concurrently, so they are not reposts of each other. Rows older than the window are ignored."""
    cutoff = now - timedelta(days=window_days)
    groups: dict[tuple[str, str], dict[str, date]] = defaultdict(dict)
    for r in rows:
        if (r.status or "added").strip() != "added":
            continue
        day = _day(r.first_seen)
        key = (r.fingerprint or r.listing_key or "").strip()
        if day is None or day < cutoff or not key or not r.url:
            continue
        company = company_key(r.normalized_company or r.company)
        seen = groups[(company, key)]
        if r.url not in seen or day < seen[r.url]:
            seen[r.url] = day
    out: dict[str, int] = {}
    for urls in groups.values():
        for url, day in urls.items():
            earlier = sum(
                1 for other, d in urls.items() if other != url and d < day and (day - d).days <= window_days
            )
            if earlier:
                out[url] = max(out.get(url, 0), earlier)
    return out
