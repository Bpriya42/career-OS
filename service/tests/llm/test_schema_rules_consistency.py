"""The model's choices, the prompt and the arithmetic must read one definition (scoring v2, item 6).

If any of these fail, rules/scoring.json and llm/schemas.py have drifted apart.
"""

from datetime import UTC, datetime
from pathlib import Path
from typing import get_args

import pytest

from career_os.domain.lanes import LaneResult
from career_os.domain.models import Job
from career_os.llm.schemas import FitBuckets, MustHave
from career_os.profile import ProfileSettings
from career_os.prompts.screening import screening_prompt
from career_os.rules import load_rules

SCORING = load_rules(Path(__file__).resolve().parents[3] / "rules").scoring


def choices(field: str) -> set[str]:
    return set(get_args(FitBuckets.model_fields[field].annotation))


@pytest.mark.parametrize(
    ("field", "table"),
    [
        ("centralWork", SCORING.capability.centralWork),
        ("scope", SCORING.capability.scope),
        ("workLane", SCORING.preference.workLane),
        ("titleLane", SCORING.preference.titleLane),
        ("location", SCORING.preference.location),
        ("salary", SCORING.preference.salary),
        ("sponsorship", SCORING.preference.sponsorship),
    ],
)
def test_schema_buckets_match_rules(field, table) -> None:
    assert choices(field) == set(table.buckets)


def test_importance_matches_rules() -> None:
    importance = set(get_args(MustHave.model_fields["importance"].annotation))
    assert importance == set(SCORING.capability.requirements.importanceDescriptions)
    assert set(SCORING.capability.requirements.weights) == importance - {"preferred"}


def test_prompt_carries_every_definition() -> None:
    now = datetime.now(UTC)
    job = Job.model_construct(
        title="ML Engineer",
        company="Acme",
        location="Boston, MA",
        workMode="hybrid",
        salaryMin=None,
        salaryMax=None,
        salaryCurrency=None,
        employmentType="",
        signals="",
        jdText="- Python",
        capturedAt=now,
    )
    settings = ProfileSettings.model_validate(
        {
            "candidateName": "Alex Example",
            "salaryFloorUsd": 90000,
            "salaryTargetUsd": 100000,
            "targetMetros": [],
            "workAuthorization": {"needsSponsorshipNow": False, "needsSponsorshipLater": False, "notes": ""},
        }
    )
    prompt = screening_prompt(job, LaneResult("aiml", None, {}, False), settings, str, SCORING)
    tables = [
        SCORING.capability.centralWork,
        SCORING.capability.scope,
        SCORING.preference.workLane,
        SCORING.preference.titleLane,
        SCORING.preference.location,
        SCORING.preference.salary,
        SCORING.preference.sponsorship,
    ]
    for table in tables:
        for bucket, text in table.descriptions.items():
            assert f"{bucket}: {text}" in prompt
    for text in SCORING.capability.requirements.importanceDescriptions.values():
        assert text in prompt
    assert "Stage 3" not in prompt
