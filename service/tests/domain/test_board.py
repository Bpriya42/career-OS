"""Board transitions and rejection derivation (plan §7.8, golden cases 7 and 8)."""

import pytest

from career_os.domain.board import CLOSABLE_FROM, MANUAL_TRANSITIONS, can_move, derive_rejection_outcome
from career_os.domain.types import COLUMN_LABEL, COLUMNS


def test_every_column_has_a_label_and_a_transition_entry() -> None:
    assert len(COLUMNS) == 8
    assert set(COLUMN_LABEL) == set(COLUMNS) == set(MANUAL_TRANSITIONS)
    assert all(dst in COLUMNS for dsts in MANUAL_TRANSITIONS.values() for dst in dsts)


@pytest.mark.parametrize(
    ("src", "dst"),
    [
        ("queue", "applied"),
        ("queue", "to_apply"),
        ("applied", "queue"),
        ("interview", "applied"),
        ("queue", "offer"),
        ("to_apply", "offer"),
        ("offer", "applied"),
        ("offer", "screening"),
        ("rejected", "offer"),
        ("removed", "offer"),
    ],
)
def test_disallowed_manual_moves(src, dst) -> None:
    assert not can_move(src, dst)


def test_removed_can_be_restored() -> None:  # FR-18
    assert can_move("removed", "queue") and can_move("removed", "to_apply")


def test_closable_columns_follow_d9() -> None:
    assert CLOSABLE_FROM == ("applied", "screening", "interview", "offer")


@pytest.mark.parametrize(
    ("src", "outcome"),
    [
        ("applied", "rejected_direct"),
        ("screening", "rejected_after_screen"),
        ("interview", "rejected_after_interview"),
        ("offer", "rejected_after_interview"),
    ],
)
def test_golden_7_rejection_outcome_from_source_column(src, outcome) -> None:
    assert can_move(src, "rejected")
    assert derive_rejection_outcome(src) == outcome


@pytest.mark.parametrize("src", ["queue", "to_apply", "rejected", "removed"])
def test_cannot_derive_rejection_from_other_columns(src) -> None:
    with pytest.raises(ValueError, match="cannot reject"):
        derive_rejection_outcome(src)


def test_golden_8_reopened_card_is_rejected_again_with_a_second_outcome() -> None:
    path = [("applied", "rejected"), ("rejected", "screening"), ("screening", "interview")]
    path.append(("interview", "rejected"))
    outcomes = []
    for src, dst in path:
        assert can_move(src, dst), f"{src} → {dst}"
        if dst == "rejected":
            outcomes.append(derive_rejection_outcome(src))
    assert outcomes == ["rejected_direct", "rejected_after_interview"]


def test_offer_transitions_follow_tp_3_3() -> None:
    assert can_move("applied", "offer") and can_move("screening", "offer") and can_move("interview", "offer")
    assert MANUAL_TRANSITIONS["offer"] == ("interview", "rejected")  # reopen or rescinded
