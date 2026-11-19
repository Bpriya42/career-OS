"""Capture: instant check for the extension popup (TP §4.7). Contract stub: 501 until WP C4."""

from fastapi import APIRouter, Request

from career_os.api.contacts import not_implemented
from career_os.domain.contracts.capture import InstantCheck, InstantCheckIn

router = APIRouter(tags=["capture"])


@router.post("/jobs/check", response_model=InstantCheck)
def instant_check(body: InstantCheckIn, request: Request) -> InstantCheck:
    raise not_implemented()
