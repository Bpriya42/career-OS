"""Scoring, the one auto-fix pass and finalize (plan §10.5, §10.6, §17). Stub model, fake pdflatex.

The fake compiler writes the log line TeX writes, so these run in CI where pdflatex is absent;
tests/worker/test_fit.py covers the real compiler.
"""

from datetime import UTC, datetime

import pytest

from career_os.domain.models import JobDraft
from career_os.llm.client import Llm
from career_os.worker.generate import run_generation

from . import gen_data as d
from .gen_stub import GenStub

ROLE = "Machine Learning Engineer, New Grad"


@pytest.fixture
def run_job(cfg, rules, repo):
    repo.ensure_default_settings(rules)

    def go(stub: GenStub, compiler=None, **fields) -> int:
        draft = {"title": ROLE, "company": "Acme Robotics", "jdText": d.JD, "source": "manual"} | fields
        job_id = repo.insert_job(JobDraft.model_validate(draft), datetime.now(UTC).isoformat())
        repo.set_status(job_id, "awaiting_generation")
        llm = Llm(repo, rules.pricing, repo.settings)
        llm._providers["anthropic"] = stub
        run_generation(cfg, rules, repo, job_id, llm=llm, compiler=compiler or d.fake_compiler())
        return job_id

    return go


def through_audit(**kit_kw) -> GenStub:
    return (
        GenStub()
        .queue("research", "Acme Robotics builds warehouse robots. Funding: could not verify.")
        .queue("KitResult", d.kit(**kit_kw))
        .queue("ResumeResult", d.resume())
        .queue("AuditResult", d.AUDIT_PASS)
    )


def files(cfg, repo, job_id) -> list[str]:
    stem = repo.get_job(job_id)["stem"]
    return sorted(p.name.replace(stem, "{stem}") for p in (cfg.apps_dir / stem).iterdir())


SCORECARD_92 = """RESUME SCORECARD — Acme Robotics / Machine Learning Engineer, New Grad

Truthfulness ....................... PASS
ATS parsability & keywords ......... 27 / 30   (keyword match 82%)
Evidence & quantification .......... 18 / 20
Impact & XYZ structure ............. 14 / 15
Relevance ordering ................. 14 / 15
Verb & language quality ............ 9 / 10
Format discipline .................. 10 / 10   (1 page, ~97% via PAGE METRICS)
                                     ---------
TOTAL .............................. 92 / 100   -> SEND

Still uncovered must-haves from the JD:
- Kubernetes  (no verified evidence exists; do not fabricate)

Transferable soft gaps:
- user studies  (surfaced)

Weakest criterion: ATS keywords. Covering "model serving" in exact JD wording would raise it.
"""


def test_worked_example_reaches_to_apply_with_four_files(run_job, cfg, repo) -> None:
    """§17.3: truthful, 92 ≥ 85 → To Apply, ready; the scorecard matches the rubric format exactly."""
    stub = through_audit().queue("ScoreResult", d.score())
    job_id = run_job(stub)
    job = repo.get_job_model(job_id)
    assert (job.column, job.processingStatus, job.truthfulness, job.resumeScore) == (
        "to_apply",
        "ready",
        "PASS",
        92,
    )
    assert files(cfg, repo, job_id) == [
        "{stem}_Resume.pdf",
        "{stem}_Resume.tex",
        "{stem}_Resume_scorecard.md",
        "{stem}_application_kit.md",
    ]
    card = next((cfg.apps_dir / job.stem).glob("*_scorecard.md")).read_text(encoding="utf-8")
    assert card == SCORECARD_92
    assert sorted(a.kind for a in repo.job_artifacts(job_id)) == ["kit", "pdf", "scorecard", "tex"]
    assert [e.toColumn for e in repo.stage_events(job_id)] == ["queue", "to_apply"]
    assert repo.job_runs(job_id)[-1].status == "succeeded"
    assert stub.count("ResumeFix") == 0  # impact 14 and verbs 9: no auto-fix needed
    assert [k for k, _ in stub.calls] == [
        "research",
        "KitResult",
        "ResumeResult",
        "AuditResult",
        "ScoreResult",
    ]


def test_golden_10_score_82_after_one_autofix_needs_attention(run_job, cfg, repo) -> None:
    low = d.score(ats=24, evidence=16, impact=12, relevance=12, verbs=8)  # 72 + format 10 = 82
    stub = (
        through_audit()
        .queue("ScoreResult", low, low)
        .queue("ResumeFix", d.fix())
        .queue("AuditResult", d.AUDIT_PASS)
    )
    job_id = run_job(stub)
    job = repo.get_job_model(job_id)
    assert (job.column, job.processingStatus) == ("queue", "needs_attention")
    assert job.statusDetail == "score 82 after auto-fix (weakest: ATS keywords)"
    assert (job.resumeScore, job.truthfulness) == (82, "PASS")
    assert stub.count("ResumeFix") == 1 and stub.count("ScoreResult") == 2  # one pass, never two
    card = next((cfg.apps_dir / job.stem).glob("*_scorecard.md")).read_text(encoding="utf-8")
    before, after = card.split("\n--- after auto-fix ---\n\n")
    assert "TOTAL .............................. 82 / 100   -> FIX" in before
    assert "TOTAL .............................. 82 / 100   -> FIX" in after
    assert len(files(cfg, repo, job_id)) == 4


def test_autofix_that_raises_the_score_reaches_to_apply(run_job, repo) -> None:
    stub = (
        through_audit()
        .queue("ScoreResult", d.score(ats=24, evidence=16, impact=12, relevance=12, verbs=8), d.score())
        .queue("ResumeFix", d.fix())
        .queue("AuditResult", d.AUDIT_PASS)
    )
    job = repo.get_job_model(run_job(stub))
    assert (job.column, job.resumeScore) == ("to_apply", 92)


def test_autofix_runs_even_at_85_when_impact_is_low(run_job, repo) -> None:
    stub = (
        through_audit()
        .queue("ScoreResult", d.score(impact=12, relevance=14), d.score())
        .queue("ResumeFix", d.fix())
        .queue("AuditResult", d.AUDIT_PASS)
    )
    job_id = run_job(stub)
    fix_call = next(kw for kind, kw in stub.calls if kind == "ResumeFix")
    assert "Impact & XYZ structure" in fix_call["user"]
    assert repo.get_job_model(job_id).column == "to_apply"


def test_autofix_that_breaks_truthfulness_is_discarded(run_job, cfg, repo) -> None:
    bad, claims = d.inflated()
    stub = (
        through_audit()
        .queue("ScoreResult", d.score(impact=12, relevance=14))  # 90: sendable, but impact < 14
        .queue("ResumeFix", d.fix(bad, claims))
    )
    job_id = run_job(stub)
    job = repo.get_job_model(job_id)
    assert (job.column, job.resumeScore) == ("to_apply", 90)  # the truthful version it started from
    stem = job.stem
    assert "answered 1,500" not in (cfg.apps_dir / stem / f"{stem}_Resume.tex").read_text(encoding="utf-8")
    card = (cfg.apps_dir / stem / f"{stem}_Resume_scorecard.md").read_text(encoding="utf-8")
    assert "Auto-fix not applied (Stage 0 failed:" in card


def test_format_row_is_computed_by_code(run_job, cfg, repo) -> None:
    """Fill 93% (no underflow but under 95%) is not a success: the fit loop keeps asking, then gives up."""
    stub = through_audit()
    stub.queue("FitEdit", *[_noop_edit()] * 6)
    job_id = run_job(stub, compiler=d.fake_compiler(pagetotal=684.0, pagegoal=736.0))
    job = repo.get_job_model(job_id)
    assert job.processingStatus == "needs_attention"
    assert job.statusDetail.startswith("could not reach 95–100% fill: pagetotal=684.0pt")


def _noop_edit():
    from career_os.llm.schemas import FitEdit

    return FitEdit(action="add_bullet", tex=d.FULL_TEX, changes=[])


def test_golden_25_start_date_conflict_still_generates(cfg, rules, repo) -> None:
    """Screening flags the start date (D20, informational); generation still runs to To Apply."""
    from datetime import date

    from career_os.worker.screen import run_screening

    from .test_screening import HIGH, JD, StubProvider, result

    repo.ensure_default_settings(rules)
    draft = JobDraft(title="Machine Learning Engineer", company="Acme Robotics", jdText=JD, source="manual")
    job_id = repo.insert_job(draft, datetime.now(UTC).isoformat())
    llm = Llm(repo, rules.pricing, repo.settings)
    llm._providers["anthropic"] = StubProvider(result(**HIGH, start=date(2026, 12, 1)))
    run_screening(cfg, rules, repo, job_id, llm=llm)
    job = repo.get_job_model(job_id)
    assert job.processingStatus == "awaiting_generation"
    assert "start_date_conflict" in [f.kind for f in job.softFlags]

    stub = through_audit().queue("ScoreResult", d.score())
    llm = Llm(repo, rules.pricing, repo.settings)
    llm._providers["anthropic"] = stub
    run_generation(cfg, rules, repo, job_id, llm=llm, compiler=d.fake_compiler())
    job = repo.get_job_model(job_id)
    assert (job.column, job.processingStatus) == ("to_apply", "ready")
    assert "start_date_conflict" in [f.kind for f in job.softFlags]  # still shown on the card
