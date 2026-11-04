"""Generation end to end with a stub provider (plan §13, §17): no live model calls.

The person ("Alex Example"), the employers ("Acme Robotics", "Globex Labs") and the JDs are synthetic.
"""

from datetime import UTC, datetime

import pytest

from career_os.domain.models import JobDraft
from career_os.llm.client import Llm, ModelRefused
from career_os.worker.generate import run_generation

from .gen_stub import GenStub

JD = """Acme Robotics is hiring a Machine Learning Engineer, New Grad to build and ship LLM-powered tools.

Location: Boston, MA (hybrid)

What you bring
- 0-2 years of experience building software in Python
- Experience with retrieval-augmented generation (RAG) or agent frameworks
- Must be authorized to work in the United States.
"""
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
    assert "Acme Robotics" in call["user"] and (call["model"], call["effort"]) == ("claude-opus-5-5", "high")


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
