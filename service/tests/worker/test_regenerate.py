"""Regenerate whole / section (FR-15, plan §9.4, §14 task 4.3). Stub model, fake pdflatex, synthetic resume.

The hard rule: a manual edit is never replaced without the user's explicit confirmation. The API asks
(409 needsConfirm), and the worker refuses on its own if anything else sends the job to generation.
"""

from datetime import UTC, datetime

from career_os.latex.order import reorder_sections
from career_os.llm.client import Llm, ProviderUnavailable
from career_os.worker.generate import MANUAL_EDIT_KEPT, run_generation

from . import gen_data as d
from .edit_helpers import current_tex, edited, use_stub, versions
from .gen_stub import GenStub


def manual_edit(client, job_id: int) -> str:
    """Saves a truthful manual edit as version 2 and returns its text."""
    tex = edited(client, job_id)
    use_stub(client, GenStub().queue("AuditResult", d.AUDIT_PASS).queue("ScoreResult", d.score()))
    assert client.put(f"/jobs/{job_id}/resume", json={"tex": tex, "baseVersion": 1}).status_code == 200
    assert versions(client, job_id, "tex")[-1] == (2, "manual_edit")
    return tex


def run_worker(client, cfg, job_id: int, stub: GenStub) -> GenStub:
    repo, rules = client.app.state.repo, client.app.state.rules
    llm = Llm(repo, rules.pricing, repo.settings)
    llm._providers["anthropic"] = stub
    run_generation(cfg, rules, repo, job_id, llm=llm, compiler=d.fake_compiler())
    return stub


def full_generation() -> GenStub:
    return (
        GenStub()
        .queue("research", "Acme Robotics builds warehouse robots. Funding: could not verify.")
        .queue("KitResult", d.kit())
        .queue("ResumeResult", d.resume())
        .queue("AuditResult", d.AUDIT_PASS)
        .queue("ScoreResult", d.score())
    )


def files(cfg, client, job_id: int) -> dict[str, bytes]:
    stem = client.app.state.repo.get_job(job_id)["stem"]
    root = cfg.apps_dir / stem
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


# ---------- the hard rule: never without confirmation ----------


def test_regenerate_without_confirmation_never_touches_a_manual_edit(client, cfg, ready_job) -> None:
    tex = manual_edit(client, ready_job)
    before_files = files(cfg, client, ready_job)
    runs = len(client.get(f"/jobs/{ready_job}").json()["runs"])
    for body in ({"scope": "all"}, {"scope": "section", "section": "EXPERIENCE"}):
        res = client.post(f"/jobs/{ready_job}/regenerate", json=body)
        assert res.status_code == 409
        assert res.json()["needsConfirm"] is True
        assert "Version 2 is your manual edit" in res.json()["detail"]
    job = client.get(f"/jobs/{ready_job}").json()
    assert (job["job"]["column"], job["job"]["processingStatus"]) == ("to_apply", "ready")
    assert len(job["runs"]) == runs
    assert files(cfg, client, ready_job) == before_files
    assert current_tex(client, ready_job) == tex


def test_worker_refuses_to_replace_a_manual_edit_it_was_not_asked_to(client, cfg, ready_job) -> None:
    """Retry, or a re-screen after a JD edit, can send the job to generation: no call, no file change."""
    tex = manual_edit(client, ready_job)
    repo = client.app.state.repo
    now = datetime.now(UTC).isoformat()
    repo.move_job(ready_job, "to_apply", "queue", actor="user", rejection_outcome=None, note=None, at=now)
    repo.set_status(ready_job, "awaiting_generation")
    before_files = files(cfg, client, ready_job)
    stub = run_worker(client, cfg, ready_job, GenStub())
    assert stub.calls == []
    job = repo.get_job_model(ready_job)
    assert (job.processingStatus, job.statusDetail) == ("needs_attention", MANUAL_EDIT_KEPT)
    assert files(cfg, client, ready_job) == before_files
    assert current_tex(client, ready_job) == tex


def test_confirmed_regenerate_replaces_the_edit_and_keeps_it_in_history(client, cfg, ready_job) -> None:
    tex = manual_edit(client, ready_job)
    res = client.post(f"/jobs/{ready_job}/regenerate", json={"scope": "all", "confirmOverwrite": True})
    assert res.status_code == 200, res.text
    queued = res.json()["job"]
    assert (queued["column"], queued["processingStatus"]) == ("queue", "awaiting_generation")
    stub = run_worker(client, cfg, ready_job, full_generation())
    assert stub.count("research") == 1 and stub.count("KitResult") == 1
    repo = client.app.state.repo
    job = repo.get_job_model(ready_job)
    assert (job.column, job.processingStatus) == ("to_apply", "ready")
    assert versions(client, ready_job, "tex") == [(1, "generated"), (2, "manual_edit"), (3, "regenerated")]
    assert versions(client, ready_job, "kit") == [(1, "generated"), (2, "regenerated")]
    assert client.get(f"/jobs/{ready_job}/artifacts/tex?version=2").text == tex  # the edit is kept
    assert current_tex(client, ready_job) == reorder_sections(d.FULL_TEX)
    assert repo.get_job(ready_job)["regenerate_request"] is None
    events = client.get(f"/jobs/{ready_job}").json()["stageEvents"]
    assert [e["reason"] for e in events[-2:]] == ["regenerate:all", "generated"]
    stem = repo.get_job(ready_job)["stem"]
    assert sorted(files(cfg, client, ready_job)) == [
        f".versions/{stem}_Resume.v1.pdf",
        f".versions/{stem}_Resume.v1.tex",
        f".versions/{stem}_Resume.v1_scorecard.md",
        f".versions/{stem}_Resume.v2.pdf",
        f".versions/{stem}_Resume.v2.tex",
        f".versions/{stem}_Resume.v2_scorecard.md",
        f".versions/{stem}_application_kit.v1.md",
        f"{stem}_Resume.pdf",
        f"{stem}_Resume.tex",
        f"{stem}_Resume_scorecard.md",
        f"{stem}_application_kit.md",
    ]


# ---------- regenerate without a manual edit ----------


def test_regenerate_section_reuses_the_kit_and_keeps_it_current(client, cfg, ready_job) -> None:
    res = client.post(f"/jobs/{ready_job}/regenerate", json={"scope": "section", "section": "EXPERIENCE"})
    assert res.status_code == 200, res.text  # a generated resume needs no confirmation
    stub = (
        GenStub()
        .queue("ResumeFix", d.fix(d.FULL_TEX))
        .queue("AuditResult", d.AUDIT_PASS)
        .queue("ScoreResult", d.score())
    )
    run_worker(client, cfg, ready_job, stub)
    assert stub.count("research") == 0 and stub.count("KitResult") == 0  # the stored kit is reused
    section_call = next(kw for kind, kw in stub.calls if kind == "ResumeFix")
    assert "Rewrite only the EXPERIENCE section" in section_call["user"]
    repo = client.app.state.repo
    job = repo.get_job_model(ready_job)
    assert (job.column, job.processingStatus) == ("to_apply", "ready")
    assert versions(client, ready_job, "tex") == [(1, "generated"), (2, "regenerated")]
    assert versions(client, ready_job, "kit") == [(1, "generated")]
    kinds = [r["kind"] for r in client.get(f"/jobs/{ready_job}").json()["runs"]]
    assert "regenerate_section" in kinds
    assert repo.get_job(ready_job)["regenerate_request"] is None


def test_failed_section_regeneration_keeps_the_request_for_retry(client, cfg, ready_job) -> None:
    client.post(f"/jobs/{ready_job}/regenerate", json={"scope": "section", "section": "SKILLS"})
    down = ProviderUnavailable("Anthropic error 529: overloaded")
    run_worker(client, cfg, ready_job, GenStub().queue("ResumeFix", down))
    repo = client.app.state.repo
    assert repo.get_job(ready_job)["processing_status"] == "generation_failed"
    assert repo.get_job(ready_job)["regenerate_request"] == "SKILLS"
    assert client.post(f"/jobs/{ready_job}/retry").status_code == 200
    stub = (
        GenStub()
        .queue("ResumeFix", d.fix(d.FULL_TEX))
        .queue("AuditResult", d.AUDIT_PASS)
        .queue("ScoreResult", d.score())
    )
    run_worker(client, cfg, ready_job, stub)
    assert "Rewrite only the SKILLS section" in next(kw for k, kw in stub.calls if k == "ResumeFix")["user"]
    assert repo.get_job(ready_job)["processing_status"] == "ready"


def test_regenerate_refusals(client, ready_job) -> None:
    body = {"scope": "section", "section": "PUBLICATION"}
    missing = client.post(f"/jobs/{ready_job}/regenerate", json=body)
    assert missing.status_code == 422 and missing.json()["detail"] == "the resume has no PUBLICATION section"
    assert client.post(f"/jobs/{ready_job}/regenerate", json={"scope": "section"}).status_code == 422
    repo = client.app.state.repo
    repo.set_status(ready_job, "generating")
    assert client.post(f"/jobs/{ready_job}/regenerate", json={"scope": "all"}).status_code == 409
    repo.set_status(ready_job, "ready")
    client.post(f"/jobs/{ready_job}/move", json={"to": "applied"})
    applied = client.post(f"/jobs/{ready_job}/regenerate", json={"scope": "all"})
    assert applied.status_code == 422
    assert client.post("/jobs/9999/regenerate", json={"scope": "all"}).status_code == 404
