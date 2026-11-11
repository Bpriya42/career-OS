from pathlib import Path

from career_os.bridge import env


def test_child_env_has_only_allowlisted_keys(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-TESTKEY0123456789")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-TESTKEY0123456789abcdef")
    monkeypatch.setenv("SERVICE_TOKEN", "TESTKEY-token-0123456789")
    monkeypatch.setenv("PATH", "/bin")
    out = env.child_env(tmp_path)
    allowed = set(env.PASS_THROUGH) | {"CAREER_OPS_ROOT", "NO_COLOR", "FORCE_COLOR"}
    assert set(out) <= allowed
    assert out["CAREER_OPS_ROOT"] == str(tmp_path) and out["NO_COLOR"] == "1" and out["FORCE_COLOR"] == "0"
    assert not any("TESTKEY" in v for v in out.values())
    assert "ANTHROPIC_API_KEY" not in out and "SERVICE_TOKEN" not in out


def test_node_path_missing_is_a_plain_sentence(monkeypatch):
    monkeypatch.setattr(env.shutil, "which", lambda _: None)
    try:
        env.node_path()
    except env.BridgeUnavailable as e:
        assert "Node.js 22" in str(e)
    else:
        raise AssertionError("expected BridgeUnavailable")


def test_check_reports_versions(cfg, monkeypatch):
    from career_os.bridge import runner

    monkeypatch.setattr(env, "node_path", lambda: "node")
    monkeypatch.setattr(runner, "node_version", lambda _n: "v22.17.0\n")
    c = env.check(cfg)
    assert c["node"] == {"ok": True, "version": "22.17.0"}
    monkeypatch.setattr(runner, "node_version", lambda _n: "v20.1.0\n")
    assert env.check(cfg)["node"]["ok"] is False


def test_health_endpoint_has_node_block(client):
    body = client.get("/health").json()
    assert set(body["node"]) == {"ok", "version"}
    assert set(body["careerOps"]) == {"ok", "commit", "nodeModules", "playwright"}
