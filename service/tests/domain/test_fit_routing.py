"""Routing on capability (scoring v2, plan §7.7) and keyword coverage (§7.9)."""

import pytest

from career_os.domain.capability import CapabilityBreakdown
from career_os.domain.gates import GateReport, GateResult, SoftFlag
from career_os.domain.keywords import KeywordItem, must_have_coverage_pct
from career_os.domain.routing import describe_review, route_after_screening

PASS = GateResult("location", "pass", "us_remote", None, "model")
UNCLEAR = GateResult(
    "work_authorization", "unclear", "no_h1b_sponsorship", "We cannot sponsor H-1B.", "model"
)
FAIL = GateResult(
    "work_authorization", "fail", "no_sponsorship_this_role", "No sponsorship for this role.", "model"
)


def cap(low, high=None, *, insufficient=False, central_unsupported=False) -> CapabilityBreakdown:
    return CapabilityBreakdown(low, low if high is None else high, [], {}, insufficient, central_unsupported)


def route(c, gates=(PASS,), hold=()):
    return route_after_screening(GateReport(list(gates)), c, list(hold), 75, 55)


def test_golden_02_capability_54_removed_low_score() -> None:
    r = route(cap(54))
    assert (r.to, r.reason, r.detail) == ("removed", "low_score", "Capability 54/100 below 55")


def test_range_reaching_the_floor_is_not_removed() -> None:
    r = route(cap(40, 60))
    assert (r.to, r.review_reasons) == ("review", ["score_borderline:40–60"])


def test_golden_03_capability_55_review_stretch() -> None:
    r = route(cap(55))
    assert (r.to, r.review_reasons) == ("review", ["score_borderline:55"])


def test_golden_04_capability_74_review_stretch() -> None:
    assert route(cap(74)).review_reasons == ["score_borderline:74"]


def test_golden_05_capability_75_generates() -> None:
    r = route(cap(75))
    assert (r.to, r.review_reasons, r.score) == ("generate", [], 75)


def test_range_crossing_the_pass_cutoff_reviews() -> None:
    r = route(cap(70, 80))
    assert (r.to, r.review_reasons) == ("review", ["score_borderline:70–80"])


def test_central_work_unsupported_never_generates() -> None:
    r = route(cap(80, central_unsupported=True))
    assert (r.to, r.review_reasons) == ("review", ["central_work_unsupported"])


def test_insufficient_requirements_review_and_are_never_removed() -> None:
    r = route(cap(0, 50, insufficient=True))
    assert (r.to, r.review_reasons) == ("review", ["insufficient_requirements"])


def test_gate_fail_removes_with_exact_text() -> None:
    r = route(None, gates=(PASS, FAIL))
    assert r.to == "removed" and r.reason == "gate_failed"
    assert r.detail == "GATE FAILED: work_authorization — No sponsorship for this role."


def test_unclear_gate_reviews() -> None:
    r = route(cap(88), gates=(PASS, UNCLEAR))
    assert r.review_reasons == ["gate_unclear:work_authorization:We cannot sponsor H-1B."]


def test_hold_flag_reviews() -> None:
    r = route(cap(82), hold=[SoftFlag("salary_below_floor", "Listed max $80,000 < $90,000")])
    assert r.review_reasons == ["hold:salary_below_floor:Listed max $80,000 < $90,000"]


def test_golden_24_low_capability_beats_unclear_gate() -> None:
    r = route(cap(44), gates=(PASS, UNCLEAR))
    assert (r.to, r.reason) == ("removed", "low_score")


def test_reasons_accumulate_in_order() -> None:
    r = route(cap(60), gates=(UNCLEAR,), hold=[SoftFlag("salary_below_floor", "d")])
    assert [x.split(":")[0] for x in r.review_reasons] == ["score_borderline", "gate_unclear", "hold"]


def test_no_capability_without_gate_failure_is_an_error() -> None:
    with pytest.raises(ValueError):
        route(None)


def test_describe_review_reads_the_new_reasons() -> None:
    text = describe_review(
        ["score_borderline:62–70", "insufficient_requirements", "central_work_unsupported"]
    )
    assert text == "capability 62–70; no verifiable JD requirements; central work unsupported"


# ---------- keyword coverage (§7.9) ----------


def kw(keyword, covered, group=None, tier="must"):
    return KeywordItem(keyword, group, tier, covered, None)


def test_or_group_counts_once() -> None:
    items = [kw("PyTorch", False, "g1"), kw("TensorFlow", True, "g1"), kw("Python", True), kw("Go", False)]
    assert must_have_coverage_pct(items) == 67  # 2 of 3 units, half-up


def test_bonus_keywords_are_ignored() -> None:
    assert must_have_coverage_pct([kw("Python", True), kw("Rust", False, tier="bonus")]) == 100


def test_no_must_haves_is_zero() -> None:
    assert must_have_coverage_pct([kw("Rust", True, tier="bonus")]) == 0
