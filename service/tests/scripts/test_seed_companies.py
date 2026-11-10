"""scripts/seed_companies.py: dry run, apply, resolve with a fake runner (public company names only)."""

import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest
from conftest import FIXTURES

from career_os.bridge import runner

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "seed_companies.py"
CSV = (
    "name,careers_url,tier\n"
    "Anthropic,,A\n"
    "Stripe,,\n"
    "Plaid,https://jobs.ashbyhq.com/plaid,C\n"
    "Zzzz Nonexistent Co,,\n"
    "stripe,,\n"
)


@pytest.fixture
def mod():
    spec = importlib.util.spec_from_file_location("seed_companies", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def fake_runner(monkeypatch):
    calls = []

    def fake(cfg, src, key, args, **kw):
        calls.append((key, list(args)))
        out = (FIXTURES / "bridge" / "discover-ats.json").read_text("utf-8")
        return runner.BridgeResult(key, args, 0, out, "", 1)

    monkeypatch.setattr(runner, "run", fake)
    return calls


def _rows(db: Path):
    with sqlite3.connect(db) as c:
        c.row_factory = sqlite3.Row
        return c.execute("SELECT * FROM companies ORDER BY id").fetchall()


def _go(mod, tmp_path, *flags):
    f = tmp_path / "companies.csv"
    f.write_text(CSV, encoding="utf-8")
    return mod.main(["--csv", str(f), "--db", str(tmp_path / "db.sqlite"), *flags])


def test_dry_run_writes_nothing(mod, tmp_path, monkeypatch, capsys, fake_runner) -> None:
    monkeypatch.setenv("CAREER_OS_DATA_DIR", str(tmp_path / "data"))
    assert _go(mod, tmp_path, "--resolve") == 0
    out = capsys.readouterr().out
    assert "Dry run" in out and "greenhouse" in out and "no board found" in out
    assert "already tracked" in out  # the duplicate stripe row
    assert _rows(tmp_path / "db.sqlite") == []
    assert len(fake_runner) == 1 and "--write" not in fake_runner[0][1]  # one batch of 25 at most


def test_apply_and_rerun(mod, tmp_path, monkeypatch, fake_runner) -> None:
    monkeypatch.setenv("CAREER_OS_DATA_DIR", str(tmp_path / "data"))
    assert _go(mod, tmp_path, "--resolve", "--apply", "--tier", "B") == 0
    rows = {r["name"]: r for r in _rows(tmp_path / "db.sqlite")}
    assert set(rows) == {"Anthropic", "Stripe", "Plaid", "Zzzz Nonexistent Co"}
    a = rows["Anthropic"]
    assert (a["tier"], a["provider"], a["source"]) == ("A", "greenhouse", "seed")
    assert a["careers_url"] == "https://job-boards.greenhouse.io/anthropic" and a["api_url"]
    assert rows["Stripe"]["tier"] == "B"
    assert rows["Plaid"]["tier"] == "C" and rows["Plaid"]["careers_url"] == "https://jobs.ashbyhq.com/plaid"
    assert rows["Zzzz Nonexistent Co"]["careers_url"] == ""
    assert _go(mod, tmp_path, "--resolve", "--apply") == 0
    assert len(_rows(tmp_path / "db.sqlite")) == 4


def test_without_resolve_never_calls_the_bridge(mod, tmp_path, monkeypatch, fake_runner) -> None:
    monkeypatch.setenv("CAREER_OS_DATA_DIR", str(tmp_path / "data"))
    assert _go(mod, tmp_path, "--apply") == 0
    assert fake_runner == [] and len(_rows(tmp_path / "db.sqlite")) == 4


def test_missing_csv(mod, tmp_path) -> None:
    assert mod.main(["--csv", str(tmp_path / "nope.csv")]) == 2
