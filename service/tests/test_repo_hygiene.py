"""Tracked files hold no secrets and no real personal data (implementation_plan_v2.md section 5.0.9).
Failures name files only, never the matched text."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FORBIDDEN = re.compile(
    r"^(profile/(?!README\.md$)|data/|eval/|vendor/career-ops-tests/)|(^|/)\.env($|\.(?!example$))"
    r"|\.sqlite($|-)|(^|/)token\.txt$|\.jsonl$|\.json\.gz$"
)
SECRET = re.compile(
    r"sk-ant-[A-Za-z0-9_-]{20,}|sk-[A-Za-z0-9_-]{32,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{30,}"
    r"|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
)
FAKE = re.compile(r"TESTKEY|SMOKETEST|EXAMPLE")
FIXTURE_DIRS = ("service/tests/", "web/src/test/", "web/e2e/", "scripts/e2e_seeds/", "extension/src/")

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def tracked() -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [p for p in out.splitlines() if p]


def text(path: str) -> str | None:
    p = ROOT / path
    if p.is_symlink() or not p.is_file() or p.stat().st_size > 5_000_000:
        return None
    data = p.read_bytes()
    return None if b"\0" in data[:4096] else data.decode("utf-8", errors="ignore")


def test_no_forbidden_paths_tracked():
    assert [p for p in tracked() if FORBIDDEN.search(p)] == []


def test_no_secret_shaped_strings_tracked():
    bad = []
    for p in tracked():
        t = text(p)
        if t and any(not FAKE.search(m.group(0)) for m in SECRET.finditer(t)):
            bad.append(p)
    assert bad == [], f"secret-shaped strings in: {bad}"


def test_fixtures_hold_no_real_identity():
    settings = ROOT / "profile" / "settings.json"
    if not settings.exists():
        pytest.skip("no local profile/settings.json (CI)")
    s = json.loads(settings.read_text(encoding="utf-8"))
    contact = s.get("contact") or {}
    needles = [
        v
        for v in (s.get("candidateName"), contact.get("email"), contact.get("phone"), contact.get("linkedin"))
        if isinstance(v, str) and len(v) >= 6
    ]
    bad = []
    for p in tracked():
        if not p.startswith(FIXTURE_DIRS):
            continue
        t = text(p)
        if t and any(n.lower() in t.lower() for n in needles):
            bad.append(p)
    assert bad == [], f"real identity found in fixture/test files: {bad}"
