"""Contest a gap (WP A12): stub model, fake pdflatex, a temp COPY of the Twin fixture."""

# ruff: noqa: F811, F401  (`ready_job` is a fixture imported by name, as tests/worker/conftest.py does)

import json
from datetime import date

from worker import gen_data as d
from worker.edit_helpers import REVIEW_LINE, current_tex, ready_job, use_stub
from worker.gen_stub import GenStub

from career_os.db.connection import connect
from career_os.db.repos.contests import ContestRepo
from career_os.db.repos.truth import TruthRepo
from career_os.db.repos.twin import TwinRepo
from career_os.llm.schemas import ContestMatch, ContestRewrite
from career_os.worker.resume_edit import EditError

INVENTED = r"  \item Invented 99\% metric across 40 teams." + "\n"
REVIEW = "Reviewed 60 pull requests a quarter and wrote the team's API style guide."
MASTER_REL = "02_Resume_System/Master_Resume.md"
NEW_FACT = "Mentored 3 interns on code review practices. They shipped two features."
NEW_SENTENCE = "Mentored 3 interns on code review practices"


def _rows(repo, sql: str, *args) -> list[dict]:
    with connect(repo.db_path) as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


def _feedback(repo) -> list[dict]:
    rows = _rows(repo, "SELECT * FROM feedback_events WHERE kind = 'gap_contested' ORDER BY id")
    for r in rows:
        r["detail"] = json.loads(r["detail"])
    return rows


def _globex(client) -> str:
    secs = client.get("/master-resume/sections").json()["sections"]
    return next(s["key"] for s in secs if s["heading"].startswith("Globex Labs — Software Engineer"))


def _red_job(client, job_id: int) -> int:
    """Swap one real bullet for an invented one by hand → one red line; returns its lineNo."""
    use_stub(client, GenStub().queue("AuditResult", d.AUDIT_PASS).queue("ScoreResult", d.score()))
    tex = current_tex(client, job_id).replace(REVIEW_LINE, INVENTED)
    assert client.put(f"/jobs/{job_id}/resume", json={"tex": tex, "baseVersion": 1}).status_code == 200
    p = client.get(f"/jobs/{job_id}/resume/provenance").json()
    return next(ln["lineNo"] for ln in p["lines"] if ln["class"] == "no_source")


def _contest(client, job_id, line_no, text, where, **extra):
    return client.post(
        f"/jobs/{job_id}/contests", json={"lineNo": line_no, "whatYouDid": text, "where": where, **extra}
    )


def _confirm_stub(client, line: str, quote: str) -> GenStub:
    return use_stub(
        client,
        GenStub()
        .queue("ContestRewrite", ContestRewrite(line=line, sourceQuote=quote))
        .queue("AuditResult", d.AUDIT_PASS)
        .queue("ScoreResult", d.score()),
    )


def test_master_sections_endpoint(client) -> None:
    secs = client.get("/master-resume/sections").json()["sections"]
    assert secs[0] == {"key": "master:experience", "heading": "Experience", "kind": "other"}
    assert {s["kind"] for s in secs} == {"other", "role", "project"}
    assert all(s["key"].startswith("master:") for s in secs)


def test_local_match_makes_no_model_call(client, ready_job) -> None:
    line_no = _red_job(client, ready_job)
    stub = use_stub(client, GenStub())  # nothing queued: any model call fails the test
    res = _contest(client, ready_job, line_no, "I reviewed 60 pull requests every quarter", _globex(client))
    assert res.status_code == 200, res.text
    out = res.json()
    assert out["result"] == "match" and out["matchedText"] == REVIEW
    assert out["matchedPath"] == MASTER_REL and out["llmCallIds"] == [] and out["proposedAddition"] is None
    assert stub.calls == []
    row = ContestRepo(client.app.state.repo).get(out["id"])
    assert row["gap_key"] == f"line:{line_no}" and row["resume_line_id"] is not None and row["run_uid"]
    (fb,) = _feedback(client.app.state.repo)
    assert fb["detail"] == {"result": "match", "where": _globex(client), "hasProof": False}
    assert fb["subject_type"] == "job" and fb["subject_id"] == ready_job and fb["run_uid"] == row["run_uid"]


def test_fallback_keeps_a_verbatim_quote(client, ready_job) -> None:
    line_no = _red_job(client, ready_job)
    stub = use_stub(client, GenStub().queue("ContestMatch", ContestMatch(quotes=[REVIEW])))
    res = _contest(
        client, ready_job, line_no, "Code reviews and style documentation for my team", _globex(client)
    )
    out = res.json()
    assert out["result"] == "match" and out["matchedText"] == REVIEW and len(out["llmCallIds"]) == 1
    assert stub.count("ContestMatch") == 1
    repo = client.app.state.repo
    row = ContestRepo(repo).get(out["id"])
    (call,) = _rows(repo, "SELECT * FROM llm_calls WHERE id = ?", out["llmCallIds"][0])
    assert call["run_uid"] == row["run_uid"] and call["purpose"] == "contest_match"
    assert _feedback(repo)[0]["llm_call_id"] == out["llmCallIds"][0]


def test_fallback_paraphrase_is_discarded_and_becomes_a_new_fact(client, ready_job) -> None:
    line_no = _red_job(client, ready_job)
    use_stub(client, GenStub().queue("ContestMatch", ContestMatch(quotes=["Reviewed sixty pull requests."])))
    res = _contest(client, ready_job, line_no, "Taught the whole team about code review", _globex(client))
    out = res.json()
    assert out["result"] == "new_fact" and out["matchedText"] is None and len(out["llmCallIds"]) == 1
    assert out["proposedAddition"] == {
        "section": "Globex Labs — Software Engineer (Jan 2025 – Present)",
        "text": "Taught the whole team about code review",
        "dated": date.today().isoformat(),
    }


def test_where_new_is_a_new_fact_without_a_model_call(client, ready_job) -> None:
    line_no = _red_job(client, ready_job)
    stub = use_stub(client, GenStub())
    out = _contest(client, ready_job, line_no, NEW_FACT, "new", proofUrl="https://example.com/p").json()
    assert out["result"] == "new_fact" and out["llmCallIds"] == []
    assert out["proposedAddition"]["section"] == "Additional experience"
    assert out["proposedAddition"]["text"] == NEW_SENTENCE
    assert stub.calls == []
    assert _feedback(client.app.state.repo)[0]["detail"] == {
        "result": "new_fact",
        "where": "new",
        "hasProof": True,
    }


def test_a_number_absent_from_the_section_is_rejected_and_cannot_be_confirmed(client, ready_job) -> None:
    line_no = _red_job(client, ready_job)
    stub = use_stub(client, GenStub())
    res = _contest(
        client, ready_job, line_no, "I reviewed 60 pull requests and cut review time by 40%", _globex(client)
    )
    out = res.json()
    assert out["result"] == "rejected" and out["numberProblems"] == ["40%"] and "40%" in out["reason"]
    assert stub.calls == []
    confirm = client.post(f"/contests/{out['id']}/confirm", json={})
    assert (
        confirm.status_code == 422
        and confirm.json()["detail"] == "This needs a change before it can be added."
    )


def test_request_validation(client, ready_job) -> None:
    line_no = _red_job(client, ready_job)
    ok = {"whatYouDid": "A sentence long enough", "where": "new"}
    both = client.post(f"/jobs/{ready_job}/contests", json={**ok, "lineNo": line_no, "gapKey": "line:0"})
    neither = client.post(f"/jobs/{ready_job}/contests", json=ok)
    assert both.status_code == 422 and neither.status_code == 422
    assert _contest(client, ready_job, line_no, "short", "new").status_code == 422  # 10-1000 chars
    assert _contest(client, ready_job, line_no, ok["whatYouDid"], "master:nope").status_code == 422
    assert _contest(client, ready_job, 99, ok["whatYouDid"], "new").status_code == 404
    assert _contest(client, 9999, 0, ok["whatYouDid"], "new").status_code == 404
    assert client.post("/contests/9999/confirm", json={}).status_code == 404


def test_spend_cap_blocks_the_fallback(client, ready_job) -> None:
    line_no = _red_job(client, ready_job)
    use_stub(client, GenStub())
    client.app.state.repo.update_settings({"spend.monthlyCapUsd": "0"})
    res = _contest(client, ready_job, line_no, "Taught the whole team about code review", _globex(client))
    assert res.status_code == 409 and res.json()["code"] == "spend_cap"
    assert ContestRepo(client.app.state.repo).for_job(ready_job) == []


def test_confirm_a_match_replaces_the_red_line_and_unlocks_the_pdf(client, ready_job) -> None:
    repo = client.app.state.repo
    line_no = _red_job(client, ready_job)
    assert client.get(f"/jobs/{ready_job}/artifacts/pdf").status_code == 409
    out = _contest(
        client, ready_job, line_no, "I reviewed 60 pull requests every quarter", _globex(client)
    ).json()
    twin = (client.app.state.cfg.twin_root / MASTER_REL).read_text(encoding="utf-8")

    _confirm_stub(client, "Reviewed 60 pull requests a quarter and wrote the API style guide.", REVIEW)
    res = client.post(f"/contests/{out['id']}/confirm", json={})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["twinChange"] is None  # a match adds nothing to the Twin
    assert (client.app.state.cfg.twin_root / MASTER_REL).read_text(encoding="utf-8") == twin
    p = body["provenance"]
    assert p["version"] == 3 and p["counts"]["noSource"] == 0 and p["downloadBlocked"] is False
    assert any(ln["class"] != "no_source" and "style guide" in ln["text"] for ln in p["lines"])
    assert client.get(f"/jobs/{ready_job}/artifacts/pdf").status_code == 200

    old = TruthRepo(repo).lines(TruthRepo(repo).artifact(ready_job, "tex", 2)["id"])[line_no]
    assert old["resolution"] == "contested"
    row = ContestRepo(repo).get(out["id"])
    assert row["resolved_at"] and row["twin_change_id"] is None
    detail = [f["detail"] for f in _feedback(repo)]
    assert detail[-1] == {"result": "match", "twinChange": None}
    (call,) = _rows(repo, "SELECT * FROM llm_calls WHERE purpose = 'contest_rewrite'")
    assert call["run_uid"] == row["run_uid"]
    gaps = client.get(f"/jobs/{ready_job}/gaps").json()["gaps"]
    assert all(g["status"] != "open" or g["key"] != f"line:{line_no}" for g in gaps)
    assert client.post(f"/contests/{out['id']}/confirm", json={}).status_code == 409  # only once


def test_confirm_a_new_fact_writes_the_twin_copy_and_traces_the_line(client, ready_job) -> None:
    repo, cfg = client.app.state.repo, client.app.state.cfg
    line_no = _red_job(client, ready_job)
    out = _contest(client, ready_job, line_no, NEW_FACT, "new", proofUrl="https://example.com/p").json()
    today = date.today().isoformat()
    bullet = f"- {NEW_SENTENCE} _(added by you {today})_ [proof](https://example.com/p)"

    quote = bullet[2:]
    _confirm_stub(client, f"{NEW_SENTENCE}", quote)
    res = client.post(f"/contests/{out['id']}/confirm", json={})
    assert res.status_code == 200, res.text
    body = res.json()

    twin = (cfg.twin_root / MASTER_REL).read_text(encoding="utf-8")
    assert bullet in twin and twin.rstrip().endswith(bullet)  # under a new "Additional experience" heading
    assert "## Additional experience" in twin
    ch = body["twinChange"]
    assert ch["path"] == MASTER_REL and ch["source"] == "contest" and ch["section"] == "Additional experience"
    assert ch["summary"] == "add fact to Additional experience" and ch["gitStatus"] == "not_a_repo"
    (row,) = TwinRepo(repo).recent(5)
    assert row["id"] == ch["id"] and row["job_id"] == ready_job and bullet in row["diff"]

    (event,) = _rows(
        repo, "SELECT * FROM pipeline_events WHERE source = 'twin' AND kind = 'write' AND status = 'ok'"
    )
    assert event["subject_id"] == ready_job

    new = next(ln for ln in body["provenance"]["lines"] if ln["text"] == NEW_SENTENCE)
    assert new["class"] == "traced" and new["sourcePath"] == MASTER_REL
    assert body["provenance"]["downloadBlocked"] is False
    assert client.get(f"/jobs/{ready_job}/artifacts/pdf").status_code == 200

    fb = _feedback(repo)
    assert [f["detail"]["result"] for f in fb] == ["new_fact", "new_fact"]
    assert fb[1]["detail"]["twinChange"] == ch["id"]


def test_confirm_uses_the_edited_wording(client, ready_job) -> None:
    cfg = client.app.state.cfg
    line_no = _red_job(client, ready_job)
    out = _contest(client, ready_job, line_no, NEW_FACT, "new").json()
    edited = "Coached 3 interns through their first code reviews"
    quote = f"{edited} _(added by you {date.today().isoformat()})_"
    _confirm_stub(client, edited, quote)
    res = client.post(f"/contests/{out['id']}/confirm", json={"editedText": edited})
    assert res.status_code == 200, res.text
    assert quote in (cfg.twin_root / MASTER_REL).read_text(encoding="utf-8")


def test_stale_twin_file_is_a_409_and_writes_nothing(client, ready_job) -> None:
    repo, cfg = client.app.state.repo, client.app.state.cfg
    line_no = _red_job(client, ready_job)
    out = _contest(client, ready_job, line_no, NEW_FACT, "new").json()
    path = cfg.twin_root / MASTER_REL
    path.write_text(path.read_text(encoding="utf-8") + "\n- Edited elsewhere.\n", encoding="utf-8")
    stub = use_stub(client, GenStub())
    res = client.post(f"/contests/{out['id']}/confirm", json={})
    assert res.status_code == 409 and res.json()["code"] == "stale"
    assert res.json()["detail"] == "Your Master Resume changed since the check. Check again."
    assert stub.calls == [] and TwinRepo(repo).recent(5) == []


def test_a_rewrite_that_changes_a_number_is_a_422_and_the_twin_stays_untouched(client, ready_job) -> None:
    repo, cfg = client.app.state.repo, client.app.state.cfg
    line_no = _red_job(client, ready_job)
    out = _contest(client, ready_job, line_no, NEW_FACT, "new").json()
    before = (cfg.twin_root / MASTER_REL).read_text(encoding="utf-8")
    quote = f"{NEW_SENTENCE} _(added by you {date.today().isoformat()})_"
    _confirm_stub(client, "Mentored 30 interns on code review practices", quote)
    res = client.post(f"/contests/{out['id']}/confirm", json={})
    assert res.status_code == 422 and "number changed: 30" in res.json()["detail"]
    assert (cfg.twin_root / MASTER_REL).read_text(encoding="utf-8") == before
    assert TwinRepo(repo).recent(5) == [] and ContestRepo(repo).get(out["id"])["resolved_at"] is None


def _missing_requirement_gap(client, job_id: int) -> str:
    """Give the job one core requirement labelled Missing; returns its gapKey from GET /gaps."""
    requirement = {
        "requirement": "Kubernetes in production",
        "importance": "core",
        "label": "Missing",
        "jdQuote": None,
        "provingQuote": None,
        "proofFile": None,
        "gapNote": "",
        "note": "",
    }
    breakdown = {"version": "v2", "total": 70, "criteria": [], "requirements": [requirement]}
    with connect(client.app.state.repo.db_path) as c:
        c.execute("UPDATE jobs SET fit_breakdown = ? WHERE id = ?", (json.dumps(breakdown), job_id))
    (gap,) = client.get(f"/jobs/{job_id}/gaps").json()["gaps"]
    assert gap["key"].startswith("req:")
    return gap["key"]


def _req_contest(client, job_id: int, key: str) -> dict:
    res = client.post(
        f"/jobs/{job_id}/contests", json={"gapKey": key, "whatYouDid": NEW_FACT, "where": "new"}
    )
    assert res.status_code == 200, res.text
    return res.json()


def test_a_requirement_gap_adds_the_fact_with_no_resume_rewrite(client, ready_job) -> None:
    repo, cfg = client.app.state.repo, client.app.state.cfg
    key = _missing_requirement_gap(client, ready_job)
    stub = use_stub(client, GenStub())  # nothing queued: any model call fails the test
    out = _req_contest(client, ready_job, key)
    assert out["result"] == "new_fact" and out["llmCallIds"] == [] and stub.calls == []
    res = client.post(f"/contests/{out['id']}/confirm", json={})
    assert res.status_code == 200, res.text
    ch = res.json()["twinChange"]
    assert ch is not None and ch["source"] == "contest"
    assert NEW_SENTENCE in (cfg.twin_root / MASTER_REL).read_text(encoding="utf-8")
    assert _rows(repo, "SELECT * FROM llm_calls WHERE purpose = 'contest_rewrite'") == []
    assert stub.calls == []
    assert ContestRepo(repo).get(out["id"])["twin_change_id"] == ch["id"]
    (gap,) = client.get(f"/jobs/{ready_job}/gaps").json()["gaps"]
    assert gap["key"] == key and gap["status"] == "closed"


def test_a_confirm_retried_after_a_failed_recompile_links_the_twin_change(
    client, ready_job, monkeypatch
) -> None:
    repo, cfg = client.app.state.repo, client.app.state.cfg
    line_no = _red_job(client, ready_job)
    out = _contest(client, ready_job, line_no, NEW_FACT, "new").json()
    bullet = f"- {NEW_SENTENCE} _(added by you {date.today().isoformat()})_"
    _confirm_stub(client, NEW_SENTENCE, bullet[2:])

    import career_os.api.contests as contests_api

    real, calls = contests_api.apply_manual_edit, []

    def flaky(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise EditError(422, "x")
        return real(*args, **kwargs)

    monkeypatch.setattr(contests_api, "apply_manual_edit", flaky)
    first = client.post(f"/contests/{out['id']}/confirm", json={})
    assert first.status_code == 422, first.text
    twin_path = cfg.twin_root / MASTER_REL
    assert bullet in twin_path.read_text(encoding="utf-8")
    assert ContestRepo(repo).get(out["id"])["resolved_at"] is None

    _confirm_stub(client, NEW_SENTENCE, bullet[2:])
    second = client.post(f"/contests/{out['id']}/confirm", json={})
    assert second.status_code == 200, second.text
    assert twin_path.read_text(encoding="utf-8").count(bullet) == 1
    (row,) = TwinRepo(repo).recent(5)
    assert second.json()["twinChange"]["id"] == row["id"]
    assert ContestRepo(repo).get(out["id"])["twin_change_id"] == row["id"]
    assert _feedback(repo)[-1]["detail"]["twinChange"] == row["id"]
