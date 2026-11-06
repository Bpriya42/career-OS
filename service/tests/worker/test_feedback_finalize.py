"""Finalize records resume_score; a Stage 0 failure records truth_fail with the lines (TP ADR-0032)."""

import json

from career_os.worker.generate import run_generation

from . import gen_data as d
from .gen_stub import GenStub
from .obs_helpers import RESEARCH, make_llm, new_job, query


def feedback(repo, kind: str) -> list[dict]:
    return query(repo, "SELECT * FROM feedback_events WHERE kind = ? ORDER BY id", (kind,))


def generate(cfg, rules, repo, stub: GenStub) -> int:
    repo.ensure_default_settings(rules)
    job_id = new_job(repo)
    repo.set_status(job_id, "awaiting_generation")
    run_generation(cfg, rules, repo, job_id, llm=make_llm(repo, rules, stub), compiler=d.fake_compiler())
    return job_id


def through_kit() -> GenStub:
    return GenStub().queue("research", RESEARCH).queue("KitResult", d.kit())


def test_finalize_records_the_score_with_the_score_call(cfg, rules, repo) -> None:
    stub = through_kit().queue("ResumeResult", d.resume()).queue("AuditResult", d.AUDIT_PASS)
    stub.queue("ScoreResult", d.score())
    job_id = generate(cfg, rules, repo, stub)
    (row,) = feedback(repo, "resume_score")
    job = repo.get_job_model(job_id)
    assert (row["subject_type"], row["subject_id"]) == ("job", job_id)
    detail = json.loads(row["detail"])
    assert detail == {"total": job.resumeScore, "threshold": int(repo.settings()["resume.sendThreshold"])}
    call = query(repo, "SELECT prompt_id, run_uid FROM llm_calls WHERE id = ?", (row["llm_call_id"],))[0]
    assert call["prompt_id"] == "score" and call["run_uid"] == row["run_uid"]
    assert feedback(repo, "truth_fail") == []


def test_truth_failure_records_lines_before_the_fix_and_again_at_the_end(cfg, rules, repo) -> None:
    bad, claims = d.inflated()
    stub = through_kit().queue("ResumeResult", d.resume(bad, claims)).queue("ResumeFix", d.fix(bad, claims))
    job_id = generate(cfg, rules, repo, stub)
    assert repo.get_job_model(job_id).truthfulness == "FAIL"
    first, last = feedback(repo, "truth_fail")
    d1, d2 = json.loads(first["detail"]), json.loads(last["detail"])
    assert d1["final"] is False and d2["final"] is True
    assert "number changed: 1,500" in d1["lines"][0] and d1["lines"] == d2["lines"]
    assert feedback(repo, "resume_score") == []  # no score was reached


def test_a_fixed_truth_failure_records_once(cfg, rules, repo) -> None:
    bad, claims = d.inflated()
    stub = (
        through_kit()
        .queue("ResumeResult", d.resume(bad, claims))
        .queue("ResumeFix", d.fix())
        .queue("AuditResult", d.AUDIT_PASS)
        .queue("ScoreResult", d.score())
    )
    generate(cfg, rules, repo, stub)
    (row,) = feedback(repo, "truth_fail")
    assert json.loads(row["detail"])["final"] is False
    assert len(feedback(repo, "resume_score")) == 1
