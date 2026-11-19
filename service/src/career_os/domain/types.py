from typing import Literal

Column = Literal["queue", "to_apply", "applied", "screening", "interview", "offer", "rejected", "removed"]
COLUMNS: tuple[Column, ...] = (
    "queue",
    "to_apply",
    "applied",
    "screening",
    "interview",
    "offer",
    "rejected",
    "removed",
)
COLUMN_LABEL: dict[Column, str] = {
    "queue": "Queue",
    "to_apply": "To Apply",
    "applied": "Applied",
    "screening": "Screening",
    "interview": "Interview",
    "offer": "Offer",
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
Source = Literal[
    "linkedin",
    "greenhouse",
    "lever",
    "ashby",
    "workday",
    "jsonld",
    "manual",
    "jobradar",
    "scan",
    "linkedin_alert",
    "twin_import",
]
OfferOutcome = Literal["pending", "accepted", "declined"]
StageKey = Literal["in_progress", "applied", "screen", "interview", "offer", "rejected", "skipped"]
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
ContactStatus = Literal[
    "later", "ready", "note_sent", "connected", "replied", "warm", "referral_asked", "referred"
]
ContactSource = Literal["extension", "csv", "connections", "pasted_link", "manual", "reply"]
StepKind = Literal["connection_note", "question", "stay_in_touch", "referral_ask", "nudge", "reply"]
StepStatus = Literal["scheduled", "drafted", "sent", "skipped", "cancelled"]
TriggerType = Literal["date", "job_opens", "funded", "ready"]
GateName = Literal["location", "seniority_title", "experience_required", "work_authorization"]

TaskKind = Literal[
    "scan",
    "retry_board",
    "retry_all",
    "discover_ats",
    "discover_new",
    "company_funded",
    "linkedin_join",
    "evaluate_batch",
    "liveness",
    "housekeeping",
]
TaskStatus = Literal["queued", "running", "succeeded", "failed", "cancelled"]
TriageGroup = Literal["worth", "maybe", "skip", "filtered"]
CompanyTier = Literal["A", "B", "C"]
BoardHealth = Literal["ok", "failing", "unknown"]
