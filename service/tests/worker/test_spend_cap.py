"""Spend cap (plan §9.6, §20, Phase 5.2): a $0 cap pauses new runs with a visible reason.

Raising the cap resumes them.

Settings are read per run, so none of this needs a restart. Stub provider only: no live model calls.
"""

from datetime import UTC, datetime

from career_os.domain.models import JobDraft
from career_os.llm.client import Llm
from career_os.worker.generate import run_generation
from career_os.worker.screen import run_screening

from . import gen_data as d
from .gen_stub import GenStub
from .test_screening import HIGH, JD, StubProvider, result


def _screen(client, cfg, provider) -> int:
    app = client.app
    r = client.post(
        "/jobs",
        json={
            "title": "Machine Learning Engineer",
            "company": "Acme Robotics",
            "jdText": JD,
            "source": "manual",
        },
    )
    assert r.status_code == 201, r.text
    job_id = r.json()["job"]["id"]
    llm = Llm(app.state.repo, app.state.rules.pricing, app.state.repo.settings)
    llm._providers["anthropic"] = provider
    run_screening(cfg, app.state.rules, app.state.repo, job_id, llm=llm)
    return job_id


def test_zero_cap_pauses_screening_and_raising_it_resumes(client, cfg) -> None:
    assert client.patch("/settings", json={"spend.monthlyCapUsd": "0"}).status_code == 200
    provider = StubProvider(result(**HIGH))
    job_id = _screen(client, cfg, provider)

    job = client.get(f"/jobs/{job_id}").json()["job"]
    assert provider.calls == []  # paused before any spend
    assert (job["processingStatus"], job["statusDetail"]) == (
        "spend_cap_reached",
        "Monthly cap $0.00 reached",
    )
    spend = client.get("/spend").json()
    # the blocked attempt leaves a zero-cost `cap_blocked` row (TP ADR-0029) but no spend
    assert (spend["monthUsd"], spend["capUsd"]) == (0.0, 0.0)
    assert [(r["step"], r["usd"]) for r in spend["byStep"]] == [("screening", 0.0)]

    # Saving another setting, or a cap that is still reached, resumes nothing.
    assert client.patch("/settings", json={"effort.screening": "low"}).json()["resumed"] == 0
    assert client.patch("/settings", json={"spend.monthlyCapUsd": "0"}).json()["resumed"] == 0

    body = client.patch("/settings", json={"spend.monthlyCapUsd": "40"}).json()
    assert body["resumed"] == 1
    job = client.get(f"/jobs/{job_id}").json()["job"]
    assert (job["processingStatus"], job["statusDetail"]) == ("awaiting_screening", None)

    # The next run goes through with the new cap, no restart.
    app = client.app
    llm = Llm(app.state.repo, app.state.rules.pricing, app.state.repo.settings)
    llm._providers["anthropic"] = provider
    run_screening(cfg, app.state.rules, app.state.repo, job_id, llm=llm)
    assert len(provider.calls) == 1
    assert client.get(f"/jobs/{job_id}").json()["job"]["processingStatus"] == "awaiting_generation"
    rows = client.get("/spend").json()["byStep"]
    assert [(r["step"], r["provider"], r["model"], r["calls"]) for r in rows] == [
        ("screening", "anthropic", "claude-haiku-5-5", 2)  # the earlier cap_blocked row counts too
    ]
    assert rows[0]["usd"] > 0


def test_zero_cap_pauses_generation_and_raising_it_resumes_at_generation(cfg, rules, repo) -> None:
    repo.ensure_default_settings(rules)
    draft = {"title": "Machine Learning Engineer, New Grad", "company": "Globex Labs", "jdText": d.JD}
    job_id = repo.insert_job(
        JobDraft.model_validate(draft | {"source": "manual"}), datetime.now(UTC).isoformat()
    )
    repo.set_status(job_id, "awaiting_generation")
    repo.update_settings({"spend.monthlyCapUsd": "0"})
    stub = GenStub()  # nothing queued: any model call fails the test
    llm = Llm(repo, rules.pricing, repo.settings)
    llm._providers["anthropic"] = stub
    run_generation(cfg, rules, repo, job_id, llm=llm)
    job = repo.get_job_model(job_id)
    assert (job.processingStatus, job.statusDetail) == ("spend_cap_reached", "Monthly cap $0.00 reached")
    assert stub.calls == []
    assert repo.job_runs(job_id)[-1].status == "paused"

    repo.update_settings({"spend.monthlyCapUsd": "5"})
    assert repo.resume_spend_capped(datetime.now(UTC).isoformat()) == 1
    assert repo.get_job_model(job_id).processingStatus == "awaiting_generation"
