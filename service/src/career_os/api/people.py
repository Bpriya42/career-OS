"""People queue (TP §4.8). Contract stub: 501 until WP C4."""

from fastapi import APIRouter, Request

from career_os.api.contacts import not_implemented
from career_os.domain.contracts.people import PeopleQueue

router = APIRouter(tags=["people"])


@router.get("/people/queue", response_model=PeopleQueue)
def people_queue(request: Request) -> PeopleQueue:
    raise not_implemented()
