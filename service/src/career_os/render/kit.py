"""Application kit markdown (Appendix A.4): sections in the A.4 order, ending with the three-line summary.

Code renders everything from checked data: labels, coverage % and the verdict are the system's, never the
model's own numbers.
"""

from dataclasses import dataclass, field

from career_os.domain.capability import Assessment, CapabilityBreakdown
from career_os.domain.gates import GateResult
from career_os.domain.kit import CheckedKeyword, CheckedSoftAsk, CheckedSwap, ProofLinkRow
from career_os.domain.likelihood import Outlook, VerdictResult
from career_os.domain.preferences import PreferenceSummary

GATE_LABEL = {
    "seniority_title": "Seniority title",
    "location": "Location",
    "experience_required": "Years required",
    "work_authorization": "Work authorization",
}


@dataclass(frozen=True)
class KitView:
    company: str
    title: str
    stem: str
    lane: str
    research: str
    citations: list[tuple[str, str]]
    gates: list[GateResult]
    gate_failed: str | None  # "GATE FAILED: <gate> - <line>" when the kit stops at 2a
    capability: CapabilityBreakdown | None = None
    assessment: Assessment | None = None
    soft_asks: list[CheckedSoftAsk] = field(default_factory=list)
    preferences: PreferenceSummary | None = None
    outlook: Outlook | None = None
    access: str = ""
    competition: str = ""
    company_type: str = ""
    verdict: VerdictResult | None = None
    keywords: list[CheckedKeyword] = field(default_factory=list)
    coverage_pct: int = 0
    target_pct: int = 80
    swaps: list[CheckedSwap] = field(default_factory=list)
    cannot_cover: list[str] = field(default_factory=list)
    proof_links: list[ProofLinkRow] = field(default_factory=list)
    outreach_hook: str = ""
    pitch60s: str = ""
    notes: list[str] = field(default_factory=list)


def cell(s: str | None) -> str:
    return (s or "").replace("|", "\\|").replace("\n", " ").strip() or "—"


def cap_span(c: CapabilityBreakdown) -> str:
    return f"{c.low}" if c.low == c.high else f"{c.low}–{c.high}"


def render_kit(v: KitView) -> str:
    out = [f"# Application kit — {v.company} / {v.title}", "", f"Stem: `{v.stem}` · Lane: {v.lane}", ""]
    out += ["## 1. Company research", "", v.research.strip() or "Could not verify.", ""]
    if v.citations:
        out += ["Sources:", *[f"- [{cell(t)}]({u})" for t, u in v.citations], ""]

    out += ["## 2. Gates → evidence → fit → outlook", "", "### 2a. Hard gates", ""]
    out += ["| Gate | Outcome | Category | JD line |", "|---|---|---|---|"]
    out += [
        f"| {GATE_LABEL.get(g.gate, g.gate)} | {g.outcome} | {cell(g.category)} | {cell(g.evidence_line)} |"
        for g in v.gates
    ]
    out.append("")
    if v.gate_failed:
        out += [v.gate_failed, "", "Stopped: no resume is written for a role that fails a hard gate.", ""]
        return "\n".join(out)

    assert v.capability and v.assessment and v.preferences and v.outlook and v.verdict
    a = v.assessment
    out += ["### 2b. Evidence map", ""]
    out += ["| Requirement | Importance | Label | Proving bullet | Gap note |", "|---|---|---|---|---|"]
    for r in a.scored + a.preferred:
        gap = "; ".join(x for x in (r.gap_note, r.note) if x)
        quote = f'"{r.proving_quote}" ({r.proof_file})' if r.proof_file else None
        out.append(f"| {cell(r.requirement)} | {r.importance} | {r.label} | {cell(quote)} | {cell(gap)} |")
    if a.dropped:
        out += ["", "Dropped (no matching JD line): " + "; ".join(d.requirement for d in a.dropped)]
    out.append("")

    out += ["### 2b-soft. Soft and stakeholder asks", ""]
    if v.soft_asks:
        out += ["| Ask | Label | Proving bullet | Honest resume wording |", "|---|---|---|---|"]
        for s in v.soft_asks:
            quote = f'"{s.proving_quote}" ({s.proof_file})' if s.proof_file else s.note or None
            out.append(f"| {cell(s.ask)} | {s.label} | {cell(quote)} | {cell(s.resume_surface)} |")
    else:
        out.append("None in this JD.")
    out.append("")

    c = v.capability
    out += [f"### 2c. Capability {cap_span(c)} / 100", ""]
    out += ["| Criterion | Points | Max | Justification |", "|---|---|---|---|"]
    for cr in c.criteria:
        pts = f"{cr.low}" if cr.low == cr.high else f"{cr.low}–{cr.high}"
        out.append(f"| {cr.label} | {pts} | {cr.max} | {cell(cr.justification)} |")
    out += ["", "Preferences (shown, never scored into capability):", ""]
    out += ["| Preference | Rating | Justification |", "|---|---|---|"]
    out += [f"| {p.label} | {p.rating} | {cell(p.justification)} |" for p in v.preferences.items]
    out.append("")

    out += ["### 2d. Screening outlook", ""]
    out += [
        f"- Outlook: **{v.outlook.band}**"
        + (f" ({'; '.join(v.outlook.reasons)})" if v.outlook.reasons else "")
    ]
    out += [f"- Access: {v.access}", f"- Competition: {v.competition}", f"- Company type: {v.company_type}"]
    out += [f"- Verdict: **{v.verdict.verdict}** — {v.verdict.reason}", ""]

    out += ["## 3. JD keyword map (ATS)", ""]
    must = [k for k in v.keywords if k.tier == "must"]
    bonus = [k for k in v.keywords if k.tier == "bonus"]
    out += [f"Must-have coverage: **{v.coverage_pct}%** (target ≥ {v.target_pct}%; OR-groups count once)", ""]
    out += ["| Keyword | OR-group | Status | Proving bullet |", "|---|---|---|---|"]
    out += [_kw_row(k) for k in must]
    if bonus:
        out += [
            "",
            "Bonus (never lowers the %):",
            "",
            "| Keyword | Status | Proving bullet |",
            "|---|---|---|",
        ]
        out += [f"| {cell(k.keyword)} | {_status(k)} | {cell(_proof(k))} |" for k in bonus]
    out += ["", "Phrasing swaps (each from a real bullet):", ""]
    ok = [s for s in v.swaps if s.ok]
    if ok:
        out += ["| Keyword | Before | After |", "|---|---|---|"]
        out += [f"| {cell(s.keyword)} | {cell(s.before)} | {cell(s.after)} |" for s in ok]
    else:
        out.append("None needed or none possible.")
    rejected = [s for s in v.swaps if not s.ok]
    if rejected:
        out += ["", "Swaps rejected by the system: " + "; ".join(f"{s.keyword} ({s.note})" for s in rejected)]
    out += ["", "Cannot be covered honestly: " + (", ".join(v.cannot_cover) or "none"), ""]

    out += ["## 4. Reference block", "", "| Claim | Proof link | Note |", "|---|---|---|"]
    out += [f"| {cell(p.claim)} | {cell(p.url)} | {cell(p.note)} |" for p in v.proof_links]
    out += [
        "",
        f"**Outreach hook:** {v.outreach_hook.strip()}",
        "",
        f"**60-second pitch:** {v.pitch60s.strip()}",
        "",
    ]
    if v.notes:
        out += ["Notes:", *[f"- {n}" for n in v.notes], ""]

    out += [
        "## Summary",
        "",
        f"Capability: {cap_span(c)} / 100",
        f"Outlook: {v.outlook.band}",
        f"Verdict: {v.verdict.verdict}",
    ]
    return "\n".join(out) + "\n"


def _status(k: CheckedKeyword) -> str:
    return "COVERED" if k.covered else "MISSING"


def _proof(k: CheckedKeyword) -> str | None:
    if k.proof_file:
        return f'"{k.proving_quote}" ({k.proof_file})'
    return k.note or None


def _kw_row(k: CheckedKeyword) -> str:
    return f"| {cell(k.keyword)} | {cell(k.group)} | {_status(k)} | {cell(_proof(k))} |"
