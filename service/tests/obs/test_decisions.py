from career_os.db.connection import connect
from career_os.domain.decision import Decision
from career_os.obs import decisions


def d(inputs=None, result_key="A"):
    return Decision(
        "tier_suggest", "job", 7, inputs or {"x": 1}, "scoring.json@abc", {"tier": result_key}, result_key
    )


def count(p):
    with connect(p) as c:
        return c.execute("SELECT COUNT(*) FROM decision_log").fetchone()[0]


def test_record_and_dedup(dbp):
    a = decisions.record(dbp, d())
    assert decisions.record(dbp, d()) == a and count(dbp) == 1
    b = decisions.record(dbp, d({"x": 2}))
    assert b != a and count(dbp) == 2
    assert decisions.record(dbp, d(), dedup_hours=0) != a


def test_user_chose(dbp):
    did = decisions.record(dbp, d())
    assert decisions.user_chose(dbp, "tier_suggest", "job", 7, "A") is False
    assert decisions.user_chose(dbp, "tier_suggest", "job", 7, "B") is True
    with connect(dbp) as c:
        r = c.execute("SELECT overridden_to, overridden_at FROM decision_log WHERE id = ?", (did,)).fetchone()
    assert r["overridden_to"] == "B" and r["overridden_at"]
    assert decisions.user_chose(dbp, "tier_suggest", "job", 7, "B") is False
    assert decisions.user_chose(dbp, "tier_suggest", "job", 99, "B") is False
