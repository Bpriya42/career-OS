"""Generation (plan §10.5, Appendix A Phases 1–3).

Every step goes through `RunContext.step`: its status is written before it starts and its output after, so
Retry resumes at the failed step and reuses earlier outputs without paying for them again.
"""

from career_os.llm.client import Llm
from career_os.prompts.research import research_prompt
from career_os.worker.steps import RunContext, run_guarded


def run_generation(cfg, rules, repo, job_id: int, llm: Llm | None = None) -> None:
    job = repo.get_job_model(job_id)
    if job is None:
        return
    if not repo.claim(job_id, "awaiting_generation", "generating"):
        return  # another worker took it, or the user moved it meanwhile
    run_id = repo.start_generation_run(job_id)
    ctx = RunContext(repo, run_id, job_id, failed_status="generation_failed")
    model = llm or Llm(repo, rules.pricing, repo.settings)

    def body() -> None:
        research_step(ctx, model, job)

    run_guarded(ctx, body)


def research_step(ctx: RunContext, llm: Llm, job) -> dict:
    """A.4 step 1: 4–6 cited sentences, with "could not verify" where true. Stored as a step output."""

    def go() -> dict:
        r = llm.research(run_id=ctx.run_id, user=research_prompt(job))
        return {"text": r.text, "citations": [list(c) for c in r.citations]}

    return ctx.step("research", go)
