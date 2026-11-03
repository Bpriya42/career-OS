"""Fit arithmetic (plan §7.5), routing (§7.7) and keyword coverage (§7.9)."""

from pathlib import Path

import pytest

from career_os.domain.fit import FitInputs, MustHaveCounts, compute_fit, round_half_up
from career_os.domain.gates import GateReport, GateResult, SoftFlag
from career_os.domain.keywords import KeywordItem, must_have_coverage_pct
from career_os.domain.routing import route_after_screening
from career_os.rules import load_rules

FIT = load_rules(Path(__file__).resolve().parents[3] / "rules").scoring.fit
J = {
    k: f"why {k}"
    for k in ("capability", "responsibilities", "titleLane", "seniorityYoe", "logistics", "domainDepth")
}


def inputs(counts=(5, 2, 1, 0), **kw) -> FitInputs:
    base = dict(
        must_haves=MustHaveCounts(*counts),
        responsibilities="building_shipping_ai",
        title_lane="exact_target_role",
        seniority_yoe="new_grad_0_2",
        location="hybrid_us",
        salary="at_or_above_target",
        sponsorship="unstated",
        ai_signal_count=4,
        justifications=J,
    )
    return FitInputs(**(base | kw))


def points(b, key: str) -> int:
    return next(c.points for c in b.criteria if c.key == key)


def test_worked_example_is_90() -> None:
    """Plan §17.2: 30 × (5 + 0.5 × 2) / 8 = 22.5 → 23, logistics 12, total 90."""
    b = compute_fit(FIT, inputs())
    assert points(b, "capability") == 23
    assert points(b, "logistics") == 12
    assert b.total == 90
    assert [c.max for c in b.criteria] == [30, 15, 15, 15, 15, 10]
    assert b.criteria[0].justification == "why capability"


def test_round_half_up_not_bankers() -> None:
    assert round_half_up(22.5) == 23
    assert round_half_up(2.5) == 3  # round(2.5) == 2
    assert round_half_up(22.49) == 22


def test_missing_caps_capability_at_20() -> None:
    assert points(compute_fit(FIT, inputs((9, 0, 0, 1))), "capability") == 20  # 27 → capped
    assert points(compute_fit(FIT, inputs((2, 0, 0, 1))), "capability") == 20  # 20 → unchanged
    assert points(compute_fit(FIT, inputs((1, 0, 1, 1))), "capability") == 10  # below the cap


def test_no_must_haves_scores_zero_capability() -> None:
    assert points(compute_fit(FIT, inputs((0, 0, 0, 0))), "capability") == 0


def test_logistics_capped_at_15() -> None:
    b = compute_fit(
        FIT,
        inputs(
            location="remote_us_or_target_metro",
            salary="at_or_above_target",
            sponsorship="available_or_routine",
        ),
    )
    assert points(b, "logistics") == 15


@pytest.mark.parametrize(("signals", "pts"), [(0, 1), (1, 4), (2, 7), (3, 10), (9, 10)])
def test_domain_depth_by_signals(signals: int, pts: int) -> None:
    assert points(compute_fit(FIT, inputs(ai_signal_count=signals)), "domainDepth") == pts


# ---------- routing (§7.7) ----------

PASS = GateResult("location", "pass", "us_remote", None, "model")
UNCLEAR = GateResult(
    "work_authorization", "unclear", "no_h1b_sponsorship", "We cannot sponsor H-1B.", "model"
)
FAIL = GateResult(
    "work_authorization", "fail", "no_sponsorship_this_role", "No sponsorship for this role.", "model"
)


def route(fit, gates=(PASS,), hold=()):
    return route_after_screening(GateReport(list(gates)), fit, list(hold), 60, 50)


def test_golden_02_fit_49_removed_low_score() -> None:
    r = route(49)
    assert (r.to, r.reason, r.detail) == ("removed", "low_score", "Fit 49/100 below 50")


def test_golden_03_fit_50_review_borderline() -> None:
    r = route(50)
    assert (r.to, r.review_reasons) == ("review", ["score_borderline:50"])


def test_golden_04_fit_59_review_borderline() -> None:
    assert route(59).review_reasons == ["score_borderline:59"]


def test_golden_05_fit_60_generates() -> None:
    r = route(60)
    assert (r.to, r.review_reasons, r.score) == ("generate", [], 60)


def test_gate_fail_removes_with_exact_text() -> None:
    r = route(None, gates=(PASS, FAIL))
    assert r.to == "removed" and r.reason == "gate_failed"
    assert r.detail == "GATE FAILED: work_authorization — No sponsorship for this role."


def test_unclear_gate_reviews() -> None:
    r = route(78, gates=(PASS, UNCLEAR))
    assert r.review_reasons == ["gate_unclear:work_authorization:We cannot sponsor H-1B."]


def test_hold_flag_reviews() -> None:
    r = route(72, hold=[SoftFlag("salary_below_floor", "Listed max $80,000 < $90,000")])
    assert r.review_reasons == ["hold:salary_below_floor:Listed max $80,000 < $90,000"]


def test_golden_24_low_score_beats_unclear_gate() -> None:
    r = route(44, gates=(PASS, UNCLEAR))
    assert (r.to, r.reason) == ("removed", "low_score")


def test_reasons_accumulate_in_order() -> None:
    r = route(55, gates=(UNCLEAR,), hold=[SoftFlag("salary_below_floor", "d")])
    assert [x.split(":")[0] for x in r.review_reasons] == ["score_borderline", "gate_unclear", "hold"]


def test_no_fit_without_gate_failure_is_an_error() -> None:
    with pytest.raises(ValueError):
        route(None)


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
