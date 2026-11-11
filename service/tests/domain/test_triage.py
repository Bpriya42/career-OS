"""Discover triage (TP §4.5) and lane_points: table-driven."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from career_os.domain.lanes import classify_lane, lane_points
from career_os.domain.triage import TriageSettings, location_ok, title_excluded, triage
from career_os.rules import load_rules

RULES = load_rules(Path(__file__).resolve().parents[3] / "rules")
NOW = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)
S = TriageSettings(
    titles_exclude=("Senior", "Sr", "Staff", "Principal", "Lead", "Manager", "Director"),
    locations=("United States", "US remote"),
)
HIDE = TriageSettings(titles_exclude=S.titles_exclude, locations=S.locations, above_band="hide")
AGENTIC = "Agentic AI Engineer title · location matches"
FS = "Software Engineer (Full Stack) title · outside your locations"


@pytest.mark.parametrize(
    ("title", "location", "settings", "above", "group", "reason"),
    [
        ("Agentic AI Engineer", "Remote, US", S, False, "worth", AGENTIC),
        ("AI/ML Engineer", "San Francisco, United States", S, False, "worth", None),
        (
            "Data Engineer",
            "Austin, United States",
            S,
            False,
            "worth",
            "Data Engineer title · location matches",
        ),
        ("Software Engineer, Leadership Programs", "United States", S, False, "worth", None),
        ("Machine Learning Engineer", "Remote", S, False, "maybe", "AI/ML Engineer title · location unclear"),
        ("Research Engineer", "", S, False, "maybe", "Research Engineer title · location unclear"),
        ("Backend Engineer, RAG", "US remote", S, False, "maybe", None),
        ("Backend Engineer", "London, UK", S, False, "maybe", FS),
        ("Agentic AI Engineer", "US remote", S, True, "maybe", AGENTIC + " · asks more years than your band"),
        ("Agentic AI Engineer", "US remote", HIDE, True, "skip", None),
        (
            "Machine Learning Engineer",
            "London, UK",
            S,
            False,
            "skip",
            "AI/ML Engineer title · outside your locations",
        ),
        ("Product Designer", "Remote, US", S, False, "skip", "No role lane matches the title"),
        ("Senior Machine Learning Engineer", "US remote", S, False, "skip", "Senior / Staff title"),
        ("Staff Software Engineer", "United States", S, False, "skip", "Senior / Staff title"),
        ("Sr. Software Engineer", "United States", S, False, "skip", "Senior / Staff title"),
        ("LEAD data engineer", "United States", S, False, "skip", "Senior / Staff title"),
    ],
)
def test_triage_table(title, location, settings, above, group, reason) -> None:
    got, why, decision = triage(
        title, location, None, NOW, settings, RULES.lanes, RULES.gates, "lanes.json@abc", above_band=above
    )
    assert got == group
    if reason:
        assert why == reason
    assert decision.kind == "triage" and decision.subject_type == "scan_result"
    assert decision.result_key == group and decision.rule_ref == "lanes.json@abc"


def test_decision_inputs_are_the_documented_ones() -> None:
    posted = datetime(2026, 11, 9, tzinfo=UTC)
    _, _, d = triage("Data Engineer", "United States", posted, NOW, S, RULES.lanes, RULES.gates, "r")
    assert d.inputs["title"] == "Data Engineer" and d.inputs["location"] == "United States"
    assert d.inputs["postedAt"] == posted.isoformat()
    assert d.inputs["settings"] == {
        "titlesExclude": list(S.titles_exclude),
        "locations": ["United States", "US remote"],
        "aboveBand": "label",
    }


def test_whole_word_exclusion() -> None:
    assert title_excluded("Sr Engineer", ("Sr",))
    assert not title_excluded("Leadership Engineer", ("Lead",))
    assert not title_excluded("Engineer", ("",))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", None),
        ("Remote", None),
        ("remote - Anywhere", None),
        ("Remote (USA)", True),
        ("Remote, United States", True),
        ("New York, United States", True),
        ("Berlin, Germany", False),
        ("Remote, Europe", False),
        ("San Francisco, CA", True),
        ("San Francisco, CA | New York City, NY", True),
        ("London, UK | Austin, TX", True),
        ("Austin, Texas", True),
        ("Remote - US", True),
        ("Washington, DC", True),
        ("London, UK", False),
        ("Toronto, ON", False),
        ("Berlin", False),
        ("Toronto, ON, CA", False),
        ("Bengaluru, KA, IN", False),
        ("Toronto, Canada", False),
        ("Tel Aviv, Israel", False),
        ("Wilmington, DE", True),
        ("Austin, TX 78701", True),
        ("Tbilisi, Georgia", False),
        ("Berlin, DE", False),
        ("Tel Aviv, IL", False),
        ("Albuquerque, New Mexico", True),
        ("Indianapolis, IN", True),
        ("Milwaukee, WI", True),
        ("Wilmington, DE", True),
        ("Chicago, IL", True),
    ],
)
def test_location_ok(text, expected) -> None:
    assert location_ok(text, ("United States", "US remote")) is expected


def test_us_city_state_needs_us_configured() -> None:
    assert location_ok("San Francisco, CA", ("Germany",)) is False


def test_triage_us_city_state_is_worth() -> None:  # was skip: "Outside your locations"
    got, why, _ = triage(
        "Machine Learning Engineer", "San Francisco, CA | New York City, NY", None, NOW, S,
        RULES.lanes, RULES.gates, "r",
    )  # fmt: skip
    assert got == "worth" and why.endswith("location matches")


def test_lane_points_matches_classify_lane() -> None:
    pts = lane_points(RULES.lanes, "Full Stack AI Engineer")
    assert pts["fullstackai"] == 3 and pts["swe"] == 1
    assert classify_lane(RULES.lanes, "Full Stack AI Engineer", "").scores == pts


def test_no_control_bytes_in_source() -> None:  # a literal 0x08 once stood in for  in a regex
    src = Path(__file__).resolve().parents[2] / "src"
    bad = [str(f) for f in src.rglob("*.py") if any(b < 32 and b not in (9, 10, 13) for b in f.read_bytes())]
    assert not bad
