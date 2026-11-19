"""People and contacts contracts (TP §4.8). Mirrors shared/types/people.ts."""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from career_os.domain.types import ContactSource, ContactStatus, StepKind, StepStatus

ContactRole = Literal["hiring_manager", "engineer", "recruiter", "alumni", "other"]


class ContactSummary(BaseModel):
    id: int
    name: str
    title: str
    company: str
    companyId: int | None
    status: ContactStatus
    inConnections: bool
    lastContactedAt: str | None
    tags: list[str]
    wokeReason: str | None


class ContactOut(ContactSummary):
    linkedinUrl: str
    email: str
    notes: str
    whyThem: str
    source: ContactSource
    connectedOn: str | None
    seqCampaignId: int | None
    seqJobId: int | None
    createdAt: str
    updatedAt: str


class ContactList2(BaseModel):
    contacts: list[ContactSummary]


class AddToJob(BaseModel):
    type: Literal["job"]
    id: int


class AddToCampaign(BaseModel):
    type: Literal["campaign"]
    id: int


class AddToLater(BaseModel):
    type: Literal["later"]


AddTo = Annotated[AddToJob | AddToCampaign | AddToLater, Field(discriminator="type")]


class WhenNow(BaseModel):
    type: Literal["now"]


class WhenJobOpens(BaseModel):
    type: Literal["job_opens"]


class WhenDate(BaseModel):
    type: Literal["date"]
    date: str  # LocalDay


class WhenReady(BaseModel):
    type: Literal["ready"]


ContactWhen = Annotated[WhenNow | WhenJobOpens | WhenDate | WhenReady, Field(discriminator="type")]


class ContactCreate(BaseModel):
    name: str = Field(min_length=1)
    title: str | None = None
    company: str | None = None
    linkedinUrl: str | None = None
    email: str | None = None
    notes: str | None = None
    whyThem: str | None = None
    source: ContactSource
    tags: list[str] | None = None
    addTo: AddTo | None = None  # default later
    contactWhen: ContactWhen | None = None  # default now when addTo is a job, else ready
    role: ContactRole | None = None  # for addTo job


class ContactPatch2(BaseModel):
    name: str | None = None
    title: str | None = None
    company: str | None = None
    linkedinUrl: str | None = None
    email: str | None = None
    notes: str | None = None
    whyThem: str | None = None


class StatusBody(BaseModel):
    status: ContactStatus
    note: str | None = None


class TagsBody(BaseModel):
    tags: list[str]


class DraftBody(BaseModel):
    instructions: str | None = None


class SentBody(BaseModel):
    sentText: str


class StepPatch(BaseModel):
    dueAt: str


class ContactStep(BaseModel):
    id: int
    contactId: int
    jobId: int | None
    campaignId: int | None
    kind: StepKind
    seqNo: int
    dueAt: str | None
    status: StepStatus
    draftText: str | None
    draftLlmCallId: int | None
    sentText: str | None
    sentAt: str | None
    charLimit: int | None
    charCount: int | None


class ContactEvent(BaseModel):
    id: int
    kind: str
    detail: dict[str, Any]
    at: str


class TriggerOut(BaseModel):
    id: int
    type: Literal["date", "job_opens", "funded", "ready"]
    params: dict[str, Any]
    status: Literal["armed", "fired", "cancelled"]
    firedAt: str | None
    label: str


class CampaignRef(BaseModel):
    id: int
    name: str


class ContactJobRef(BaseModel):
    id: int
    title: str
    company: str
    role: str


class ContactDetail(BaseModel):
    contact: ContactOut
    campaigns: list[CampaignRef]
    jobs: list[ContactJobRef]
    steps: list[ContactStep]
    nextStep: ContactStep | None
    triggers: list[TriggerOut]
    timeline: list[ContactEvent]


class QueueFor(BaseModel):
    type: Literal["job", "campaign"]
    id: int
    label: str


class QueueRow(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    key: str  # "step:<id>" | "trigger:<id>" | "reply:<contactId>" | "job:<jobId>"
    contactId: int | None
    name: str  # person, or a role ("Hiring manager") for job rows without a contact
    company: str
    for_: QueueFor = Field(alias="for")
    due: str
    dueAt: str | None
    lastContactedAt: str | None
    action: Literal["find_and_draft", "open"]
    rank: float


class CapToday(BaseModel):
    used: int
    cap: int


class PeopleQueue(BaseModel):
    rows: list[QueueRow]
    capToday: CapToday


class ConnectionsImportResult(BaseModel):
    read: int
    matched: int
    warmPathsAdded: int
    contacts: list[ContactSummary]


CsvField = Literal["name", "title", "company", "linkedinUrl", "email", "notes", "tags"]


class CsvPreview(BaseModel):
    fileToken: str  # server keeps the upload 1 h under data/tmp/
    columns: list[str]
    sample: list[list[str]]
    suggestedMapping: dict[CsvField, str]


class CsvCommit(BaseModel):
    fileToken: str
    mapping: dict[CsvField, str]
    campaignId: int | None = None
    tags: list[str] | None = None


class CsvRowError(BaseModel):
    row: int
    reason: str


class CsvCommitOut(BaseModel):
    imported: int
    duplicates: int
    errors: list[CsvRowError]


class LinksImportBody(BaseModel):
    urls: list[str]
    campaignId: int | None = None


class LinksImportOut(BaseModel):
    created: list[ContactSummary]
    invalid: list[str]
    duplicates: list[ContactSummary]
