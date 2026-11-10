"""Company suggestion endpoints (TP §4.6). 501 not_implemented until WP B6 fills them in."""

from fastapi import APIRouter

from career_os.api.errors import ApiError
from career_os.domain.contracts.companies import CompanyRow, SuggestionAddIn, SuggestionsOut
from career_os.domain.contracts.tasks import TaskOut

router = APIRouter(tags=["suggestions"])


def _not_implemented() -> ApiError:
    return ApiError(501, "This is not available yet.", "not_implemented")


@router.get("/company-suggestions", response_model=SuggestionsOut)
def list_suggestions() -> SuggestionsOut:
    raise _not_implemented()


@router.post("/company-suggestions/refresh", status_code=202, response_model=TaskOut)
def refresh_suggestions() -> TaskOut:
    raise _not_implemented()


@router.post("/company-suggestions/{suggestion_id}/add", response_model=CompanyRow)
def add_suggestion(suggestion_id: int, body: SuggestionAddIn | None = None) -> CompanyRow:
    raise _not_implemented()


@router.post("/company-suggestions/{suggestion_id}/dismiss", status_code=204)
def dismiss_suggestion(suggestion_id: int) -> None:
    raise _not_implemented()
