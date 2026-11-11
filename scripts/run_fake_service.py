"""Start career-OS against a throwaway data folder with the fake model provider (e2e + smoke runs).

Usage: uv run --project service python scripts/run_fake_service.py [--port 4399] [--keep]
Seeds come from scripts/e2e_seeds/*.py (each module defines seed(repo, cfg)), applied in file-name order.

Never touches the real data/ folder, profile/ or Twin folder: everything lives in a temp directory that is
deleted on exit unless --keep is given.
"""

import argparse
import atexit
import dataclasses
import importlib
import os
import pkgutil
import shutil
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TOKEN = "e2e-token-0000000000000000000000000000"
GROUPS = ("screening", "research", "kit", "resume", "audit", "outreach")


def _keep_offline() -> None:
    """Tests may not touch the network (plan 5.0.9): the career-ops Node tools stay off unless asked for."""
    from career_os.bridge import env as benv

    def node_path() -> str:
        if os.environ.get("CAREER_OS_FAKE_ALLOW_NODE") == "1":
            return real_node_path()
        raise benv.BridgeUnavailable("The career-ops tools are off in the test service.")

    real_node_path = benv.node_path
    benv.node_path = node_path


def build(port: int, extra_env: dict[str, str] | None = None):
    """Create the temp folders, set the environment, build the app and apply the seeds.

    Returns (app, data_dir, tmp). `extra_env` overrides the blank API keys (smoke sets fake secrets).
    """
    tmp = Path(tempfile.mkdtemp(prefix="twin-e2e-"))
    shutil.copytree(REPO / "service/tests/fixtures/twin", tmp / "twin")
    shutil.copytree(REPO / "service/tests/fixtures/profile", tmp / "profile")
    os.environ.update(
        {
            "CAREER_OS_DATA_DIR": str(tmp / "data"),
            "TWIN_ROOT": str(tmp / "twin"),
            "CAREER_OS_ALLOW_FAKE": "1",
            "SERVICE_PORT": str(port),
            "SERVICE_TOKEN": TOKEN,
            "ANTHROPIC_API_KEY": "",
            "OPENAI_API_KEY": "",
            **(extra_env or {}),
        }
    )
    for p in (REPO, REPO / "service/src"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    from career_os.app import create_app
    from career_os.config import load_config

    _keep_offline()
    cfg = load_config()
    cfg = dataclasses.replace(cfg, profile_dir=tmp / "profile")
    app = create_app(cfg)
    repo = app.state.repo
    repo.update_settings(
        {
            f"{k}.{g}": v
            for g in GROUPS
            for k, v in (("provider", "fake"), ("model", "fake"), ("effort", "low"))
        }
    )
    import scripts.e2e_seeds as seeds  # needs the repo root on sys.path (added above)

    for info in sorted(pkgutil.iter_modules(seeds.__path__), key=lambda m: m.name):
        importlib.import_module(f"scripts.e2e_seeds.{info.name}").seed(repo, cfg)
    return app, tmp / "data", tmp


def start(port: int, extra_env: dict[str, str] | None = None) -> tuple[str, str, Path, Callable[[], None]]:
    """Run the service in a background thread: (base_url, token, data_dir, stop)."""
    import uvicorn

    app, data_dir, tmp = build(port, extra_env)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 30
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    if not server.started:
        raise RuntimeError("the fake service did not start within 30 seconds")

    def stop() -> None:
        server.should_exit = True
        thread.join(timeout=15)
        shutil.rmtree(tmp, ignore_errors=True)

    return f"http://127.0.0.1:{port}", TOKEN, data_dir, stop


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=4399)
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    import uvicorn

    app, _data, tmp = build(a.port)
    if not a.keep:
        atexit.register(shutil.rmtree, tmp, ignore_errors=True)
    print(f"twin e2e service on http://127.0.0.1:{a.port}/app/  data={tmp}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
