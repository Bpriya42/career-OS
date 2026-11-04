"""Compile + page-fit loop with real pdflatex (plan §11.4) and a stub model. Skipped without pdflatex.

The resume is the synthetic "Alex Example" one in tests/fixtures/resume; every line is a fixture fact.
"""

import dataclasses
import os
import shutil
from datetime import UTC, datetime

import pytest

from career_os.domain.models import JobDraft
from career_os.llm.client import Llm
from career_os.llm.schemas import FitEdit
from career_os.worker.generate import run_generation

from . import gen_data as d
from .gen_stub import GenStub

LATEX = os.getenv("LATEX_BIN") or shutil.which("pdflatex")
pytestmark = pytest.mark.skipif(LATEX is None, reason="pdflatex not installed")

ETL = [
    "Wrote an Airflow DAG that loads 2 million rows of public transit data into PostgreSQL every night.",
    "Added data-quality checks that flag missing stops and duplicate trips before each load.",
    "Published the DAG with a setup guide that 3 classmates used to run it on their own laptops.",
]


def edit(tex: str, lines: list[str], added: bool, action: str) -> FitEdit:
    return FitEdit.model_validate(
        {
            "action": action,
            "tex": tex,
            "changes": [{"text": t, "sourceQuote": t, "sourceFile": d.MASTER, "added": added} for t in lines],
        }
    )


@pytest.fixture
def run_job(cfg, rules, repo):
    repo.ensure_default_settings(rules)
    latex_cfg = dataclasses.replace(cfg, latex_bin=LATEX)

    def go(stub: GenStub, job_id: int | None = None, use_cfg=latex_cfg) -> int:
        if job_id is None:
            draft = JobDraft(
                title="Machine Learning Engineer, New Grad",
                company="Acme Robotics",
                jdText=d.JD,
                source="manual",
            )
            job_id = repo.insert_job(draft, datetime.now(UTC).isoformat())
            repo.set_status(job_id, "awaiting_generation")
        llm = Llm(repo, rules.pricing, repo.settings)
        llm._providers["anthropic"] = stub
        run_generation(use_cfg, rules, repo, job_id, llm=llm)
        return job_id

    return go


def through_audit(tex: str) -> GenStub:
    return (
        GenStub()
        .queue("research", "Acme Robotics builds robots. Funding: could not verify.")
        .queue("KitResult", d.kit())
        .queue("ResumeResult", d.resume(tex))
        .queue("AuditResult", d.AUDIT_PASS)
    )


def fit_call(stub: GenStub) -> str:
    return [kw for kind, kw in stub.calls if kind == "FitEdit"][-1]["user"]


def files(cfg, repo, job_id) -> list[str]:
    stem = repo.get_job(job_id)["stem"]
    return sorted(p.name.replace(stem, "{stem}") for p in (cfg.apps_dir / stem).iterdir())


def fit_report(repo, job_id) -> dict:
    return repo.get_run_outputs(repo.job_runs(job_id)[-1].id).get("fit_report") or {}


def test_underflow_adds_a_verified_entry_and_reaches_95(run_job, cfg, repo) -> None:
    stub = through_audit(d.without_etl(d.FULL_TEX)).queue(
        "FitEdit", edit(d.FULL_TEX, ETL, True, "add_bullet")
    )
    stub.queue("ScoreResult", d.score())
    job_id = run_job(stub)
    r = fit_report(repo, job_id)
    assert r["ok"] and r["iterations"] == 1 and r["changed"]
    assert r["draft"]["underflow"] and r["draft"]["fill"] < 0.95
    assert r["report"]["pages"] == 1 and not r["report"]["overflow"] and r["report"]["fill"] >= 0.95
    assert "underflow" in fit_call(stub) or "empty space" in fit_call(stub)
    job = repo.get_job_model(job_id)
    assert (job.column, job.processingStatus, job.statusDetail) == ("to_apply", "ready", None)
    # only artifact files remain: no .aux/.log/.out/_draft.pdf
    assert files(cfg, repo, job_id) == [
        "{stem}_Resume.pdf",
        "{stem}_Resume.tex",
        "{stem}_Resume_scorecard.md",
        "{stem}_application_kit.md",
    ]
    pdf = (cfg.apps_dir / job.stem / f"{job.stem}_Resume.pdf").read_bytes()
    assert pdf.startswith(b"%PDF")


def test_overflow_removes_content(run_job, repo) -> None:
    start = d.FULL_TEX.index(d.ETL_ENTRY_START)
    end = d.FULL_TEX.index(d.END_ITEMIZE, start) + len(d.END_ITEMIZE)
    doubled = d.FULL_TEX[:end] + "\n" + d.FULL_TEX[start:end] + d.FULL_TEX[end:]
    stub = through_audit(doubled).queue("FitEdit", edit(d.FULL_TEX, ETL, False, "remove_bullet"))
    job_id = run_job(stub)
    r = fit_report(repo, job_id)
    assert r["draft"]["overflow"] and r["ok"] and r["report"]["fill"] >= 0.95
    assert "overflows" in fit_call(stub)


def test_edit_adding_an_unverified_line_is_rejected_and_the_loop_gives_up(run_job, repo) -> None:
    bad = d.FULL_TEX.replace("loads 2 million rows", "loads 5 million rows")
    inflated = edit(bad, [ETL[0].replace("2 million", "5 million")], True, "add_bullet")
    inflated.changes[0].sourceQuote = ETL[0]  # a real source line, but the number on the page differs
    stub = through_audit(d.without_etl(d.FULL_TEX))
    stub.queue("FitEdit", *[inflated] * 6)
    job_id = run_job(stub)
    job = repo.get_job_model(job_id)
    assert job.processingStatus == "needs_attention"
    assert job.statusDetail.startswith("could not reach 95–100% fill: pagetotal=")
    r = fit_report(repo, job_id)
    assert stub.count("FitEdit") == 6 and len(r["rejected"]) == 6
    assert "number changed: 5" in r["rejected"][0]


def test_compile_error_gets_a_syntax_only_fix(run_job, repo) -> None:
    broken = d.FULL_TEX.replace(r"\resumesection{SKILLS}", r"\resumesectionx{SKILLS}")
    stub = through_audit(broken).queue("FitEdit", edit(d.FULL_TEX, [], True, "syntax"))
    job_id = run_job(stub)
    r = fit_report(repo, job_id)
    assert r["ok"] and r["iterations"] == 1 and not r["changed"]
    assert "Undefined control sequence" in fit_call(stub)


def test_retry_after_compile_failure_reuses_every_paid_step(run_job, cfg, repo) -> None:
    """pdflatex missing → generation_failed. Retry with it set: no research/kit/resume/audit call again."""
    stub = through_audit(d.FULL_TEX)
    job_id = run_job(stub, use_cfg=cfg)  # cfg.latex_bin is None
    job = repo.get_job_model(job_id)
    assert (job.processingStatus, job.statusDetail) == (
        "generation_failed",
        "pdflatex not found — set LATEX_BIN",
    )
    assert repo.job_runs(job_id)[-1].step == "fit"
    repo.retry(job_id, "generation_failed", "awaiting_generation", datetime.now(UTC).isoformat())
    again = GenStub().queue("ScoreResult", d.score())  # only the step that never ran
    run_job(again, job_id)
    assert [k for k, _ in again.calls] == ["ScoreResult"]
    assert fit_report(repo, job_id)["ok"]
