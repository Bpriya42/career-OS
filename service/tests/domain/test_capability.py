"""Capability score (scoring v2): weighted, verified evidence with Unknown ranges."""

from pathlib import Path

import pytest

from career_os.domain.capability import (
    Requirement,
    assess_requirements,
    compute_capability,
    round_half_up,
    shares_a_skill_term,
)
from career_os.rules import load_rules

CAP = load_rules(Path(__file__).resolve().parents[3] / "rules").scoring.capability
FACT = "ground_truth/Master_Resume.md"
PROOF = "Built a FastAPI service that serves retrieval results to 40 internal users."
FILES = {FACT: f"## Experience\n- {PROOF}\n"}
JD = """Applied AI Engineer
- Build backend services in Python
- Evaluate retrieval quality
- Experience with Kubernetes
- Experience with Terraform
- Nice to have: Rust
"""
J = {"requirements": "why r", "centralWork": "why c", "scope": "why s"}


def req(text: str, label: str = "Direct", importance: str = "core", **kw) -> Requirement:
    base = dict(
        requirement=text,
        importance=importance,
        label=label,
        jd_quote=text,
        proving_quote=PROOF if label in ("Direct", "Transferable") else None,
        source_file=FACT if label in ("Direct", "Transferable") else None,
        gap_note="bridge: FastAPI services map to this" if label == "Transferable" else "",
    )
    return Requirement(**(base | kw))


def score(reqs, central="direct", scope="comparable", jd=JD):
    a = assess_requirements(reqs, jd, FILES)
    return a, compute_capability(CAP, a, central, scope, J)


def test_all_direct_is_100() -> None:
    _, c = score([req("Build backend services in Python"), req("Evaluate retrieval quality")])
    assert (c.low, c.high) == (100, 100)


def test_one_missing_supporting_does_not_cap() -> None:
    """v1 capped capability at 20/30 for any Missing. v2: 9 Direct core weight + 1 Missing supporting."""
    reqs = [
        req("Build backend services in Python"),
        req("Evaluate retrieval quality"),
        req("Experience with Terraform", "Missing", "supporting"),
    ]
    _, c = score(reqs)
    # W = 3 + 3 + 1 = 7, E = 6 → 50 × 6/7 = 42.86 → 43
    assert (c.low, c.high) == (93, 93)


def test_two_missing_supporting_tools_do_not_force_a_low_score() -> None:
    reqs = [
        req("Build backend services in Python"),
        req("Evaluate retrieval quality"),
        req("Experience with Kubernetes", "Missing", "supporting"),
        req("Experience with Terraform", "Missing", "supporting"),
    ]
    _, c = score(reqs, scope="next_step")
    # W = 8, E = 6 → 37.5 → 38; + 30 + 14
    assert c.low == 82
    assert c.low >= 55


def test_transferable_earns_0_7() -> None:
    _, c = score([req("Evaluate retrieval quality", "Transferable")])
    assert c.criteria[0].low == 35


def test_preferred_and_duplicates_do_not_change_the_score() -> None:
    base = [
        req("Build backend services in Python"),
        req("Evaluate retrieval quality", "Missing"),
        req("Experience with Kubernetes", "Missing", "supporting"),
    ]
    _, plain = score(base)
    extra = [
        *base,
        req("Nice to have: Rust", "Missing", "preferred"),
        req("build backend services in python"),  # same requirement, different case
    ]
    a, more = score(extra)
    assert (more.low, more.high) == (plain.low, plain.high)
    assert a.duplicates == 1
    assert [p.requirement for p in a.preferred] == ["Nice to have: Rust"]


def test_invented_requirement_is_dropped() -> None:
    reqs = [req("Build backend services in Python"), req("10 years of Haskell", "Missing")]
    a, c = score(reqs)
    assert [d.requirement for d in a.dropped] == ["10 years of Haskell"]
    assert c.low == 100


def test_unverified_quote_gives_a_range_not_zero() -> None:
    reqs = [
        req("Build backend services in Python"),
        req("Evaluate retrieval quality", proving_quote="Led evaluation of retrieval at a large company."),
    ]
    a, c = score(reqs)
    assert a.scored[1].label == "Unverified"
    assert "not in the fact files" in a.scored[1].note
    assert (c.criteria[0].low, c.criteria[0].high) == (25, 50)
    assert c.counts["Unverified"] == 1


def test_transferable_without_a_bridge_is_unverified() -> None:
    a, _ = score([req("Evaluate retrieval quality", "Transferable", gap_note=" ")])
    assert a.scored[0].label == "Unverified"


def test_unknown_widens_the_range() -> None:
    _, c = score([req("Build backend services in Python"), req("Evaluate retrieval quality", "Unknown")])
    assert (c.low, c.high) == (75, 100)


def test_no_assessable_requirements_is_insufficient() -> None:
    _, c = score([], central="partial", scope="next_step")
    assert c.insufficient
    assert (c.low, c.high) == (26, 76)


def test_no_jd_drops_every_requirement() -> None:
    a, c = score([req("Build backend services in Python")], jd="")
    assert len(a.dropped) == 1
    assert c.insufficient


def test_central_unsupported_is_reported() -> None:
    _, c = score([req("Build backend services in Python")], central="unsupported")
    assert c.central_unsupported


def test_round_half_up() -> None:
    assert round_half_up(42.5) == 43
    assert round_half_up(22.5) == 23


def test_thin_requirements_count_preferred_items_at_reduced_weight() -> None:
    """A JD that lists almost everything as preferred is not judged on one line alone."""
    reqs = [
        req("Build backend services in Python"),
        req("Experience with Kubernetes", "Missing", "preferred"),
        req("Experience with Terraform", "Missing", "preferred"),
    ]
    _, c = score(reqs)
    # W = 3 + 0.5 + 0.5 = 4, E = 3 → 37.5 → 38
    assert c.thin
    assert c.criteria[0].low == 38
    assert c.counts["Missing"] == 2


def test_enough_requirements_keep_preferred_items_out() -> None:
    reqs = [
        req("Build backend services in Python"),
        req("Evaluate retrieval quality"),
        req("Experience with Terraform", "Missing", "supporting"),
        req("Nice to have: Rust", "Missing", "preferred"),
    ]
    _, c = score(reqs)
    assert not c.thin
    assert c.counts["Missing"] == 1


def test_direct_proof_must_mention_the_skill() -> None:
    a, _ = score([req("Experience with Kubernetes")])  # PROOF is about a FastAPI service
    assert a.scored[0].label == "Unverified"
    assert "does not mention this skill" in a.scored[0].note


@pytest.mark.parametrize(
    ("requirement", "proof", "ok"),
    [
        ("Experience with Kubernetes", "Ran services on Kubernetes clusters.", True),
        ("Front-end work in ReactJS", "Built a dashboard in React and TypeScript.", True),
        ("Cloud platforms", "Shipped a serverless service on AWS Lambda and S3.", True),
        ("Version control (Git)", "Merged changes through PR-based workflows.", True),
        ("Automated tests", "Added pytest suites to the API.", True),
        ("Version control (Git)", "Met weekly with client stakeholders.", False),
        ("Proficient in Java", "Built React apps in JavaScript.", False),
        ("Strong experience building software", "Anything at all.", True),  # no specific skill to check
    ],
)
def test_shares_a_skill_term(requirement: str, proof: str, ok: bool) -> None:
    assert shares_a_skill_term(requirement, proof, CAP.requirements.skillAliases) is ok


@pytest.mark.parametrize(
    ("requirement", "proof"),
    [
        (
            "Understanding of authentication and secure API design",
            "Integrated Auth0 identity management and MFA",
        ),
        ("Collaborate with product and domain experts", "Reviewed fixes with client stakeholders weekly"),
    ],
)
def test_aliases_accept_real_stand_ins(requirement: str, proof: str) -> None:
    assert shares_a_skill_term(requirement, proof, CAP.requirements.skillAliases)
