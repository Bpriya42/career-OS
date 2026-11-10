"""Scan endpoints (TP §4.5). 501 not_implemented until WP B4 fills them in."""

from fastapi import APIRouter

from career_os.api.errors import ApiError
from career_os.domain.contracts.discover import ScanStartIn, ScanStatus
from career_os.domain.contracts.tasks import TaskOut

router = APIRouter(tags=["scans"])


@router.post("/scans", status_code=202, response_model=TaskOut)
def start_scan(body: ScanStartIn | None = None) -> TaskOut:
    raise ApiError(501, "This is not available yet.", "not_implemented")


@router.get("/scans/latest", response_model=ScanStatus)
def latest_scan() -> ScanStatus:
    raise ApiError(501, "This is not available yet.", "not_implemented")
