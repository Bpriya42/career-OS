"""Company endpoints (TP §4.6)."""

from fastapi import APIRouter, Request

from career_os.api.errors import ApiError
from career_os.api.tasks import to_out
from career_os.bridge import env as benv
from career_os.db.repos.companies import CompaniesRepo, DuplicateCompany
from career_os.db.repos.tasks import TasksRepo
from career_os.domain.contracts.companies import (
    BulkCompaniesIn,
    BulkCompaniesOut,
    CompanyIn,
    CompanyList,
    CompanyPatch,
    CompanyRow,
    DiscoverNamesIn,
    SkippedCompany,
)
from career_os.domain.contracts.tasks import TaskOut

router = APIRouter(tags=["companies"])
DUPLICATE = "That company is already tracked."


def _repo(request: Request) -> CompaniesRepo:
    return CompaniesRepo(request.app.state.repo)


def _name(raw: str) -> str:
    name = (raw or "").strip()
    if not name:
        raise ApiError(422, "Company name is required.")
    return name


@router.get("/companies", response_model=CompanyList)
def list_companies(request: Request) -> CompanyList:
    return CompanyList(companies=_repo(request).list_rows())


@router.post("/companies", status_code=201, response_model=CompanyRow)
def create_company(body: CompanyIn, request: Request) -> CompanyRow:
    repo = _repo(request)
    try:
        cid = repo.insert(
            _name(body.name),
            careers_url=body.careersUrl or "",
            api_url=body.apiUrl,
            provider=body.provider,
            tier=body.tier or "B",
            source="manual",
        )
    except DuplicateCompany as e:
        raise ApiError(409, DUPLICATE, "duplicate") from e
    return repo.get_row(cid)


@router.post("/companies/discover", status_code=202, response_model=TaskOut)
def discover_boards(body: DiscoverNamesIn, request: Request) -> TaskOut:
    names = [n.strip() for n in body.names if n.strip()]
    if not names:
        raise ApiError(422, "Enter at least one company name.")
    try:
        benv.node_path()
        if not (benv.vendor_dir(request.app.state.cfg) / "discover-ats.mjs").exists():
            raise benv.BridgeUnavailable("The career-ops tools are not installed.")
    except benv.BridgeUnavailable as e:
        raise ApiError(503, str(e), "dependency_missing") from e
    tasks = TasksRepo(request.app.state.repo)
    return to_out(tasks.get(tasks.enqueue("discover_ats", {"names": names})))


@router.post("/companies/bulk", response_model=BulkCompaniesOut)
def bulk_companies(body: BulkCompaniesIn, request: Request) -> BulkCompaniesOut:
    if not body.entries:
        raise ApiError(422, "Nothing to add.")
    repo = _repo(request)
    added: list[CompanyRow] = []
    skipped: list[SkippedCompany] = []
    for e in body.entries:
        name = (e.name or "").strip()
        if not name:
            skipped.append(SkippedCompany(name="", reason="Name is empty."))
            continue
        try:
            cid = repo.insert(
                name,
                careers_url=e.careersUrl or "",
                api_url=e.apiUrl,
                provider=e.provider,
                tier=e.tier or "B",
                source="discovered",
            )
        except DuplicateCompany:
            skipped.append(SkippedCompany(name=name, reason="Already tracked."))
        else:
            added.append(repo.get_row(cid))
    return BulkCompaniesOut(added=added, skipped=skipped)


@router.patch("/companies/{company_id}", response_model=CompanyRow)
def patch_company(company_id: int, body: CompanyPatch, request: Request) -> CompanyRow:
    repo = _repo(request)
    if repo.get_raw(company_id) is None:
        raise ApiError(404, "Company not found.")
    sent = body.model_fields_set
    fields: dict = {}
    if body.name is not None:
        fields["name"] = _name(body.name)
    if body.tier is not None:
        fields["tier"] = body.tier
    if body.enabled is not None:
        fields["enabled"] = int(body.enabled)
    if "careersUrl" in sent:
        fields["careers_url"] = (body.careersUrl or "").strip()
    if "apiUrl" in sent:
        fields["api_url"] = body.apiUrl or None
    if "provider" in sent:
        fields["provider"] = body.provider or None
    try:
        repo.update(company_id, fields)
    except DuplicateCompany as e:
        raise ApiError(409, DUPLICATE, "duplicate") from e
    return repo.get_row(company_id)


@router.delete("/companies/{company_id}", status_code=204)
def delete_company(company_id: int, request: Request) -> None:
    if not _repo(request).delete(company_id):
        raise ApiError(404, "Company not found.")
