"""Contact steps (TP §4.8). Contract stubs: 501 until WP C5."""

from fastapi import APIRouter, Request

from career_os.api.contacts import not_implemented
from career_os.domain.contracts.people import ContactDetail, ContactStep, DraftBody, SentBody, StepPatch

router = APIRouter(tags=["steps"])


@router.post("/contact-steps/{step_id}/draft", response_model=ContactStep)
def draft_step(step_id: int, body: DraftBody, request: Request) -> ContactStep:
    raise not_implemented()


@router.post("/contact-steps/{step_id}/sent", response_model=ContactDetail)
def step_sent(step_id: int, body: SentBody, request: Request) -> ContactDetail:
    raise not_implemented()


@router.post("/contact-steps/{step_id}/skip", response_model=ContactStep)
def skip_step(step_id: int, request: Request) -> ContactStep:
    raise not_implemented()


@router.patch("/contact-steps/{step_id}", response_model=ContactStep)
def move_step(step_id: int, body: StepPatch, request: Request) -> ContactStep:
    raise not_implemented()
