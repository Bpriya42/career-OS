"""Campaigns (TP §4.10). Contract stubs: 501 until WP C5."""

from fastapi import APIRouter, Request

from career_os.api.contacts import not_implemented
from career_os.domain.contracts.campaigns import (
    Campaign,
    CampaignDetail,
    CampaignIn,
    CampaignList,
    CampaignPatch,
    MembersBody,
)

router = APIRouter(tags=["campaigns"])


@router.get("/campaigns", response_model=CampaignList)
def list_campaigns(request: Request) -> CampaignList:
    raise not_implemented()


@router.post("/campaigns", status_code=201, response_model=Campaign)
def create_campaign(body: CampaignIn, request: Request) -> Campaign:
    raise not_implemented()


@router.get("/campaigns/{campaign_id}", response_model=CampaignDetail)
def get_campaign(
    campaign_id: int, request: Request, status: str | None = None, tag: str | None = None
) -> CampaignDetail:
    raise not_implemented()


@router.patch("/campaigns/{campaign_id}", response_model=Campaign)
def patch_campaign(campaign_id: int, body: CampaignPatch, request: Request) -> Campaign:
    raise not_implemented()


@router.post("/campaigns/{campaign_id}/members", response_model=CampaignDetail)
def add_members(campaign_id: int, body: MembersBody, request: Request) -> CampaignDetail:
    raise not_implemented()


@router.delete("/campaigns/{campaign_id}/members/{contact_id}", status_code=204)
def remove_member(campaign_id: int, contact_id: int, request: Request) -> None:
    raise not_implemented()
