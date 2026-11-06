"""API behaviour (plan §13): auth 401, duplicate 409, disallowed move 422, close outcomes, CORS."""

from fastapi.testclient import TestClient

from career_os.app import create_app

GH = "https://job-boards.greenhouse.io/acmerobotics/jobs/4012345007"
DRAFT = {
    "title": "Machine Learning Engineer, New Grad",
    "company": "Acme Robotics",
    "location": "Boston, MA",
    "url": GH,
    "jdText": "Acme Robotics builds warehouse robots. You will train perception models.",
    "source": "greenhouse",
    "postedAt": "2026-10-28T09:00:00Z",
}


def create(client, **kw) -> dict:
    r = client.post("/jobs", json=DRAFT | kw)
    assert r.status_code == 201, r.text
    return r.json()["job"]


def put_in(client, job_id: int, *path: str) -> None:
    for col in path:
        r = client.post(f"/jobs/{job_id}/move", json={"to": col})
        assert r.status_code == 200, r.text


def test_health_needs_no_token(cfg) -> None:
    with TestClient(create_app(cfg, start_worker=False)) as c:
        body = c.get("/health").json()
    assert body["ok"] is True and body["profile"] == "ok" and body["rules"] == "ok"
    assert body["latex"] == "not found" and body["apiKey"] is False


def test_every_other_route_needs_the_token(cfg) -> None:
    with TestClient(create_app(cfg, start_worker=False)) as c:
        assert c.get("/meta").status_code == 401
        assert c.get("/jobs").status_code == 401
        assert c.post("/jobs", json=DRAFT).status_code == 401
        assert c.get("/contacts").status_code == 401
        assert c.get("/jobs", headers={"Authorization": "Bearer wrong"}).status_code == 401
        assert c.get("/jobs", headers={"Authorization": "Bearer "}).status_code == 401


def test_cors_allows_only_extension_origins(client) -> None:
    ext = "chrome-extension://" + "abcdefghijklmnopabcdefghijklmnop"
    r = client.options("/jobs", headers={"Origin": ext, "Access-Control-Request-Method": "POST"})
    assert r.headers.get("access-control-allow-origin") == ext
    r = client.options(
        "/jobs", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"}
    )
    assert "access-control-allow-origin" not in r.headers


def test_meta_comes_from_the_domain(client) -> None:
    m = client.get("/meta").json()
    assert m["columns"] == [
        "queue",
        "to_apply",
        "applied",
        "screening",
        "interview",
        "offer",
        "rejected",
        "removed",
    ]
    assert m["labels"]["to_apply"] == "To Apply"
    assert m["transitions"]["queue"] == ["removed"]
    assert m["closableFrom"] == ["applied", "screening", "interview", "offer"]
    assert m["rejectionFrom"] == {
        "applied": "rejected_direct",
        "screening": "rejected_after_screen",
        "interview": "rejected_after_interview",
        "offer": "rejected_after_interview",
    }
    assert m["thresholds"] == {
        "passCutoff": 75,
        "reviewBandFloor": 55,
        "sendThreshold": 85,
        "freshPostingHours": 24,
    }


def test_create_list_get(client) -> None:
    job = create(client)
    assert (job["column"], job["processingStatus"], job["source"]) == (
        "queue",
        "awaiting_screening",
        "greenhouse",
    )
    jobs = client.get("/jobs", params={"column": "queue"}).json()["jobs"]
    assert [j["id"] for j in jobs] == [job["id"]]
    assert client.get("/jobs", params={"q": "globex"}).json()["jobs"] == []
    detail = client.get(f"/jobs/{job['id']}").json()
    assert detail["job"]["jdText"].startswith("Acme Robotics builds")
    assert [e["toColumn"] for e in detail["stageEvents"]] == ["queue"]
    assert client.get("/jobs/999").status_code == 404


def test_manual_add_without_a_page(client) -> None:  # FR-4
    r = client.post("/jobs", json={"title": "Data Engineer", "company": "Globex Labs", "source": "manual"})
    assert r.status_code == 201
    assert r.json()["job"]["url"] == ""


def test_golden_11_duplicate_url_with_tracking_params_is_409(client) -> None:
    first = create(client)
    r = client.post(
        "/jobs", json=DRAFT | {"url": GH + "?gh_src=abc123&utm_source=linkedin", "location": "Remote"}
    )
    assert r.status_code == 409
    body = r.json()
    assert body["detail"] == "duplicate"
    assert [d["id"] for d in body["duplicates"]] == [first["id"]]
    assert body["duplicates"][0]["column"] == "queue"

    forced = client.post("/jobs", json=DRAFT | {"url": GH + "?gh_src=abc123", "force": True})
    assert forced.status_code == 201


def test_duplicate_by_company_title_location(client) -> None:
    create(client, url=None)
    r = client.post(
        "/jobs",
        json=DRAFT | {"url": None, "company": "acme robotics", "title": "Machine-Learning Engineer New Grad"},
    )
    assert r.status_code == 409
    r = client.post("/jobs", json=DRAFT | {"url": None, "title": "Robotics Software Engineer"})  # D12
    assert r.status_code == 201
    assert r.json()["job"]["sameCompanyCount"] == 1


def test_disallowed_move_is_422(client) -> None:
    job = create(client)
    r = client.post(f"/jobs/{job['id']}/move", json={"to": "applied"})
    assert r.status_code == 422
    assert r.json()["detail"] == "move queue → applied is not allowed"
    assert client.post(f"/jobs/{job['id']}/move", json={}).status_code == 422
    assert client.post(f"/jobs/{job['id']}/move", json={"to": "offer"}).status_code == 422


def test_golden_7_rejection_outcome_is_derived_by_the_server(client) -> None:
    expected = {
        "applied": "rejected_direct",
        "screening": "rejected_after_screen",
        "interview": "rejected_after_interview",
    }
    for i, (src, outcome) in enumerate(expected.items()):
        job = create(client, url=f"{GH}{i}", title=f"Role {i}")
        _force_column(client, job["id"], "applied")
        if src != "applied":
            put_in(client, job["id"], src)
        r = client.post(f"/jobs/{job['id']}/move", json={"to": "rejected", "note": "form email"})
        assert r.status_code == 200
        assert (r.json()["job"]["rejectionOutcome"], r.json()["job"]["rejectedFrom"]) == (outcome, src)
        events = client.get(f"/jobs/{job['id']}").json()["stageEvents"]
        assert (events[-1]["rejectionOutcome"], events[-1]["note"]) == (outcome, "form email")


def test_close_outcomes(client) -> None:
    for outcome in ("accepted", "withdrew", "closed_business_needs"):
        job = create(client, url=f"{GH}-{outcome}", title=outcome)
        _force_column(client, job["id"], "applied")
        r = client.post(f"/jobs/{job['id']}/move", json={"closedOutcome": outcome, "note": "done"})
        assert r.status_code == 200, r.text
        assert r.json()["job"]["closedOutcome"] == outcome
        assert client.post(f"/jobs/{job['id']}/move", json={"to": "screening"}).status_code == 422
        # Archive drawer (D9): the board list carries the outcome, the column and when it was closed
        card = next(j for j in client.get("/jobs").json()["jobs"] if j["id"] == job["id"])
        assert (card["closedOutcome"], card["column"]) == (outcome, "applied")
        assert card["closedAt"] is not None
        # closing is final (plan §7.8): no reopen, no second close
        again = client.post(f"/jobs/{job['id']}/move", json={"closedOutcome": "withdrew"})
        assert again.status_code == 422 and again.json()["detail"] == "card is closed"

    queued = create(client, url=f"{GH}-q", title="queued")
    r = client.post(f"/jobs/{queued['id']}/move", json={"closedOutcome": "accepted"})
    assert r.status_code == 422 and r.json()["detail"] == "cannot close a card in queue"
    assert client.post(f"/jobs/{queued['id']}/move", json={"closedOutcome": "offer"}).status_code == 422


def test_restore_from_removed(client) -> None:
    job = create(client)
    put_in(client, job["id"], "removed")
    r = client.post(f"/jobs/{job['id']}/move", json={"to": "to_apply"})  # send anyway needs a ready resume
    assert r.status_code == 422 and r.json()["detail"] == "no ready resume; use Re-screen"
    put_in(client, job["id"], "queue")
    detail = client.get(f"/jobs/{job['id']}").json()
    assert detail["job"]["processingStatus"] == "awaiting_screening"
    assert [(e["toColumn"], e["reason"]) for e in detail["stageEvents"]] == [
        ("queue", "captured"),
        ("removed", "manual"),
        ("queue", None),
    ]


def test_patch_fields(client) -> None:
    job = create(client)
    r = client.patch(
        f"/jobs/{job['id']}",
        json={"title": "ML Engineer I", "postedAt": "2026-10-30T08:15:00-04:00", "notes": "via Globex alum"},
    )
    assert r.status_code == 200
    j = r.json()["job"]
    assert (j["title"], j["notes"]) == ("ML Engineer I", "via Globex alum")
    assert j["postedAt"].startswith("2026-10-30T12:15:00")
    assert client.patch(f"/jobs/{job['id']}", json={"title": ""}).status_code == 422
    assert client.patch("/jobs/999", json={"notes": "x"}).status_code == 404


def test_contacts_crud_and_link(client) -> None:
    job = create(client)
    c = {"name": "Jordan Sample", "title": "Recruiter", "company": "Acme Robotics", "status": "messaged"}
    r = client.post(f"/jobs/{job['id']}/contacts", json={"contact": c})
    assert r.status_code == 200
    [linked] = r.json()["contacts"]
    assert client.get("/jobs").json()["jobs"][0]["contactCount"] == 1

    r = client.patch(f"/contacts/{linked['id']}", json={"status": "replied", "notes": "coffee chat"})
    assert r.json()["contact"]["status"] == "replied"
    assert client.patch(f"/contacts/{linked['id']}", json={"status": "friends"}).status_code == 422

    other = client.post("/contacts", json={"name": "Sam Placeholder", "company": "Globex Labs"}).json()[
        "contact"
    ]
    assert [
        x["name"] for x in client.get("/contacts", params={"company": "globex labs"}).json()["contacts"]
    ] == ["Sam Placeholder"]
    r = client.post(f"/jobs/{job['id']}/contacts", json={"contactId": other["id"]})
    assert len(r.json()["contacts"]) == 2
    assert client.post(f"/jobs/{job['id']}/contacts", json={}).status_code == 422
    r = client.delete(f"/jobs/{job['id']}/contacts/{other['id']}")
    assert len(r.json()["contacts"]) == 1
    assert client.delete(f"/contacts/{linked['id']}").status_code == 204
    assert client.get(f"/jobs/{job['id']}").json()["contacts"] == []


def _force_column(client, job_id: int, column: str) -> None:
    """Put a card where the pipeline would (queue → to_apply is a system move, Phase 3)."""
    from career_os.db.connection import connect

    with connect(client.app.state.repo.db_path) as conn:
        conn.execute("UPDATE jobs SET column_key = ? WHERE id = ?", (column, job_id))
