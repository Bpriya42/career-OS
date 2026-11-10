"""Settings and spend (plan §9.4). Provider/model per step can be switched here (D21, §10.1a)."""

import logging
import os
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from career_os.domain.settings import EDITABLE, models_by_provider, validate_settings

router = APIRouter(tags=["settings"])
log = logging.getLogger("career_os.api")


class SpendRow(BaseModel):
    """Month-to-date spend per step (`llm_calls.purpose`: screening, research, kit, …) and model."""

    step: str
    provider: str
    model: str
    calls: int
    usd: float


class Spend(BaseModel):
    monthUsd: float
    capUsd: float
    calls: int
    byStep: list[SpendRow]  # most expensive first


class SettingsOut(BaseModel):
    values: dict[str, str]
    models: dict[str, list[str]]  # priced model IDs per provider (rules/pricing.json)
    keys: dict[str, bool]  # which provider API keys are set in .env
    resumed: int = 0  # jobs paused by the cap that a raised cap sent back to their step (PATCH only)


@router.get("/spend")
def spend(request: Request) -> Spend:
    repo = request.app.state.repo
    usd, calls = repo.month_spend()
    rows = [
        SpendRow(
            step=r["purpose"],
            provider=r["provider"],
            model=r["model"],
            calls=r["calls"],
            usd=round(r["usd"], 4),
        )
        for r in repo.month_spend_breakdown()
    ]
    cap = float(repo.settings()["spend.monthlyCapUsd"])
    return Spend(monthUsd=round(usd, 4), capUsd=cap, calls=calls, byStep=rows)


def allow_fake() -> bool:
    """The fake provider is for tests and e2e only; the API layer reads the flag, never `domain/`."""
    return os.environ.get("CAREER_OS_ALLOW_FAKE") == "1"


def _out(request: Request) -> SettingsOut:
    s = request.app.state.repo.settings()
    return SettingsOut(
        values={k: s[k] for k in EDITABLE},
        models=models_by_provider(list(request.app.state.rules.pricing.models), allow_fake()),
        keys={
            "anthropic": bool(os.environ.get("ANTHROPIC_API_KEY")),
            "openai": bool(os.environ.get("OPENAI_API_KEY")),
        },
    )


@router.get("/settings")
def get_settings(request: Request) -> SettingsOut:
    return _out(request)


@router.patch("/settings", responses={422: {"description": "invalid value; nothing was saved"}})
def patch_settings(body: dict[str, str | int | float], request: Request) -> SettingsOut:
    """Any subset of the editable keys. The merged result is validated as a whole, then saved at once."""
    repo = request.app.state.repo
    unknown = sorted(set(body) - set(EDITABLE))
    if unknown:
        raise HTTPException(422, f"unknown setting: {', '.join(unknown)}.")
    changes = {k: str(v).strip() for k, v in body.items()}
    errors = validate_settings(
        repo.settings() | changes, list(request.app.state.rules.pricing.models), allow_fake()
    )
    if errors:
        raise HTTPException(422, " ".join(errors))
    repo.update_settings(changes)
    log.info("settings changed: %s", ", ".join(sorted(changes)))
    out = _out(request)
    # A raised cap resumes the runs it paused; they continue from the step they stopped at (§9.6 outputs).
    if "spend.monthlyCapUsd" in changes and repo.month_spend_usd() < float(changes["spend.monthlyCapUsd"]):
        out.resumed = repo.resume_spend_capped(datetime.now(UTC).isoformat())
        if out.resumed:
            log.info("spend cap raised: %d paused jobs resumed", out.resumed)
    return out
