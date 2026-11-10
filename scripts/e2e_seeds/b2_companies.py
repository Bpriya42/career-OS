"""WP B8 seed: tracked companies (one per tier, one without a board, one failing) and two suggestion lists.

Made-up employers only. INSERT OR IGNORE so a sibling seed that also writes companies never collides.
"""

import json
from datetime import UTC, datetime

from career_os.db.connection import connect, transaction

NOW = datetime.now(UTC).isoformat()

# name, tier, provider, health, health_reason
COMPANIES = [
    ("Cobalt Example", "A", "greenhouse", "ok", None),
    ("Delta Example", "B", "lever", "ok", None),
    ("Ember Example", "C", None, "unknown", None),
    ("Fjord Example", "B", "ashby", "failing", "HTTP 404"),
]
SUGGESTIONS = [
    ("Garnet Example", "seen", {"roles": 2, "where": "greenhouse"}),
    ("Harbor Example", "seen", {"roles": 1, "where": "lever"}),
    ("Jasper Example", "seen", {"roles": 2, "where": "ashby"}),
    ("Kestrel Example", "seen", {"roles": 1, "where": "lever"}),
    ("Indigo Example", "funded", {"round": "Series A", "date": "2026-10-30"}),
]


def seed(repo, cfg) -> None:  # noqa: ANN001, ARG001
    with connect(repo.db_path) as conn, transaction(conn):
        for name, tier, provider, health, reason in COMPANIES:
            conn.execute(
                "INSERT OR IGNORE INTO companies (name, name_norm, tier, careers_url, provider, health,"
                " health_reason, source, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, 'manual', ?, ?)",
                (
                    name,
                    name.lower(),
                    tier,
                    f"https://example.com/{name.split()[0].lower()}/careers",
                    provider,
                    health,
                    reason,
                    NOW,
                    NOW,
                ),
            )
        for name, kind, detail in SUGGESTIONS:
            conn.execute(
                "INSERT OR IGNORE INTO company_suggestions (name, name_norm, kind, detail, first_seen_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (name, name.lower(), kind, json.dumps(detail), NOW, NOW),
            )
