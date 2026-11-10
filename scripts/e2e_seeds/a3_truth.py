"""Seed for web/e2e/truth.spec.ts (WP A13): one ready job whose current resume has one invented bullet.

- "Seeded Truth Role": status ready, the fixture tex plus one bullet that is in no Master Resume or lane file,
  so the provenance has exactly one red line and Download PDF is blocked.
- The job sits in the `removed` column on purpose: it is not "open", so the job counts that jobs.spec.ts
  (In progress = 4) and job.spec.ts assert do not change. The job page opens by id regardless of column.
All text is synthetic (Alex Example / Pied Example / example.com).
"""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FIXTURE_TEX = REPO / "service/tests/fixtures/resume/Alex_Example_Resume.tex"
STEM = "20261105_Pied_Example_Seeded_Truth_Role"
INVENTED = "Integrated HL7/FHIR clinical data feeds for a patient intake service."
PDF = b"%PDF-1.4\n% stand-in resume for the e2e seed\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
KIT = "# Application kit\n\n## Keywords\n- Python\n- FHIR\n"
SCORECARD = "# Scorecard\n\nTotal: 80/100\n\nFormat discipline: 1 page, ~97% via PAGE METRICS\n"


def seed(repo, cfg) -> None:  # noqa: ANN001
    from career_os.db.connection import connect, transaction
    from career_os.domain.models import JobDraft

    now = datetime.now(UTC)
    job = repo.insert_job(
        JobDraft.model_validate(
            {
                "title": "Seeded Truth Role",
                "company": "Pied Example",
                "location": "Dallas, TX",
                "jdText": "Build Python services. FHIR experience is a plus.",
                "source": "manual",
                "postedAt": (now - timedelta(days=2)).isoformat(),
            }
        ),
        now.isoformat(),
    )
    tex = FIXTURE_TEX.read_text(encoding="utf-8")
    assert "\\end{itemize}" in tex
    tex = tex.replace("\\end{itemize}", f"  \\item {INVENTED}\n\\end{{itemize}}", 1)

    folder = cfg.apps_dir / STEM
    folder.mkdir(parents=True, exist_ok=True)
    files = {
        "tex": (folder / f"{STEM}_Resume.tex", tex.encode("utf-8")),
        "pdf": (folder / f"{STEM}_Resume.pdf", PDF),
        "kit": (folder / f"{STEM}_Kit.md", KIT.encode()),
        "scorecard": (folder / f"{STEM}_Scorecard.md", SCORECARD.encode()),
    }
    for kind, (path, body) in files.items():
        path.write_bytes(body)
        rel = path.relative_to(cfg.data_dir).as_posix()
        repo.add_artifact(job, kind, rel, "generated", hashlib.sha256(body).hexdigest(), now.isoformat())

    gates = [
        {"gate": g, "outcome": "pass", "category": "ok", "evidenceLine": None, "decidedBy": "code", "note": ""}
        for g in ("location", "seniority_title", "experience_required", "work_authorization")
    ]
    with connect(cfg.db_path) as conn, transaction(conn):
        conn.execute(
            "UPDATE jobs SET column_key = 'removed', processing_status = 'ready', stem = ?, truthfulness = 'PASS',"
            " resume_score = 80, keyword_coverage = 70, fit_total = 70, fit_high = 78, gate_results = ?"
            " WHERE id = ?",
            (STEM, json.dumps(gates), job),
        )
