"""The .githooks/pre-commit guard blocks profile/ files except README.md (plan §14, Phase 0.6)."""

import shutil
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[2] / ".githooks" / "pre-commit"

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=False)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "alex@example.com")
    git(tmp_path, "config", "user.name", "Alex Example")
    git(tmp_path, "config", "commit.gpgsign", "false")
    hooks = tmp_path / ".githooks"
    hooks.mkdir()
    shutil.copy2(HOOK, hooks / "pre-commit")
    git(tmp_path, "config", "core.hooksPath", ".githooks")
    (tmp_path / "profile").mkdir()
    return tmp_path


def test_readme_is_allowed(repo: Path) -> None:
    (repo / "profile" / "README.md").write_text("ok\n", encoding="utf-8")
    git(repo, "add", "profile/README.md")
    assert git(repo, "commit", "-q", "-m", "readme").returncode == 0


def test_profile_file_is_blocked(repo: Path) -> None:
    (repo / "profile" / "settings.json").write_text("{}\n", encoding="utf-8")
    git(repo, "add", "-f", "profile/settings.json")
    result = git(repo, "commit", "-q", "-m", "oops")
    assert result.returncode != 0
    assert "profile/settings.json" in result.stderr


def test_other_paths_are_allowed(repo: Path) -> None:
    (repo / "notes.md").write_text("ok\n", encoding="utf-8")
    git(repo, "add", "notes.md")
    assert git(repo, "commit", "-q", "-m", "notes").returncode == 0
