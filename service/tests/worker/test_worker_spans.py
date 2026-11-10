"""Every worker run is a span (TP ADR-0033); the regenerate action leaves F:regenerated (TP ADR-0032)."""

import json

from career_os.worker.generate import run_generation

from . import gen_data as d
from .gen_stub import GenStub
from .obs_helpers import SCREENING, generation_stub, make_llm, new_job, query, screen_and_generate


def events(repo) -> list[tuple[str, str, str]]:
    rows = query(repo, "SELECT source, kind, status FROM pipeline_events ORDER BY id")
    return [(r["source"], r["kind"], r["status"]) for r in rows]


def test_screening_and_generation_are_spans(cfg, rules, repo) -> None:
    repo.ensure_default_settings(rules)
    screen_and_generate(cfg, rules, repo, generation_stub().queue("ScreeningResult", SCREENING))
    assert events(repo) == [
        ("worker", "screening", "started"),
        ("worker", "screening", "ok"),
        ("worker", "generation", "started"),
        ("worker", "generation", "ok"),
    ]
    ok = query(repo, "SELECT * FROM pipeline_events WHERE status = 'ok' AND kind = 'generation'")[0]
    assert ok["subject_type"] == "job" and ok["duration_ms"] is not None
    assert json.loads(ok["detail"])["runUid"] in {
        r["run_uid"] for r in query(repo, "SELECT run_uid FROM pipeline_runs")
    }


def test_a_step_failure_ends_the_span_failed(cfg, rules, repo) -> None:
    repo.ensure_default_settings(rules)
    job_id = new_job(repo)
    repo.set_status(job_id, "awaiting_generation")
    stub = GenStub().queue("research", RuntimeError("boom"))
    run_generation(cfg, rules, repo, job_id, llm=make_llm(repo, rules, stub), compiler=d.fake_compiler())
    assert events(repo)[-1] == ("worker", "generation", "failed")
    detail = json.loads(
        query(repo, "SELECT detail FROM pipeline_events ORDER BY id DESC LIMIT 1")[0]["detail"]
    )
    assert detail["error"] == "RuntimeError" and detail["step"] == "research"


def test_spend_cap_pause_is_a_partial_span(cfg, rules, repo) -> None:
    repo.ensure_default_settings(rules)
    repo.update_settings({"spend.monthlyCapUsd": "0"})
    job_id = new_job(repo)
    repo.set_status(job_id, "awaiting_generation")
    run_generation(cfg, rules, repo, job_id, llm=make_llm(repo, rules, GenStub()), compiler=d.fake_compiler())
    assert events(repo)[-1] == ("worker", "generation", "partial")
    row = query(repo, "SELECT detail FROM pipeline_events ORDER BY id DESC LIMIT 1")[0]
    assert json.loads(row["detail"])["reason"] == "spend_cap"


def test_regenerate_endpoint_records_feedback(client, ready_job) -> None:
    res = client.post(f"/jobs/{ready_job}/regenerate", json={"scope": "section", "section": "EXPERIENCE"})
    assert res.status_code == 200, res.text
    (row,) = query(client.app.state.repo, "SELECT * FROM feedback_events WHERE kind = 'regenerated'")
    assert (row["subject_type"], row["subject_id"]) == ("job", ready_job)
    assert json.loads(row["detail"])["section"] == "EXPERIENCE"
