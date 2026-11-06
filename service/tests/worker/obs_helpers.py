"""Shared by the worker observability tests (WP A5): a stubbed screening and generation, row readers."""

import json
from datetime import UTC, datetime
from pathlib import Path

from career_os.db.connection import connect
from career_os.domain.models import JobDraft
from career_os.llm.client import Llm
from career_os.llm.schemas import ScreeningResult
from career_os.worker.generate import run_generation
from career_os.worker.screen import run_screening

from . import gen_data as d
from .gen_stub import GenStub

FAKE = Path(__file__).resolve().parents[1] / "fixtures" / "fake_llm"
SCREENING = ScreeningResult.model_validate(json.loads((FAKE / "ScreeningResult.json").read_text("utf-8")))
RESEARCH = "Acme Robotics builds warehouse robots. Funding: could not verify."


def generation_stub(**kit_kw) -> GenStub:
    return (
        GenStub()
        .queue("research", RESEARCH)
        .queue("KitResult", d.kit(**kit_kw))
        .queue("ResumeResult", d.resume())
        .queue("AuditResult", d.AUDIT_PASS)
        .queue("ScoreResult", d.score())
    )


def new_job(repo, **fields) -> int:
    draft = {
        "title": "Machine Learning Engineer, New Grad",
        "company": "Acme Robotics",
        "jdText": d.JD,
        "source": "manual",
    } | fields
    return repo.insert_job(JobDraft.model_validate(draft), datetime.now(UTC).isoformat())


def make_llm(repo, rules, stub: GenStub) -> Llm:
    llm = Llm(repo, rules.pricing, repo.settings)
    llm._providers["anthropic"] = stub
    return llm


def screen_and_generate(cfg, rules, repo, stub: GenStub, **fields) -> int:
    """Screens a job and, when it passes, generates its resume; every model call goes to `stub`."""
    job_id = new_job(repo, **fields)
    llm = make_llm(repo, rules, stub)
    run_screening(cfg, rules, repo, job_id, llm=llm)
    run_generation(cfg, rules, repo, job_id, llm=llm, compiler=d.fake_compiler())
    return job_id


def query(repo, sql: str, args=()) -> list[dict]:
    with connect(repo.db_path) as c:
        return [dict(r) for r in c.execute(sql, args)]
