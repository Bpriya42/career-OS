"""`GET /health` — the only route without a token (plan §9.4)."""

import subprocess

from fastapi import APIRouter, Request
from pydantic import BaseModel, ValidationError

from career_os.bridge import env as bridge_env
from career_os.profile import ProfileError, load_profile
from career_os.twin_paths import TWIN_FILES, effective_twin_root
from career_os.twin_write import is_git_repo

router = APIRouter(tags=["health"])


class TwinHealth(BaseModel):
    ok: bool
    root: str
    gitRepo: bool
    detail: str


class NodeHealth(BaseModel):
    ok: bool
    version: str | None


class CareerOpsHealth(BaseModel):
    ok: bool
    commit: str | None
    nodeModules: bool
    playwright: bool


class WebHealth(BaseModel):
    built: bool


class Health(BaseModel):
    ok: bool
    profile: str  # "ok" or what is wrong (never file contents)
    latex: str  # path + first line of `pdflatex --version`, or "not found"
    apiKey: bool  # ANTHROPIC_API_KEY set
    openaiKey: bool  # OPENAI_API_KEY set
    rules: str
    twin: TwinHealth
    node: NodeHealth
    careerOps: CareerOpsHealth
    web: WebHealth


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


def _twin_status(request: Request) -> TwinHealth:
    cfg = request.app.state.cfg
    try:
        settings = request.app.state.repo.settings()
    except Exception:  # health must answer even when the database is unreadable
        settings = {}
    root = effective_twin_root(cfg, settings)
    if root is None:
        return TwinHealth(
            ok=False,
            root="",
            gitRepo=False,
            detail="No Twin folder is set. Set it in Settings › Twin folder.",
        )
    if not (root / TWIN_FILES["master"]).is_file():
        return TwinHealth(
            ok=False,
            root=str(root),
            gitRepo=False,
            detail=f"Twin file {TWIN_FILES['master']} is missing. Check Settings › Twin folder.",
        )
    git = is_git_repo(root, timeout=5)
    detail = (
        "Twin folder found."
        if git
        else "Twin folder found, but it is not a git repository, so changes are not committed."
    )
    return TwinHealth(ok=True, root=str(root), gitRepo=git, detail=detail)


@router.get("/health")
def health(request: Request) -> Health:
    cfg = request.app.state.cfg
    node_block, ops_block = bridge_env.health_blocks(cfg)
    return Health(
        ok=True,
        profile=_profile_status(request),
        latex=_latex_status(cfg.latex_bin),
        apiKey=cfg.api_key_set,
        openaiKey=cfg.openai_key_set,
        rules="ok",  # invalid rules stop the service at start-up
        twin=_twin_status(request),
        node=NodeHealth(**node_block),
        careerOps=CareerOpsHealth(**ops_block),
        web=WebHealth(built=(cfg.repo / "web" / "dist" / "index.html").is_file()),
    )
