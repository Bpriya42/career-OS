import dataclasses

import pytest
from fastapi.testclient import TestClient

from career_os.app import create_app


def _client(cfg, base="http://127.0.0.1:4317"):
    return TestClient(create_app(cfg, start_worker=False), base_url=base)


def test_not_built_page_sets_the_session_cookie(cfg, tmp_path):
    cfg = dataclasses.replace(cfg, repo=tmp_path / "empty-repo")
    with _client(cfg) as c:
        r = c.get("/app/")
    assert r.status_code == 200 and "The web UI is not built yet" in r.text
    cookie = r.headers["set-cookie"]
    assert cookie.startswith("twin_session=")
    assert "HttpOnly" in cookie and "Path=/" in cookie and "SameSite=strict" in cookie


@pytest.fixture
def built(cfg, tmp_path):
    repo = tmp_path / "fake-repo"
    (repo / "web" / "dist" / "assets").mkdir(parents=True)
    (repo / "web" / "dist" / "index.html").write_text("<p>INDEX</p>", encoding="utf-8")
    (repo / "web" / "dist" / "assets" / "a.js").write_text("console.log(1)", encoding="utf-8")
    (repo / "pyproject.toml").write_text("SECRET-FILE", encoding="utf-8")
    return dataclasses.replace(cfg, repo=repo)


def test_serves_index_for_routes_and_files_for_assets(built):
    with _client(built) as c:
        r = c.get("/app/jobs/3")
        assert r.status_code == 200 and "INDEX" in r.text and "twin_session" in r.headers["set-cookie"]
        assert r.headers["cache-control"] == "no-store"
        r = c.get("/app/assets/a.js")
        assert r.status_code == 200 and r.text == "console.log(1)"


def test_foreign_host_is_refused(built):
    with _client(built) as c:
        r = c.get("/app/", headers={"Host": "evil.example"})
    assert r.status_code == 403


@pytest.mark.parametrize(
    "path", ["/app/../pyproject.toml", "/app/%2e%2e/pyproject.toml", "/app/..%2fpyproject.toml"]
)
def test_path_traversal_gets_the_index(built, path):
    with _client(built) as c:
        r = c.get(path)
    assert "SECRET-FILE" not in r.text
