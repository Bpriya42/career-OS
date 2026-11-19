"""Reach contracts (TP §4.9). Mirrors the Reach types in shared/types/people.ts."""

from pydantic import BaseModel

from career_os.domain.contracts.people import ContactCreate, ContactRole, ContactStep
from career_os.domain.types import ContactStatus, StepKind


class ReachPerson(BaseModel):
    contactId: int
    name: str
    title: str
    why: str  # "In your connections" | "Saved person" | "Alumni" | "ex-Deloitte"
    warm: bool
    status: ContactStatus
    step: ContactStep | None


class RoleToFind(BaseModel):
    role: str
    why: str
    searchString: str
    searchUrl: str


class FirstMoveOut(BaseModel):
    companyType: str
    companyTypeLabel: str
    move: str
    frame: str


class ReachOut(BaseModel):
    jobId: int
    firstMove: FirstMoveOut
    suggested: list[ReachPerson]  # warm first, then others at the company
    rolesToFind: list[RoleToFind]  # from rules/networking.json targetOrder
    charLimit: int  # 300 for connection notes


class ReachAddExisting(BaseModel):
    contactId: int
    role: ContactRole


class ReachAddNew(BaseModel):
    contact: ContactCreate
    role: ContactRole


ReachAdd = ReachAddExisting | ReachAddNew


class ReachDraftBody(BaseModel):
    contactId: int
    kind: StepKind | None = None
