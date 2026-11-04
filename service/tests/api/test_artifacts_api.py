"""PDF preview and download (plan §12.6, FR-13): the board always gets the current version."""

import hashlib
from datetime import UTC, datetime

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
