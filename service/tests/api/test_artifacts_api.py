"""PDF preview and download (plan §12.6, FR-13): the board always gets the current version."""

import hashlib
from datetime import UTC, datetime

import factories

from career_os.db.repos.truth import TruthRepo
from career_os.domain.models import JobDraft


def _job_with_pdfs(cfg, repo, *bodies: bytes) -> int:
    job_id = repo.insert_job(
        JobDraft.model_validate({"title": "ML Engineer", "company": "Acme Robotics", "source": "manual"}),
        datetime.now(UTC).isoformat(),
    )
    folder = cfg.apps_dir / "20261104_Acme_Robotics_ML_Engineer"
    (folder / ".versions").mkdir(parents=True)
    for n, body in enumerate(bodies, start=1):
        current = n == len(bodies)
        name = "20261104_Acme_Robotics_ML_Engineer_Resume" + ("" if current else f".v{n}") + ".pdf"
        path = folder / name if current else folder / ".versions" / name
        path.write_bytes(body)
        rel = path.relative_to(cfg.data_dir).as_posix()
        origin = "generated" if n == 1 else "manual_edit"
        sha = hashlib.sha256(body).hexdigest()
        repo.add_artifact(job_id, "pdf", rel, origin, sha, "2026-11-04T10:00:00Z")
    return job_id


def test_pdf_download_is_the_current_version(client, cfg) -> None:
    repo = client.app.state.repo
    job_id = _job_with_pdfs(cfg, repo, b"%PDF-1.5 version one", b"%PDF-1.5 version two")
    res = client.get(f"/jobs/{job_id}/artifacts/pdf")
    assert res.status_code == 200
    assert res.content == b"%PDF-1.5 version two"
    assert res.headers["content-type"] == "application/pdf"
    assert res.headers["cache-control"] == "no-store"
    assert 'filename="20261104_Acme_Robotics_ML_Engineer_Resume.pdf"' in res.headers["content-disposition"]
    old = client.get(f"/jobs/{job_id}/artifacts/pdf?version=1")
    assert old.content == b"%PDF-1.5 version one"


def test_artifacts_need_the_token(client, cfg) -> None:
    job_id = _job_with_pdfs(cfg, client.app.state.repo, b"%PDF-1.5 x")
    del client.headers["Authorization"]
    assert client.get(f"/jobs/{job_id}/artifacts/pdf").status_code == 401


def test_pdf_is_blocked_while_a_red_line_is_unresolved(client, cfg) -> None:
    repo = client.app.state.repo
    job_id = _job_with_pdfs(cfg, repo, b"%PDF-1.5 version one", b"%PDF-1.5 version two")
    art = factories.artifact(cfg.db_path, job_id, "tex", 1, "applications/x/x.v1.tex")
    art2 = factories.artifact(cfg.db_path, job_id, "tex", 2, "applications/x/x.tex", origin="manual_edit")
    for artifact_id, line_no, cls in ((art, 0, "no_source"), (art2, 0, "no_source"), (art2, 1, "traced")):
        factories._insert(
            cfg.db_path,
            "resume_lines",
            {
                "artifact_id": artifact_id,
                "line_no": line_no,
                "section": "EXPERIENCE",
                "text": "A line.",
                "class": cls,
                "created_at": factories.NOW,
            },
        )

    res = client.get(f"/jobs/{job_id}/artifacts/pdf")
    assert res.status_code == 409
    assert res.json()["code"] == "truth_blocked"
    assert res.json()["detail"] == (
        "Download is blocked: 1 line has no source in your Master Resume or lane files."
    )
    assert client.get(f"/jobs/{job_id}/artifacts/pdf?version=1").status_code == 200  # history

    TruthRepo(cfg.db_path).set_resolution(art2, 0, "removed")  # resolved: the current version downloads
    assert client.get(f"/jobs/{job_id}/artifacts/pdf").status_code == 200
