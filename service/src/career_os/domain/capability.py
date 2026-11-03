"""Capability score (scoring v2): can the candidate do this job, on verified evidence only.

The model reads the JD and labels each requirement; code checks every quote, weights the
requirements, and reports a range: Unknown and Unverified evidence widen it instead of counting as zero.
"""

from dataclasses import dataclass, field

from career_os.domain.verify import normalise, verify_quote
from career_os.rules import CapabilityRules

UNCERTAIN = ("Unknown", "Unverified")


@dataclass(frozen=True)
class Requirement:
    """One requirement as the model read it."""

    requirement: str
    importance: str  # core | supporting | preferred
    label: str  # Direct | Transferable | Unknown | Missing
    jd_quote: str | None
    proving_quote: str | None
    source_file: str | None
    gap_note: str


@dataclass(frozen=True)
class AssessedRequirement:
    requirement: str
    importance: str
    label: str  # the model's label, or Unverified when its proof did not check out
    jd_quote: str | None
    proving_quote: str | None
    proof_file: str | None  # the fact file the proving quote was found in
    gap_note: str
    note: str = ""  # why code changed the label


@dataclass(frozen=True)
class Assessment:
    scored: list[AssessedRequirement]  # core and supporting
    preferred: list[AssessedRequirement]  # strengths, never gaps
    dropped: list[Requirement] = field(default_factory=list)  # JD quote not found in the JD
    duplicates: int = 0


def assess_requirements(reqs: list[Requirement], jd_text: str, fact_files: dict[str, str]) -> Assessment:
    jd = normalise(jd_text)
    seen: set[str] = set()
    scored: list[AssessedRequirement] = []
    preferred: list[AssessedRequirement] = []
    dropped: list[Requirement] = []
    duplicates = 0
    for r in reqs:
        # A requirement must be a line the JD really contains; with no JD nothing can be checked.
        quote = normalise(r.jd_quote or "")
        if not quote or quote not in jd:
            dropped.append(r)
            continue
        key = normalise(r.requirement)
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)

        label, note, proof = r.label, "", None
        if label in ("Direct", "Transferable"):
            proof = verify_quote(r.proving_quote, r.source_file, fact_files)
            if proof is None:
                label, note = (
                    "Unverified",
                    f"{r.label} claimed, but the proving quote is not in the fact files",
                )
            elif label == "Transferable" and not r.gap_note.strip():
                label, note = "Unverified", "Transferable claimed with no named bridge"
        item = AssessedRequirement(
            r.requirement, r.importance, label, r.jd_quote, r.proving_quote, proof, r.gap_note, note
        )
        (preferred if r.importance == "preferred" else scored).append(item)
    return Assessment(scored, preferred, dropped, duplicates)


@dataclass(frozen=True)
class CapabilityCriterion:
    key: str
    label: str
    low: int
    high: int
    max: int
    justification: str


@dataclass(frozen=True)
class CapabilityBreakdown:
    low: int
    high: int
    criteria: list[CapabilityCriterion]
    counts: dict[str, int]  # scored requirements by final label
    insufficient: bool  # no assessable requirement: the requirement range is the whole 0..max
    central_unsupported: bool


def compute_capability(
    r: CapabilityRules, a: Assessment, central_work: str, scope: str, justifications: dict[str, str]
) -> CapabilityBreakdown:
    rq = r.requirements
    weight: dict[str, int] = dict(rq.weights)
    value: dict[str, float] = dict(rq.evidence)
    total_w = sum(weight[i.importance] for i in a.scored)
    earned = sum(weight[i.importance] * value[i.label] for i in a.scored if i.label in value)
    unsure = sum(weight[i.importance] for i in a.scored if i.label in UNCERTAIN)
    insufficient = total_w == 0
    if insufficient:
        req_low, req_high = 0, rq.max
    else:
        req_low = round_half_up(rq.max * earned / total_w)
        req_high = round_half_up(rq.max * (earned + unsure) / total_w)

    central = r.centralWork.buckets[central_work]
    sc = r.scope.buckets[scope]
    counts = {k: 0 for k in ("Direct", "Transferable", "Unverified", "Unknown", "Missing")}
    for i in a.scored:
        counts[i.label] = counts.get(i.label, 0) + 1
    j = justifications
    criteria = [
        CapabilityCriterion(
            "requirements", "Weighted requirement evidence", req_low, req_high, rq.max, j["requirements"]
        ),
        CapabilityCriterion(
            "centralWork", "Central responsibilities", central, central, r.centralWork.max, j["centralWork"]
        ),
        CapabilityCriterion("scope", "Scope and independence", sc, sc, r.scope.max, j["scope"]),
    ]
    return CapabilityBreakdown(
        low=sum(c.low for c in criteria),
        high=sum(c.high for c in criteria),
        criteria=criteria,
        counts=counts,
        insufficient=insufficient,
        central_unsupported=central == 0,
    )


def round_half_up(x: float) -> int:
    """'Round to the nearest point'. Python's round() is banker's rounding; use half-up."""
    return int(x + 0.5)
