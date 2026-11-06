from fastapi.testclient import TestClient

from career_os.api.errors import ApiError
from career_os.app import create_app


def test_api_error_body_has_detail_and_code(cfg):
    app = create_app(cfg, start_worker=False)

    @app.get("/boom")
    def boom():
        raise ApiError(409, "x", "stale")

    @app.get("/boom-extra")
    def boom_extra():
        raise ApiError(409, "y", None, jobId=3)

    with TestClient(app) as c:
        r = c.get("/boom")
        assert r.status_code == 409 and r.json() == {"detail": "x", "code": "stale"}
        r = c.get("/boom-extra")
        assert r.json() == {"detail": "y", "code": None, "jobId": 3}
