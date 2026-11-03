"""`GET /health` — the only route without a token (plan §9.4)."""

import subprocess

from fastapi import APIRouter, Request
from pydantic import BaseModel, ValidationError

from career_os.profile import ProfileError, load_profile

router = APIRouter(tags=["health"])


class Health(BaseModel):
    ok: bool
    profile: str  # "ok" or what is wrong (never file contents)
    latex: str  # path + first line of `pdflatex --version`, or "not found"
    apiKey: bool  # ANTHROPIC_API_KEY set
    openaiKey: bool  # OPENAI_API_KEY set
    rules: str


def _profile_status(request: Request) -> str:
    cfg, rules = request.app.state.cfg, request.app.state.rules
    try:
        load_profile(cfg.profile_dir, rules.lanes)
    except ProfileError as e:
        return str(e)
    except ValidationError as e:  # its message would echo personal values
        return f"profile/settings.json is invalid ({e.error_count()} errors)"
    return "ok"


def _latex_status(latex_bin: str | None) -> str:
    if not latex_bin:
        return "not found"
    try:
        out = subprocess.run(
            [latex_bin, "--version"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return "not found"
    return f"{latex_bin} — {(out.splitlines() or ['(no version output)'])[0]}"


@router.get("/health")
def health(request: Request) -> Health:
    cfg = request.app.state.cfg
    return Health(
        ok=True,
        profile=_profile_status(request),
        latex=_latex_status(cfg.latex_bin),
        apiKey=cfg.api_key_set,
        openaiKey=cfg.openai_key_set,
        rules="ok",  # invalid rules stop the service at start-up
    )
