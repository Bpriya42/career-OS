"""GET /status: agent state, month spend, scan block (Phase B fills the scan block) (TP §4.2)."""

from fastapi import APIRouter, Request

from career_os.db.repos.platform import PlatformRepo
from career_os.domain.contracts.platform import AgentOut, ScanOut, SpendOut, StatusOut

router = APIRouter(tags=["status"])


@router.get("/status", response_model=StatusOut)
def status(request: Request) -> StatusOut:
    repo = request.app.state.repo
    state, detail = PlatformRepo(repo).agent_state()
    usd, _ = repo.month_spend()
    cap = float(repo.settings()["spend.monthlyCapUsd"])
    return StatusOut(
        agent=AgentOut(state=state, detail=detail),
        spend=SpendOut(monthUsd=round(usd, 4), capUsd=cap),
        scan=ScanOut(lastAt=None, nextAt=None, running=False),
    )
