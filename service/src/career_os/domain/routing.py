"""Routing after screening (plan §7.7). Order matters: gate removal, capability floor, review, generate."""

from dataclasses import dataclass, field

from career_os.domain.capability import CapabilityBreakdown
from career_os.domain.gates import GateReport, GateResult, SoftFlag


@dataclass(frozen=True)
class Route:
    to: str  # "removed" | "review" | "generate"
    reason: str | None = None  # removed: gate_failed | low_score
    score: int | None = None
    detail: str | None = None
    review_reasons: list[str] = field(default_factory=list)


def route_after_screening(
    report: GateReport,
    cap: CapabilityBreakdown | None,
    hold_flags: list[SoftFlag],
    pass_cutoff: int,
    review_floor: int,
) -> Route:
    """Route on capability only (scoring v2); preferences never move a job between outcomes.

    The low end of the range must reach a cutoff to earn it; the high end only keeps a job out of removal.
    """
    failed = report.failed
    if failed:
        return Route(
            "removed",
            reason="gate_failed",
            detail=f"GATE FAILED: {failed.gate} — {failed.evidence_line or ''}",
        )
    if cap is None:
        raise ValueError("capability required when no gate failed")
    span = f"{cap.low}–{cap.high}" if cap.high != cap.low else f"{cap.low}"
    if cap.high < review_floor and not cap.insufficient:
        return Route(
            "removed",
            reason="low_score",
            score=cap.low,
            detail=f"Capability {span}/100 below {review_floor}",
        )

    reasons: list[str] = []
    if cap.insufficient:
        reasons.append("insufficient_requirements")
    elif cap.low < pass_cutoff:
        reasons.append(f"score_borderline:{span}")
    if cap.central_unsupported:
        reasons.append("central_work_unsupported")
    reasons += [f"gate_unclear:{g.gate}:{g.evidence_line or ''}" for g in report.unclear]
    reasons += [f"hold:{f.kind}:{f.detail}" for f in hold_flags]
    if reasons:
        return Route("review", score=cap.low, review_reasons=reasons)
    return Route("generate", score=cap.low)


def route_title_gate(g: GateResult) -> Route:
    """The seniority-title gate runs in code before any spend: a fail removes, unclear holds for review."""
    if g.outcome == "fail":
        return Route(
            "removed", reason="gate_failed", detail=f"GATE FAILED: {g.gate} — {g.evidence_line or ''}"
        )
    return Route("review", review_reasons=[f"gate_unclear:{g.gate}:{g.evidence_line or ''}"])


def describe_review(reasons: list[str]) -> str:
    """The card's one-line `status_detail` for a review (plan §20): "capability 55–70; salary …"."""
    parts: list[str] = []
    for r in reasons:
        kind, _, rest = r.partition(":")
        if kind == "score_borderline":
            parts.append(f"capability {rest}")
        elif kind == "insufficient_requirements":
            parts.append("no verifiable JD requirements")
        elif kind == "central_work_unsupported":
            parts.append("central work unsupported")
        elif kind == "gate_unclear" and rest.startswith("seniority_title:"):
            parts.append(f"senior title, approve to screen: {rest.partition(':')[2]}")
        elif kind == "gate_unclear":
            gate, _, line = rest.partition(":")
            parts.append(
                f"{gate.replace('_', ' ')} unclear: {line}" if line else f"{gate.replace('_', ' ')} unclear"
            )
        elif kind == "hold":
            flag, _, detail = rest.partition(":")
            parts.append(f"{flag.replace('_', ' ')}: {detail}" if detail else flag.replace("_", " "))
        else:
            parts.append(r)
    return "; ".join(parts)
