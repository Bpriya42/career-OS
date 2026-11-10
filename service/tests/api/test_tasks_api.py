"""GET /tasks and /tasks/{id} read worker_tasks (TP §4.2); every other Phase B endpoint is a 501 stub."""

import factories
import pytest


def test_lists_and_gets_tasks(client, cfg, repo) -> None:
    a = factories.task(cfg.db_path, kind="scan")
    b = factories.task(cfg.db_path, kind="liveness", status="succeeded", result='{"checked": 3}')
    rows = client.get("/tasks").json()["tasks"]
    assert [t["id"] for t in rows] == [b, a]
    assert client.get("/tasks", params={"kind": "scan"}).json()["tasks"][0]["id"] == a
    assert client.get("/tasks", params={"status": "succeeded"}).json()["tasks"][0]["result"] == {"checked": 3}
    one = client.get(f"/tasks/{a}").json()
    assert one["kind"] == "scan" and one["status"] == "queued" and one["result"] is None
    assert client.get("/tasks/999").status_code == 404


STUBS = [
    ("get", "/discover", None),
    ("get", "/discover/filtered", None),
    ("post", "/discover/1/evaluate", None),
    ("post", "/discover/evaluate-all", {"ids": [1]}),
    ("post", "/discover/1/skip", {"reason": None}),
    ("post", "/discover/1/restore", None),
    ("post", "/discover/linkedin-alert", {"text": "x"}),
    ("post", "/scans", {}),
    ("get", "/scans/latest", None),
    ("get", "/companies", None),
    ("post", "/companies", {"name": "Acme Example"}),
    ("patch", "/companies/1", {"tier": "A"}),
    ("delete", "/companies/1", None),
    ("post", "/companies/discover", {"names": ["Acme Example"]}),
    ("post", "/companies/bulk", {"entries": []}),
    ("get", "/boards/health", None),
    ("post", "/boards/1/retry", None),
    ("post", "/boards/retry-all", None),
    ("get", "/company-suggestions", None),
    ("post", "/company-suggestions/refresh", None),
    ("post", "/company-suggestions/1/add", {}),
    ("post", "/company-suggestions/1/dismiss", None),
]


@pytest.mark.parametrize(("method", "path", "body"), STUBS)
def test_phase_b_endpoints_are_501_stubs(client, method, path, body) -> None:
    kwargs = {"json": body} if body is not None else {}
    r = client.request(method.upper(), path, headers={"X-Twin": "1"}, **kwargs)
    assert r.status_code == 501, r.text
    assert r.json()["code"] == "not_implemented"
