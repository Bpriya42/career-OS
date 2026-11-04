"""Contacts and their links to jobs (plan §9.4, FR-7, FR-8)."""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, model_validator

from career_os.domain.models import Contact, ContactIn, ContactPatch
from career_os.worker.card import refresh_cards

router = APIRouter(tags=["contacts"])


class ContactOut(BaseModel):
    contact: Contact


class ContactList(BaseModel):
    contacts: list[Contact]


class LinkBody(BaseModel):
    """Link an existing contact (`contactId`) or create one and link it (`contact`)."""

    contactId: int | None = None
    contact: ContactIn | None = None

    @model_validator(mode="after")
    def one_of(self) -> "LinkBody":
        if (self.contactId is None) == (self.contact is None):
            raise ValueError("send either contactId or contact")
        return self


def _now() -> str:
    return datetime.now(UTC).isoformat()


@router.get("/contacts")
def list_contacts(request: Request, company: str | None = None) -> ContactList:
    return ContactList(contacts=request.app.state.repo.list_contacts(company))


@router.post("/contacts", status_code=201)
def create_contact(body: ContactIn, request: Request) -> ContactOut:
    repo = request.app.state.repo
    contact_id = repo.insert_contact(body, _now())
    _refresh(request, repo.jobs_for_contact(contact_id))  # a contact at the company changes access
    return ContactOut(contact=repo.get_contact(contact_id))


@router.patch("/contacts/{contact_id}")
def update_contact(contact_id: int, body: ContactPatch, request: Request) -> ContactOut:
    repo = request.app.state.repo
    repo.get_contact(contact_id) or _404()
    before = repo.jobs_for_contact(contact_id)  # its company may change
    repo.update_contact(contact_id, body, _now())
    _refresh(request, before + repo.jobs_for_contact(contact_id))
    return ContactOut(contact=repo.get_contact(contact_id))


@router.delete("/contacts/{contact_id}", status_code=204)
def delete_contact(contact_id: int, request: Request) -> Response:
    repo = request.app.state.repo
    repo.get_contact(contact_id) or _404()
    affected = repo.jobs_for_contact(contact_id)
    repo.delete_contact(contact_id)
    _refresh(request, affected)
    return Response(status_code=204)


@router.post("/jobs/{job_id}/contacts")
def link_contact(job_id: int, body: LinkBody, request: Request) -> ContactList:
    repo = request.app.state.repo
    if repo.get_job(job_id) is None:
        raise HTTPException(404, "job not found")
    if body.contact is not None:
        contact_id = repo.insert_contact(body.contact, _now())
    else:
        assert body.contactId is not None
        contact_id = body.contactId
        repo.get_contact(contact_id) or _404()
    repo.link_contact(job_id, contact_id)
    _refresh(request, [job_id, *repo.jobs_for_contact(contact_id)])
    return ContactList(contacts=repo.contacts_for_job(job_id))


@router.delete("/jobs/{job_id}/contacts/{contact_id}")
def unlink_contact(job_id: int, contact_id: int, request: Request) -> ContactList:
    repo = request.app.state.repo
    if repo.get_job(job_id) is None:
        raise HTTPException(404, "job not found")
    repo.unlink_contact(job_id, contact_id)
    _refresh(request, [job_id])
    return ContactList(contacts=repo.contacts_for_job(job_id))


def _refresh(request: Request, job_ids: list[int]) -> None:
    """Contacts changed: recompute access, outlook, badge and first move in code (§9.5). No model call."""
    refresh_cards(request.app.state.repo, request.app.state.rules, job_ids)


def _404():
    raise HTTPException(404, "contact not found")
