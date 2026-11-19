"""Verdict and screening outlook (scoring v2, ADR 0014): access and freshness never decide the verdict."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from career_os.domain.likelihood import (
    OutlookInputs,
    VerdictInputs,
    access_from_contacts,
    decide_verdict,
    is_fresh,
    screening_outlook,
)
from career_os.rules import load_rules

OUTLOOK = load_rules(Path(__file__).resolve().parents[3] / "rules").scoring.outlook
BASE = VerdictInputs(
    gate_failed=False,
    gate_unclear=False,
    cap_low=93,
    cap_high=93,
    insufficient=False,
    central_unsupported=False,
    pass_cutoff=75,
    review_floor=55,
)


def verdict(**kw) -> str:
    return decide_verdict(replace(BASE, **kw)).verdict


def test_strong_fit_at_big_tech_with_no_referral_is_apply_now() -> None:
    """The November 2 kit scored 93 and said referral-only; v2 has no referral input at all."""
    r = decide_verdict(BASE)
    assert r.verdict == "Apply now"
    assert "93" in r.reason


def test_two_supporting_gaps_are_not_skip() -> None:
    # 2 core Direct + 2 supporting Missing at next-step scope scores 82 (tests/domain/test_capability.py)
    assert verdict(cap_low=82, cap_high=82) == "Apply now"
    assert verdict(cap_low=64, cap_high=64) == "Apply as a stretch"


@pytest.mark.parametrize(
    ("kw", "expected"),
    [
        ({"gate_failed": True}, "Skip"),
        ({"central_unsupported": True}, "Skip"),
        ({"cap_low": 40, "cap_high": 50}, "Skip"),
        ({"gate_unclear": True}, "Verify before applying"),
        ({"insufficient": True, "cap_low": 26, "cap_high": 76}, "Verify before applying"),
        ({"cap_low": 70, "cap_high": 80}, "Verify before applying"),
        ({"cap_low": 50, "cap_high": 60}, "Verify before applying"),
        ({"preferences_outside": ["salary"]}, "Keep as backup"),
        (
            {"coverage_pct": 70, "coverage_gap_closable": True, "fix_keywords": ["Kubernetes"]},
            "Apply after a specific fix",
        ),
        ({"coverage_pct": 70, "coverage_gap_closable": False}, "Apply now"),
        ({"cap_low": 60, "cap_high": 60}, "Apply as a stretch"),
    ],
)
def test_verdict_table(kw: dict, expected: str) -> None:
    assert verdict(**kw) == expected


def test_confirmed_gate_failure_beats_strong_capability() -> None:
    assert verdict(gate_failed=True, cap_low=100, cap_high=100) == "Skip"


def test_fix_names_the_keywords() -> None:
    r = decide_verdict(
        replace(BASE, coverage_pct=70, coverage_gap_closable=True, fix_keywords=["Kubernetes"])
    )
    assert "Kubernetes" in r.reason


def test_verdict_has_no_access_or_freshness_input() -> None:
    """A freshness bonus or a referral cannot turn a mismatch into Apply now: there is no such input."""
    fields = set(VerdictInputs.__dataclass_fields__)
    assert not fields & {
        "access",
        "warm_path",
        "referral",
        "fresh",
        "posted_at",
        "company_type",
        "competition",
    }
    assert verdict(cap_low=40, cap_high=40) == "Skip"


# ---------- outlook ----------


def outlook(**kw):
    base = dict(direct_share=0.8, scope="next_step", access="cold", competition="mid_or_7_21d")
    return screening_outlook(OUTLOOK, OutlookInputs(**(base | kw)))


def test_outlook_bands() -> None:
    assert outlook(competition="niche_under_7d").band == "favorable"
    assert outlook().band == "mixed"
    assert outlook(direct_share=0.3, competition="bigtech_or_21d_plus").band == "difficult"
    assert outlook(direct_share=None).band == "unknown"


def test_outlook_gives_reasons() -> None:
    o = outlook(direct_share=0.3, scope="substantial_stretch", access="referral_committed")
    assert o.reasons == [
        "only 30% of the requirement weight is proven directly",
        "scope is a stretch (substantial stretch)",
        "referral committed",
    ]


@pytest.mark.parametrize(
    ("statuses", "access"),
    [
        ([], "cold"),
        (["later"], "contact_identified"),
        (["ready", "note_sent", "connected"], "contact_identified"),
        (["note_sent", "replied"], "conversation_active"),
        (["warm"], "conversation_active"),
        (["referral_asked"], "conversation_active"),
        (["replied", "referred"], "referral_committed"),
    ],
)
def test_access_from_contacts(statuses, access) -> None:
    assert access_from_contacts(statuses) == access


def test_is_fresh() -> None:
    now = datetime(2026, 11, 3, 12, tzinfo=UTC)
    assert is_fresh(now - timedelta(hours=23), now, 24, False)
    assert not is_fresh(now - timedelta(hours=25), now, 24, False)
    assert is_fresh(now - timedelta(days=1), now, 24, True)
    assert not is_fresh(None, now, 24, False)
