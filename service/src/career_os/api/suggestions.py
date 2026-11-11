"""Company suggestion endpoints (TP §4.6)."""

from fastapi import APIRouter, Request

from career_os.api.errors import ApiError
from career_os.api.tasks import to_out
from career_os.db.repos.companies import CompaniesRepo
from career_os.db.repos.tasks import TasksRepo
from career_os.domain.contracts.companies import CompanyRow, SuggestionAddIn, SuggestionsOut
from career_os.domain.contracts.tasks import TaskOut

router = APIRouter(tags=["suggestions"])


@router.get("/company-suggestions", response_model=SuggestionsOut)
def list_suggestions(request: Request) -> SuggestionsOut:
    rows = CompaniesRepo(request.app.state.repo).list_suggestions()
    return SuggestionsOut(
        seen=[r for r in rows if r.kind == "seen"], funded=[r for r in rows if r.kind == "funded"]
    )


@router.post("/company-suggestions/refresh", status_code=202, response_model=TaskOut)
def refresh_suggestions(request: Request) -> TaskOut:
    tasks = TasksRepo(request.app.state.repo)
    if tasks.running_or_queued("discover_new") or tasks.running_or_queued("company_funded"):
        raise ApiError(409, "Suggestions are already refreshing.", "busy")
    tasks.enqueue("discover_new")
    # Both run in queue order; the caller polls the later one to know both are done.
    return to_out(tasks.get(tasks.enqueue("company_funded")))


@router.post("/company-suggestions/{suggestion_id}/add", response_model=CompanyRow)
def add_suggestion(suggestion_id: int, request: Request, body: SuggestionAddIn | None = None) -> CompanyRow:
    repo = CompaniesRepo(request.app.state.repo)
    s = repo.get_suggestion(suggestion_id)
    if s is None:
        raise ApiError(404, "Suggestion not found.")
    existing = repo.find_by_name(s["name"])
    if existing is not None:
        cid = existing["id"]
    else:
        cid = repo.insert(
            s["name"],
            tier=(body.tier if body and body.tier else "B"),
            source="funded" if s["kind"] == "funded" else "suggested",
        )
    repo.set_suggestion_status(suggestion_id, "added")
    return repo.get_row(cid)


@router.post("/company-suggestions/{suggestion_id}/dismiss", status_code=204)
def dismiss_suggestion(suggestion_id: int, request: Request) -> None:
    repo = CompaniesRepo(request.app.state.repo)
    if repo.get_suggestion(suggestion_id) is None:
        raise ApiError(404, "Suggestion not found.")
    repo.set_suggestion_status(suggestion_id, "dismissed")
