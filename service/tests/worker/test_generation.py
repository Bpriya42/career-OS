"""Generation end to end with a stub provider (plan §13, §17): no live model calls.

The person ("Alex Example"), the employers ("Acme Robotics", "Globex Labs") and the JDs are synthetic.
"""

from datetime import UTC, datetime

import pytest

from career_os.domain.models import JobDraft
from career_os.latex.order import reorder_sections
from career_os.llm.client import Llm, ModelRefused
from career_os.worker.generate import run_generation

from . import gen_data as d
from .gen_stub import GenStub

JD = d.JD

RESEARCH = "Acme Robotics builds warehouse robots (acme.example, March 2026). Funding: could not verify."


@pytest.fixture
def gen(cfg, rules, repo):
    """gen(stub, **job_fields) → job id after one generation attempt."""
    repo.ensure_default_settings(rules)

    def make(**fields) -> int:
        draft = {
            "title": "Machine Learning Engineer, New Grad",
            "company": "Acme Robotics",
            "jdText": JD,
            "source": "manual",
        }
        job_id = repo.insert_job(JobDraft.model_validate(draft | fields), datetime.now(UTC).isoformat())
        repo.set_status(job_id, "awaiting_generation")
        return job_id

    def run(stub: GenStub, job_id: int) -> None:
        llm = Llm(repo, rules.pricing, repo.settings)
        llm._providers["anthropic"] = stub
        run_generation(cfg, rules, repo, job_id, llm=llm)

    return make, run


def outputs(repo, job_id: int) -> dict:
    return repo.get_run_outputs(repo.job_runs(job_id)[-1].id)


# ---------- 3.1 research ----------


def test_research_is_stored_as_a_step_output(gen, repo) -> None:
    make, run = gen
    stub = GenStub().queue("research", RESEARCH)
    job_id = make()
    run(stub, job_id)
    out = outputs(repo, job_id)
    assert out["research"] == {"text": RESEARCH, "citations": []}
    call = stub.calls[0][1]
    assert "Acme Robotics" in call["user"] and (call["model"], call["effort"]) == (
        "claude-haiku-5-5",
        "medium",
    )


def test_research_refusal_is_a_visible_failure(gen, repo) -> None:
    make, run = gen
    job_id = make()
    run(GenStub().queue("research", ModelRefused("model declined after fallback")), job_id)
    job = repo.get_job_model(job_id)
    assert (job.processingStatus, job.statusDetail) == (
        "generation_failed",
        "research: model declined after fallback",
    )
    assert repo.job_runs(job_id)[-1].step == "research"  # the step was recorded before it started


# ---------- 3.2 kit ----------


def kit_job(gen, stub: GenStub, **fields):
    make, run = gen
    job_id = make(**fields)
    run(stub, job_id)
    return job_id


def folder(cfg, repo, job_id):
    return cfg.apps_dir / repo.get_job(job_id)["stem"]


def test_kit_file_is_written_in_a4_order(gen, cfg, repo) -> None:
    stub = GenStub().queue("research", RESEARCH).queue("KitResult", d.kit())
    job_id = kit_job(gen, stub)
    stem = repo.get_job(job_id)["stem"]
    assert stem.endswith("_Acme_Robotics_Machine_Learning_Engineer_New_Grad") and len(stem.split("_")[0]) == 8
    md = (folder(cfg, repo, job_id) / f"{stem}_application_kit.md").read_text(encoding="utf-8")
    heads = [
        "## 1. Company research",
        "### 2a. Hard gates",
        "### 2b. Evidence map",
        "### 2b-soft.",
        "### 2c. Capability",
        "### 2d. Screening outlook",
        "## 3. JD keyword map (ATS)",
        "## 4. Reference block",
        "## Summary",
    ]
    pos = [md.index(h) for h in heads]
    assert pos == sorted(pos)
    assert RESEARCH in md
    tail = md.rstrip().splitlines()[-3:]
    assert tail == ["Capability: 100 / 100", "Outlook: favorable", "Verdict: Apply now"]
    assert md.count("| no public proof |") == 2  # padded to exactly three proof links


def test_kit_checks_every_quote_in_code(gen, cfg, repo) -> None:
    stub = GenStub().queue("research", RESEARCH).queue("KitResult", d.kit(invented_keyword=True))
    job_id = kit_job(gen, stub)
    md = next(folder(cfg, repo, job_id).glob("*_application_kit.md")).read_text(encoding="utf-8")
    # invented proving quote → MISSING; coverage recomputed: 12 of 14 units
    assert "| Python | — | MISSING | quote not found in ground truth |" in md
    assert "Must-have coverage: **86%**" in md
    # invented soft proof ("customer workshops") → Unverified, no resume wording offered
    assert "| Run customer workshops | Unverified | quote not found in ground truth | — |" in md
    # a swap that changes a number is rejected
    assert "Triton (number changed: 300)" in md
    assert "| model serving | Built a retrieval-augmented" in md


def test_keyword_count_out_of_range_is_retried_once(gen, cfg, repo) -> None:
    stub = GenStub().queue("research", RESEARCH).queue("KitResult", d.kit(n_missing=0), d.kit(n_missing=0))
    job_id = kit_job(gen, stub)
    assert stub.count("KitResult") == 2
    kit_calls = [kw for kind, kw in stub.calls if kind == "KitResult"]
    assert "previous keyword map had 14" in kit_calls[1]["user"]
    md = next(folder(cfg, repo, job_id).glob("*_application_kit.md")).read_text(encoding="utf-8")
    assert "Keyword map has 14 must-have keywords (asked for 15–25)." in md


def test_kit_gate_failure_stops_generation(gen, cfg, repo) -> None:
    jd = JD + "- We do not offer sponsorship for this role.\n"
    wa = ("no_sponsorship_this_role", "- We do not offer sponsorship for this role.")
    stub = GenStub().queue("research", RESEARCH).queue("KitResult", d.kit(wa=wa))
    job_id = kit_job(gen, stub, jdText=jd)
    job = repo.get_job_model(job_id)
    assert (job.column, job.removalReason) == ("removed", "gate_failed")
    assert (
        job.removalDetail == "GATE FAILED: work_authorization — - We do not offer sponsorship for this role."
    )
    md = next(folder(cfg, repo, job_id).glob("*_application_kit.md")).read_text(encoding="utf-8")
    assert "GATE FAILED: work_authorization" in md and "## 3." not in md
    assert [a.kind for a in repo.job_artifacts(job_id)] == ["kit"]


def test_kit_research_is_reused_after_a_failure(gen, repo) -> None:
    make, run = gen
    job_id = make()
    run(GenStub().queue("research", RESEARCH).queue("KitResult", ModelRefused("model declined (x)")), job_id)
    assert repo.get_job_model(job_id).statusDetail == "kit: model declined (x)"
    repo.retry(job_id, "generation_failed", "awaiting_generation", datetime.now(UTC).isoformat())
    stub = GenStub().queue("KitResult", d.kit())  # no research queued: a second research call would fail
    run(stub, job_id)
    assert stub.count("research") == 0 and stub.count("KitResult") == 1
    assert outputs(repo, job_id)["research"]["text"] == RESEARCH


# ---------- 3.3 resume, Stage 0, truth fix ----------


def through_kit(**kit_kw) -> GenStub:
    return GenStub().queue("research", RESEARCH).queue("KitResult", d.kit(**kit_kw))


def test_golden_09_changed_number_fails_truthfulness_and_never_reaches_to_apply(gen, cfg, repo) -> None:
    bad, claims = d.inflated()
    stub = through_kit().queue("ResumeResult", d.resume(bad, claims)).queue("ResumeFix", d.fix(bad, claims))
    job_id = kit_job(gen, stub)
    job = repo.get_job_model(job_id)
    assert (job.column, job.processingStatus, job.truthfulness) == ("queue", "needs_attention", "FAIL")
    assert job.statusDetail == (
        "Truthfulness FAIL — Built a retrieval-augmented support assistant in Python and FastAPI"
        " that answered 1,500 tickets per week. (number changed: 1,500)"
    )
    assert stub.count("AuditResult") == 0  # a code FAIL is already a FAIL: no model audit was paid for
    assert stub.count("ResumeFix") == 1  # exactly one truth fix
    assert (folder(cfg, repo, job_id) / f"{job.stem}_Resume.tex").read_text(
        encoding="utf-8"
    ) == reorder_sections(bad)
    out = outputs(repo, job_id)
    assert out["audit"]["failures"] == out["reaudit"]["failures"]


def test_one_truth_fix_then_model_audit_passes(gen, repo) -> None:
    bad, claims = d.inflated()
    stub = (
        through_kit()
        .queue("ResumeResult", d.resume(bad, claims))
        .queue("ResumeFix", d.fix())
        .queue("AuditResult", d.AUDIT_PASS)
    )
    job_id = kit_job(gen, stub)
    assert "1,500 tickets" in stub.calls[3][1]["user"]  # the fix call names the failure
    assert outputs(repo, job_id)["reaudit"] == {"failures": [], "model": "PASS"}
    assert repo.get_job_model(job_id).truthfulness is None  # not failed; scored later


def test_model_audit_failure_is_fixed_once(gen, repo) -> None:
    fail = d.AuditResult(
        failures=[{"resumeText": "Python, TypeScript", "reason": "skill not in ground truth"}], verdict="FAIL"
    )
    stub = (
        through_kit()
        .queue("ResumeResult", d.resume())
        .queue("AuditResult", fail, d.AUDIT_PASS)
        .queue("ResumeFix", d.fix())
    )
    job_id = kit_job(gen, stub)
    assert outputs(repo, job_id)["audit"]["failures"] == ["Python, TypeScript (skill not in ground truth)"]
    assert stub.count("AuditResult") == 2
    job = repo.get_job_model(job_id)  # no pdflatex configured in this test: the compile step fails visibly
    assert (job.processingStatus, job.statusDetail) == (
        "generation_failed",
        "pdflatex not found — set LATEX_BIN",
    )


def test_fix_that_would_invent_facts_returns_unchanged_and_fails(gen, repo) -> None:
    fail = d.AuditResult(failures=[], verdict="FAIL")
    stub = (
        through_kit()
        .queue("ResumeResult", d.resume())
        .queue("AuditResult", fail, fail)
        .queue("ResumeFix", d.fix(unchanged=True))
    )
    job_id = kit_job(gen, stub)
    job = repo.get_job_model(job_id)
    assert job.statusDetail == "Truthfulness FAIL — model audit returned FAIL with no detail"


def test_line_without_claim_and_em_dash_fail_in_code(gen, repo) -> None:
    tex = d.FULL_TEX.replace(
        "lowering monthly compute spend by 22", "lowering --- monthly compute spend by 22"
    )
    claims = [c for c in d.claims_for(d.FULL_TEX) if "Reviewed 60" not in c["resumeText"]]
    stub = through_kit().queue("ResumeResult", d.resume(tex, claims)).queue("ResumeFix", d.fix(tex, claims))
    job_id = kit_job(gen, stub)
    fails = outputs(repo, job_id)["audit"]["failures"]
    assert fails[0] == "LaTeX: em-dash (---) in prose"
    assert any("Reviewed 60 pull requests" in f and "no claim" in f for f in fails)


def test_model_cannot_change_the_preamble(gen, repo) -> None:
    tex = d.FULL_TEX.replace("[11pt,letterpaper]", "[8pt,letterpaper]").replace(
        "margin=0.5in", "margin=0.1in"
    )
    stub = through_kit().queue("ResumeResult", d.resume(tex)).queue("AuditResult", d.AUDIT_PASS)
    job_id = kit_job(gen, stub)
    assert outputs(repo, job_id)["audit"] == {"failures": [], "model": "PASS"}
    assert "8pt" not in stub.calls[-1][1]["user"]  # the audit read the restored tex
