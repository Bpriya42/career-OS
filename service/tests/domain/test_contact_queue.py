from datetime import UTC, datetime, timedelta

import pytest

from career_os.domain.contact_queue import QueueCandidate, rank
from career_os.rules import rule_ref

NOW = datetime(2026, 3, 2, 9, 0, tzinfo=UTC)


def cand(key, kind, for_type="campaign", due=0, open_job=False, **kw):
    return QueueCandidate(
        key=key,
        contact_id=int(key.split(":")[1]),
        name="Alex Example",
        company="Example Co",
        for_type=for_type,
        for_id=1,
        for_label="x",
        kind=kind,
        due_at=NOW + timedelta(hours=due),
        company_has_open_job=open_job,
        **kw,
    )


def test_priority_order_and_decisions(rules):
    ref = rule_ref(rules, "networking.json")
    rows = [
        cand("step:1", "nudge", "job"),
        cand("step:2", "question"),
        cand("step:3", "question", "job"),
        cand("reply:4", "reply", "job"),
        cand("step:5", "referral_ask", "job", open_job=True),
        cand("step:6", "referral_ask", "job", open_job=False),
    ]
    out, decisions = rank(rows, NOW, 0, 10, rule_ref=ref)
    assert [r.key for r in out] == ["step:5", "reply:4", "step:3", "step:6", "step:2", "step:1"]
    assert [r.rank for r in out] == [1, 2, 3, 4, 5, 6]
    assert [d.result["score"] for d in decisions] == [100, 80, 60, 60, 40, 20]
    assert [d.result_key for d in decisions] == [f"rank:{n}" for n in range(1, 7)]
    d = decisions[0]
    assert d.kind == "contact_queue_rank" and d.subject_type == "contact" and d.subject_id == 5
    assert d.rule_ref == ref and d.rule_ref.startswith("networking.json@")
    assert all(x.rule_ref == ref for x in decisions)
    assert d.inputs["key"] == "step:5" and d.inputs["companyHasOpenJob"] is True
    assert d.inputs["capUsed"] == 0 and d.inputs["cap"] == 10
    assert d.result["category"] == "referral_open_job"
    assert out[0].due == "Referral ask" and out[1].due == "Reply waiting"


def test_ties_by_due_ascending_then_key(rules):
    rows = [
        cand("step:2", "question", due=5),
        cand("step:1", "question", due=1),
        cand("step:3", "question", due=1),
    ]
    out, _ = rank(rows, NOW, 0, 10, rule_ref=rule_ref(rules, "networking.json"))
    assert [r.key for r in out] == ["step:1", "step:3", "step:2"]


def test_daily_cap_turns_notes_into_open_tomorrow(rules):
    rows = [cand(f"step:{i}", "connection_note", due=i) for i in range(1, 4)]
    out, decisions = rank(rows, NOW, 1, 2, rule_ref=rule_ref(rules, "networking.json"))
    assert [r.due for r in out] == ["Connection note", "Tomorrow (daily cap)", "Tomorrow (daily cap)"]
    assert [r.action for r in out] == ["open", "open", "open"]
    assert [d.result["capped"] for d in decisions] == [False, True, True]
    assert decisions[1].inputs["capUsed"] == 1


def test_job_row_without_contact_finds_and_drafts(rules):
    c = QueueCandidate(
        "job:9",
        None,
        "Hiring manager",
        "Example Co",
        "job",
        9,
        "AI Engineer",
        "connection_note",
        due_at=NOW,
        needs_contact=True,
    )
    out, decisions = rank([c], NOW, 0, 5, rule_ref=rule_ref(rules, "networking.json"))
    assert out[0].action == "find_and_draft" and decisions[0].subject_id is None


def test_empty(rules):
    assert rank([], NOW, 0, 5, rule_ref=rule_ref(rules, "networking.json")) == ([], [])


def test_rule_ref_is_required():
    with pytest.raises(TypeError):
        rank([], NOW, 0, 5)
