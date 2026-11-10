"""Seed for web/e2e/job.spec.ts (WP A11): one ready job with a resume, one job waiting for review.

- "Seeded Ready Role": column to_apply, status ready, the fixture tex as the current resume (every line
  traces to the fixture Master Resume), a stand-in PDF, a scorecard that carries the page-fill line.
  The PDF is a tiny stand-in, not a compiled one: the Download button only needs bytes to save.
- "Seeded Review Role": queue, needs_review (location unclear), so Generate anyway can be tried.
All text is synthetic (Alex Example / Globex Labs / example.com).
"""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FIXTURE_TEX = REPO / "service/tests/fixtures/resume/Alex_Example_Resume.tex"
STEM = "20261105_Globex_Labs_Seeded_Ready_Role"
PDF = b"%PDF-1.4\n% stand-in resume for the e2e seed\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
KIT = "# Application kit\n\n## Keywords\n- Python\n- FastAPI\n\n## Pitch\nBuilt retrieval-assisted tools in Python.\n"
SCORECARD = "# Scorecard\n\nTotal: 88/100\n\nFormat discipline: 1 page, ~97% via PAGE METRICS\n"
GATES = [
    {"gate": g, "outcome": "pass", "category": "ok", "evidenceLine": None, "decidedBy": "code", "note": ""}
    for g in ("location", "seniority_title", "experience_required", "work_authorization")
]


def seed(repo, cfg) -> None:  # noqa: ANN001
    from career_os.db.connection import connect, transaction
    from career_os.domain.models import JobDraft

    now = datetime.now(UTC)
    posted = (now - timedelta(days=2)).isoformat()
    ready = repo.insert_job(
        JobDraft.model_validate(
            {
                "title": "Seeded Ready Role",
                "company": "Globex Labs",
                "location": "Dallas, TX",
                "jdText": "Build and run Python services. FastAPI experience helps.",
                "source": "manual",
                "postedAt": posted,
            }
        ),
        now.isoformat(),
    )
    review = repo.insert_job(
        JobDraft.model_validate(
            {
                "title": "Seeded Review Role",
                "company": "Initech Example",
                "location": "Remote, somewhere",
                "jdText": "Build Python services for our platform team. Location is flexible.",
                "source": "manual",
                "postedAt": posted,
            }
        ),
        now.isoformat(),
    )

    folder = cfg.apps_dir / STEM
    folder.mkdir(parents=True, exist_ok=True)
    files = {
        "tex": (folder / f"{STEM}_Resume.tex", FIXTURE_TEX.read_bytes()),
        "pdf": (folder / f"{STEM}_Resume.pdf", PDF),
        "kit": (folder / f"{STEM}_Kit.md", KIT.encode()),
        "scorecard": (folder / f"{STEM}_Scorecard.md", SCORECARD.encode()),
    }
    for kind, (path, body) in files.items():
        path.write_bytes(body)
        rel = path.relative_to(cfg.data_dir).as_posix()
        repo.add_artifact(ready, kind, rel, "generated", hashlib.sha256(body).hexdigest(), now.isoformat())

    with connect(cfg.db_path) as conn, transaction(conn):
        conn.execute(
            "UPDATE jobs SET column_key = 'to_apply', processing_status = 'ready', stem = ?, truthfulness = 'PASS',"
            " resume_score = 88, keyword_coverage = 84, fit_total = 72, fit_high = 80, gate_results = ?, verdict = ?"
            " WHERE id = ?",
            (STEM, json.dumps(GATES), "Apply now", ready),
        )
        unclear = [dict(g, outcome="unclear", category="unclear_location") if g["gate"] == "location" else g for g in GATES]
        conn.execute(
            "UPDATE jobs SET processing_status = 'needs_review', status_detail = ?, review_reasons = ?,"
            " gate_results = ?, fit_total = 66, fit_high = 74 WHERE id = ?",
            (
                "The location is unclear: check it, then decide.",
                json.dumps(["gate_unclear:location:Remote, somewhere"]),
                json.dumps(unclear),
                review,
            ),
        )
