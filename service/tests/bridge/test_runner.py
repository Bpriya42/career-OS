import dataclasses
import json
import shutil
from pathlib import Path

import pytest

from career_os.bridge import runner, scripts
from career_os.bridge.paths import RootPaths
from career_os.db.connection import connect

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
FAKES = Path(__file__).resolve().parents[1] / "fixtures" / "fake_node"


@pytest.fixture
def bcfg(cfg, repo, tmp_path, monkeypatch):
    vendor = tmp_path / "fakerepo" / "vendor" / "career-ops"
    shutil.copytree(FAKES, vendor)
    for key in ("ok", "partial", "fatal", "sleep", "env", "stdin"):
        monkeypatch.setitem(scripts.SCRIPTS, key, scripts.Script(f"{key}.mjs", 30, lambda *a: list(a)))
    return dataclasses.replace(cfg, repo=tmp_path / "fakerepo")


def events(cfg):
    with connect(cfg.db_path) as c:
        return c.execute("SELECT * FROM pipeline_events WHERE source='bridge' ORDER BY id").fetchall()


def test_ok_runs_in_data_root(bcfg):
    r = runner.run(bcfg, bcfg.db_path, "ok", ["a", "b"], timeout_s=20)
    data = json.loads(r.stdout)
    assert r.ok and data["args"] == ["a", "b"]
    assert Path(data["cwd"]).resolve() == RootPaths.for_cfg(bcfg).root.resolve()
    assert not (RootPaths.for_cfg(bcfg).root / ".env").exists()


def test_partial_and_fatal_exit_codes(bcfg):
    assert runner.run(bcfg, bcfg.db_path, "partial", [], timeout_s=20).exit_code == 2
    assert events(bcfg)[-1]["status"] == "partial"
    r = runner.run(bcfg, bcfg.db_path, "fatal", [], timeout_s=20)
    assert r.exit_code == 1 and not r.ok
    assert events(bcfg)[-1]["status"] == "failed"


def test_stderr_tail_is_redacted_and_span_recorded(bcfg):
    r = runner.run(bcfg, bcfg.db_path, "fatal", [], timeout_s=20)
    assert "boom" in r.stderr_tail and "TESTKEY" not in r.stderr_tail
    ev = events(bcfg)
    assert [e["kind"] for e in ev] == ["fatal", "fatal"]
    detail = json.loads(ev[-1]["detail"])
    assert detail["exitCode"] == 1 and detail["durationMs"] >= 0 and "TESTKEY" not in detail["stderrTail"]


def test_timeout_kills_the_process(bcfg):
    r = runner.run(bcfg, bcfg.db_path, "sleep", [], timeout_s=1)
    assert r.exit_code == -1 and r.duration_ms < 8000
    assert events(bcfg)[-1]["status"] == "failed"


def test_child_gets_no_secrets(bcfg, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-TESTKEY0123456789")
    monkeypatch.setenv("SERVICE_TOKEN", "TESTKEY-token-0123456789")
    r = runner.run(bcfg, bcfg.db_path, "env", [], timeout_s=20)
    got = json.loads(r.stdout)
    assert "ANTHROPIC_API_KEY" not in got and "SERVICE_TOKEN" not in got and "TESTKEY" not in r.stdout
    assert got["CAREER_OPS_ROOT"].endswith("career-ops-root")


def test_stdin_is_passed(bcfg):
    r = runner.run(bcfg, bcfg.db_path, "stdin", [], timeout_s=20, stdin="hello")
    assert json.loads(r.stdout) == {"got": "hello"}


def test_unknown_script_is_refused(bcfg):
    with pytest.raises(KeyError):
        runner.run(bcfg, bcfg.db_path, "rm-rf", [], timeout_s=5)
