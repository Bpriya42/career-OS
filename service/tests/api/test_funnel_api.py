"""Funnel report (plan §9.7, §18.5, FR-19/20) against a seeded synthetic database.

Every count below is worked out by hand from the seed table, so a change in the SQL shows up as a mismatch.
"""

import pytest

from career_os.db.connection import connect
from career_os.db.repo import Repo
from career_os.domain.board import derive_rejection_outcome
from career_os.domain.models import JobDraft

ACME, GLOBEX = "Acme Robotics", "Globex Labs"
THROUGH_INTERVIEW = ["to_apply", "applied", "screening", "interview"]

# (company, source, lane, path, removal reason / closed outcome / status, capture day)
# A path is the columns the card walks through after capture; "close" ends it with the outcome.
SEED = [
    (ACME, "greenhouse", "agentic", ["to_apply", "applied", "rejected"], None, "2026-10-02"),  # J1
    (ACME, "greenhouse", "aiml", ["to_apply", "applied", "screening", "rejected"], None, "2026-10-03"),  # J2
    (GLOBEX, "lever", "agentic", [*THROUGH_INTERVIEW, "rejected"], None, "2026-10-04"),  # J3
    # J4, golden 8: rejected straight from Applied, reopened to Screening, rejected again after the interview
    (
        GLOBEX,
        "lever",
        "aiml",
        ["to_apply", "applied", "rejected", "screening", "interview", "rejected"],
        None,
        "2026-10-05",
    ),
    (ACME, "ashby", "agentic", ["removed"], "gate_failed", "2026-10-06"),  # J5
    (GLOBEX, "lever", "aiml", ["removed"], "low_score", "2026-10-07"),  # J6
    (ACME, "greenhouse", "agentic", [], "needs_review", "2026-10-08"),  # J7: borderline awaiting
    (GLOBEX, "greenhouse", "agentic", ["removed"], "manual_borderline", "2026-10-09"),  # J8
    (ACME, "lever", "aiml", ["to_apply", "removed"], "manual", "2026-10-10"),  # J9
    (GLOBEX, "ashby", "aiml", ["removed"], "duplicate", "2026-10-11"),  # J10: counted as "other"
    (ACME, "greenhouse", "aiml", ["to_apply", "applied", "close"], "withdrew", "2026-10-12"),  # J11
    (GLOBEX, "lever", "agentic", [*THROUGH_INTERVIEW, "close"], "accepted", "2026-10-31"),  # J12
    (ACME, "greenhouse", "agentic", ["to_apply"], None, "2026-11-03"),  # J13: November
]


def seed(repo: Repo) -> list[int]:
    ids = []
    for n, (company, source, lane, path, extra, day) in enumerate(SEED, start=1):
        at = f"{day}T09:00:00+00:00"
        job_id = repo.insert_job(
            JobDraft.model_validate({"title": f"ML Engineer {n}", "company": company, "source": source}), at
        )
        with connect(repo.db_path) as conn:
            conn.execute("UPDATE jobs SET lane_primary = ? WHERE id = ?", (lane, job_id))
        src = "queue"
        for i, dst in enumerate(path, start=1):
            t = f"{day}T{9 + i:02d}:30:00+00:00" if day != "2026-10-31" else f"{day}T{18 + i}:30:00+00:00"
            if dst == "close":
                repo.close_job(job_id, src, extra, None, t)
                break
            outcome = derive_rejection_outcome(src) if dst == "rejected" else None
            actor = "system" if (src, dst) in {("queue", "to_apply"), ("queue", "removed")} else "user"
            reason = extra if dst == "removed" else None
            repo.move_job(
                job_id, src, dst, actor=actor, rejection_outcome=outcome, note=None, at=t, reason=reason
            )
            src = dst
        if extra == "needs_review":
            repo.set_status(job_id, "needs_review", "borderline 60")
        ids.append(job_id)
    return ids


@pytest.fixture
def seeded(client):
    seed(client.app.state.repo)
    return client


def stages(body) -> dict[str, tuple[int, float | None]]:
    return {s["column"]: (s["reached"], s["conversionFromPrev"]) for s in body["stages"]}


OCTOBER = {"from": "2026-10-01", "to": "2026-10-31"}


def rej(direct: int, screen: int, interview: int) -> dict[str, int]:
    return {
        "rejected_direct": direct,
        "rejected_after_screen": screen,
        "rejected_after_interview": interview,
    }


def removed(gate: int, low: int, manual: int, borderline: int, other: int) -> dict[str, int]:
    keys = ("gate_failed", "low_score", "manual", "manual_borderline", "other")
    return dict(zip(keys, (gate, low, manual, borderline, other), strict=True))


def test_october_counts_match_the_seed(seeded) -> None:
    body = seeded.get("/funnel", params=OCTOBER).json()
    assert stages(body) == {
        "queue": (12, None),
        "to_apply": (7, 0.58),
        "applied": (6, 0.86),
        "screening": (4, 0.67),
        "interview": (3, 0.75),
        "offer": (0, 0.0),
    }
    assert body["rejected"] == {
        "rejected_direct": 2,
        "rejected_after_screen": 1,
        "rejected_after_interview": 2,
    }
    assert body["removed"] == removed(1, 1, 1, 1, 1)
    assert body["closed"] == {"accepted": 1, "withdrew": 1, "closed_business_needs": 0}
    assert body["borderlineAwaiting"] == 1


def test_golden_8_reopened_and_rejected_again_counts_both_outcomes(client) -> None:
    repo = client.app.state.repo
    seed(repo)
    golden = 4  # J4
    events = [e for e in repo.stage_events(golden) if e.toColumn == "rejected"]
    assert [e.rejectionOutcome for e in events] == ["rejected_direct", "rejected_after_interview"]
    narrow = OCTOBER | {"company": GLOBEX, "source": "lever", "lane": "aiml"}
    only_j4 = client.get("/funnel", params=narrow).json()
    # J4 and J6 match; J6 never left the Queue except to Removed
    assert only_j4["rejected"] == {
        "rejected_direct": 1,
        "rejected_after_screen": 0,
        "rejected_after_interview": 1,
    }
    assert stages(only_j4)["interview"] == (1, 1.0)


def test_company_filter(seeded) -> None:
    body = seeded.get("/funnel", params=OCTOBER | {"company": GLOBEX}).json()
    assert stages(body) == {
        "queue": (6, None),
        "to_apply": (3, 0.5),
        "applied": (3, 1.0),
        "screening": (3, 1.0),
        "interview": (3, 1.0),
        "offer": (0, 0.0),
    }
    assert body["rejected"] == rej(1, 0, 2)
    assert body["removed"] == removed(0, 1, 0, 1, 1)
    assert body["closed"] == {"accepted": 1, "withdrew": 0, "closed_business_needs": 0}
    assert body["borderlineAwaiting"] == 0


def test_source_filter(seeded) -> None:
    body = seeded.get("/funnel", params=OCTOBER | {"source": "lever"}).json()
    assert [s["reached"] for s in body["stages"]] == [5, 4, 3, 3, 3, 0]
    assert body["removed"]["manual"] == 1 and body["removed"]["low_score"] == 1


def test_lane_filter(seeded) -> None:
    body = seeded.get("/funnel", params=OCTOBER | {"lane": "agentic"}).json()
    assert [s["reached"] for s in body["stages"]] == [6, 3, 3, 2, 2, 0]
    assert body["rejected"] == rej(1, 0, 1)
    assert body["borderlineAwaiting"] == 1


def test_date_range_is_inclusive_and_excludes_other_months(seeded) -> None:
    last_day = seeded.get("/funnel", params={"from": "2026-10-31", "to": "2026-10-31"}).json()
    assert [s["reached"] for s in last_day["stages"]] == [1, 1, 1, 1, 1, 0]  # J12, that evening
    assert last_day["closed"]["accepted"] == 1
    november = seeded.get("/funnel", params={"from": "2026-11-01", "to": "2026-11-30"}).json()
    assert stages(november) == {
        "queue": (1, None),
        "to_apply": (1, 1.0),
        "applied": (0, 0.0),
        "screening": (0, None),
        "interview": (0, None),
        "offer": (0, None),
    }
    everything = seeded.get("/funnel").json()
    assert everything["stages"][0]["reached"] == 13


def test_options_list_what_the_filters_can_take(seeded) -> None:
    opts = seeded.get("/funnel").json()["options"]
    assert opts["companies"] == [ACME, GLOBEX]
    assert opts["sources"] == ["ashby", "greenhouse", "lever"]
    assert opts["lanes"] == ["agentic", "aiml"]


def test_reversed_date_range_is_a_plain_422(client) -> None:
    r = client.get("/funnel", params={"from": "2026-10-31", "to": "2026-10-01"})
    assert r.status_code == 422
    assert r.json()["detail"] == "The start date must be on or before the end date."


def test_funnel_needs_the_token(client) -> None:
    del client.headers["Authorization"]
    assert client.get("/funnel").status_code == 401


def test_offer_stage_and_offer_counts(client) -> None:
    repo = client.app.state.repo
    ids = []
    for n in range(3):
        j = repo.insert_job(
            JobDraft.model_validate({"title": f"ML Engineer {n}", "company": ACME, "source": "lever"}),
            "2026-10-02T09:00:00+00:00",
        )
        for i, dst in enumerate(["to_apply", "applied", "screening", "interview", "offer"], start=1):
            src = "queue" if dst == "to_apply" else ["to_apply", "applied", "screening", "interview"][i - 2]
            repo.move_job(
                j,
                src,
                dst,
                actor="user",
                rejection_outcome=None,
                note=None,
                at=f"2026-10-02T{9 + i:02d}:00:00+00:00",
            )
        ids.append(j)
    assert client.post(f"/jobs/{ids[1]}/offer", json={"outcome": "declined"}).status_code == 200
    assert client.post(f"/jobs/{ids[2]}/offer", json={"outcome": "accepted"}).status_code == 200
    body = client.get("/funnel").json()
    assert stages(body)["offer"] == (3, 1.0)
    assert body["offers"] == {"pending": 1, "accepted": 1, "declined": 1}
    assert body["closed"]["accepted"] == 1


def test_imported_unknown_rows_are_not_counted(client) -> None:
    repo = client.app.state.repo
    draft = JobDraft.model_validate({"title": "ML Engineer", "company": ACME, "source": "twin_import"})
    job_id = repo.insert_imported_job(draft, "20261001_Acme_ML_Engineer", "2026-10-01T12:00:00+00:00", 90)
    assert job_id is not None
    before = client.get("/funnel").json()
    assert all(s["reached"] == 0 for s in before["stages"])
    assert before["borderlineAwaiting"] == 0
    client.patch(f"/jobs/{job_id}/import-status", json={"status": "Interview"})
    after = stages(client.get("/funnel").json())
    assert after["applied"][0] == 1 and after["interview"][0] == 1
