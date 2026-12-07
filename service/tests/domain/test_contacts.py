import pytest

from career_os.domain.contacts import TRANSITIONS, after_step_sent, can_change

ALL = list(TRANSITIONS)


def test_all_pairs_follow_table():
    for src in ALL:
        for dst in ALL:
            assert can_change(src, dst) == (dst in TRANSITIONS[src])


@pytest.mark.parametrize(
    "src,dst",
    [
        ("later", "ready"),
        ("ready", "note_sent"),
        ("note_sent", "connected"),
        ("connected", "replied"),
        ("replied", "warm"),
        ("warm", "referral_asked"),
        ("referral_asked", "referred"),
    ],
)
def test_happy_path(src, dst):
    assert can_change(src, dst)


def test_illegal_and_terminal():
    assert not can_change("later", "connected")
    assert not can_change("referred", "later")
    assert not can_change("ready", "ready")
    assert TRANSITIONS["referred"] == set()


def test_after_step_sent():
    assert after_step_sent("ready", "connection_note") == "note_sent"
    assert after_step_sent("note_sent", "connection_note") == "note_sent"
    assert after_step_sent("connected", "referral_ask") == "referral_asked"
    assert after_step_sent("replied", "referral_ask") == "referral_asked"
    assert after_step_sent("later", "referral_ask") == "later"  # not reachable: unchanged
    assert after_step_sent("connected", "question") == "connected"
    assert after_step_sent("referral_asked", "referral_ask") == "referral_asked"
