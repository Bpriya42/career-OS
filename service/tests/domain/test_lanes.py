"""Golden cases for lane classification, computed from the original getRoleType (plan §7.3)."""

from pathlib import Path

import pytest

from career_os.domain.lanes import classify_lane
from career_os.rules import load_rules

LANES = load_rules(Path(__file__).resolve().parents[3] / "rules").lanes
LABEL = {k: v.label for k, v in LANES.lanes.items()}


@pytest.mark.parametrize(
    ("title", "signals", "primary", "secondary", "defaulted"),
    [
        ("Agentic AI Engineer", "", "Agentic AI Engineer", None, False),
        ("Software Engineer, Agents Platform", "", "Software Engineer (Full Stack)", None, False),
        ("Machine Learning Engineer", "", "AI/ML Engineer", None, False),
        ("Generative AI Engineer", "", "Applied AI / Generative AI Engineer", None, False),
        ("Full Stack AI Engineer", "", "Full Stack AI Engineer", "Software Engineer (Full Stack)", False),
        ("Full-Stack Software Engineer", "", "Software Engineer (Full Stack)", None, False),
        ("Research Engineer, LLM Evaluation", "", "Research Engineer", None, False),
        ("Data Engineer", "", "Data Engineer", None, False),
        ("Applied Scientist", "", "Research Engineer", None, False),
        ("Member of Technical Staff", "", "Agentic AI Engineer", None, True),
        ("Product Designer", "", "Agentic AI Engineer", None, True),
        ("Backend Engineer", "python, rag", "Agentic AI Engineer", "Software Engineer (Full Stack)", False),
        (
            "Software Engineer, Machine Learning",
            "",
            "Software Engineer (Full Stack)",
            "AI/ML Engineer",
            False,
        ),
        ("AI Engineer", "langgraph, multi-agent", "Agentic AI Engineer", None, False),
        ("Platform Engineer", "maintain storage systems", "Agentic AI Engineer", None, False),
        ("Data Platform Engineer", "airflow, etl", "Data Engineer", None, False),
        ("ML Engineer, Applied AI", "", "AI/ML Engineer", "Applied AI / Generative AI Engineer", False),
        ("Frontend Engineer", "", "Software Engineer (Full Stack)", None, False),
    ],
)
def test_golden(title: str, signals: str, primary: str, secondary: str | None, defaulted: bool) -> None:
    r = classify_lane(LANES, title, signals)
    assert LABEL[r.primary] == primary
    assert (LABEL[r.secondary] if r.secondary else None) == secondary
    assert r.defaulted is defaulted
