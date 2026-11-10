"""WP B7 seed: one scan run with 3 worth, 2 maybe, 2 skip and 4 filtered rows (two reasons), plus one failing board.

Only made-up employers (example.com style). Rows are written straight into the Phase B tables (TP §3.4) so the
Discover tab has something to show without a real scan.
"""

import json
from datetime import UTC, datetime, timedelta

from career_os.db.connection import connect, transaction
from career_os.domain.dedupe import company_key, norm_url


def _iso(hours_ago: float) -> str:
    return (datetime.now(UTC) - timedelta(hours=hours_ago)).isoformat()


def _signals(warm: int = 0, repost: int = 0, above: bool = False) -> str:
    return json.dumps({"warmCount": warm, "repostCount": repost, "aboveBand": above, "triggerContactIds": []})


# (title, company, group, co_status, posted hours ago or None, signals)
ROWS = [
    ("Platform Engineer Discover One", "Globex Labs", "worth", "added", 3, _signals()),
    ("Backend Engineer Discover Two", "Globex Labs", "worth", "added", 50, _signals(repost=1)),
    ("AI Engineer Discover Three", "Hooli Example", "worth", "added", 30, _signals(above=True)),
    ("Applied Researcher Discover Four", "Initech Example", "maybe", "added", 60, _signals()),
    ("ML Engineer Discover Five", "Hooli Example", "maybe", "added", 70, _signals()),
    ("Sales Engineer Discover Six", "Globex Labs", "skip", "added", 80, _signals()),
    ("Account Executive Discover Seven", "Hooli Example", "skip", "added", 90, _signals()),
    ("Staff Engineer Discover Eight", "Globex Labs", "filtered", "skipped_title", 40, _signals()),
    ("Principal Engineer Discover Nine", "Hooli Example", "filtered", "skipped_title", 41, _signals()),
    ("Senior Engineer Discover Ten", "Globex Labs", "filtered", "skipped_title", 42, _signals()),
    ("Engineer London Discover Eleven", "Hooli Example", "filtered", "skipped_location", 43, _signals()),
]


def seed(repo, cfg) -> None:  # noqa: ANN001, ARG001
    now = _iso(0)
    with connect(repo.db_path) as conn, transaction(conn):
        ids: dict[str, int] = {}
        for name, tier, health, reason, since in [
            ("Globex Labs", "A", "ok", None, None),
            ("Hooli Example", "B", "ok", None, None),
            ("Initech Example", "B", "failing", "No answer for 3 days", _iso(72)),
        ]:
            cur = conn.execute(
                "INSERT INTO companies (name, name_norm, tier, careers_url, provider, health, health_reason,"
                " failing_since, source, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, 'greenhouse', ?, ?, ?, 'manual', ?, ?)",
                (name, company_key(name), tier, f"https://example.com/{company_key(name)}/careers", health, reason,
                 since, now, now),
            )
            ids[name] = int(cur.lastrowid)
        run = conn.execute(
            "INSERT INTO scan_runs (trigger, status, scanned, found, filtered, duplicates, added, closed_dropped,"
            " board_errors, started_at, finished_at) VALUES ('schedule', 'ok', 3, 40, 4, 10, 7, 5, 1, ?, ?)",
            (_iso(0.2), _iso(0.1)),
        ).lastrowid
        for n, (title, company, group, status, posted_h, sig) in enumerate(ROWS):
            url = f"https://example.com/{company_key(company)}/jobs/{n + 1}"
            conn.execute(
                "INSERT INTO scan_results (scan_run_id, url, url_norm, title, company, company_id, location, portal,"
                " posted_at, first_seen, co_status, triage_group, signals, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, 'Remote US', 'greenhouse', ?, ?, ?, ?, ?, ?)",
                (run, url, norm_url(url), title, company, ids[company], _iso(posted_h),
                 datetime.now(UTC).date().isoformat(), status, group, sig, now),
            )
