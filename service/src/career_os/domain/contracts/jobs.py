"""Jobs and board contracts (TP §4.3). Mirrors jobs.ts."""

from typing import Literal

from pydantic import BaseModel

from career_os.domain.types import ClosedOutcome, Column, OfferOutcome, RejectionOutcome

StepState = Literal["done", "now", "todo"]
JobStep = Literal["decide", "prepare", "reach", "apply", "followup"]
ImportedStatus = Literal[
    "Not applied",
    "Applied",
    "Screen",
    "Interview",
    "Offer",
    "Accepted",
    "Rejected - no response",
    "Rejected after screen",
    "Rejected after interview",
    "Closed - business needs",
    "Withdrew",
    "Skipped",
]


class JobSteps(BaseModel):
    decide: StepState
    prepare: StepState
    reach: StepState
    apply: StepState
    followup: StepState


class MoveBody(BaseModel):
    to: Column | None = None
    closedOutcome: ClosedOutcome | None = None
    note: str | None = None
    rejectionOutcome: RejectionOutcome | None = None  # overrides the derived outcome ("Rejected from?")
    offerOutcome: OfferOutcome | None = None  # used when to = "offer"; default "pending"


class OfferBody(BaseModel):
    outcome: OfferOutcome
    note: str | None = None


class ImportStatusBody(BaseModel):
    status: ImportedStatus
