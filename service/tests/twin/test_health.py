import shutil


def test_health_twin_block(client, cfg) -> None:
    body = client.get("/health").json()
    assert body["twin"]["ok"] is True
    assert body["twin"]["root"] == str(cfg.twin_root)
    assert body["twin"]["gitRepo"] is False  # the temp copy is not a repo
    assert set(body["node"]) == {"ok", "version"}  # filled by the bridge (WP B3); depends on this machine
    assert set(body["careerOps"]) == {"ok", "commit", "nodeModules", "playwright"}
    assert isinstance(body["web"]["built"], bool)


def test_health_twin_missing_master(client, cfg) -> None:
    (cfg.twin_root / "02_Resume_System" / "Master_Resume.md").unlink()
    t = client.get("/health").json()["twin"]
    assert t["ok"] is False and "Master_Resume.md is missing" in t["detail"]
    shutil.rmtree(cfg.twin_root)
    assert client.get("/health").json()["twin"]["ok"] is False
