from career_os.db.connection import connect
from career_os.obs import feedback


def test_edit_distance():
    assert feedback.edit_distance("same", "same") == 0.0
    assert feedback.edit_distance("hello world", "hello there") > 0


def test_record_with_diff_and_links(dbp):
    fid = feedback.record(
        dbp,
        "edited",
        subject_type="job",
        subject_id=3,
        run_uid="r1",
        before="line one\nline two\n",
        after="line one\nline 2\n",
        detail={"field": "note"},
    )
    with connect(dbp) as c:
        r = c.execute("SELECT * FROM feedback_events WHERE id = ?", (fid,)).fetchone()
    assert r["edit_distance"] > 0 and "-line two" in r["diff"] and "+line 2" in r["diff"]
    assert r["subject_id"] == 3 and r["run_uid"] == "r1" and '"field"' in r["detail"]


def test_record_links_call_and_decision(dbp):
    from career_os.db.repos.obs import ObsRepo
    from career_os.domain.decision import Decision

    did = ObsRepo(dbp).insert_decision(
        Decision("triage", "job", 1, {}, "g@x", {}, "pass"), "{}", "h", "{}", "t"
    )
    fid = feedback.record(dbp, "accepted", decision_id=did)
    with connect(dbp) as c:
        r = c.execute(
            "SELECT decision_id, diff, edit_distance FROM feedback_events WHERE id = ?", (fid,)
        ).fetchone()
    assert r["decision_id"] == did and r["diff"] is None and r["edit_distance"] is None
