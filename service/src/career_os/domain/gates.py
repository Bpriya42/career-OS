"""Gates and soft flags (plan §7.4, policy in rules/gates.json §6.2)."""

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Literal

from career_os.domain.models import Job, JobDraft
from career_os.domain.types import GateName
from career_os.domain.verify import normalise
from career_os.rules import GatesRules

Outcome = Literal["pass", "fail", "unclear"]
_STRICTNESS = {"pass": 0, "unclear": 1, "fail": 2}


@dataclass(frozen=True)
class GateResult:
    gate: GateName
    outcome: Outcome
    category: str  # e.g. "no_h1b_sponsorship", "title_match", "years_4_hard"
    evidence_line: str | None
    decided_by: Literal["code", "model"]
    note: str = ""

    @property
    def passed(self) -> bool:
        return self.outcome == "pass"


@dataclass(frozen=True)
class SoftFlag:
    kind: str
    detail: str


@dataclass(frozen=True)
class GateReport:
    gates: list[GateResult]
    flags: list[SoftFlag] = field(default_factory=list)

    @property
    def failed(self) -> GateResult | None:
        return next((g for g in self.gates if g.outcome == "fail"), None)

    @property
    def unclear(self) -> list[GateResult]:
        return [g for g in self.gates if g.outcome == "unclear"]


# ---------- seniority title: code only, before any model call ----------


def seniority_title_gate(rules: GatesRules, title: str) -> tuple[GateResult, list[SoftFlag]]:
    t = title.lower()
    flags: list[SoftFlag] = []
    if re.search(rules.seniorityTitle.levelAboveEntryRegex, t):
        flags.append(SoftFlag("level_above_entry", f"Title level: {title}"))
    # Remove exception phrases first, then check what is left:
    # "Member of Technical Staff" passes, "Senior Member of Technical Staff" still fails on "senior".
    rest = t
    for x in rules.seniorityTitle.exceptions:
        rest = rest.replace(x, " ")
    hit = re.search(rules.seniorityTitle.failRegex, rest)
    if hit:
        return GateResult("seniority_title", "fail", f"title_match:{hit.group(1)}", title, "code"), flags
    hit = re.search(rules.seniorityTitle.reviewRegex, rest)
    if hit:
        return GateResult("seniority_title", "unclear", f"title_review:{hit.group(1)}", title, "code"), flags
    note = "title exception" if rest != t else ""
    return GateResult("seniority_title", "pass", "no_match", None, "code", note), flags


# ---------- model-classified gates: category → outcome via gates.json ----------


def map_category(
    rules: GatesRules, gate: Literal["location", "work_authorization"], category: str
) -> Outcome:
    table = rules.location if gate == "location" else rules.workAuthorization
    if category not in table:
        return "unclear"  # unknown category: never auto-remove
    return table[category]


def experience_outcome(rules: GatesRules, e, entry_level_title: bool) -> tuple[Outcome, str]:
    """e: ExperienceReading from the screening schema (§10.4)."""
    if e.ambiguous and e.minYears is None:
        return ("pass", "ambiguous_entry_title") if entry_level_title else ("unclear", "ambiguous")
    if (
        e.isHardMinimum
        and e.minYears is not None
        and e.minYears >= rules.experience.failAtOrAboveYears
        and not e.includesInternships
        and not e.alternativeMet
    ):
        return "fail", f"years_{e.minYears}_hard"
    return "pass", f"years_{e.minYears}" if e.minYears is not None else "silent"


def apply_proof_rule(g: GateResult, jd_text: str) -> tuple[GateResult, SoftFlag | None]:
    """§6.2.2: a fail/unclear needs a JD line that really is in the JD."""
    if g.outcome == "pass" or g.decided_by == "code":
        return g, None
    line_ok = bool(g.evidence_line) and normalise(g.evidence_line) in normalise(jd_text)
    if line_ok:
        return g, None
    if g.outcome == "fail":
        return GateResult(
            g.gate,
            "unclear",
            g.category,
            g.evidence_line,
            g.decided_by,
            "fail downgraded: quoted line not found in JD",
        ), None
    return (
        GateResult(g.gate, "pass", g.category, None, g.decided_by, "unclear dropped: no verifiable line"),
        SoftFlag("gate_quote_unverified", f"{g.gate}: model flagged it but quoted no JD line"),
    )


def strictest(a: Outcome, b: Outcome) -> Outcome:
    return a if _STRICTNESS[a] >= _STRICTNESS[b] else b


# ---------- soft flags computed in code ----------


def code_soft_flags(
    rules: GatesRules, job: JobDraft | Job, salary_floor_usd: int, now: datetime
) -> list[SoftFlag]:
    flags: list[SoftFlag] = []
    top = job.salaryMax or job.salaryMin
    if top is not None and (job.salaryCurrency or "USD") == "USD" and top < salary_floor_usd:
        flags.append(SoftFlag("salary_below_floor", f"Listed max ${top:,} < ${salary_floor_usd:,}"))
    etype = job.employmentType.lower()
    if any(t in etype for t in rules.softFlags.employmentTypesFlagged):
        flags.append(SoftFlag("contract_part_time_unpaid", f"Employment type: {job.employmentType}"))
    if job.postedAt is not None:
        days = (now - job.postedAt).days
        if days > rules.softFlags.maxPostingAgeDays:
            flags.append(SoftFlag("posting_stale", f"Posted {days} days ago"))
    return flags


def start_date_flag(stated_start: date | None, available_from: date | None) -> SoftFlag | None:
    if stated_start and available_from and stated_start < available_from:
        return SoftFlag(
            "start_date_conflict",
            f"JD start {stated_start:%b %d, %Y}; available from {available_from:%b %d, %Y}",
        )
    return None


def holds(rules: GatesRules, flags: list[SoftFlag]) -> list[SoftFlag]:
    return [f for f in flags if f.kind in rules.softFlags.holdForReview]
