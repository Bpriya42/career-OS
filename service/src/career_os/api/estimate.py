"""GET /estimate: spend estimate for an action, from history or typical tokens (TP §4.2)."""

import json
from typing import Any

from fastapi import APIRouter, Query, Request

from career_os.db.repos.platform import PlatformRepo
from career_os.domain.contracts.platform import EstimateAction, EstimateOut
from career_os.domain.settings import provider_of

router = APIRouter(tags=["estimate"])

ACTION_PROMPTS: dict[str, list[str]] = {
    "screen": ["screening"],
    "tailor": ["research", "kit", "resume", "audit", "fit_edit", "scoring"],
    "cover_letter": ["cover_letter"],
    "answer": ["answer"],
    "note": ["outreach_note"],
    "followup": ["followup_email"],
    "contest": ["contest_match", "contest_rewrite"],
    "resume_edit": ["audit", "score"],
}

# Built-in table identical to TP §4.2; rules/pricing.json `typicalTokens` (added by WP A5) overrides it.
DEFAULT_TYPICAL: dict[str, dict[str, int]] = {
    "screening": {"input": 9000, "output": 1500},
    "research": {"input": 3000, "output": 2500, "webSearches": 3},
    "kit": {"input": 14000, "output": 3500},
    "resume": {"input": 16000, "output": 4000},
    "audit": {"input": 18000, "output": 2500},
    "fit_edit": {"input": 6000, "output": 1500},
    "scoring": {"input": 8000, "output": 1500},
    "cover_letter": {"input": 12000, "output": 600},
    "answer": {"input": 12000, "output": 500},
    "outreach_note": {"input": 9000, "output": 300},
    "followup_email": {"input": 6000, "output": 300},
    "contest_match": {"input": 9000, "output": 400},
    "contest_rewrite": {"input": 4000, "output": 300},
}
ALIASES = {"score": "scoring"}  # the resume_edit mapping says `score`; the token table says `scoring`


def _group(prompt_id: str) -> str:
    if prompt_id in ("screening", "research", "kit"):
        return prompt_id
    if prompt_id in ("resume", "fit_edit"):
        return "resume"
    if prompt_id in ("audit", "score", "scoring"):
        return "audit"
    return "outreach"


def _model_for(settings: dict[str, str], group: str) -> str:
    """The model set for a group; falls back to the generation or screening model until A5 adds groups."""
    for key in (f"model.{group}", "model.generation", "model.screening"):
        if settings.get(key):
            return settings[key]
    return "claude-opus-5-5"


def _typical_table(request: Request) -> dict[str, Any]:
    table: dict[str, Any] = dict(DEFAULT_TYPICAL)
    try:
        raw = json.loads((request.app.state.cfg.rules_dir / "pricing.json").read_text(encoding="utf-8"))
        table.update(raw.get("typicalTokens") or {})
    except (OSError, ValueError):
        pass
    return table


@router.get("/estimate", response_model=EstimateOut)
def estimate(
    request: Request,
    action: EstimateAction,
    count: int = Query(default=1, ge=1),
    jobId: int | None = None,
) -> EstimateOut:
    repo = request.app.state.repo
    pricing = request.app.state.rules.pricing
    settings = repo.settings()
    platform = PlatformRepo(repo)
    typical = _typical_table(request)
    ids = ACTION_PROMPTS.get(action, [])
    per_item, all_history, models = 0.0, True, []
    for pid in ids:
        model = _model_for(settings, _group(pid))
        models.append(model)
        mean = platform.prompt_mean_cost(pid)
        if mean is not None:
            per_item += mean
            continue
        all_history = False
        t = typical.get(ALIASES.get(pid, pid)) or {}
        price = pricing.models.get(model)
        if price is None:
            continue
        per_item += (t.get("input", 0) * price.input + t.get("output", 0) * price.output) / 1e6
        per_item += t.get("webSearches", 0) * pricing.webSearchPer1000.get(provider_of(model), 0.0) / 1000
    per_item = round(per_item, 4)
    return EstimateOut(
        action=action,
        count=count,
        usd=round(per_item * count, 4),
        perItemUsd=per_item,
        model=models[-1] if len(set(models)) == 1 else ", ".join(dict.fromkeys(models)),
        basis="history" if ids and all_history else "typical",
    )
