"""Board health endpoints (TP §4.6). 501 not_implemented until WP B6 fills them in."""

from fastapi import APIRouter

from career_os.api.errors import ApiError
from career_os.domain.contracts.companies import BoardHealthOut
from career_os.domain.contracts.tasks import TaskOut

router = APIRouter(tags=["boards"])


def _not_implemented() -> ApiError:
    return ApiError(501, "This is not available yet.", "not_implemented")


@router.get("/boards/health", response_model=BoardHealthOut)
def board_health() -> BoardHealthOut:
    raise _not_implemented()


@router.post("/boards/retry-all", status_code=202, response_model=TaskOut)
def retry_all() -> TaskOut:
    raise _not_implemented()


@router.post("/boards/{company_id}/retry", status_code=202, response_model=TaskOut)
def retry_board(company_id: int) -> TaskOut:
    raise _not_implemented()
