"""Shared by the resume edit and regenerate tests (plan §11.5, FR-15): a ready job and stub helpers."""

from datetime import UTC, datetime

import pytest

from career_os.domain.models import JobDraft
from career_os.llm.client import Llm
from career_os.worker.generate import run_generation

from . import gen_data as d
from .gen_stub import GenStub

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
