import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from career_os.domain.sequences import SentStep, first_step, next_step
from career_os.rules import NetworkingRules

RULES_FILE = Path(__file__).resolve().parents[3] / "rules" / "networking.json"
NET = NetworkingRules.model_validate_json(RULES_FILE.read_text(encoding="utf-8"))
SEQ = NET.defaultSequence
T0 = datetime(2026, 3, 2, 9, 0, tzinfo=UTC)


def test_default_sequence_matches_cam5():
    got = [(s.seqNo, s.kind, s.offsetDays, s.after, s.charLimit, s.ask, s.stopIfNoReply) for s in SEQ]
    assert got == [
        (0, "connection_note", 0, "start", 300, False, False),
        (1, "question", 2, "connected", None, False, False),
        (2, "stay_in_touch", 30, "sent", None, False, False),
        (3, "referral_ask", 0, "job_opens", None, True, False),
        (4, "nudge", 14, "sent", None, False, True),
    ]
    assert NET.limits.model_dump() == {
        "connectionNoteChars": 300,
        "messageChars": 1000,
        "referralAskChars": 1000,
    }
    assert json.loads(RULES_FILE.read_text(encoding="utf-8"))["limits"]["connectionNoteChars"] == 300


def test_first_step():
    p = first_step(SEQ, T0)
    assert (p.seq_no, p.kind, p.due_at, p.char_limit, p.ask) == (0, "connection_note", T0, 300, False)


def test_question_waits_for_connection():
    p = next_step(SEQ, SentStep(0, T0), "note_sent", False)
    assert p.kind == "question" and p.due_at is None and p.waiting_for == "connected"


def test_question_due_two_days_after_when_connected():
    p = next_step(SEQ, SentStep(0, T0), "connected", False)
    assert p.kind == "question" and p.due_at == T0 + timedelta(days=2)


def test_stay_in_touch_30_days():
    p = next_step(SEQ, SentStep(1, T0), "connected", False)
    assert p.kind == "stay_in_touch" and p.due_at == T0 + timedelta(days=30)


def test_referral_ask_waits_for_job():
    p = next_step(SEQ, SentStep(2, T0), "connected", False)
    assert p.kind == "referral_ask" and p.due_at is None and p.waiting_for == "job_opens" and p.ask
    p = next_step(SEQ, SentStep(2, T0), "connected", True)
    assert p.due_at == T0


def test_nudge_14_days_then_end():
    p = next_step(SEQ, SentStep(3, T0), "referral_asked", True)
    assert p.kind == "nudge" and p.due_at == T0 + timedelta(days=14)
    assert next_step(SEQ, SentStep(4, T0), "referral_asked", True) is None


def test_nudge_skipped_after_reply():
    assert next_step(SEQ, SentStep(3, T0), "replied", True) is None
    assert next_step(SEQ, SentStep(3, T0), "warm", True) is None
