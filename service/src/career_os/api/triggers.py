"""Triggers (TP §4.10). Contract stubs: 501 until WP C5."""

from fastapi import APIRouter, Request

from career_os.api.contacts import not_implemented
from career_os.domain.contracts.campaigns import TriggerIn
from career_os.domain.contracts.people import ContactOut, TriggerOut

router = APIRouter(tags=["triggers"])


@router.post("/contacts/{contact_id}/triggers", response_model=TriggerOut)
def add_trigger(contact_id: int, body: TriggerIn, request: Request) -> TriggerOut:
    raise not_implemented()


@router.delete("/triggers/{trigger_id}", status_code=204)
def delete_trigger(trigger_id: int, request: Request) -> None:
    raise not_implemented()


@router.post("/contacts/{contact_id}/ready", response_model=ContactOut)
def mark_ready(contact_id: int, request: Request) -> ContactOut:
    raise not_implemented()
