"""Campaign and trigger contracts (TP §4.10). Mirrors shared/types/campaigns.ts."""

from typing import Literal

from pydantic import BaseModel

from career_os.domain.contracts.people import ContactSummary
from career_os.domain.types import ContactSource, StepKind, TriggerType

CampaignStatus = Literal["active", "paused", "archived"]


class SequenceStep(BaseModel):
    seqNo: int
    kind: StepKind
    offsetDays: int  # from the previous step's sent_at (step 0: from start)
    after: Literal["start", "sent", "connected", "job_opens"]
    charLimit: int | None
    ask: bool  # false for D0 and D+2 (no ask)
    stopIfNoReply: bool


class Campaign(BaseModel):
    id: int
    name: str
    goal: str
    sequence: list[SequenceStep]
    dailyCap: int | None
    status: CampaignStatus
    createdAt: str
    updatedAt: str


class CampaignSummary(BaseModel):
    id: int
    name: str
    goal: str
    status: CampaignStatus
    members: int
    due: int
    warm: int


class CampaignList(BaseModel):
    campaigns: list[CampaignSummary]


class CampaignIn(BaseModel):
    name: str
    goal: str | None = None
    dailyCap: int | None = None
    sequence: list[SequenceStep] | None = None


class CampaignPatch(BaseModel):
    name: str | None = None
    goal: str | None = None
    dailyCap: int | None = None
    sequence: list[SequenceStep] | None = None
    status: CampaignStatus | None = None


class CampaignMemberRow(BaseModel):
    contact: ContactSummary
    whyThem: str
    when: str  # "D+2 question" | "Job opened: AI Engineer"
    whenAt: str | None
    source: ContactSource
    inSequence: bool


class CampaignDetail(BaseModel):
    campaign: Campaign
    members: list[CampaignMemberRow]
    tags: list[str]
    conflicts: list[ContactSummary]


class MembersBody(BaseModel):
    contactIds: list[int]
    startSequence: bool | None = None


class TriggerIn(BaseModel):
    type: TriggerType
    date: str | None = None  # LocalDay
