"""Every model call the pipeline makes leaves one traced llm_calls row (TP ADR-0029, plan WP A5)."""

import pytest

from .gen_stub import GenStub
from .obs_helpers import SCREENING, generation_stub, query, screen_and_generate


@pytest.fixture
def stub_all() -> GenStub:
    stub = generation_stub()
    stub.queue("ScreeningResult", SCREENING)
    return stub


def test_one_row_per_provider_call_with_prompt_and_run(cfg, rules, repo, stub_all) -> None:
    repo.ensure_default_settings(rules)
    job_id = screen_and_generate(cfg, rules, repo, stub_all)
    assert repo.get_job_model(job_id).processingStatus == "ready"
    rows = query(repo, "SELECT * FROM llm_calls ORDER BY id")
    assert len(rows) == len(stub_all.calls) == 6
    for r in rows:
        assert r["prompt_id"] and r["prompt_version"] and r["run_uid"]
        assert r["prompt_version"] != "legacy" and r["status"] == "ok" and r["payload_path"]
        assert (r["subject_type"], r["subject_id"]) == ("job", job_id)
    assert [r["prompt_id"] for r in rows] == ["screening", "research", "kit", "resume", "audit", "score"]
    assert [r["settings_group"] for r in rows] == ["screening", "research", "kit", "resume", "audit", "audit"]
    # screening is one run, generation another; each run row stores its own uid
    runs = {r["id"]: r["run_uid"] for r in query(repo, "SELECT id, run_uid FROM pipeline_runs")}
    assert {r["run_uid"] for r in rows} == set(runs.values()) and len(set(runs.values())) == 2
    assert all(r["run_id"] in runs for r in rows)
    # the opened profile files are stored on the calls that read them
    assert all(r["twin_hashes"] for r in rows if r["prompt_id"] != "research")
