"""Outreach drafting (WP C3): checks in code, one retry, never truncated, traced under group outreach."""

import pytest

from career_os.llm.client import Llm, Subject
from career_os.llm.providers.fake_provider import FakeProvider
from career_os.llm.schemas import OutreachDraft
from career_os.profile import load_profile
from career_os.worker.drafting import DraftRequest, check_draft, draft_message

from .gen_stub import GenStub
from .obs_helpers import make_llm, query

FACT = "Built a retrieval-augmented support assistant in Python and FastAPI that answered 1,200 tickets per week."  # noqa: E501


def req(**kw) -> DraftRequest:
    base = dict(
        kind="connection_note",
        contact_name="Sam Example",
        contact_title="Engineering Manager",
        company="Acme Robotics",
        why_them="In your connections",
        job_title="ML Engineer",
        frame="Short, specific, no ask.",
        char_limit=300,
        facts=[FACT],
        instructions=None,
    )
    return DraftRequest(**(base | kw))


def good(text="I build support assistants in Python. How do you evaluate answers?") -> OutreachDraft:
    return OutreachDraft(text=text, factsUsed=[FACT])


@pytest.fixture
def profile(cfg, rules):
    return load_profile(cfg.profile_dir, rules.lanes, twin_root=cfg.twin_root)


def run(cfg, rules, repo, profile, stub, r=None):
    repo.ensure_default_settings(rules)
    return draft_message(make_llm(repo, rules, stub), profile, r or req(), Subject("contact", 7))


def test_check_draft_unknown_fact_numbers_and_limit() -> None:
    assert check_draft("Hi there", [FACT], 300, [FACT]) == []
    assert any("not one of the supplied" in p for p in check_draft("Hi", [FACT], 300, ["Made up line"]))
    assert any("999" in p for p in check_draft("I handled 999 tickets", [FACT], 300))
    assert any("limit is 10" in p for p in check_draft("x" * 11, [FACT], 10))


def test_passes_first_time_one_call(cfg, rules, repo, profile) -> None:
    stub = GenStub().queue("OutreachDraft", good())
    res = run(cfg, rules, repo, profile, stub)
    assert (res.problems, res.over_limit, stub.count("OutreachDraft")) == ([], False, 1)
    assert res.char_count == len(res.text)


def test_failed_check_retries_exactly_once_with_problems(cfg, rules, repo, profile) -> None:
    bad = OutreachDraft(text="I handled 999 tickets", factsUsed=[FACT])
    stub = GenStub().queue("OutreachDraft", bad, good())
    res = run(cfg, rules, repo, profile, stub)
    assert stub.count("OutreachDraft") == 2 and res.problems == []
    first, second = (kw["user"] for _, kw in stub.calls)
    assert "FAILED THESE CHECKS" not in first and "999" in second.split("FAILED THESE CHECKS")[1]


def test_unknown_fact_is_a_problem_then_retry(cfg, rules, repo, profile) -> None:
    bad = OutreachDraft(text="Hello", factsUsed=["Invented line"])
    stub = GenStub().queue("OutreachDraft", bad, bad)
    res = run(cfg, rules, repo, profile, stub)
    assert stub.count("OutreachDraft") == 2
    assert any("not one of the supplied" in p for p in res.problems)


def test_over_limit_is_flagged_not_truncated(cfg, rules, repo, profile) -> None:
    long = good("word " * 80)
    stub = GenStub().queue("OutreachDraft", long, long)
    res = run(cfg, rules, repo, profile, stub)
    assert res.over_limit and res.text == long.text and res.char_count == len(long.text)
    assert stub.count("OutreachDraft") == 2 and res.problems


def test_trace_rows_share_run_uid_and_carry_prompt_and_subject(cfg, rules, repo, profile) -> None:
    stub = GenStub().queue("OutreachDraft", OutreachDraft(text="I did 999 things", factsUsed=[]), good())
    res = run(cfg, rules, repo, profile, stub)
    rows = query(repo, "SELECT * FROM llm_calls ORDER BY id")
    assert len(rows) == 2
    for r in rows:
        assert (r["prompt_id"], r["settings_group"]) == ("outreach_note", "outreach")
        assert (r["subject_type"], r["subject_id"], r["run_uid"]) == ("contact", 7, res.run_uid)
    assert res.llm_call_id == rows[-1]["id"]


def test_fake_provider_draft_under_300_and_traced(cfg, rules, repo, profile, monkeypatch) -> None:
    monkeypatch.setenv("CAREER_OS_ALLOW_FAKE", "1")
    repo.ensure_default_settings(rules)
    llm = Llm(repo, rules.pricing, repo.settings)
    llm._providers["anthropic"] = FakeProvider()
    res = draft_message(llm, profile, req(), Subject("contact", 1))
    assert 0 < res.char_count <= 300 and res.problems == []
    assert query(repo, "SELECT prompt_id FROM llm_calls")[0]["prompt_id"] == "outreach_note"
