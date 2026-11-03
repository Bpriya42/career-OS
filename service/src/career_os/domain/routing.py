"""Routing after screening (plan §7.7). Order matters: gate removal, score floor, review, generate."""

from dataclasses import dataclass, field

from career_os.domain.gates import GateReport, SoftFlag


@dataclass(frozen=True)
class Route:
    to: str  # "removed" | "review" | "generate"
    reason: str | None = None  # removed: gate_failed | low_score
    score: int | None = None
    detail: str | None = None
    review_reasons: list[str] = field(default_factory=list)


def route_after_screening(
    report: GateReport, fit_total: int | None, hold_flags: list[SoftFlag], pass_cutoff: int, review_floor: int
) -> Route:
    failed = report.failed
    if failed:
        return Route(
            "removed",
            reason="gate_failed",
            detail=f"GATE FAILED: {failed.gate} — {failed.evidence_line or ''}",
        )
    if fit_total is None:
        raise ValueError("fit score required when no gate failed")
    if fit_total < review_floor:
        return Route(
            "removed", reason="low_score", score=fit_total, detail=f"Fit {fit_total}/100 below {review_floor}"
        )

    reasons: list[str] = []
    if fit_total < pass_cutoff:
        reasons.append(f"score_borderline:{fit_total}")
    reasons += [f"gate_unclear:{g.gate}:{g.evidence_line or ''}" for g in report.unclear]
    reasons += [f"hold:{f.kind}:{f.detail}" for f in hold_flags]
    if reasons:
        return Route("review", score=fit_total, review_reasons=reasons)
    return Route("generate", score=fit_total)


def describe_review(reasons: list[str]) -> str:
    """The card's one-line `status_detail` for a review (plan §20): "borderline 55; salary below floor: …"."""
    parts: list[str] = []
    for r in reasons:
        kind, _, rest = r.partition(":")
        if kind == "score_borderline":
            parts.append(f"borderline {rest}")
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
