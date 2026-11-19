"""People queue ranking (TP §4.8). Pure."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .decision import Decision

SCORE_REFERRAL_OPEN_JOB = 100
SCORE_REPLY = 80
SCORE_JOB_STEP = 60
SCORE_CAMPAIGN_STEP = 40
SCORE_NUDGE = 20
CAP_DUE = "Tomorrow (daily cap)"
DUE_LABEL = {
    "connection_note": "Connection note",
    "question": "Question",
    "stay_in_touch": "Stay in touch",
    "referral_ask": "Referral ask",
    "nudge": "Nudge",
    "reply": "Reply waiting",
}


@dataclass(frozen=True)
class QueueCandidate:
    key: str  # "step:<id>" | "trigger:<id>" | "reply:<contactId>" | "job:<jobId>"
    contact_id: int | None
    name: str
    company: str
    for_type: str  # job | campaign
    for_id: int
    for_label: str
    kind: str  # StepKind; "reply" for a reply waiting
    due_at: datetime | None = None
    last_contacted_at: datetime | None = None
    company_has_open_job: bool = False
    needs_contact: bool = False  # job row without a contact


@dataclass(frozen=True)
class QueueRowOut:
    key: str
    contact_id: int | None
    name: str
    company: str
    for_type: str
    for_id: int
    for_label: str
    due: str
    due_at: datetime | None
    last_contacted_at: datetime | None
    action: str
    rank: int


def score(c: QueueCandidate) -> tuple[int, str]:
    if c.kind == "referral_ask" and c.company_has_open_job:
        return SCORE_REFERRAL_OPEN_JOB, "referral_open_job"
    if c.kind == "reply":
        return SCORE_REPLY, "reply_waiting"
    if c.kind == "nudge":
        return SCORE_NUDGE, "nudge"
    if c.for_type == "job":
        return SCORE_JOB_STEP, "job_step"
    return SCORE_CAMPAIGN_STEP, "campaign_step"


def rank(
    rows: list[QueueCandidate],
    now: datetime,
    cap_used: int,
    cap: int,
    *,
    rule_ref: str = "domain/contact_queue@v1",
) -> tuple[list[QueueRowOut], list[Decision]]:
    far = datetime.max.replace(tzinfo=now.tzinfo)
    scored = sorted(((score(c), c) for c in rows), key=lambda sc: (-sc[0][0], sc[1].due_at or far, sc[1].key))
    out: list[QueueRowOut] = []
    decisions: list[Decision] = []
    used = cap_used
    for n, ((pts, category), c) in enumerate(scored, start=1):
        due = DUE_LABEL.get(c.kind, c.kind)
        action = "find_and_draft" if c.needs_contact else "open"
        capped = False
        if c.kind == "connection_note":
            if used >= cap:
                due, action, capped = CAP_DUE, "open", True
            else:
                used += 1
        out.append(
            QueueRowOut(
                c.key,
                c.contact_id,
                c.name,
                c.company,
                c.for_type,
                c.for_id,
                c.for_label,
                due,
                c.due_at,
                c.last_contacted_at,
                action,
                n,
            )
        )
        decisions.append(
            Decision(
                kind="contact_queue_rank",
                subject_type="contact",
                subject_id=c.contact_id,
                inputs={
                    "key": c.key,
                    "kind": c.kind,
                    "forType": c.for_type,
                    "companyHasOpenJob": c.company_has_open_job,
                    "dueAt": c.due_at.isoformat() if c.due_at else None,
                    "capUsed": cap_used,
                    "cap": cap,
                    "now": now.isoformat(),
                },
                rule_ref=rule_ref,
                result={"rank": n, "score": pts, "category": category, "capped": capped, "due": due},
                result_key=f"rank:{n}",
            )
        )
    return out, decisions
