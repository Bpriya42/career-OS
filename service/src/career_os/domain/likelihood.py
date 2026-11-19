"""Screening outlook and verdict (scoring v2, plan §7.6, ADR 0014).

Two separate reads. The verdict comes from eligibility, capability and preferences only. The outlook says how
a screen might go (evidence, scope, access, competition); it is shown beside the verdict and never changes it.
Access is a badge: a missing referral never blocks or lowers anything. Freshness is urgency, not an input.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from career_os.domain.types import Verdict
from career_os.rules import Access, Competition, OutlookRules

# ---------- access (warm path), from contacts linked to the job or at the company ----------


def access_from_contacts(statuses: Iterable[str]) -> Access:
    s = set(statuses)
    if "referred" in s:
        return "referral_committed"
    if s & {"replied", "warm", "referral_asked"}:
        return "conversation_active"
    if s:
        return "contact_identified"
    return "cold"


ACCESS_LABEL: dict[str, str] = {
    "cold": "Cold application",
    "contact_identified": "Contact identified",
    "conversation_active": "Conversation active",
    "referral_committed": "Referral committed",
}


# ---------- outlook ----------


@dataclass(frozen=True)
class OutlookInputs:
    direct_share: float | None  # Direct weight / scored requirement weight; None when nothing was assessable
    scope: str  # capability scope bucket
    access: Access
    competition: Competition


@dataclass(frozen=True)
class Outlook:
    band: str  # favorable | mixed | difficult | unknown
    reasons: list[str]


def screening_outlook(r: OutlookRules, i: OutlookInputs) -> Outlook:
    if i.direct_share is None:
        return Outlook("unknown", ["no requirement could be checked against the JD"])
    reasons: list[str] = []
    ev = r.evidence
    if i.direct_share >= ev.favorableDirectShare:
        evidence, reasons = 1, [f"{i.direct_share:.0%} of the requirement weight is proven directly"]
    elif i.direct_share < ev.difficultDirectShare:
        evidence, reasons = -1, [f"only {i.direct_share:.0%} of the requirement weight is proven directly"]
    else:
        evidence = 0
    signals = {
        "evidence": evidence,
        "scope": r.scope[i.scope],
        "access": r.access[i.access],
        "competition": r.competition[i.competition],
    }
    if signals["scope"] < 0:
        reasons.append(f"scope is a stretch ({i.scope.replace('_', ' ')})")
    if signals["access"] > 0:
        reasons.append(ACCESS_LABEL[i.access].lower())
    if signals["competition"] < 0:
        reasons.append("high competition or an older posting")
    elif signals["competition"] > 0:
        reasons.append("fresh posting at a lesser-known company")
    total = sum(signals.values())
    band = next(name for (minimum, name) in r.bands if total >= minimum)
    return Outlook(band, reasons)


# ---------- verdict ----------


@dataclass(frozen=True)
class VerdictInputs:
    gate_failed: bool  # a confirmed incompatibility (or an explicit dealbreaker)
    gate_unclear: bool  # an eligibility question still open
    cap_low: int
    cap_high: int
    insufficient: bool
    central_unsupported: bool
    pass_cutoff: int
    review_floor: int
    preferences_outside: list[str] = field(default_factory=list)
    coverage_pct: int | None = None  # must-have keyword coverage of the tailored resume
    coverage_target: int = 80
    coverage_gap_closable: bool = False  # real bullets can close the gap
    fix_keywords: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class VerdictResult:
    verdict: Verdict
    reason: str


def decide_verdict(i: VerdictInputs) -> VerdictResult:
    """First matching rule wins. There is deliberately no access, referral or freshness input."""
    span = f"{i.cap_low}–{i.cap_high}" if i.cap_high != i.cap_low else f"{i.cap_low}"
    if i.gate_failed:
        return VerdictResult("Skip", "Confirmed incompatibility with an eligibility requirement.")
    if i.central_unsupported:
        return VerdictResult("Skip", "The central work of the role is not supported by the fact files.")
    if not i.insufficient and i.cap_high < i.review_floor:
        return VerdictResult("Skip", f"Capability {span} is below {i.review_floor}.")
    if i.gate_unclear:
        return VerdictResult("Verify before applying", "An eligibility question is still open.")
    if i.insufficient:
        return VerdictResult("Verify before applying", "No requirement could be checked against the JD.")
    if i.cap_low < i.pass_cutoff <= i.cap_high or i.cap_low < i.review_floor <= i.cap_high:
        return VerdictResult(
            "Verify before applying", f"Capability {span} crosses a cutoff; resolve the unknown evidence."
        )
    if i.preferences_outside:
        return VerdictResult(
            "Keep as backup", f"Outside preference: {', '.join(p for p in i.preferences_outside)}."
        )
    if i.coverage_pct is not None and i.coverage_pct < i.coverage_target and i.coverage_gap_closable:
        words = ", ".join(i.fix_keywords) if i.fix_keywords else "the uncovered must-haves"
        return VerdictResult("Apply after a specific fix", f"Express real experience for: {words}.")
    if i.cap_low >= i.pass_cutoff:
        return VerdictResult("Apply now", f"Capability {span}; core work supported.")
    return VerdictResult("Apply as a stretch", f"Capability {span}; name the gaps in the application.")


# ---------- urgency ----------


def is_fresh(posted_at: datetime | None, now: datetime, fresh_hours: int, date_only: bool) -> bool:
    """Urgency only (D14). A date with no time is fresh if dated today or yesterday (UTC)."""
    if posted_at is None:
        return False
    if date_only:
        return (now.date() - posted_at.date()).days <= 1
    return now - posted_at <= timedelta(hours=fresh_hours)
