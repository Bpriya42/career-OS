"""Discover endpoints (TP §4.5). Every route answers 501 not_implemented until WP B5 fills it in."""

from fastapi import APIRouter, Query

from career_os.api.errors import ApiError
from career_os.api.jobs import JobOut
from career_os.domain.contracts.discover import (
    AlertImportOut,
    DiscoverOut,
    EvaluateAllIn,
    FilteredOut,
    LinkedinAlertIn,
    ScanResultRow,
    SkipIn,
)
from career_os.domain.contracts.tasks import TaskOut

router = APIRouter(tags=["discover"])


def _not_implemented() -> ApiError:
    return ApiError(501, "This is not available yet.", "not_implemented")


@router.get("/discover", response_model=DiscoverOut)
def get_discover(days: int = Query(default=7, ge=1)) -> DiscoverOut:
    raise _not_implemented()


@router.get("/discover/filtered", response_model=FilteredOut)
def get_filtered(runId: int | None = None) -> FilteredOut:
    raise _not_implemented()


@router.post("/discover/evaluate-all", status_code=202, response_model=TaskOut)
def evaluate_all(body: EvaluateAllIn) -> TaskOut:
    raise _not_implemented()


@router.post("/discover/linkedin-alert", response_model=AlertImportOut)
def linkedin_alert(body: LinkedinAlertIn) -> AlertImportOut:
    raise _not_implemented()


@router.post("/discover/{result_id}/evaluate", status_code=201, response_model=JobOut)
def evaluate(result_id: int) -> JobOut:
    raise _not_implemented()


@router.post("/discover/{result_id}/skip", response_model=ScanResultRow)
def skip(result_id: int, body: SkipIn | None = None) -> ScanResultRow:
    raise _not_implemented()


@router.post("/discover/{result_id}/restore", response_model=ScanResultRow)
def restore(result_id: int) -> ScanResultRow:
    raise _not_implemented()
