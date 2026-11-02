"""Stem/slug (plan §7.10) and JobDraft validation (§7.2)."""

from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from career_os.domain.models import JobDraft, JobPatch
from career_os.domain.slug import slug, stem_for


def test_slug_collapses_punctuation_and_trims() -> None:
    assert slug("  Machine Learning Engineer, New Grad (2027)!") == "Machine_Learning_Engineer_New_Grad_2027"
    assert slug("") == ""


def test_stem_uses_the_utc_date() -> None:
    late_pacific = datetime(2026, 10, 29, 20, 30, tzinfo=timezone(timedelta(hours=-7)))
    assert stem_for(late_pacific, "Acme Robotics", "ML Engineer") == "20261030_Acme_Robotics_ML_Engineer"
    assert stem_for(datetime(2026, 1, 2, tzinfo=UTC), "Globex Labs", "AI/ML Eng.") == (
        "20260102_Globex_Labs_AI_ML_Eng"
    )


def test_draft_strips_and_requires_title_and_company() -> None:
    d = JobDraft(title="  ML Engineer ", company=" Acme Robotics", source="manual")
    assert (d.title, d.company, d.workMode, d.url) == ("ML Engineer", "Acme Robotics", "unknown", None)
    with pytest.raises(ValidationError):
        JobDraft(title="", company="Acme Robotics", source="manual")
    with pytest.raises(ValidationError):
        JobDraft(title="ML Engineer", company="Acme Robotics", source="somewhere")


def test_draft_rejects_bad_salary_and_currency() -> None:
    with pytest.raises(ValidationError):
        JobDraft(title="t", company="c", source="manual", salaryMin=0)
    with pytest.raises(ValidationError):
        JobDraft(title="t", company="c", source="manual", salaryCurrency="US")


def test_patch_only_carries_what_was_sent() -> None:
    p = JobPatch.model_validate({"notes": "asked a friend", "location": " Remote "})
    assert p.model_dump(exclude_unset=True) == {"notes": "asked a friend", "location": "Remote"}
