"""Settings and spend (plan §9.4). Phase 2 adds `GET /spend`; the Settings page arrives in Phase 5."""

from fastapi import APIRouter, Request
from pydantic import BaseModel

router = APIRouter(tags=["settings"])


class Spend(BaseModel):
    monthUsd: float
    capUsd: float
    calls: int


@router.get("/spend")
def spend(request: Request) -> Spend:
    repo = request.app.state.repo
    usd, calls = repo.month_spend()
    return Spend(monthUsd=round(usd, 4), capUsd=float(repo.settings()["spend.monthlyCapUsd"]), calls=calls)
