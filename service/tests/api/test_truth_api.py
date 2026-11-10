"""Provenance, remove/replace a line, candidates and gaps (WP A9). Stub model, fake pdflatex."""

# ruff: noqa: F811, F401  (`ready_job` is a fixture imported by name, as tests/worker/conftest.py does)

import json

from worker import gen_data as d
from worker.edit_helpers import REVIEW_LINE, current_tex, ready_job, use_stub
from worker.gen_stub import GenStub

from career_os.api import truth as truth_api
from career_os.db.connection import connect
from career_os.db.repos.truth import TruthRepo
from career_os.profile import ProfileError

INVENTED = r"  \item Invented 99\% metric across 40 teams." + "\n"


def _feedback(repo, kind: str) -> list[dict]:
    with connect(repo.db_path) as c:
        rows = c.execute("SELECT * FROM feedback_events WHERE kind = ? ORDER BY id", (kind,)).fetchall()
    out = [dict(r) for r in rows]
    for r in out:
        r["detail"] = json.loads(r["detail"])
    return out


def _stub_ok(client) -> None:
    use_stub(client, GenStub().queue("AuditResult", d.AUDIT_PASS).queue("ScoreResult", d.score()))


def _invent(client, job_id: int) -> dict:
    """Edit by hand: swap one real bullet for an invented one (still saved, never demoted)."""
    _stub_ok(client)
    tex = current_tex(client, job_id).replace(REVIEW_LINE, INVENTED)
    res = client.put(f"/jobs/{job_id}/resume", json={"tex": tex, "baseVersion": 1})
    assert res.status_code == 200, res.text
    return res.json()


def test_generation_writes_resume_lines_for_the_new_tex(client, ready_job) -> None:
    repo = client.app.state.repo
    truth = TruthRepo(repo)
    art = truth.current_tex(ready_job)
    rows = truth.lines(art["id"])
    assert len(rows) > 0
    assert {r["class"] for r in rows} <= {"traced", "reworded"}  # the stub data is fully sourced
    assert [r["line_no"] for r in rows] == list(range(len(rows)))
    assert _feedback(repo, "truth_fail") == []


def test_provenance_shape_for_a_ready_job(client, ready_job) -> None:
    res = client.get(f"/jobs/{ready_job}/resume/provenance")
    assert res.status_code == 200, res.text
    p = res.json()
    assert p["jobId"] == ready_job and p["version"] == 1 and p["downloadBlocked"] is False
    assert p["counts"]["noSource"] == 0 and p["counts"]["traced"] + p["counts"]["reworded"] == len(p["lines"])
    assert p["threshold"] == 85 and p["score"] is not None and p["keywordPct"] is not None
    line = p["lines"][0]
    assert set(line) == {
        "lineNo",
        "section",
        "text",
        "class",
        "sourcePath",
        "sourceText",
        "diff",
        "numbersOk",
        "keywordsAdded",
        "resolution",
    }
    assert line["class"] in ("traced", "reworded") and line["resolution"] is None
    assert line["sourcePath"].endswith("Master_Resume.md") or "Role_Variants" in line["sourcePath"]
    assert {ln["section"] for ln in p["lines"]} <= {"EXPERIENCE", "PROJECTS", "EDUCATION", "SKILLS"}
    assert client.get(f"/jobs/{ready_job}/resume/provenance?version=1").status_code == 200
    assert client.get(f"/jobs/{ready_job}/resume/provenance?version=9").status_code == 404
    assert client.get("/jobs/9999/resume/provenance").status_code == 404


def test_manual_edit_with_an_invented_bullet_blocks_the_pdf(client, ready_job) -> None:
    repo = client.app.state.repo
    assert client.get(f"/jobs/{ready_job}/artifacts/pdf").status_code == 200
    _invent(client, ready_job)

    p = client.get(f"/jobs/{ready_job}/resume/provenance").json()
    red = [ln for ln in p["lines"] if ln["class"] == "no_source"]
    assert p["version"] == 2 and p["counts"]["noSource"] == 1 and len(red) == 1 and p["downloadBlocked"]
    assert red[0]["text"] == "Invented 99% metric across 40 teams." and red[0]["sourcePath"] is None

    blocked = client.get(f"/jobs/{ready_job}/artifacts/pdf")
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "truth_blocked"
    assert blocked.json()["detail"].startswith("Download is blocked: 1 line has no source")
    assert client.get(f"/jobs/{ready_job}/artifacts/pdf?version=1").status_code == 200  # history stays open

    fails = _feedback(repo, "truth_fail")
    assert len(fails) == 1 and fails[0]["detail"]["lines"] == [red[0]["lineNo"]]
    edited = _feedback(repo, "edited")
    assert len(edited) == 1 and edited[0]["subject_id"] == ready_job and edited[0]["diff"]
    # reading the provenance again records nothing more
    client.get(f"/jobs/{ready_job}/resume/provenance")
    assert len(_feedback(repo, "truth_fail")) == 1


def test_pdf_blocked_for_a_resume_without_stored_lines(client, ready_job, monkeypatch) -> None:
    repo = client.app.state.repo
    _invent(client, ready_job)
    art = TruthRepo(repo).current_tex(ready_job)
    with connect(repo.db_path) as c:
        c.execute("DELETE FROM resume_lines WHERE artifact_id = ?", (art["id"],))
    assert TruthRepo(repo).lines(art["id"]) == []

    blocked = client.get(f"/jobs/{ready_job}/artifacts/pdf")
    assert blocked.status_code == 409 and blocked.json()["code"] == "truth_blocked"

    # a Twin folder that can't be read never blocks the download
    with connect(repo.db_path) as c:
        c.execute("DELETE FROM resume_lines WHERE artifact_id = ?", (art["id"],))

    def _unreadable(*a, **k):
        raise ProfileError("twin folder missing")

    monkeypatch.setattr(truth_api, "load_profile", _unreadable)
    assert client.get(f"/jobs/{ready_job}/artifacts/pdf").status_code == 200


def test_remove_line_makes_a_new_version_and_resolves_the_old_line(client, ready_job) -> None:
    repo = client.app.state.repo
    _invent(client, ready_job)
    red = next(
        ln
        for ln in client.get(f"/jobs/{ready_job}/resume/provenance").json()["lines"]
        if ln["class"] == "no_source"
    )
    old_artifact = TruthRepo(repo).current_tex(ready_job)["id"]

    _stub_ok(client)
    res = client.post(f"/jobs/{ready_job}/resume/lines/{red['lineNo']}/remove", json={"baseVersion": 2})
    assert res.status_code == 200, res.text
    p = res.json()
    assert p["version"] == 3 and p["downloadBlocked"] is False and p["counts"]["noSource"] == 0
    assert "Invented 99% metric" not in current_tex(client, ready_job)
    old = {r["line_no"]: r for r in TruthRepo(repo).lines(old_artifact)}
    assert old[red["lineNo"]]["resolution"] == "removed"
    assert client.get(f"/jobs/{ready_job}/artifacts/pdf").status_code == 200

    edits = _feedback(repo, "edited")
    last = edits[-1]
    assert last["detail"]["via"] == "line_removed" and last["subject_id"] == ready_job
    assert "Invented 99% metric" in last["diff"] and last["edit_distance"] > 0

    stale = client.post(f"/jobs/{ready_job}/resume/lines/0/remove", json={"baseVersion": 2})
    assert stale.status_code == 409 and stale.json()["code"] == "stale"
    assert (
        client.post(f"/jobs/{ready_job}/resume/lines/99/remove", json={"baseVersion": 3}).status_code == 404
    )


def test_candidates_are_sorted_and_exclude_lines_already_in_the_resume(client, ready_job) -> None:
    _invent(client, ready_job)
    red = next(
        ln
        for ln in client.get(f"/jobs/{ready_job}/resume/provenance").json()["lines"]
        if ln["class"] == "no_source"
    )
    res = client.get(f"/jobs/{ready_job}/resume/lines/{red['lineNo']}/candidates")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["lineNo"] == red["lineNo"] and 0 < len(body["candidates"]) <= 5
    scores = [c["score"] for c in body["candidates"]]
    assert scores == sorted(scores, reverse=True)
    present = {ln["text"] for ln in client.get(f"/jobs/{ready_job}/resume/provenance").json()["lines"]}
    assert not present & {c["text"] for c in body["candidates"]}
    assert all(c["sourcePath"] for c in body["candidates"])
    assert client.get(f"/jobs/{ready_job}/resume/lines/99/candidates").status_code == 404


def test_replace_with_a_line_that_is_not_a_fact_is_422(client, ready_job) -> None:
    _invent(client, ready_job)
    red = next(
        ln
        for ln in client.get(f"/jobs/{ready_job}/resume/provenance").json()["lines"]
        if ln["class"] == "no_source"
    )
    res = client.post(
        f"/jobs/{ready_job}/resume/lines/{red['lineNo']}/replace",
        json={
            "baseVersion": 2,
            "sourcePath": "02_Resume_System/Master_Resume.md",
            "sourceText": "Invented 99% metric across 40 teams.",
        },
    )
    assert res.status_code == 422
    assert res.json()["detail"] == "That line is not in your Master Resume or lane files."
    assert current_tex(client, ready_job).count("Invented 99") == 1  # nothing changed


def test_replace_with_a_candidate_traces_the_new_line(client, ready_job) -> None:
    repo = client.app.state.repo
    _invent(client, ready_job)
    red = next(
        ln
        for ln in client.get(f"/jobs/{ready_job}/resume/provenance").json()["lines"]
        if ln["class"] == "no_source"
    )
    cand = client.get(f"/jobs/{ready_job}/resume/lines/{red['lineNo']}/candidates").json()["candidates"][0]
    old_artifact = TruthRepo(repo).current_tex(ready_job)["id"]

    _stub_ok(client)
    res = client.post(
        f"/jobs/{ready_job}/resume/lines/{red['lineNo']}/replace",
        json={"baseVersion": 2, "sourcePath": cand["sourcePath"], "sourceText": cand["text"]},
    )
    assert res.status_code == 200, res.text
    p = res.json()
    assert p["version"] == 3 and p["downloadBlocked"] is False
    assert p["lines"][red["lineNo"]]["class"] in ("traced", "reworded")
    assert "Invented 99" not in current_tex(client, ready_job)
    assert {r["line_no"]: r for r in TruthRepo(repo).lines(old_artifact)}[red["lineNo"]][
        "resolution"
    ] == "replaced"
    last = _feedback(repo, "edited")[-1]
    assert last["detail"]["via"] == "line_replaced" and "Invented 99% metric" in last["diff"]


def test_gaps_list_missing_core_requirements_and_red_lines(client, ready_job) -> None:
    repo = client.app.state.repo
    requirement = lambda text, importance, label: {  # noqa: E731
        "requirement": text,
        "importance": importance,
        "label": label,
        "jdQuote": None,
        "provingQuote": None,
        "proofFile": None,
        "gapNote": "",
        "note": "",
    }
    breakdown = {
        "version": "v2",
        "total": 70,
        "criteria": [],
        "requirements": [
            requirement("Kubernetes in production", "core", "Missing"),
            requirement("Rust", "preferred", "Missing"),
            requirement("Direct fit", "core", "Direct"),
            requirement("Model serving", "supporting", "Unknown"),
        ],
    }
    with connect(repo.db_path) as c:
        c.execute("UPDATE jobs SET fit_breakdown = ? WHERE id = ?", (json.dumps(breakdown), ready_job))
    res = client.get(f"/jobs/{ready_job}/gaps")
    assert res.status_code == 200, res.text
    gaps = res.json()["gaps"]
    assert [g["requirement"] for g in gaps] == ["Kubernetes in production", "Model serving"]
    assert all(g["status"] == "open" and g["contestId"] is None and g["suggestion"] for g in gaps)
    assert all(g["key"].startswith("req:") and len(g["key"]) == 12 for g in gaps)

    _invent(client, ready_job)
    gaps = client.get(f"/jobs/{ready_job}/gaps").json()["gaps"]
    assert (
        gaps[-1]["key"].startswith("line:")
        and gaps[-1]["requirement"] == "Invented 99% metric across 40 teams."
    )
    assert client.get("/jobs/9999/gaps").status_code == 404


def test_truth_routes_need_the_token(client, ready_job) -> None:
    del client.headers["Authorization"]
    assert client.get(f"/jobs/{ready_job}/resume/provenance").status_code == 401
    assert client.get(f"/jobs/{ready_job}/gaps").status_code == 401
