"""Capture: extension popup contracts (TP §4.7). Mirrors shared/types/capture.ts."""

from typing import Literal

from pydantic import BaseModel

from career_os.domain.models import JobDraft, JobSummary
from career_os.domain.types import GateName


class InstantGate(BaseModel):
    gate: GateName
    outcome: Literal["pass", "fail", "unclear"]
    note: str


class InstantCheckIn(BaseModel):
    draft: JobDraft


class InstantCheck(BaseModel):
    gates: list[InstantGate]
    capabilityHint: str | None
    peopleCount: int
    duplicates: list[JobSummary]
