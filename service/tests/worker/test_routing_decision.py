"""Screening records its routing as a decision (TP ADR-0031, plan WP A5 instrumentation)."""

import json

from career_os.worker.screen import run_screening

from .gen_stub import GenStub
from .obs_helpers import SCREENING, make_llm, new_job, query


def decisions(repo) -> list[dict]:
    return query(repo, "SELECT * FROM decision_log WHERE kind = 'routing' ORDER BY id")


def test_routing_after_the_model_is_recorded_with_inputs_and_rule_ref(cfg, rules, repo) -> None:
    repo.ensure_default_settings(rules)
    job_id = new_job(repo)
    run_screening(
        cfg, rules, repo, job_id, llm=make_llm(repo, rules, GenStub().queue("ScreeningResult", SCREENING))
    )
    (row,) = decisions(repo)
    assert (row["subject_type"], row["subject_id"], row["result_key"]) == ("job", job_id, "generate")
    assert row["rule_ref"].startswith("scoring.json@")
    assert json.loads(row["result"]) == {"to": "generate", "reason": None}
    inputs = json.loads(row["inputs"])
    assert set(inputs) == {"fitTotal", "fitHigh", "gates", "passCutoff", "reviewBandFloor"}
    job = repo.get_job_model(job_id)
    assert (inputs["fitTotal"], inputs["fitHigh"]) == (job.fitTotal, job.fitHigh)
    assert inputs["passCutoff"] == int(repo.settings()["fit.passCutoff"])
    assert inputs["gates"]["seniority_title"] == "pass"


def test_routing_by_the_title_gate_is_recorded_without_a_model_call(cfg, rules, repo) -> None:
    repo.ensure_default_settings(rules)
    job_id = new_job(repo, title="Staff ML Engineer")
    stub = GenStub()
    run_screening(cfg, rules, repo, job_id, llm=make_llm(repo, rules, stub))
    assert stub.calls == []
    (row,) = decisions(repo)
    assert row["result_key"] == "removed" and json.loads(row["result"])["reason"] == "gate_failed"
    assert json.loads(row["inputs"])["fitTotal"] is None
