"""Reach (TP §4.9). Contract stubs: 501 until WP C6."""

from fastapi import APIRouter, Request

from career_os.api.contacts import not_implemented
from career_os.domain.contracts.people import ContactStep
from career_os.domain.contracts.reach import ReachAdd, ReachDraftBody, ReachOut

router = APIRouter(tags=["reach"])


@router.get("/jobs/{job_id}/reach", response_model=ReachOut)
def get_reach(job_id: int, request: Request) -> ReachOut:
    raise not_implemented()


@router.post("/jobs/{job_id}/reach/people", response_model=ReachOut)
def add_reach_person(job_id: int, body: ReachAdd, request: Request) -> ReachOut:
    raise not_implemented()


@router.post("/jobs/{job_id}/reach/draft", response_model=ContactStep)
def draft_reach(job_id: int, body: ReachDraftBody, request: Request) -> ContactStep:
    raise not_implemented()
