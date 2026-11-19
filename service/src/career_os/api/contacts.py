"""Contacts (TP §4.8). Contract stubs: every endpoint answers 501 until WP C4 fills it."""

from fastapi import APIRouter, Request

from career_os.api.errors import ApiError
from career_os.domain.contracts.people import (
    ContactCreate,
    ContactDetail,
    ContactList2,
    ContactOut,
    ContactPatch2,
    StatusBody,
    TagsBody,
)

router = APIRouter(tags=["contacts"])


def not_implemented() -> ApiError:
    return ApiError(501, "Not implemented yet.", "not_implemented")


@router.get("/contacts", response_model=ContactList2)
def list_contacts(
    request: Request,
    q: str | None = None,
    companyId: int | None = None,
    campaignId: int | None = None,
    status: str | None = None,
    tag: str | None = None,
) -> ContactList2:
    raise not_implemented()


@router.post("/contacts", status_code=201, response_model=ContactOut)
def create_contact(body: ContactCreate, request: Request) -> ContactOut:
    raise not_implemented()


@router.get("/contacts/{contact_id}", response_model=ContactDetail)
def get_contact(contact_id: int, request: Request) -> ContactDetail:
    raise not_implemented()


@router.patch("/contacts/{contact_id}", response_model=ContactOut)
def patch_contact(contact_id: int, body: ContactPatch2, request: Request) -> ContactOut:
    raise not_implemented()


@router.delete("/contacts/{contact_id}", status_code=204)
def delete_contact(contact_id: int, request: Request) -> None:
    raise not_implemented()


@router.post("/contacts/{contact_id}/status", response_model=ContactOut)
def set_status(contact_id: int, body: StatusBody, request: Request) -> ContactOut:
    raise not_implemented()


@router.put("/contacts/{contact_id}/tags", response_model=ContactOut)
def set_tags(contact_id: int, body: TagsBody, request: Request) -> ContactOut:
    raise not_implemented()
