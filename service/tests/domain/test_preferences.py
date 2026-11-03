"""Preferences (scoring v2): rated and ordered, never part of capability."""

from pathlib import Path

import pytest

from career_os.domain.preferences import PreferenceInputs, compute_preferences, salary_bucket
from career_os.rules import load_rules

PREF = load_rules(Path(__file__).resolve().parents[3] / "rules").scoring.preference
J = {k: f"why {k}" for k in ("workLane", "titleLane", "logistics", "domainDepth")}


def inputs(**kw) -> PreferenceInputs:
    base = dict(
        work_lane="building_shipping_ai",
        title_lane="exact_target_role",
        location="hybrid_us",
        salary="unlisted",
        sponsorship="unstated",
        ai_signal_count=3,
        justifications=J,
    )
    return PreferenceInputs(**(base | kw))


def rating(summary, key: str) -> str:
    return next(i.rating for i in summary.items if i.key == key)


def test_max_and_score() -> None:
    p = compute_preferences(PREF, inputs())
    assert p.max == 55
    assert p.score == 15 + 15 + 5 + 2 + 2 + 10


def test_generic_software_title_is_acceptable_not_outside() -> None:
    p = compute_preferences(PREF, inputs(title_lane="generic_engineering", ai_signal_count=0))
    assert rating(p, "titleLane") == "Acceptable"
    assert rating(p, "domainDepth") == "Acceptable"
    assert p.outside == []


def test_unlisted_salary_is_unknown_and_below_floor_is_outside() -> None:
    assert rating(compute_preferences(PREF, inputs()), "salary") == "Unknown"
    p = compute_preferences(PREF, inputs(salary="below_floor"))
    assert p.outside == ["salary"]


@pytest.mark.parametrize(
    ("top", "currency", "expected"),
    [
        (None, None, "unlisted"),
        (120_000, "USD", "at_or_above_target"),
        (95_000, None, "between_floor_and_target"),
        (80_000, "USD", "below_floor"),
        (80_000, "CAD", "unlisted"),
    ],
)
def test_salary_bucket_from_structured_salary(top, currency, expected) -> None:
    assert salary_bucket("unlisted", top, currency, 90_000, 100_000) == expected
