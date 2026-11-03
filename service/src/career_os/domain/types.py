from typing import Literal

Column = Literal["queue", "to_apply", "applied", "screening", "interview", "rejected", "removed"]
COLUMNS: tuple[Column, ...] = (
    "queue",
    "to_apply",
    "applied",
    "screening",
    "interview",
    "rejected",
    "removed",
)
COLUMN_LABEL: dict[Column, str] = {
    "queue": "Queue",
    "to_apply": "To Apply",
    "applied": "Applied",
    "screening": "Screening",
    "interview": "Interview",
    "rejected": "Rejected",
    "removed": "Removed",
}

ProcessingStatus = Literal[
    "awaiting_screening",
    "screening",
    "screening_failed",  # error during screening — retry
    "needs_review",  # borderline score, unclear gate, or hold flag; reasons in jobs.review_reasons
    "awaiting_generation",
    "generating",  # detail in pipeline_runs.step
    "generation_failed",  # error — retry
    "needs_attention",  # truthfulness FAIL, score < threshold after auto-fix, or page fit not reached
    "spend_cap_reached",  # paused by the monthly cap
    "ready",
    "none",  # manual cards after To Apply, removed cards
]

RejectionOutcome = Literal["rejected_direct", "rejected_after_screen", "rejected_after_interview"]
ClosedOutcome = Literal["accepted", "withdrew", "closed_business_needs"]
RemovalReason = Literal["gate_failed", "low_score", "manual_borderline", "manual", "duplicate", "stale"]
Source = Literal["linkedin", "greenhouse", "lever", "ashby", "workday", "jsonld", "manual", "jobradar"]
WorkMode = Literal["remote", "hybrid", "onsite", "unknown"]
EvidenceLabel = Literal["Direct", "Transferable", "Unknown", "Missing"]
Verdict = Literal[
    "Apply now",
    "Apply as a stretch",
    "Apply after a specific fix",
    "Verify before applying",
    "Keep as backup",
    "Skip",
]
ContactStatus = Literal["not_contacted", "messaged", "replied", "referral_committed"]
GateName = Literal["location", "seniority_title", "experience_required", "work_authorization"]
