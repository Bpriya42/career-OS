"""Step states (TP 4.3): one test per row of the rule table, plus skippable Reach and a tier B job."""

from career_os.domain.steps import StepFacts, steps

APPLIED_AT = "2026-10-01T12:00:00+00:00"


def facts(**kw) -> StepFacts:
    base = {
        "column": "queue",
        "processing_status": "awaiting_screening",
        "resume_score": None,
        "threshold": 85,
        "tier": None,
        "base_resume_path": None,
        "applied_at": None,
    }
    return StepFacts(**(base | kw))


def test_decide_is_now_for_a_fresh_queue_card() -> None:
    s, nxt = steps(facts())
    assert s == {"decide": "now", "prepare": "todo", "reach": "todo", "apply": "todo", "followup": "todo"}
    assert nxt == "decide"


def test_decide_done_when_the_card_left_the_queue() -> None:
    s, _ = steps(facts(column="removed", processing_status="none"))
    assert s["decide"] == "done"


def test_decide_done_when_generation_was_approved() -> None:
    for status in ("awaiting_generation", "generating", "ready", "needs_attention"):
        s, _ = steps(facts(processing_status=status))
        assert s["decide"] == "done", status
    s, _ = steps(facts(processing_status="needs_review"))
    assert s["decide"] == "now"


def test_prepare_is_now_while_the_resume_is_being_built() -> None:
    s, nxt = steps(facts(processing_status="generating"))
    assert (s["decide"], s["prepare"], s["apply"]) == ("done", "now", "todo")
    assert nxt == "prepare"


def test_prepare_done_needs_ready_and_a_score_at_the_threshold() -> None:
    s, _ = steps(facts(column="to_apply", processing_status="ready", resume_score=84))
    assert s["prepare"] == "now"
    s, _ = steps(facts(column="to_apply", processing_status="ready", resume_score=85))
    assert s["prepare"] == "done"


def test_reach_is_skippable_so_apply_is_now_while_reach_is_now() -> None:
    s, nxt = steps(facts(column="to_apply", processing_status="ready", resume_score=90))
    assert (s["prepare"], s["reach"], s["apply"], s["followup"]) == ("done", "now", "now", "todo")
    assert nxt == "reach"


def test_reach_done_leaves_apply_as_the_next_step() -> None:
    s, nxt = steps(facts(column="to_apply", processing_status="ready", resume_score=90, reach_sent=True))
    assert (s["reach"], s["apply"]) == ("done", "now")
    assert nxt == "apply"


def test_apply_done_needs_a_stage_event_into_applied() -> None:
    s, _ = steps(facts(column="applied", processing_status="none", applied_at=APPLIED_AT))
    assert (s["apply"], s["followup"]) == ("done", "now")
    s, _ = steps(facts(column="applied", processing_status="none", applied_at=None))
    assert s["apply"] == "now"


def test_followup_done_from_screening_and_when_closed() -> None:
    for col in ("screening", "interview", "offer", "rejected"):
        s, nxt = steps(facts(column=col, processing_status="none", applied_at=APPLIED_AT))
        assert s["followup"] == "done" and nxt == "followup", col
    s, _ = steps(facts(column="applied", applied_at=APPLIED_AT, followup_closed=True))
    assert s["followup"] == "done"


def test_tier_b_job_with_a_base_resume_has_prepare_done_without_a_ready_resume() -> None:
    s, nxt = steps(
        facts(column="to_apply", processing_status="none", tier="B", base_resume_path="resume/base.tex")
    )
    assert s["prepare"] == "done" and nxt == "reach"
    s, _ = steps(facts(column="to_apply", processing_status="none", tier="B", base_resume_path=None))
    assert s["prepare"] == "now"


def test_next_step_is_followup_when_everything_is_done() -> None:
    s, nxt = steps(
        facts(column="screening", processing_status="none", applied_at=APPLIED_AT, reach_sent=True)
    )
    assert set(s.values()) == {"done"} and nxt == "followup"
