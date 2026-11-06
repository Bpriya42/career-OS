"""The fake provider (TP ADR-0036): env-gated, static fixtures, and a full run through the real pipeline."""

from datetime import UTC, datetime

import pytest
from worker import gen_data as d

from career_os.db.connection import connect
from career_os.domain.models import JobDraft
from career_os.domain.settings import GROUPS
from career_os.llm.client import ApiKeyMissing, Llm
from career_os.llm.providers.fake_provider import FakeProvider
from career_os.llm.schemas import AuditResult
from career_os.worker.generate import run_generation
from career_os.worker.screen import run_screening


def test_refuses_without_the_env_flag(monkeypatch) -> None:
    monkeypatch.delenv("CAREER_OS_ALLOW_FAKE", raising=False)
    with pytest.raises(ApiKeyMissing, match="only for tests"):
        FakeProvider()


def test_returns_fixtures_with_fixed_usage(monkeypatch) -> None:
    monkeypatch.setenv("CAREER_OS_ALLOW_FAKE", "1")
    p = FakeProvider()
    out, usage, stop = p.structured(
        model="fake", effort="low", system_text="s", user="u", schema=AuditResult, max_tokens=10
    )
    assert out.verdict == "PASS" and (usage.input_tokens, usage.output_tokens, stop) == (
        1000,
        200,
        "end_turn",
    )
    research, _, _ = p.research(model="fake", effort="low", user="u")
    assert research.text.startswith("Acme Robotics") and research.citations[0][1].startswith("https://")


def test_screening_and_generation_with_the_fake_provider(cfg, rules, repo, monkeypatch) -> None:
    monkeypatch.setenv("CAREER_OS_ALLOW_FAKE", "1")
    repo.ensure_default_settings(rules)
    repo.update_settings(
        {
            f"{k}.{g}": v
            for g in GROUPS
            for k, v in (("provider", "fake"), ("model", "fake"), ("effort", "low"))
        }
    )
    draft = JobDraft.model_validate(
        {
            "title": "Machine Learning Engineer, New Grad",
            "company": "Acme Robotics",
            "jdText": d.JD,
            "source": "manual",
        }
    )
    job_id = repo.insert_job(draft, datetime.now(UTC).isoformat())
    llm = Llm(repo, rules.pricing, repo.settings)

    run_screening(cfg, rules, repo, job_id, llm=llm)
    assert repo.get_job_model(job_id).processingStatus == "awaiting_generation"
    run_generation(cfg, rules, repo, job_id, llm=llm, compiler=d.fake_compiler())
    assert repo.get_job_model(job_id).processingStatus == "ready"

    with connect(repo.db_path) as c:
        rows = [dict(r) for r in c.execute("SELECT * FROM llm_calls ORDER BY id")]
        runs = {r["id"]: r["run_uid"] for r in c.execute("SELECT id, run_uid FROM pipeline_runs")}
    by_run: dict[str, list[str]] = {}
    for r in rows:
        assert r["status"] == "ok" and r["provider"] == "fake" and r["cost_usd"] == 0
        by_run.setdefault(r["run_uid"], []).append(r["prompt_id"])
    assert sorted(by_run) == sorted(u for u in runs.values() if u)  # one uid per run, all stored on the run
    assert sorted(by_run.values(), key=len) == [
        ["screening"],
        ["research", "kit", "resume", "audit", "score"],
    ]
