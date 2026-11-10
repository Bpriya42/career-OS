"""Company endpoints (TP §4.6). 501 not_implemented until WP B6 fills them in."""

from fastapi import APIRouter

from career_os.api.errors import ApiError
from career_os.domain.contracts.companies import (
    BulkCompaniesIn,
    BulkCompaniesOut,
    CompanyIn,
    CompanyList,
    CompanyPatch,
    CompanyRow,
    DiscoverNamesIn,
)
from career_os.domain.contracts.tasks import TaskOut

router = APIRouter(tags=["companies"])


def _not_implemented() -> ApiError:
    return ApiError(501, "This is not available yet.", "not_implemented")


@router.get("/companies", response_model=CompanyList)
def list_companies() -> CompanyList:
    raise _not_implemented()


@router.post("/companies", status_code=201, response_model=CompanyRow)
def create_company(body: CompanyIn) -> CompanyRow:
    raise _not_implemented()


@router.post("/companies/discover", status_code=202, response_model=TaskOut)
def discover_boards(body: DiscoverNamesIn) -> TaskOut:
    raise _not_implemented()


@router.post("/companies/bulk", response_model=BulkCompaniesOut)
def bulk_companies(body: BulkCompaniesIn) -> BulkCompaniesOut:
    raise _not_implemented()


@router.patch("/companies/{company_id}", response_model=CompanyRow)
def patch_company(company_id: int, body: CompanyPatch) -> CompanyRow:
    raise _not_implemented()


@router.delete("/companies/{company_id}", status_code=204)
def delete_company(company_id: int) -> None:
    raise _not_implemented()
