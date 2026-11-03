"""Capability score (scoring v2): can the candidate do this job, on verified evidence only.

The model reads the JD and labels each requirement; code checks every quote, weights the
requirements, and reports a range: Unknown and Unverified evidence widen it instead of counting as zero.
"""

import re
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


def assess_requirements(
    reqs: list[Requirement],
    jd_text: str,
    fact_files: dict[str, str],
    aliases: dict[str, list[str]] | None = None,
) -> Assessment:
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
            elif label == "Direct" and not shares_a_skill_term(r.requirement, r.proving_quote, aliases or {}):
                label, note = (
                    "Unverified",
                    "Direct claimed, but the proving quote does not mention this skill",
                )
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
    thin: bool = False  # fewer than thinBelow core/supporting requirements: preferred items counted too


def compute_capability(
    r: CapabilityRules, a: Assessment, central_work: str, scope: str, justifications: dict[str, str]
) -> CapabilityBreakdown:
    rq = r.requirements
    weight: dict[str, float] = dict(rq.weights)
    value: dict[str, float] = dict(rq.evidence)
    # A JD that puts nearly everything under "preferred" would otherwise be judged on one or two lines.
    thin = len(a.scored) < rq.thinBelow and bool(a.preferred)
    items = a.scored + a.preferred if thin else a.scored
    if thin:
        weight["preferred"] = rq.preferredWeightWhenThin
    total_w = sum(weight[i.importance] for i in items)
    earned = sum(weight[i.importance] * value[i.label] for i in items if i.label in value)
    unsure = sum(weight[i.importance] for i in items if i.label in UNCERTAIN)
    insufficient = total_w == 0
    if insufficient:
        req_low, req_high = 0, rq.max
    else:
        req_low = round_half_up(rq.max * earned / total_w)
        req_high = round_half_up(rq.max * (earned + unsure) / total_w)

    central = r.centralWork.buckets[central_work]
    sc = r.scope.buckets[scope]
    counts = {k: 0 for k in ("Direct", "Transferable", "Unverified", "Unknown", "Missing")}
    for i in items:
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
        thin=thin,
    )


# Words that say nothing about which skill a bullet shows. A Direct proof must share a term outside this list
# with the requirement (or an alias from rules/scoring.json), so "version control (Git)" cannot be proven by a
# bullet about client meetings.
_GENERIC = """
    a an and or the of to in on for with by at as from into via per is are be been being this that these those
    such etc e.g i.e including include includes like plus other others any all each both either within across
    experience experienced experiences years year professional strong solid deep good great excellent proven
    ability able skills skill skilled knowledge familiarity familiar understanding proficient proficiency
    expertise expert working work worked hands hands-on practical demonstrated track record background
    preferred required requirement requirements must should will can plus bonus nice have has having
    modern effective best practices practice using use used build building built develop developing developed
    development design designing designed implement implementing implemented engineering engineer engineers
    software system systems solution solutions tool tools technology technologies platform platforms
    application applications product products feature features project projects team teams environment
    environments data related relevant similar equivalent common basic advanced core key new end end-to-end
    one two three multiple various high large scale complex real world quality well clear clearly
"""
GENERIC_WORDS = frozenset(_GENERIC.split())
_TOKEN = re.compile(r"[a-z0-9][a-z0-9+#]*(?:[./-][a-z0-9+#]+)*")


def skill_terms(text: str | None) -> set[str]:
    terms: set[str] = set()
    for t in _TOKEN.findall(normalise(text or "")):
        parts = [t, *re.split(r"[./-]", t)] if re.search(r"[./-]", t) else [t]
        terms |= {p for p in parts if len(p) >= 2 and p not in GENERIC_WORDS and not p.isdigit()}
    return terms


def _stem(t: str) -> str:
    return t[:-1] if len(t) > 3 and t.endswith("s") and not t.endswith("ss") else t


def _related(a: str, b: str) -> bool:
    """Same word up to a plural, or a shared 5-letter stem ("integrations" / "integrated", "reactjs")."""
    a, b = _stem(a), _stem(b)
    return a == b or (len(a) >= 5 and len(b) >= 5 and a[:5] == b[:5])


def shares_a_skill_term(requirement: str, proving_quote: str | None, aliases: dict[str, list[str]]) -> bool:
    """True when the proof mentions the skill (or an accepted stand-in from rules/scoring.json skillAliases),
    or when the requirement names no specific skill to check."""
    wanted = skill_terms(requirement)
    if not wanted:
        return True
    accepted = wanted | {alias for w in wanted for alias in aliases.get(_stem(w), aliases.get(w, []))}
    shown = skill_terms(proving_quote)
    return any(_related(w, s) for w in accepted for s in shown)


def round_half_up(x: float) -> int:
    """'Round to the nearest point'. Python's round() is banker's rounding; use half-up."""
    return int(x + 0.5)
