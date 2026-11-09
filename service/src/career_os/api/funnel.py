"""Funnel report (plan §9.7, FR-19/20). Counts come from `stage_events`, never from the current column."""

from datetime import date
from typing import Annotated, Literal, get_args

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from career_os.domain.types import ClosedOutcome, OfferOutcome, RejectionOutcome

router = APIRouter(tags=["funnel"])

FunnelColumn = Literal["queue", "to_apply", "applied", "screening", "interview", "offer"]
REMOVED_BUCKETS = ("gate_failed", "low_score", "manual", "manual_borderline", "other")


class FunnelStage(BaseModel):
    column: FunnelColumn
    reached: int
    conversionFromPrev: float | None


class FunnelOptions(BaseModel):
    """Values the filters can take, from the jobs in the database (so the extension holds no lane list)."""

    sources: list[str]
    lanes: list[str]
    laneLabels: dict[str, str]
    companies: list[str]


class FunnelReport(BaseModel):
    stages: list[FunnelStage]
    rejected: dict[RejectionOutcome, int]
    removed: dict[str, int]  # gate_failed, low_score, manual, manual_borderline, other
    closed: dict[ClosedOutcome, int]
    offers: dict[OfferOutcome, int]  # pending, accepted, declined
    borderlineAwaiting: int  # current count (brief §11)
    options: FunnelOptions


@router.get("/funnel", responses={422: {"description": "invalid date range"}})
def funnel(
    request: Request,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    source: str | None = None,
    lane: str | None = None,
    company: str | None = None,
) -> FunnelReport:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "The start date must be on or before the end date.")
    raw = request.app.state.repo.funnel(
        date_from=date_from.isoformat() if date_from else None,
        date_to=date_to.isoformat() if date_to else None,
        source=source,
        lane=lane,
        company=company,
    )
    stages: list[FunnelStage] = []
    prev: int | None = None
    for col in get_args(FunnelColumn):
        n = int(raw["reached"].get(col, 0))
        conversion = round(n / prev, 2) if prev else None
        stages.append(FunnelStage(column=col, reached=n, conversionFromPrev=conversion))
        prev = n
    removed = dict.fromkeys(REMOVED_BUCKETS, 0)
    for reason, n in raw["removed"].items():
        removed[reason if reason in removed else "other"] += n
    return FunnelReport(
        stages=stages,
        rejected={o: raw["rejected"].get(o, 0) for o in get_args(RejectionOutcome)},
        removed=removed,
        closed={o: raw["closed"].get(o, 0) for o in get_args(ClosedOutcome)},
        offers={o: raw["offers"].get(o, 0) for o in get_args(OfferOutcome)},
        borderlineAwaiting=raw["borderlineAwaiting"],
        options=FunnelOptions(**raw["options"]),
    )
