"""Verdict, access badge and first move on the card (plan §7.6 under scoring v2, ADR 0015, D16).

Golden 13–18 restated for scoring v2: the verdict has no access, referral or freshness input; the
"Referral helpful" badge and the first move come from contacts, company type and posting age. Contacts and
posted-date edits recompute them in code; the stub model fails the test on any extra call.
"""

from datetime import UTC, datetime, timedelta

import factories
import pytest

from career_os.db.connection import connect, transaction
from career_os.domain.models import JobDraft
from career_os.llm.client import Llm
from career_os.worker.card import refresh_cards
from career_os.worker.generate import run_generation

from . import gen_data as d
from .gen_stub import GenStub

BIG_TECH_FRESH = "Apply within hours and message the hiring manager"
BIG_TECH_OLD = "Apply, and pursue a referral in parallel (it helps, it is not required)"
GROWTH = "Message an employee first (advice only); ask for a referral on message 2 or 3"


def set_contact(db, contact_id: int, *, status: str | None = None, delete: bool = False) -> None:
    with connect(db) as c, transaction(c):
        if delete:
            c.execute("DELETE FROM contacts WHERE id = ?", (contact_id,))
        else:
            c.execute("UPDATE contacts SET status = ? WHERE id = ?", (status, contact_id))


@pytest.fixture
def gen_job(client, cfg):
    """Runs one full generation (stub model, fake pdflatex) and returns the job id."""
    repo, rules = client.app.state.repo, client.app.state.rules

    def go(posted: datetime | None, *, date_only: bool = False, **kit_kw) -> int:
        draft = JobDraft(
            title="Machine Learning Engineer, New Grad",
            company="Acme Robotics",
            jdText=d.JD,
            source="manual",
            postedAt=posted,
            postedAtDateOnly=date_only,
        )
        job_id = repo.insert_job(draft, datetime.now(UTC).isoformat())
        repo.set_status(job_id, "awaiting_generation")
        stub = (
            GenStub()
            .queue("research", "Acme Robotics builds warehouse robots. Funding: could not verify.")
            .queue("KitResult", d.kit(**kit_kw))
            .queue("ResumeResult", d.resume())
            .queue("AuditResult", d.AUDIT_PASS)
            .queue("ScoreResult", d.score())
        )
        llm = Llm(repo, rules.pricing, repo.settings)
        llm._providers["anthropic"] = stub
        run_generation(cfg, rules, repo, job_id, llm=llm, compiler=d.fake_compiler())
        assert stub.calls and all(not q for q in stub.queues.values())
        return job_id

    return go


def card(client, job_id: int) -> dict:
    return client.get(f"/jobs/{job_id}").json()["job"]


def calls(client) -> int:
    return client.get("/spend").json()["calls"]


def now() -> datetime:
    """The reference instant, read at test time (never at import: a run can cross midnight UTC)."""
    return datetime.now(UTC)


def pin_card_clock(monkeypatch, instant: datetime) -> None:
    """Makes the card worker's datetime.now(UTC) return `instant`, so test and code share one clock."""

    class Pinned(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant if tz is None else instant.astimezone(tz)

    monkeypatch.setattr("career_os.worker.card.datetime", Pinned)


def test_golden_13_big_tech_fresh_no_contacts(client, gen_job) -> None:
    job = card(client, gen_job(now() - timedelta(hours=5), company_type="big_tech"))
    assert (job["verdict"], job["column"]) == ("Apply now", "to_apply")
    assert job["firstMove"]["move"] == BIG_TECH_FRESH and job["firstMove"]["frame"] == "Hiring manager"
    assert job["referralFirst"] is False
    assert job["card"]["fresh"] is True and job["card"]["access"] == "cold"


def test_golden_14_big_tech_old_no_contacts_is_not_blocked(client, gen_job) -> None:
    job = card(client, gen_job(now() - timedelta(days=3), company_type="big_tech"))
    assert job["verdict"] == "Apply now"  # no referral rule: capability decides
    assert (job["column"], job["processingStatus"]) == ("to_apply", "ready")  # resume generated
    assert job["referralFirst"] is True  # the "Referral helpful" badge
    assert job["firstMove"]["move"] == BIG_TECH_OLD
    assert job["card"]["outreachHook"].startswith("Your fleet tools")


def test_golden_15_committed_referral_clears_the_badge_without_a_model_call(client, gen_job) -> None:
    job_id = gen_job(now() - timedelta(days=3), company_type="big_tech")
    before = calls(client)
    cid = factories.contact(client.app.state.repo.db_path, name="Pat Example", status="referred")
    factories.link_contact(client.app.state.repo.db_path, job_id, cid)
    refresh_cards(client.app.state.repo, client.app.state.rules, [job_id])
    job = card(client, job_id)
    assert job["referralFirst"] is False
    assert job["verdict"] == "Apply now"  # unchanged: access is never a verdict input
    assert job["card"]["access"] == "referral_committed"
    assert "referral committed" in job["card"]["outlookReasons"]
    assert calls(client) == before


def test_golden_16_growth_old_contact_replied(client, gen_job) -> None:
    job_id = gen_job(now() - timedelta(days=3), company_type="growth")
    # a contact at the same company counts even when it is not linked to the job (§9.5)
    db, repo, rules = client.app.state.repo.db_path, client.app.state.repo, client.app.state.rules
    cid = factories.contact(db, name="Sam Example", company="acme robotics", status="note_sent")
    refresh_cards(repo, rules, [job_id])
    assert card(client, job_id)["card"]["access"] == "contact_identified"
    set_contact(db, cid, status="replied")
    refresh_cards(repo, rules, [job_id])
    job = card(client, job_id)
    assert job["card"]["access"] == "conversation_active"
    assert (job["verdict"], job["firstMove"]["move"]) == ("Apply now", GROWTH)
    assert job["referralFirst"] is True  # a reply is not a committed referral
    set_contact(db, cid, delete=True)
    refresh_cards(repo, rules, [job_id])
    assert card(client, job_id)["card"]["access"] == "cold"


@pytest.mark.parametrize(
    "instant",
    [datetime(2026, 3, 10, 23, 59, 30, tzinfo=UTC), datetime(2026, 3, 11, 0, 0, 30, tzinfo=UTC)],
    ids=["just_before_midnight_utc", "just_after_midnight_utc"],
)
def test_golden_17_date_only_yesterday_is_fresh_two_days_is_not(
    client, gen_job, monkeypatch, instant
) -> None:
    pin_card_clock(monkeypatch, instant)
    yesterday = (instant - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    job_id = gen_job(yesterday, date_only=True, company_type="big_tech")
    job = card(client, job_id)
    assert job["card"]["fresh"] is True and job["firstMove"]["move"] == BIG_TECH_FRESH
    before = calls(client)
    client.patch(f"/jobs/{job_id}", json={"postedAt": (yesterday - timedelta(days=1)).isoformat()})
    job = card(client, job_id)
    assert job["card"]["fresh"] is False and job["firstMove"]["move"] == BIG_TECH_OLD
    assert job["verdict"] == "Apply now" and calls(client) == before


def test_golden_18_fresh_posting_with_unsupported_central_work_is_skip(client, gen_job) -> None:
    job = card(client, gen_job(now() - timedelta(hours=2), central="unsupported"))
    assert job["verdict"] == "Skip"  # freshness never rescues a mismatch
    assert job["card"]["verdictReason"] == "The central work of the role is not supported by the fact files."
    assert job["card"]["fresh"] is True


def test_editing_a_contact_of_another_company_changes_nothing(client, gen_job) -> None:
    job_id = gen_job(now() - timedelta(days=3), company_type="big_tech")
    factories.contact(
        client.app.state.repo.db_path, name="Lee Example", company="Globex Labs", status="replied"
    )
    assert card(client, job_id)["card"]["access"] == "cold"


def test_job_without_a_kit_has_no_card(client) -> None:
    job = client.post("/jobs", json={"title": "ML Engineer", "company": "Acme Robotics", "source": "manual"})
    job_id = job.json()["job"]["id"]
    client.patch(f"/jobs/{job_id}", json={"postedAt": now().isoformat()})
    j = card(client, job_id)
    assert j["card"] is None and j["verdict"] is None


def test_artifacts_are_served_read_only(client, gen_job) -> None:
    job_id = gen_job(now() - timedelta(days=3))
    kit = client.get(f"/jobs/{job_id}/artifacts/kit")
    assert kit.status_code == 200 and kit.text.rstrip().endswith("Verdict: Apply now")
    pdf = client.get(f"/jobs/{job_id}/artifacts/pdf")
    assert pdf.headers["content-type"] == "application/pdf" and pdf.content.startswith(b"%PDF")
    card_text = client.get(f"/jobs/{job_id}/artifacts/scorecard").text
    assert card_text.startswith("RESUME SCORECARD — Acme Robotics")
    assert client.get(f"/jobs/{job_id}/artifacts/pdf?version=2").status_code == 404
    assert client.get(f"/jobs/{job_id}/artifacts/zip").status_code == 422
    assert client.get("/jobs/9999/artifacts/kit").status_code == 404
