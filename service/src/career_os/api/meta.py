"""`GET /meta` — columns and allowed moves, so the extension holds no rules (plan §7.8)."""

from fastapi import APIRouter, Request
from pydantic import BaseModel

from career_os.domain.board import CLOSABLE_FROM, MANUAL_TRANSITIONS, can_move, derive_rejection_outcome
from career_os.domain.types import COLUMN_LABEL, COLUMNS, ClosedOutcome, Column, RejectionOutcome

router = APIRouter(tags=["meta"])

CLOSED_LABEL: dict[ClosedOutcome, str] = {
    "accepted": "Accepted",
    "withdrew": "Withdrew",
    "closed_business_needs": "Closed — business needs",
}
REJECTION_LABEL: dict[RejectionOutcome, str] = {
    "rejected_direct": "Rejected — no screen",
    "rejected_after_screen": "Rejected after screen",
    "rejected_after_interview": "Rejected after interview",
}


class Meta(BaseModel):
    columns: list[Column]
    labels: dict[Column, str]
    transitions: dict[Column, list[Column]]
    closableFrom: list[Column]
    closedOutcomes: dict[ClosedOutcome, str]
    rejectionOutcomes: dict[RejectionOutcome, str]
    rejectionFrom: dict[Column, RejectionOutcome]  # outcome the server records for a drop from each column
    thresholds: dict[str, int]


@router.get("/meta")
def meta(request: Request) -> Meta:
    s = request.app.state.repo.settings()
    return Meta(
        columns=list(COLUMNS),
        labels=COLUMN_LABEL,
        transitions={k: list(v) for k, v in MANUAL_TRANSITIONS.items()},
        closableFrom=list(CLOSABLE_FROM),
        closedOutcomes=CLOSED_LABEL,
        rejectionOutcomes=REJECTION_LABEL,
        rejectionFrom={c: derive_rejection_outcome(c) for c in COLUMNS if can_move(c, "rejected")},
        thresholds={
            k: int(s[f"{p}.{k}"])
            for p, k in (
                ("fit", "passCutoff"),
                ("fit", "reviewBandFloor"),
                ("resume", "sendThreshold"),
                ("verdict", "freshPostingHours"),
            )
        },
    )
