from conftest import TOKEN
from fastapi.testclient import TestClient

from career_os.api.auth import COOKIE, session_value
from career_os.app import create_app

COPY = {"targetType": "followup", "targetId": 1, "text": "t"}


def _web_client(cfg, cookie=None):
    c = TestClient(create_app(cfg, start_worker=False), base_url="http://127.0.0.1:4317")
    c.cookies.set(COOKIE, cookie if cookie is not None else session_value(TOKEN))
    return c


def test_cookie_get_passes(cfg):
    with _web_client(cfg) as c:
        assert c.get("/status").status_code == 200


def test_cookie_post_needs_x_twin(cfg):
    with _web_client(cfg) as c:
        assert c.post("/signals/copy", json=COPY).status_code == 403
        r = c.post("/signals/copy", json=COPY, headers={"X-Twin": "1"})
        assert r.status_code == 404  # passed auth; Phase A has no such draft


def test_wrong_cookie_is_401(cfg):
    with _web_client(cfg, cookie="nope") as c:
        assert c.get("/status").status_code == 401


def test_bearer_still_works(cfg):
    bearer = {"Authorization": f"Bearer {TOKEN}"}
    with TestClient(create_app(cfg, start_worker=False)) as c:
        assert c.get("/status").status_code == 401
        assert c.get("/status", headers=bearer).status_code == 200
        assert c.post("/signals/copy", json=COPY, headers=bearer).status_code == 404
