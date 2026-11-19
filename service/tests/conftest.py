"""Shared pytest fixtures (plan §13). Everything lives under tmp_path; the profile is the synthetic one."""

import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from career_os.app import create_app
from career_os.config import Config
from career_os.db.migrate import migrate
from career_os.db.repo import Repo
from career_os.rules import Rules, load_rules

REPO = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
TOKEN = "test-token-0123456789abcdef"


@pytest.fixture(autouse=True)
def _no_real_remote_rocketship(tmp_path: Path, monkeypatch) -> None:
    """Scans also run the saved Remote Rocketship search; tests never read the real key or call the API."""
    monkeypatch.setenv("REMOTE_ROCKETSHIP_CONFIG_DIR", str(tmp_path / "remoterocketship-unset"))
    monkeypatch.delenv("REMOTE_ROCKETSHIP_API_KEY", raising=False)


@pytest.fixture
def cfg(tmp_path: Path) -> Config:
    data = tmp_path / "data"
    data.mkdir()
    shutil.copytree(FIXTURES / "profile", tmp_path / "profile")
    shutil.copytree(FIXTURES / "twin", tmp_path / "twin")  # writes must never touch the repo
    return Config(
        repo=REPO,
        data_dir=data,
        db_path=data / "career-os.sqlite",
        apps_dir=data / "applications",
        profile_dir=tmp_path / "profile",
        rules_dir=REPO / "rules",
        port=4317,
        token=TOKEN,
        latex_bin=None,
        api_key_set=False,
        twin_root=tmp_path / "twin",
    )


@pytest.fixture
def rules() -> Rules:
    return load_rules(REPO / "rules")


@pytest.fixture
def repo(cfg: Config) -> Repo:
    migrate(cfg.db_path)
    return Repo(cfg.db_path)


@pytest.fixture
def client(cfg: Config):
    with TestClient(create_app(cfg, start_worker=False)) as c:
        c.headers["Authorization"] = f"Bearer {TOKEN}"
        yield c
