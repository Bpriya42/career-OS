"""Gates, proof rule and soft flags: every row of the plan §6.2.1 tables, §6.2.2 and §6.2.3."""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from career_os.domain.gates import (
    GateReport,
    GateResult,
    SoftFlag,
    apply_proof_rule,
    code_soft_flags,
    experience_outcome,
    holds,
    map_category,
    seniority_title_gate,
    start_date_flag,
    strictest,
)
from career_os.domain.models import JobDraft
from career_os.rules import load_rules

GATES = load_rules(Path(__file__).resolve().parents[3] / "rules").gates
NOW = datetime(2026, 11, 3, 12, 0, tzinfo=UTC)


# ---------- seniority title (§6.2.1) ----------


@pytest.mark.parametrize(
    ("title", "outcome", "flagged"),
    [
        ("Senior Software Engineer", "unclear", False),
        ("Sr. ML Engineer", "unclear", False),
        ("Staff AI Engineer", "fail", False),
        ("Senior Staff Engineer", "fail", False),
        ("Tech Lead, Platform", "unclear", False),
        ("Engineering Manager", "fail", False),
        ("Head of Applied AI", "fail", False),
        ("Member of Technical Staff", "pass", False),
        ("Senior Member of Technical Staff", "unclear", False),
        ("Leadership Development Engineer", "pass", False),
        ("Software Engineer III", "pass", True),
        ("Software Engineer II", "pass", False),
        ("Machine Learning Engineer, New Grad", "pass", False),
    ],
)
def test_seniority_title_table(title: str, outcome: str, flagged: bool) -> None:
    g, flags = seniority_title_gate(GATES, title)
    assert g.outcome == outcome
    assert g.decided_by == "code"
    assert [f.kind for f in flags] == (["level_above_entry"] if flagged else [])
    if outcome != "pass":
        assert g.evidence_line == title


@pytest.mark.parametrize("title", ["Principal Engineer", "Director of AI", "VP Engineering"])
def test_seniority_other_terms_fail(title: str) -> None:
    assert seniority_title_gate(GATES, title)[0].outcome == "fail"


@pytest.mark.parametrize(("title", "term"), [("Snr Data Engineer", "snr"), ("Lead ML Engineer", "lead")])
def test_senior_and_lead_titles_are_held_for_review(title: str, term: str) -> None:
    g, _ = seniority_title_gate(GATES, title)
    assert (g.outcome, g.category, g.decided_by) == ("unclear", f"title_review:{term}", "code")


@pytest.mark.parametrize(
    "title", ["Staffing Platform Engineer", "Leader Election Engineer", "Seniority Analyst"]
)
def test_seniority_is_whole_word(title: str) -> None:
    assert seniority_title_gate(GATES, title)[0].outcome == "pass"


def test_member_of_technical_staff_notes_the_exception() -> None:
    g, _ = seniority_title_gate(GATES, "Member of Technical Staff")
    assert g.note == "title exception"


# ---------- location (§6.2.1) ----------


@pytest.mark.parametrize(
    ("category", "outcome"),
    [
        ("us_onsite", "pass"),
        ("us_hybrid", "pass"),
        ("us_remote", "pass"),
        ("remote_includes_us", "pass"),
        ("us_state_restricted", "pass"),
        ("silent", "pass"),
        ("us_listed_conflicting_signals", "unclear"),
        ("multi_country_unclear", "unclear"),
        ("outside_us", "fail"),
        ("remote_non_us_only", "fail"),
    ],
)
def test_location_table(category: str, outcome: str) -> None:
    assert map_category(GATES, "location", category) == outcome


# ---------- work authorization (§6.2.1) ----------


@pytest.mark.parametrize(
    ("category", "outcome"),
    [
        ("silent", "pass"),
        ("authorized_to_work_only", "pass"),
        ("sponsorship_available", "pass"),
        ("no_h1b_sponsorship", "unclear"),
        ("sponsorship_case_by_case", "unclear"),
        ("no_sponsorship_this_role", "fail"),
        ("no_sponsorship_now_or_future", "fail"),
        ("us_citizenship_required", "fail"),
        ("security_clearance_required", "fail"),
        ("itar_us_person_required", "fail"),
        ("green_card_required", "fail"),
    ],
)
def test_work_authorization_table(category: str, outcome: str) -> None:
    assert map_category(GATES, "work_authorization", category) == outcome


def test_unknown_category_is_unclear() -> None:
    assert map_category(GATES, "work_authorization", "something_new") == "unclear"
    assert map_category(GATES, "location", "mars") == "unclear"


def test_strictest() -> None:
    assert strictest("pass", "unclear") == "unclear"
    assert strictest("fail", "unclear") == "fail"
    assert strictest("pass", "pass") == "pass"


# ---------- experience (§6.2.1) ----------


def reading(min_years, hard=True, internships=False, alt=False, ambiguous=False):
    return SimpleNamespace(
        minYears=min_years,
        isHardMinimum=hard,
        includesInternships=internships,
        alternativeMet=alt,
        ambiguous=ambiguous,
        evidenceLine=None,
    )


@pytest.mark.parametrize(
    ("label", "e", "entry", "outcome"),
    [
        ("2+ years of experience", reading(2), False, "pass"),
        ("3–5 years of experience", reading(3), False, "pass"),
        ("4+ years of professional experience", reading(4), False, "fail"),
        ("5+ years preferred", reading(5, hard=False), False, "pass"),
        ("4+ years, or an MS and 2+ years", reading(4, alt=True), False, "pass"),
        ("4+ years including internships", reading(4, internships=True), False, "pass"),
        ("Experienced engineer, title Software Engineer", reading(None, ambiguous=True), False, "unclear"),
        ("Experienced engineer, title New Grad", reading(None, ambiguous=True), True, "pass"),
    ],
)
def test_experience_table(label: str, e, entry: bool, outcome: str) -> None:
    assert experience_outcome(GATES, e, entry)[0] == outcome, label


def test_experience_categories() -> None:
    assert experience_outcome(GATES, reading(4), False) == ("fail", "years_4_hard")
    assert experience_outcome(GATES, reading(2), False) == ("pass", "years_2")
    assert experience_outcome(GATES, reading(None), False) == ("pass", "silent")


# ---------- proof rule (§6.2.2) ----------

JD = """About us
Acme Robotics builds warehouse robots.

Requirements
• We do not offer sponsorship for this role.
• **Location:** Toronto, ON
- We are unable to sponsor H-1B visas.
"""


def model_gate(outcome: str, line: str | None, gate: str = "work_authorization") -> GateResult:
    return GateResult(gate, outcome, "cat", line, "model")  # type: ignore[arg-type]


def test_fail_with_found_quote_stays_fail() -> None:
    g, flag = apply_proof_rule(model_gate("fail", "We do not offer sponsorship for this role."), JD)
    assert g.outcome == "fail" and flag is None


def test_found_quote_survives_bullets_markdown_and_curly_quotes() -> None:
    g, _ = apply_proof_rule(model_gate("fail", "Location: Toronto, ON", "location"), JD)
    assert g.outcome == "fail"
    g, _ = apply_proof_rule(model_gate("unclear", "we are unable to sponsor H‑1B visas."), JD)
    # A non-breaking hyphen is not normalised to "-": the line is not found, so unclear drops to pass.
    assert g.outcome == "pass"


def test_fail_without_found_quote_becomes_unclear() -> None:
    g, flag = apply_proof_rule(model_gate("fail", "Must not require sponsorship now or in the future."), JD)
    assert g.outcome == "unclear" and flag is None
    assert "downgraded" in g.note


def test_fail_with_no_quote_becomes_unclear() -> None:
    g, _ = apply_proof_rule(model_gate("fail", None), JD)
    assert g.outcome == "unclear"


def test_unclear_with_found_quote_stays_unclear() -> None:
    g, flag = apply_proof_rule(model_gate("unclear", "We are unable to sponsor H-1B visas."), JD)
    assert g.outcome == "unclear" and flag is None


def test_unclear_without_quote_becomes_pass_with_flag() -> None:
    g, flag = apply_proof_rule(model_gate("unclear", None), JD)
    assert g.outcome == "pass" and g.evidence_line is None
    assert flag is not None and flag.kind == "gate_quote_unverified"


def test_unclear_with_invented_quote_becomes_pass_with_flag() -> None:
    g, flag = apply_proof_rule(model_gate("unclear", "Sponsorship considered case by case."), JD)
    assert g.outcome == "pass" and flag is not None and flag.kind == "gate_quote_unverified"


def test_pass_and_code_gates_are_untouched() -> None:
    p = model_gate("pass", None)
    assert apply_proof_rule(p, JD) == (p, None)
    code = GateResult("seniority_title", "fail", "title_match:senior", "Senior Engineer", "code")
    assert apply_proof_rule(code, "") == (code, None)


def test_empty_jd_never_proves_anything() -> None:
    g, _ = apply_proof_rule(model_gate("fail", "We do not offer sponsorship for this role."), "")
    assert g.outcome == "unclear"


def test_report_failed_and_unclear() -> None:
    a = GateResult("location", "pass", "us_remote", None, "model")
    b = GateResult("work_authorization", "unclear", "no_h1b_sponsorship", "x", "model")
    c = GateResult("experience_required", "fail", "years_5_hard", "y", "model")
    assert GateReport([a, b]).failed is None
    assert GateReport([a, b]).unclear == [b]
    assert GateReport([a, b, c]).failed == c


# ---------- soft flags (§6.2.3) ----------


def draft(**kw) -> JobDraft:
    return JobDraft.model_validate(
        {"title": "ML Engineer", "company": "Acme Robotics", "source": "manual"} | kw
    )


def kinds(flags: list[SoftFlag]) -> list[str]:
    return [f.kind for f in flags]


def test_salary_below_floor_from_structured_salary() -> None:
    flags = code_soft_flags(GATES, draft(salaryMin=70000, salaryMax=80000), 90000, NOW)
    assert kinds(flags) == ["salary_below_floor"]
    assert flags[0].detail == "Listed max $80,000 < $90,000"


def test_salary_at_floor_and_non_usd_are_not_flagged() -> None:
    assert code_soft_flags(GATES, draft(salaryMax=90000), 90000, NOW) == []
    assert code_soft_flags(GATES, draft(salaryMax=80000, salaryCurrency="CAD"), 90000, NOW) == []
    assert code_soft_flags(GATES, draft(), 90000, NOW) == []


def test_salary_min_only_is_used() -> None:
    assert kinds(code_soft_flags(GATES, draft(salaryMin=60000), 90000, NOW)) == ["salary_below_floor"]


@pytest.mark.parametrize("etype", ["Contract", "Part-time", "part time", "Unpaid internship", "Temporary"])
def test_employment_type_flag(etype: str) -> None:
    assert kinds(code_soft_flags(GATES, draft(employmentType=etype), 90000, NOW)) == [
        "contract_part_time_unpaid"
    ]


def test_full_time_is_not_flagged() -> None:
    assert code_soft_flags(GATES, draft(employmentType="Full-time"), 90000, NOW) == []


def test_posting_stale_after_30_days() -> None:
    assert code_soft_flags(GATES, draft(postedAt=NOW - timedelta(days=30)), 90000, NOW) == []
    flags = code_soft_flags(GATES, draft(postedAt=NOW - timedelta(days=31)), 90000, NOW)
    assert kinds(flags) == ["posting_stale"] and flags[0].detail == "Posted 31 days ago"


def test_start_date_conflict() -> None:
    flag = start_date_flag(date(2026, 12, 1), date(2027, 1, 4))
    assert flag is not None and flag.kind == "start_date_conflict"
    assert flag.detail == "JD start Dec 01, 2026; available from Jan 04, 2027"
    assert start_date_flag(date(2027, 1, 4), date(2027, 1, 4)) is None
    assert start_date_flag(None, date(2027, 1, 4)) is None
    assert start_date_flag(date(2026, 12, 1), None) is None


def test_only_salary_below_floor_holds() -> None:
    flags = [
        SoftFlag(k, "")
        for k in (
            "salary_below_floor",
            "posting_stale",
            "contract_part_time_unpaid",
            "single_person_ai_team",
            "research_only",
            "level_above_entry",
            "start_date_conflict",
            "gate_quote_unverified",
        )
    ]
    assert kinds(holds(GATES, flags)) == ["salary_below_floor"]
