"""Manual resume edit (plan §11.5, §18.4, FR-12, FR-14). Stub model, fake pdflatex, synthetic resume only.

Golden 12: a manual edit that drops the score below 85 stays in To Apply with a banner, and the scorecard
version is incremented. Also: 409 on a stale baseVersion, the preamble confirmation, versions moved into
.versions/, a compile failure that saves nothing, and a Truthfulness FAIL that never demotes the card.
"""

from datetime import UTC, datetime

import pytest

from career_os.domain.models import JobDraft
from career_os.latex.compile import CompileResult
from career_os.llm.client import Llm
from career_os.worker.generate import run_generation

from . import gen_data as d
from .gen_stub import GenStub

NOW = datetime.now(UTC).isoformat()
REVIEW_LINE = r"  \item Reviewed 60 pull requests a quarter and wrote the team's API style guide." + "\n"


@pytest.fixture
def ready_job(client, cfg):
    """One full generation (stub model, fake pdflatex) → a card in To Apply with v1 of each file."""
    repo, rules = client.app.state.repo, client.app.state.rules
    draft = JobDraft(
        title="Machine Learning Engineer, New Grad", company="Acme Robotics", jdText=d.JD, source="manual"
    )
    job_id = repo.insert_job(draft, datetime.now(UTC).isoformat())
    repo.set_status(job_id, "awaiting_generation")
    stub = (
        GenStub()
        .queue("research", "Acme Robotics builds warehouse robots. Funding: could not verify.")
        .queue("KitResult", d.kit())
        .queue("ResumeResult", d.resume())
        .queue("AuditResult", d.AUDIT_PASS)
        .queue("ScoreResult", d.score())
    )
    llm = Llm(repo, rules.pricing, repo.settings)
    llm._providers["anthropic"] = stub
    run_generation(cfg, rules, repo, job_id, llm=llm, compiler=d.fake_compiler())
    assert repo.get_job(job_id)["column_key"] == "to_apply"
    return job_id


def use_stub(client, stub: GenStub, compiler=None) -> GenStub:
    repo, rules = client.app.state.repo, client.app.state.rules
    llm = Llm(repo, rules.pricing, repo.settings)
    llm._providers["anthropic"] = stub
    client.app.state.llm = llm
    client.app.state.compiler = compiler or d.fake_compiler()
    return stub


def current_tex(client, job_id: int) -> str:
    return client.get(f"/jobs/{job_id}/artifacts/tex").text


def versions(client, job_id: int, kind: str) -> list[tuple[int, str]]:
    arts = client.get(f"/jobs/{job_id}").json()["artifacts"]
    return [(a["version"], a["origin"]) for a in arts if a["kind"] == kind]


def edited(client, job_id: int) -> str:
    tex = current_tex(client, job_id)
    assert REVIEW_LINE in tex
    return tex.replace(REVIEW_LINE, "")  # still truthful: one bullet fewer (4 left)


def test_golden_12_edit_below_threshold_stays_in_to_apply_with_banner(client, cfg, ready_job) -> None:
    stub = use_stub(
        client, GenStub().queue("AuditResult", d.AUDIT_PASS).queue("ScoreResult", d.score(ats=18))
    )
    res = client.put(f"/jobs/{ready_job}/resume", json={"tex": edited(client, ready_job), "baseVersion": 1})
    assert res.status_code == 200, res.text
    out = res.json()
    assert out["version"] == 2
    assert out["scorecard"]["version"] == 2  # scorecard version incremented
    assert out["scorecard"]["total"] == 18 + 18 + 14 + 14 + 9 + 10 == 83
    assert out["scorecard"]["truthfulness"] == "PASS"
    assert out["scorecard"]["banner"] == "Edited resume: 83/100 — below 85"
    assert out["compile"]["ok"] is True and out["compile"]["pages"] == 1
    assert out["failures"] == [] and out["warnings"] == []
    assert stub.count("AuditResult") == 1 and stub.count("ScoreResult") == 1

    job = client.get(f"/jobs/{ready_job}").json()["job"]
    assert (job["column"], job["processingStatus"]) == ("to_apply", "ready")  # never demoted
    assert job["statusDetail"] == "Edited resume: 83/100 — below 85"
    assert (job["resumeScore"], job["truthfulness"]) == (83, "PASS")
    assert versions(client, ready_job, "scorecard") == [(1, "generated"), (2, "manual_edit")]
    assert versions(client, ready_job, "tex") == [(1, "generated"), (2, "manual_edit")]
    assert versions(client, ready_job, "kit") == [(1, "generated")]  # an edit does not touch the kit
    assert REVIEW_LINE not in current_tex(client, ready_job)
    card = client.get(f"/jobs/{ready_job}/artifacts/scorecard").text
    assert (
        card.startswith("Manual edit, version 2.") and "TOTAL .............................. 83 / 100" in card
    )


def test_edit_moves_the_previous_version_into_versions_folder(client, cfg, ready_job) -> None:
    use_stub(client, GenStub().queue("AuditResult", d.AUDIT_PASS).queue("ScoreResult", d.score()))
    before = current_tex(client, ready_job)
    assert (
        client.put(
            f"/jobs/{ready_job}/resume", json={"tex": edited(client, ready_job), "baseVersion": 1}
        ).status_code
        == 200
    )
    stem = client.app.state.repo.get_job(ready_job)["stem"]
    folder = cfg.apps_dir / stem
    assert sorted(p.name.replace(stem, "{stem}") for p in folder.iterdir() if p.is_file()) == [
        "{stem}_Resume.pdf",
        "{stem}_Resume.tex",
        "{stem}_Resume_scorecard.md",
        "{stem}_application_kit.md",
    ]
    assert sorted(p.name.replace(stem, "{stem}") for p in (folder / ".versions").iterdir()) == [
        "{stem}_Resume.v1.pdf",
        "{stem}_Resume.v1.tex",
        "{stem}_Resume.v1_scorecard.md",
    ]
    assert client.get(f"/jobs/{ready_job}/artifacts/tex?version=1").text == before
    assert not (folder / ".edit").exists()
    job = client.get(f"/jobs/{ready_job}").json()["job"]
    assert job["statusDetail"] is None and job["resumeScore"] == 92  # at or above 85: no banner


def test_stale_base_version_is_409_and_changes_nothing(client, ready_job) -> None:
    stub = use_stub(client, GenStub().queue("AuditResult", d.AUDIT_PASS).queue("ScoreResult", d.score()))
    tex = edited(client, ready_job)
    assert client.put(f"/jobs/{ready_job}/resume", json={"tex": tex, "baseVersion": 1}).status_code == 200
    stale = client.put(f"/jobs/{ready_job}/resume", json={"tex": tex, "baseVersion": 1})
    assert stale.status_code == 409
    assert stale.json() == {"detail": "resume changed since version 1; reload"}
    assert versions(client, ready_job, "tex") == [(1, "generated"), (2, "manual_edit")]
    assert stub.count("AuditResult") == 1  # the stale request made no model call


def test_preamble_difference_needs_confirmation(client, ready_job) -> None:
    stub = use_stub(client, GenStub().queue("AuditResult", d.AUDIT_PASS).queue("ScoreResult", d.score()))
    tex = edited(client, ready_job).replace(r"\begin{document}", "\\usepackage{xcolor}\n\\begin{document}", 1)
    first = client.put(f"/jobs/{ready_job}/resume", json={"tex": tex, "baseVersion": 1})
    assert first.status_code == 409
    body = first.json()
    assert body["needsConfirm"] == "preamble"
    assert "preamble differs from the template" in body["warnings"]
    assert stub.calls == [] and versions(client, ready_job, "tex") == [(1, "generated")]

    ok = client.put(f"/jobs/{ready_job}/resume", json={"tex": tex, "baseVersion": 1, "confirmPreamble": True})
    assert ok.status_code == 200, ok.text
    assert ok.json()["version"] == 2
    assert "preamble differs from the template" in ok.json()["warnings"]
    assert r"\usepackage{xcolor}" in current_tex(client, ready_job)


def test_compile_failure_saves_nothing_and_spends_nothing(client, cfg, ready_job) -> None:
    def broken(tex_path, job_name):
        return CompileResult(
            False, None, "! Undefined control sequence.", ["! Undefined control sequence."], None
        )

    stub = use_stub(client, GenStub(), compiler=broken)
    res = client.put(f"/jobs/{ready_job}/resume", json={"tex": edited(client, ready_job), "baseVersion": 1})
    assert res.status_code == 422
    assert res.json()["detail"] == "LaTeX did not compile: ! Undefined control sequence."
    assert stub.calls == []
    assert versions(client, ready_job, "tex") == [(1, "generated")]
    stem = client.app.state.repo.get_job(ready_job)["stem"]
    assert not (cfg.apps_dir / stem / ".versions").exists() and not (cfg.apps_dir / stem / ".edit").exists()


def test_truthfulness_fail_keeps_card_in_to_apply_with_banner(client, ready_job) -> None:
    tex = edited(client, ready_job).replace("answered 1,200 tickets", "answered 1,500 tickets")
    use_stub(client, GenStub().queue("AuditResult", d.AUDIT_PASS).queue("ScoreResult", d.score()))
    res = client.put(f"/jobs/{ready_job}/resume", json={"tex": tex, "baseVersion": 1})
    assert res.status_code == 200, res.text
    out = res.json()
    line = d.RAG.replace("1,200", "1,500")
    assert out["failures"] == [f"{line} (number changed: 1,500)"]
    assert out["scorecard"]["truthfulness"] == "FAIL"
    assert out["scorecard"]["banner"] == f"Truthfulness FAIL — {line} (number changed: 1,500)"
    job = client.get(f"/jobs/{ready_job}").json()["job"]
    assert (job["column"], job["processingStatus"], job["truthfulness"]) == ("to_apply", "ready", "FAIL")
    card = client.get(f"/jobs/{ready_job}/artifacts/scorecard").text
    assert "DO NOT SEND" in card and "Lines that failed Stage 0:" in card and "1,500" in card


def test_model_audit_failure_is_listed_too(client, ready_job) -> None:
    audit = d.AuditResult.model_validate(
        {
            "failures": [{"resumeText": "Example State University 2024", "reason": "date stretched"}],
            "verdict": "FAIL",
        }
    )
    use_stub(client, GenStub().queue("AuditResult", audit).queue("ScoreResult", d.score()))
    out = client.put(
        f"/jobs/{ready_job}/resume", json={"tex": edited(client, ready_job), "baseVersion": 1}
    ).json()
    assert out["failures"] == ["Example State University 2024 (date stretched)"]
    assert out["scorecard"]["truthfulness"] == "FAIL"


def test_model_failure_saves_nothing(client, ready_job) -> None:
    from career_os.llm.client import ProviderUnavailable

    use_stub(client, GenStub().queue("AuditResult", ProviderUnavailable("Anthropic error 529: overloaded")))
    res = client.put(f"/jobs/{ready_job}/resume", json={"tex": edited(client, ready_job), "baseVersion": 1})
    assert res.status_code == 502 and res.json()["detail"] == "Anthropic error 529: overloaded"
    assert versions(client, ready_job, "tex") == [(1, "generated")]
    assert client.get(f"/jobs/{ready_job}").json()["job"]["processingStatus"] == "ready"


def test_passing_edit_moves_a_needs_attention_card_to_to_apply(client, ready_job) -> None:
    repo = client.app.state.repo
    repo.move_job(ready_job, "to_apply", "queue", actor="user", rejection_outcome=None, note=None, at=NOW)
    repo.set_status(ready_job, "needs_attention", "score 82 after auto-fix (weakest: ATS keywords)")
    use_stub(client, GenStub().queue("AuditResult", d.AUDIT_PASS).queue("ScoreResult", d.score()))
    assert (
        client.put(
            f"/jobs/{ready_job}/resume", json={"tex": edited(client, ready_job), "baseVersion": 1}
        ).status_code
        == 200
    )
    job = client.get(f"/jobs/{ready_job}").json()
    assert (job["job"]["column"], job["job"]["processingStatus"]) == ("to_apply", "ready")
    assert job["stageEvents"][-1]["reason"] == "manual_edit"


def test_no_edit_while_generating_or_without_a_resume(client, ready_job) -> None:
    use_stub(client, GenStub())
    client.app.state.repo.set_status(ready_job, "generating")
    busy = client.put(f"/jobs/{ready_job}/resume", json={"tex": "x", "baseVersion": 1})
    assert busy.status_code == 409
    new = client.post("/jobs", json={"title": "ML Engineer", "company": "Globex Labs", "source": "manual"})
    none = client.put(f"/jobs/{new.json()['job']['id']}/resume", json={"tex": "x", "baseVersion": 1})
    assert none.status_code == 404 and none.json()["detail"] == "no resume for this job yet"


def test_truthfulness_fail_in_generation_can_be_fixed_by_hand(client, cfg) -> None:
    """§20: needs_attention after a Truthfulness FAIL → "edit the resume". The kept tex is editable."""
    repo, rules = client.app.state.repo, client.app.state.rules
    draft = JobDraft(title="ML Engineer", company="Acme Robotics", jdText=d.JD, source="manual")
    job_id = repo.insert_job(draft, datetime.now(UTC).isoformat())
    repo.set_status(job_id, "awaiting_generation")
    bad, claims = d.inflated()
    stub = (
        GenStub()
        .queue("research", "Acme Robotics builds warehouse robots.")
        .queue("KitResult", d.kit())
        .queue("ResumeResult", d.resume(bad, claims))
        .queue("ResumeFix", d.fix(bad, claims))
    )
    llm = Llm(repo, rules.pricing, repo.settings)
    llm._providers["anthropic"] = stub
    run_generation(cfg, rules, repo, job_id, llm=llm, compiler=d.fake_compiler())
    job = repo.get_job_model(job_id)
    assert (job.column, job.processingStatus) == ("queue", "needs_attention")
    assert versions(client, job_id, "tex") == [(1, "generated")] and versions(client, job_id, "pdf") == []

    fixed = current_tex(client, job_id).replace("1,500 tickets", "1,200 tickets")
    use_stub(client, GenStub().queue("AuditResult", d.AUDIT_PASS).queue("ScoreResult", d.score()))
    res = client.put(f"/jobs/{job_id}/resume", json={"tex": fixed, "baseVersion": 1})
    assert res.status_code == 200, res.text
    job = repo.get_job_model(job_id)
    assert (job.column, job.processingStatus, job.truthfulness) == ("to_apply", "ready", "PASS")
    assert versions(client, job_id, "pdf") == [(1, "manual_edit")]
