"""Child environment (allowlist) and runtime checks for the career-ops bridge (TP ADR-0025)."""

import json
import os
import re
import shutil
from pathlib import Path
from typing import Any

PASS_THROUGH = (
    "PATH",
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "PATHEXT",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "HOME",
    "APPDATA",
    "LOCALAPPDATA",
    "PLAYWRIGHT_BROWSERS_PATH",
)
MIN_NODE = (22, 13)


class BridgeUnavailable(Exception):
    """Node or career-ops is not installed; the message is a plain sentence. API → 503 dependency_missing."""


def child_env(root: Path) -> dict[str, str]:
    env = {k: os.environ[k] for k in PASS_THROUGH if k in os.environ}
    env.update({"CAREER_OPS_ROOT": str(root), "NO_COLOR": "1", "FORCE_COLOR": "0"})
    return env  # no API keys, no SERVICE_TOKEN, ever


def vendor_dir(cfg) -> Path:
    return cfg.repo / "vendor" / "career-ops"


def node_path() -> str:
    found = shutil.which("node")
    if not found:
        raise BridgeUnavailable("Node.js 22 or newer is not installed or not on PATH.")
    return found


def _parse_version(text: str) -> tuple[int, int, int] | None:
    m = re.match(r"v?(\d+)\.(\d+)\.(\d+)", text.strip())
    return (int(m[1]), int(m[2]), int(m[3])) if m else None


def _playwright_present(env: dict[str, str]) -> bool:
    explicit = env.get("PLAYWRIGHT_BROWSERS_PATH")
    if explicit and explicit != "0":
        base = Path(explicit)
    elif os.name == "nt" and env.get("LOCALAPPDATA"):
        base = Path(env["LOCALAPPDATA"]) / "ms-playwright"
    else:
        base = Path.home() / ".cache" / "ms-playwright"
    return base.is_dir() and any(base.glob("chromium-*"))


def check(cfg) -> dict[str, Any]:
    """Health blocks: {"node": {ok, version}, "careerOps": {ok, commit, nodeModules, playwright}}."""
    from career_os.bridge import runner  # local: runner imports this module

    version: str | None = None
    node_ok = False
    try:
        out = runner.node_version(node_path())
        parsed = _parse_version(out)
        if parsed:
            version = out.strip().lstrip("v")
            node_ok = parsed[:2] >= MIN_NODE
    except BridgeUnavailable:
        pass
    vendor = vendor_dir(cfg)
    commit: str | None = None
    try:
        commit = json.loads((vendor / "VENDOR.json").read_text(encoding="utf-8")).get("commit")
    except (OSError, ValueError):
        commit = None
    modules = (vendor / "node_modules").is_dir()
    playwright = _playwright_present(dict(os.environ))
    return {
        "node": {"ok": node_ok, "version": version},
        "careerOps": {
            "ok": bool(node_ok and commit and modules),
            "commit": commit,
            "nodeModules": modules,
            "playwright": playwright,
        },
    }


def health_blocks(cfg) -> tuple[dict[str, Any], dict[str, Any]]:
    """(node block, careerOps block) for GET /health."""
    c = check(cfg)
    return c["node"], c["careerOps"]
