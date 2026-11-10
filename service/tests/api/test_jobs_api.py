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


# ---------- WP A8: views, steps, offer, import status, outcome feedback, routing overrides ----------


def _rows(client, sql: str, *args) -> list:
    from career_os.db.connection import connect

    with connect(client.app.state.repo.db_path) as conn:
        return conn.execute(sql, args).fetchall()


def _outcomes(client, job_id: int) -> list[dict]:
    import json

    rows = _rows(
        client,
        "SELECT detail FROM feedback_events WHERE kind = 'outcome' AND subject_id = ? ORDER BY id",
        job_id,
    )
    return [json.loads(r["detail"]) for r in rows]


def _import(client, key: str = "20261001_Acme_ML_Engineer") -> int:
    from career_os.domain.models import JobDraft

    draft = JobDraft.model_validate(
        {"title": "ML Engineer", "company": "Acme Robotics", "source": "twin_import"}
    )
    job_id = client.app.state.repo.insert_imported_job(draft, key, "2026-10-01T12:00:00+00:00", 90)
    assert job_id is not None
    return job_id


def _in_column(client, column: str, **kw) -> int:
    job = create(client, url=f"{GH}-{column}-{kw.get('title', '')}", **kw)
    _force_column(client, job["id"], column)
    return job["id"]


def test_views_filter_the_list(client) -> None:
    q = create(client, url=f"{GH}-q", title="q")["id"]
    t = _in_column(client, "to_apply", title="t")
    a = _in_column(client, "applied", title="a")
    i = _in_column(client, "interview", title="i")
    o = _in_column(client, "offer", title="o")
    rj = _in_column(client, "rejected", title="rj")
    rm = _in_column(client, "removed", title="rm")
    closed = _in_column(client, "applied", title="closed")
    assert client.post(f"/jobs/{closed}/move", json={"closedOutcome": "withdrew"}).status_code == 200

    def ids(view: str) -> set[int]:
        return {j["id"] for j in client.get("/jobs", params={"view": view}).json()["jobs"]}

    assert ids("in_progress") == {q, t}
    assert ids("applied") == {a, i, o}
    assert ids("board") == {q, t, a, i, o, rj, rm}  # Skipped is a board column; closed cards leave
    assert ids("all") == {q, t, a, i, o, rj, rm, closed}
    assert client.get("/jobs", params={"view": "nope"}).status_code == 422


def test_summary_carries_steps_next_step_and_tier(client) -> None:
    job = create(client)
    assert job["steps"] == {
        "decide": "now",
        "prepare": "todo",
        "reach": "todo",
        "apply": "todo",
        "followup": "todo",
    }
    assert (job["nextStep"], job["tier"], job["offerOutcome"], job["importStatus"]) == (
        "decide",
        None,
        None,
        None,
    )
    a = _in_column(client, "applied", title="x")
    card = client.get(f"/jobs/{a}").json()["job"]
    assert card["appliedAt"] is None  # forced column: no stage event into applied
    assert card["steps"]["apply"] == "now"  # a card in applied with no stage event into applied yet


def test_applied_at_is_the_first_stage_event_into_applied(client) -> None:
    job = create(client)
    repo = client.app.state.repo
    repo.move_job(
        job["id"],
        "queue",
        "to_apply",
        actor="system",
        rejection_outcome=None,
        note=None,
        at="2026-10-02T09:00:00+00:00",
    )
    put_in(client, job["id"], "applied")
    card = client.get(f"/jobs/{job['id']}").json()["job"]
    assert card["appliedAt"] is not None
    assert card["steps"]["apply"] == "done" and card["steps"]["decide"] == "done"
    assert card["nextStep"] == "followup"
    put_in(client, job["id"], "screening")
    card = client.get(f"/jobs/{job['id']}").json()["job"]
    assert card["steps"]["followup"] == "done" and card["nextStep"] == "followup"


def test_move_to_offer_is_pending_and_records_outcome_feedback(client) -> None:
    jid = _in_column(client, "interview", title="offer")
    r = client.post(f"/jobs/{jid}/move", json={"to": "offer"})
    assert r.status_code == 200 and r.json()["job"]["offerOutcome"] == "pending"
    assert r.json()["job"]["column"] == "offer"
    assert _outcomes(client, jid) == [{"stage": "offer", "outcome": "pending", "from": "interview"}]
    # transitions from offer: reopen to interview clears the offer, rejection is derived
    r = client.post(f"/jobs/{jid}/move", json={"to": "interview"})
    assert r.json()["job"]["offerOutcome"] is None
    client.post(f"/jobs/{jid}/move", json={"to": "offer"})
    r = client.post(f"/jobs/{jid}/move", json={"to": "rejected"})
    assert r.json()["job"]["rejectionOutcome"] == "rejected_after_interview"
    assert client.post(f"/jobs/{jid}/move", json={"to": "offer"}).status_code == 422


def test_offer_accepted_closes_and_declined_stays_open(client) -> None:
    a = _in_column(client, "offer", title="a")
    b = _in_column(client, "offer", title="b")
    r = client.post(f"/jobs/{a}/offer", json={"outcome": "accepted", "note": "signed"})
    assert r.status_code == 200
    job = r.json()["job"]
    assert (job["offerOutcome"], job["closedOutcome"], job["column"]) == ("accepted", "accepted", "offer")
    events = client.get(f"/jobs/{a}").json()["stageEvents"]
    assert events[-1]["closedOutcome"] == "accepted" and events[-1]["note"] == "signed"
    assert client.post(f"/jobs/{a}/offer", json={"outcome": "declined"}).status_code == 422  # closed

    r = client.post(f"/jobs/{b}/offer", json={"outcome": "declined"})
    job = r.json()["job"]
    assert (job["offerOutcome"], job["closedOutcome"], job["column"]) == ("declined", None, "offer")
    assert [o["outcome"] for o in _outcomes(client, b)] == ["declined"]
    assert _outcomes(client, b)[0]["stage"] == "offer"

    not_offer = _in_column(client, "applied", title="c")
    assert client.post(f"/jobs/{not_offer}/offer", json={"outcome": "accepted"}).status_code == 422
    assert client.post(f"/jobs/{b}/offer", json={"outcome": "maybe"}).status_code == 422
    assert client.post("/jobs/999/offer", json={"outcome": "accepted"}).status_code == 404


def test_move_to_offer_accepted_in_one_call(client) -> None:
    jid = _in_column(client, "interview", title="one call")
    r = client.post(f"/jobs/{jid}/move", json={"to": "offer", "offerOutcome": "accepted"})
    job = r.json()["job"]
    assert (job["offerOutcome"], job["closedOutcome"]) == ("accepted", "accepted")


def test_rejected_with_explicit_outcome_overrides_the_derived_one(client) -> None:
    jid = _in_column(client, "applied", title="explicit")
    r = client.post(
        f"/jobs/{jid}/move", json={"to": "rejected", "rejectionOutcome": "rejected_after_interview"}
    )
    job = r.json()["job"]
    assert job["rejectionOutcome"] == "rejected_after_interview" and job["rejectedFrom"] == "applied"
    assert _outcomes(client, jid) == [
        {"stage": "rejected", "outcome": "rejected_after_interview", "from": "applied"}
    ]


def test_outcome_feedback_on_screening_and_interview_moves_with_run_uid(client) -> None:
    jid = _in_column(client, "applied", title="fb")
    repo = client.app.state.repo
    run = repo.start_generation_run(jid)
    repo.set_run_uid(run, "run-uid-1")
    repo.finish_run(run, "succeeded")
    client.post(f"/jobs/{jid}/move", json={"to": "screening"})
    client.post(f"/jobs/{jid}/move", json={"to": "interview"})
    assert _outcomes(client, jid) == [
        {"stage": "screen", "outcome": None, "from": "applied"},
        {"stage": "interview", "outcome": None, "from": "screening"},
    ]
    uids = [
        r["run_uid"] for r in _rows(client, "SELECT run_uid FROM feedback_events WHERE subject_id = ?", jid)
    ]
    assert uids == ["run-uid-1", "run-uid-1"]
    # a move that is not an outcome records nothing
    other = _in_column(client, "to_apply", title="none")
    client.post(f"/jobs/{other}/move", json={"to": "applied"})
    assert _outcomes(client, other) == []


IMPORT_CASES = {
    # status: (column, rejection, closed, offer, stage-event path after the import event)
    "Not applied": ("removed", None, None, None, ["removed"]),
    "Applied": ("applied", None, None, None, []),
    "Screen": ("screening", None, None, None, ["screening"]),
    "Interview": ("interview", None, None, None, ["screening", "interview"]),
    "Offer": ("offer", None, None, "pending", ["screening", "interview", "offer"]),
    "Accepted": ("offer", None, "accepted", "accepted", ["screening", "interview", "offer", "offer"]),
    "Rejected - no response": ("rejected", "rejected_direct", None, None, ["rejected"]),
    "Rejected after screen": ("rejected", "rejected_after_screen", None, None, ["screening", "rejected"]),
    "Rejected after interview": (
        "rejected",
        "rejected_after_interview",
        None,
        None,
        ["screening", "interview", "rejected"],
    ),
    "Closed - business needs": ("applied", None, "closed_business_needs", None, ["applied"]),
    "Withdrew": ("applied", None, "withdrew", None, ["applied"]),
    "Skipped": ("removed", None, None, None, ["removed"]),
}


def test_import_status_covers_every_imported_status(client) -> None:
    from typing import get_args

    from career_os.domain.contracts.jobs import ImportedStatus

    assert set(IMPORT_CASES) == set(get_args(ImportedStatus))
    for n, (status, (column, rejection, closed, offer, path)) in enumerate(IMPORT_CASES.items()):
        jid = _import(client, f"2026100{n % 10}_Key_{n}")
        listed = client.get("/jobs", params={"view": "applied", "importStatus": "unknown"}).json()["jobs"]
        assert jid in {j["id"] for j in listed}
        r = client.patch(f"/jobs/{jid}/import-status", json={"status": status})
        assert r.status_code == 200, (status, r.text)
        job = r.json()["job"]
        assert (job["column"], job["rejectionOutcome"], job["closedOutcome"], job["offerOutcome"]) == (
            column,
            rejection,
            closed,
            offer,
        ), status
        assert job["importStatus"] is None
        events = client.get(f"/jobs/{jid}").json()["stageEvents"]
        assert events[0]["toColumn"] == "applied" and events[0]["reason"] == "import"
        assert [e["toColumn"] for e in events[1:]] == path, status
        assert all(e["actor"] == "user" and e["reason"] in ("import_status", "closed") for e in events[1:])
        assert len(_outcomes(client, jid)) == 1  # F:outcome on every import-status change
        # no longer unknown: a second PATCH is refused
        assert client.patch(f"/jobs/{jid}/import-status", json={"status": "Screen"}).status_code == 422


def test_import_status_errors_and_unknown_list(client) -> None:
    assert client.patch("/jobs/999/import-status", json={"status": "Screen"}).status_code == 404
    normal = _in_column(client, "applied", title="normal")
    assert client.patch(f"/jobs/{normal}/import-status", json={"status": "Screen"}).status_code == 422
    jid = _import(client)
    assert client.patch(f"/jobs/{jid}/import-status", json={"status": "Hired"}).status_code == 422
    listed = client.get("/jobs", params={"importStatus": "unknown"}).json()["jobs"]
    assert [j["id"] for j in listed] == [jid] and listed[0]["importStatus"] == "unknown"
    rejected = client.patch(f"/jobs/{jid}/import-status", json={"status": "Rejected after screen"})
    assert rejected.json()["job"]["rejectedFrom"] == "screening"
    assert client.get("/jobs", params={"importStatus": "unknown"}).json()["jobs"] == []


def _routing(client, job_id: int, to: str) -> int:
    from career_os.domain.decision import Decision
    from career_os.obs import decisions

    return decisions.record(
        client.app.state.repo,
        Decision(
            kind="routing",
            subject_type="job",
            subject_id=job_id,
            inputs={"fitTotal": 80},
            rule_ref="scoring.json@test",
            result={"to": to},
            result_key=to,
        ),
    )


def _override(client, decision_id: int):
    return _rows(client, "SELECT overridden_to FROM decision_log WHERE id = ?", decision_id)[0][
        "overridden_to"
    ]


def test_approve_records_routing_override_when_routing_said_review(client) -> None:
    jid = create(client)["id"]
    client.app.state.repo.set_status(jid, "needs_review", "borderline")
    d = _routing(client, jid, "review")
    assert client.post(f"/jobs/{jid}/approve").status_code == 200
    assert _override(client, d) == "generate"


def test_approve_agreeing_with_routing_records_nothing(client) -> None:
    jid = create(client, url=f"{GH}-agree")["id"]
    client.app.state.repo.set_status(jid, "needs_review", "borderline")
    d = _routing(client, jid, "generate")
    client.post(f"/jobs/{jid}/approve")
    assert _override(client, d) is None


def test_rescreen_and_override_record_routing_overrides(client) -> None:
    jid = create(client)["id"]
    put_in(client, jid, "removed")
    d = _routing(client, jid, "removed")
    assert client.post(f"/jobs/{jid}/rescreen").status_code == 200
    assert _override(client, d) == "rescreen"

    gate = create(client, url=f"{GH}-gate", title="gate")["id"]
    client.app.state.repo.move_job(
        gate,
        "queue",
        "removed",
        actor="system",
        rejection_outcome=None,
        note=None,
        at="2026-10-02T09:00:00+00:00",
        reason="gate_failed",
    )
    d2 = _routing(client, gate, "removed")
    assert client.post(f"/jobs/{gate}/override", json={}).status_code == 200
    assert _override(client, d2) == "generate"


def test_remove_records_routing_override_only_when_routing_said_generate(client) -> None:
    gen = _in_column(client, "to_apply", title="gen")
    d = _routing(client, gen, "generate")
    assert client.post(f"/jobs/{gen}/remove", json={}).status_code == 200
    assert _override(client, d) == "removed"

    rev = create(client, url=f"{GH}-rev", title="rev")["id"]
    d2 = _routing(client, rev, "review")
    assert client.post(f"/jobs/{rev}/remove", json={}).status_code == 200
    assert _override(client, d2) is None
