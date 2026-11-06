"""Screening end to end with a stub provider (plan §13): no live model calls.

Golden cases from plan §13 are named test_golden_NN_…. The JDs are hand-written and synthetic; proving quotes
come from the synthetic profile in tests/fixtures/profile ("Alex Example").
"""

import asyncio
import json
from datetime import UTC, date, datetime

import pytest
from pydantic import BaseModel, ValidationError

from career_os.app import create_app
from career_os.domain.models import JobDraft
from career_os.llm.client import Llm, ModelRefused
from career_os.llm.providers.base import Usage
from career_os.llm.schemas import ScreeningResult
from career_os.profile import load_profile
from career_os.worker import loop
from career_os.worker.screen import run_screening

QUOTE = (
    "Built a retrieval-augmented support assistant in Python and FastAPI"
    " that answered 1,200 tickets per week."
)
USAGE = Usage(input_tokens=6000, output_tokens=900, cache_read_tokens=5000)

JD = """Acme Robotics is hiring a Machine Learning Engineer to ship perception models.

Location: Boston, MA (hybrid, 3 days a week in the office)

What you bring
- 2+ years of experience building ML systems in Python
- Experience with PyTorch
- Must be authorized to work in the United States.
"""
JD_NO_SPONSOR = JD + "- We do not offer sponsorship for this role.\n"
JD_NO_H1B = JD + "- We are unable to sponsor H-1B visas.\n"
JD_EXPERIENCE = JD.replace(
    "- 2+ years of experience building ML systems in Python",
    "- 4+ years of professional experience, or an MS and 2+ years",
)
JD_EXPERIENCE_HARD = JD.replace(
    "- 2+ years of experience building ML systems in Python", "- 4+ years of professional experience"
)
JD_CONFLICT = """Globex Labs — Applied ML Engineer
Location: United States
Compensation: CA$120,000 – CA$140,000 per year
#LI-Hybrid Vancouver
- 1+ years of experience with Python
"""

# Capability = requirements (core "2+ years …" weight 3, supporting "PyTorch" weight 1) + centralWork + scope.
# LOW: central 12 + scope 14 = 26. HIGH: 30 + 20 = 50. Preferences never change these.
LOW = dict(
    central="partial", scope="next_step", work="half_off_target", title="generic_engineering", signals=[]
)
HIGH = dict(
    central="direct",
    scope="comparable",
    work="building_shipping_ai",
    title="exact_target_role",
    signals=["PyTorch"],
)
CORE = "2+ years of experience building ML systems in Python"
SUPPORTING = "Experience with PyTorch"
SKILLS_LINE = "Python, TypeScript, FastAPI, React, PostgreSQL, Airflow, PyTorch, LangGraph, Docker"
INVENTED = "Led a team of five engineers shipping a robotics platform to production."


def must(text: str, importance: str, label: str, quote: str = QUOTE) -> dict:
    proven = label in ("Direct", "Transferable")
    return {
        "requirement": text,
        "importance": importance,
        "jdQuote": text,
        "label": label,
        "provingQuote": quote if proven else None,
        "sourceFile": None,  # the checker finds the file; no layout is assumed here
        "gapNote": "bridge: Python ML services" if label == "Transferable" else "",
    }


def result(
    core: str = "Direct",
    supporting: str = "Direct",
    *,
    central: str,
    scope: str,
    work: str,
    title: str,
    signals: list[str],
    loc=("us_hybrid", "Location: Boston, MA (hybrid, 3 days a week in the office)"),
    wa=("authorized_to_work_only", "Must be authorized to work in the United States."),
    exp: dict | None = None,
    start: date | None = None,
    salary: str = "unlisted",
    invented_supporting: bool = False,
    extra: list[dict] | None = None,
) -> ScreeningResult:
    musts = [
        must(CORE, "core", core),
        must(SUPPORTING, "supporting", supporting, INVENTED if invented_supporting else SKILLS_LINE),
        *(extra or []),
    ]
    return ScreeningResult.model_validate(
        {
            "location": {"category": loc[0], "evidenceLine": loc[1]},
            "experience": exp
            or {
                "minYears": 2,
                "isHardMinimum": True,
                "includesInternships": False,
                "alternativeMet": False,
                "ambiguous": False,
                "evidenceLine": "2+ years of experience building ML systems in Python",
            },
            "workAuthorization": {"category": wa[0], "evidenceLine": wa[1]},
            "statedStartDate": start.isoformat() if start else None,
            "softFlags": [],
            "mustHaves": musts,
            "fit": {
                "centralWork": central,
                "scope": scope,
                "workLane": work,
                "titleLane": title,
                "location": "hybrid_us",
                "salary": salary,
                "sponsorship": "unstated",
                "aiSignals": signals,
                "justifications": {
                    k: f"synthetic {k}"
                    for k in (
                        "requirements",
                        "centralWork",
                        "scope",
                        "workLane",
                        "titleLane",
                        "logistics",
                        "domainDepth",
                    )
                },
            },
        }
    )


class StubProvider:
    """Stands in for AnthropicProvider: returns recorded Pydantic objects, or raises what it was given."""

    name = "anthropic"

    def __init__(self, out: BaseModel | Exception):
        self.out = out
        self.calls: list[dict] = []

    def structured(self, **kw):
        self.calls.append(kw)
        if isinstance(self.out, Exception):
            raise self.out
        return self.out, USAGE, "end_turn"


@pytest.fixture
def screen(cfg, rules, repo):
    """screen(draft_fields, model_output) → (job, provider). Runs one screening synchronously."""
    repo.ensure_default_settings(rules)

    def go(out: BaseModel | Exception | None = None, **fields):
        draft = {
            "title": "Machine Learning Engineer",
            "company": "Acme Robotics",
            "jdText": JD,
            "source": "manual",
        }
        job_id = repo.insert_job(JobDraft.model_validate(draft | fields), datetime.now(UTC).isoformat())
        provider = StubProvider(out if out is not None else RuntimeError("model must not be called"))
        llm = Llm(repo, rules.pricing, repo.settings)
        llm._providers["anthropic"] = provider
        run_screening(cfg, rules, repo, job_id, llm=llm)
        return repo.get_job_model(job_id), provider

    return go


def reasons(job) -> list[str]:
    return [r.split(":")[0] for r in job.reviewReasons]


def gate(job, name: str):
    return next(g for g in job.gateResults if g.gate == name)


# ---------- golden 1: seniority title in code, $0 ----------


def test_golden_01_staff_title_removed_without_model_call(screen, repo) -> None:
    job, provider = screen(title="Staff ML Engineer")
    assert provider.calls == []
    assert (job.column, job.processingStatus) == ("removed", "none")
    assert job.removalReason == "gate_failed"
    assert job.removalDetail == "GATE FAILED: seniority_title — Staff ML Engineer"
    assert repo.month_spend() == (0.0, 0)
    ev = repo.stage_events(job.id)[-1]
    assert (ev.fromColumn, ev.toColumn, ev.actor, ev.reason) == ("queue", "removed", "system", "gate_failed")


def test_golden_01_senior_title_held_for_review_without_model_call(screen, repo) -> None:
    job, provider = screen(title="Senior ML Engineer")
    assert provider.calls == []
    assert (job.column, job.processingStatus, job.fitTotal) == ("queue", "needs_review", None)
    assert job.reviewReasons == ["gate_unclear:seniority_title:Senior ML Engineer"]
    assert job.statusDetail == "senior title, approve to screen: Senior ML Engineer"
    assert repo.month_spend() == (0.0, 0)


def test_golden_01_member_of_technical_staff_passes(screen) -> None:
    job, provider = screen(result(**LOW), title="Member of Technical Staff")
    assert len(provider.calls) == 1
    assert gate(job, "seniority_title").outcome == "pass"
    assert job.processingStatus == "awaiting_generation"


def test_golden_01_engineer_iii_passes_with_flag(screen) -> None:
    job, _ = screen(result(**LOW), title="Software Engineer III")
    assert gate(job, "seniority_title").outcome == "pass"
    assert "level_above_entry" in [f.kind for f in job.softFlags]


# ---------- golden 2–5: routing at the boundaries ----------


def test_golden_02_capability_26_removed_low_score(screen) -> None:
    job, _ = screen(result("Missing", "Missing", **LOW))
    assert (job.fitTotal, job.fitHigh) == (26, 26)
    assert (job.column, job.removalReason, job.removalDetail) == (
        "removed",
        "low_score",
        "Capability 26/100 below 55",
    )


@pytest.mark.parametrize(
    ("core", "supporting", "low", "high", "span"),
    [("Direct", "Missing", 64, 64, "64"), ("Unknown", "Direct", 39, 76, "39–76")],
)
def test_golden_03_04_stretch_and_unknown_range_need_review(
    screen, repo, core: str, supporting: str, low: int, high: int, span: str
) -> None:
    job, _ = screen(result(core, supporting, **LOW))
    assert (job.fitTotal, job.fitHigh) == (low, high)
    assert (job.column, job.processingStatus) == ("queue", "needs_review")
    assert job.reviewReasons == [f"score_borderline:{span}"]
    assert job.statusDetail == f"capability {span}"
    assert [r.kind for r in repo.job_runs(job.id)] == ["screening"]  # no generation run created


def test_golden_05_capability_76_awaits_generation(screen) -> None:
    job, _ = screen(result(**LOW))
    assert job.fitTotal == 76
    assert (job.column, job.processingStatus, job.reviewReasons) == ("queue", "awaiting_generation", [])


def test_two_missing_supporting_tools_do_not_remove_a_strong_role(screen) -> None:
    extra = [
        must("Experience with Kubernetes", "supporting", "Missing"),
        must("Experience with Terraform", "supporting", "Missing"),
    ]
    jd = JD + "- Experience with Kubernetes\n- Experience with Terraform\n"
    job, _ = screen(result(**HIGH, extra=extra), jdText=jd)
    assert job.fitTotal == 50 + 33  # W = 6, E = 4 → 33.3
    assert job.processingStatus == "awaiting_generation"


# ---------- golden 6: Approve / Remove on a borderline card ----------


@pytest.fixture
def api(client, cfg):
    """The API client plus a screen() that runs against the app's own repo."""
    app = client.app
    repo, rules = app.state.repo, app.state.rules

    def go(out: BaseModel, **fields) -> int:
        body = {
            "title": "Machine Learning Engineer",
            "company": "Acme Robotics",
            "jdText": JD,
            "source": "manual",
        }
        r = client.post("/jobs", json=body | fields)
        assert r.status_code == 201, r.text
        job_id = r.json()["job"]["id"]
        llm = Llm(repo, rules.pricing, repo.settings)
        llm._providers["anthropic"] = StubProvider(out)
        run_screening(cfg, rules, repo, job_id, llm=llm)
        return job_id

    return client, go


def test_golden_06_approve_a_64_card(api) -> None:
    client, go = api
    job_id = go(result("Direct", "Missing", **LOW))
    job = client.get(f"/jobs/{job_id}").json()["job"]
    assert (job["fitTotal"], job["processingStatus"]) == (64, "needs_review")
    job = client.post(f"/jobs/{job_id}/approve").json()["job"]
    assert (job["column"], job["processingStatus"], job["reviewReasons"]) == (
        "queue",
        "awaiting_generation",
        [],
    )
    assert client.post(f"/jobs/{job_id}/approve").status_code == 409  # nothing left to approve


def test_golden_06_remove_a_64_card(api) -> None:
    client, go = api
    job_id = go(result("Direct", "Missing", **LOW))
    job = client.post(f"/jobs/{job_id}/remove", json={}).json()["job"]
    assert (job["column"], job["removalReason"]) == ("removed", "manual_borderline")
    events = client.get(f"/jobs/{job_id}").json()["stageEvents"]
    assert (events[-1]["toColumn"], events[-1]["reason"]) == ("removed", "manual_borderline")


def test_approving_a_senior_title_screens_it_once(api, cfg) -> None:
    client, go = api
    app = client.app
    job_id = go(result(**HIGH), title="Senior ML Engineer")
    assert client.get(f"/jobs/{job_id}").json()["job"]["processingStatus"] == "needs_review"

    job = client.post(f"/jobs/{job_id}/approve").json()["job"]
    assert (job["processingStatus"], job["reviewReasons"]) == ("awaiting_screening", [])

    provider = StubProvider(result(**HIGH))
    llm = Llm(app.state.repo, app.state.rules.pricing, app.state.repo.settings)
    llm._providers["anthropic"] = provider
    run_screening(cfg, app.state.rules, app.state.repo, job_id, llm=llm)
    job = client.get(f"/jobs/{job_id}").json()["job"]
    assert len(provider.calls) == 1
    assert "The title is senior" in provider.calls[0]["user"]
    title = next(g for g in job["gateResults"] if g["gate"] == "seniority_title")
    assert (title["outcome"], title["note"]) == ("pass", "approved by user")
    assert "senior_title" in [f["kind"] for f in job["softFlags"]]
    assert (job["fitTotal"], job["processingStatus"]) == (100, "awaiting_generation")


def test_remove_of_a_card_not_in_review_is_manual(api) -> None:
    client, go = api
    job_id = go(result(**LOW))
    assert client.post(f"/jobs/{job_id}/remove", json={}).json()["job"]["removalReason"] == "manual"


# ---------- golden 19–26: gates, proof rule, holds ----------


def test_golden_19_no_sponsorship_this_role_removed_then_generate_anyway(api) -> None:
    client, go = api
    out = result(**HIGH, wa=("no_sponsorship_this_role", "We do not offer sponsorship for this role."))
    job_id = go(out, jdText=JD_NO_SPONSOR)
    job = client.get(f"/jobs/{job_id}").json()["job"]
    assert (job["column"], job["removalReason"]) == ("removed", "gate_failed")
    assert (
        job["removalDetail"] == "GATE FAILED: work_authorization — We do not offer sponsorship for this role."
    )
    job = client.post(f"/jobs/{job_id}/override", json={}).json()["job"]
    assert (job["column"], job["processingStatus"], job["gateOverride"]) == (
        "queue",
        "awaiting_generation",
        True,
    )
    detail = client.get(f"/jobs/{job_id}").json()
    assert detail["stageEvents"][-1]["reason"] == "gate_override"
    assert any(
        e["note"] and e["note"].startswith("GATE FAILED") for e in detail["stageEvents"]
    )  # history kept
    # The kit-step re-check honouring gate_override is Phase 3 (§10.5).


def test_override_only_for_gate_failures(api) -> None:
    client, go = api
    job_id = go(result("Missing", "Missing", **LOW))  # removed for low_score
    assert client.post(f"/jobs/{job_id}/override", json={}).status_code == 422


def test_golden_20_no_h1b_needs_review_then_approve(api) -> None:
    client, go = api
    out = result(**HIGH, wa=("no_h1b_sponsorship", "We are unable to sponsor H-1B visas."))
    job_id = go(out, jdText=JD_NO_H1B)
    job = client.get(f"/jobs/{job_id}").json()["job"]
    assert job["fitTotal"] == 100
    assert (job["column"], job["processingStatus"]) == ("queue", "needs_review")
    assert job["reviewReasons"] == ["gate_unclear:work_authorization:We are unable to sponsor H-1B visas."]
    assert job["statusDetail"] == "work authorization unclear: We are unable to sponsor H-1B visas."
    job = client.post(f"/jobs/{job_id}/approve").json()["job"]
    assert job["processingStatus"] == "awaiting_generation"


def test_golden_21_unverified_fail_quote_downgraded_to_review(screen) -> None:
    out = result(
        **HIGH, wa=("no_sponsorship_now_or_future", "Must not require sponsorship now or in the future.")
    )
    job, _ = screen(out)  # the JD does not contain that line
    g = gate(job, "work_authorization")
    assert (g.outcome, g.note) == ("unclear", "fail downgraded: quoted line not found in JD")
    assert (job.column, job.processingStatus) == ("queue", "needs_review")
    assert reasons(job) == ["gate_unclear"]


def test_unclear_without_quote_passes_with_flag(screen) -> None:
    job, _ = screen(result(**HIGH, wa=("sponsorship_case_by_case", None)))
    assert gate(job, "work_authorization").outcome == "pass"
    assert "gate_quote_unverified" in [f.kind for f in job.softFlags]
    assert job.processingStatus == "awaiting_generation"


EXP_ALT = {
    "minYears": 4,
    "isHardMinimum": True,
    "includesInternships": False,
    "alternativeMet": True,
    "ambiguous": False,
    "evidenceLine": "4+ years of professional experience, or an MS and 2+ years",
}


def test_golden_22_experience_alternative_met_passes(screen) -> None:
    job, _ = screen(result(**HIGH, exp=EXP_ALT), jdText=JD_EXPERIENCE)
    assert gate(job, "experience_required").outcome == "pass"
    assert job.processingStatus == "awaiting_generation"


def test_golden_22_experience_hard_four_years_fails(screen) -> None:
    exp = EXP_ALT | {"alternativeMet": False, "evidenceLine": "4+ years of professional experience"}
    job, _ = screen(result(**HIGH, exp=exp), jdText=JD_EXPERIENCE_HARD)
    g = gate(job, "experience_required")
    assert (g.outcome, g.category) == ("fail", "years_4_hard")
    assert job.removalDetail == "GATE FAILED: experience_required — 4+ years of professional experience"


def test_golden_23_salary_below_floor_holds_a_100(screen) -> None:
    job, _ = screen(result(**HIGH), salaryMin=70000, salaryMax=80000, salaryCurrency="USD")
    assert job.fitTotal == 100  # salary is a preference: it never lowers capability
    assert (job.column, job.processingStatus) == ("queue", "needs_review")
    assert job.reviewReasons == ["hold:salary_below_floor:Listed max $80,000 < $90,000"]
    salary = next(p for p in job.fitBreakdown.preferences if p.key == "salary")
    assert (salary.rating, salary.points) == ("Outside preference", 0)  # bucket overridden by code


def test_golden_24_capability_26_with_unclear_gate_removed_low_score(screen) -> None:
    wa = ("no_h1b_sponsorship", "We are unable to sponsor H-1B visas.")
    out = result("Missing", "Missing", **LOW, wa=wa)
    job, _ = screen(out, jdText=JD_NO_H1B)
    assert job.fitTotal == 26
    assert (job.column, job.removalReason) == ("removed", "low_score")


def test_golden_25_start_date_conflict_is_a_flag_only(screen) -> None:
    job, _ = screen(result(**HIGH, start=date(2026, 12, 1)))
    flag = next(f for f in job.softFlags if f.kind == "start_date_conflict")
    assert flag.detail == "JD start Dec 01, 2026; available from Jan 04, 2027"
    assert job.processingStatus == "awaiting_generation"


def test_golden_26_us_listed_with_cad_salary_needs_review(screen) -> None:
    out = result(
        **HIGH,
        loc=("us_listed_conflicting_signals", "Location: United States"),
        exp=None,
        wa=("silent", None),
    )
    job, _ = screen(out, title="Applied ML Engineer", company="Globex Labs", jdText=JD_CONFLICT)
    g = gate(job, "location")
    assert (g.outcome, g.evidenceLine) == ("unclear", "Location: United States")
    assert (job.column, job.processingStatus) == ("queue", "needs_review")
    # the synthetic requirements are not lines of this JD, so they are dropped as well
    assert job.reviewReasons == [
        "insufficient_requirements",
        "gate_unclear:location:Location: United States",
    ]


# ---------- evidence and fit details ----------


def test_invented_proving_quote_is_unverified_and_widens_the_range(screen) -> None:
    job, _ = screen(result(**LOW, invented_supporting=True))
    assert (job.fitTotal, job.fitHigh) == (64, 76)  # W = 4, E = 3, U = 1 → 38..50, + 26
    row = next(r for r in job.fitBreakdown.requirements if r.requirement == SUPPORTING)
    assert (row.label, row.provingQuote) == ("Unverified", None)


def test_invented_requirement_is_dropped(screen) -> None:
    extra = [must("10+ years of Haskell", "core", "Missing")]
    job, _ = screen(result(**HIGH, extra=extra))
    assert job.fitTotal == 100
    assert job.fitBreakdown.droppedRequirements == ["10+ years of Haskell"]


def loaded_profile(cfg, rules):
    return load_profile(cfg.profile_dir, rules.lanes, twin_root=cfg.twin_root)


def test_fit_breakdown_and_gates_are_stored(screen, repo, rules, cfg) -> None:
    job, _ = screen(result(**HIGH))
    b = job.fitBreakdown
    assert (b.version, b.total, b.high, job.fitTotal) == ("v2", 100, 100, 100)
    assert (b.policyVersion, b.rulesVersion) == ("scoring-v2", rules.rulesVersion)
    assert [c.key for c in b.criteria] == ["requirements", "centralWork", "scope"]
    assert b.criteria[0].justification == "synthetic requirements"
    assert [r.label for r in b.requirements] == ["Direct", "Direct"]
    assert b.requirements[0].proofFile == loaded_profile(cfg, rules).master.rel_path
    assert [p.key for p in b.preferences] == [
        "workLane",
        "titleLane",
        "location",
        "salary",
        "sponsorship",
        "domainDepth",
    ]
    assert [g.gate for g in job.gateResults] == [
        "seniority_title",
        "location",
        "experience_required",
        "work_authorization",
    ]
    assert repo.get_job(job.id)["lane_primary"] == "aiml"


def test_no_jd_text_screens_on_title_only(screen) -> None:
    out = result(**HIGH, wa=("no_sponsorship_this_role", "We do not offer sponsorship for this role."))
    job, provider = screen(out, jdText="")
    assert "JOB DESCRIPTION: none attached" in provider.calls[0]["user"]
    assert all(g.outcome == "pass" for g in job.gateResults)
    assert "no_jd_text" in [f.kind for f in job.softFlags]


def test_prompt_puts_job_data_only_in_the_user_message(screen, cfg, rules) -> None:
    _, provider = screen(result(**HIGH))
    call = provider.calls[0]
    assert "<job_description>" in call["user"] and "Acme Robotics is hiring" not in call["system_text"]
    profile = loaded_profile(cfg, rules)
    assert f'<file path="{profile.master.rel_path}">' in call["system_text"]
    assert f'<file path="{profile.lanes["aiml"].rel_path}">' in call["system_text"]
    assert (call["model"], call["effort"]) == ("claude-haiku-5-5", "low")


# ---------- spend, failures and recovery ----------


def test_spend_is_recorded_per_call(screen, repo, rules) -> None:
    screen(result(**HIGH))
    usd, calls = repo.month_spend()
    p = rules.pricing.models["claude-haiku-5-5"]
    assert calls == 1
    assert usd == pytest.approx((6000 * p.input + 900 * p.output + 5000 * p.cacheRead) / 1e6)


def test_spend_cap_reached_pauses_before_the_call(screen, repo) -> None:
    with repo_settings(repo, "spend.monthlyCapUsd", "0"):
        job, provider = screen(result(**HIGH))
    assert provider.calls == []
    assert (job.processingStatus, job.statusDetail) == ("spend_cap_reached", "Monthly cap $0.00 reached")
    assert repo.job_runs(job.id)[-1].status == "paused"


def test_refusal_is_a_visible_failure_and_still_billed(screen, repo) -> None:
    job, _ = screen(ModelRefused("model declined (cyber)", USAGE))
    assert (job.processingStatus, job.statusDetail) == (
        "screening_failed",
        "screening: model declined (cyber)",
    )
    assert repo.month_spend()[1] == 1


def test_schema_mismatch_message_hides_model_output(screen) -> None:
    try:
        ScreeningResult.model_validate({"location": {"category": "secret model text"}})
    except ValidationError as e:
        err = e
    job, _ = screen(err)
    assert (job.processingStatus, job.statusDetail) == (
        "screening_failed",
        "screening: response did not match schema",
    )


def test_missing_api_key_fails_visibly(cfg, rules, repo, monkeypatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    repo.ensure_default_settings(rules)
    job_id = repo.insert_job(
        JobDraft(title="ML Engineer", company="Acme Robotics", jdText=JD, source="manual"),
        datetime.now(UTC).isoformat(),
    )
    run_screening(cfg, rules, repo, job_id)  # the real Llm and AnthropicProvider: fails before any request
    job = repo.get_job_model(job_id)
    assert (job.processingStatus, job.statusDetail) == (
        "screening_failed",
        "API key not set (ANTHROPIC_API_KEY)",
    )
    assert repo.job_runs(job_id)[-1].error == "API key not set (ANTHROPIC_API_KEY)"


def test_retry_after_failure_requeues_screening(api, monkeypatch) -> None:
    client, go = api
    job_id = go(ModelRefused("model declined (cyber)"))
    assert client.get(f"/jobs/{job_id}").json()["job"]["processingStatus"] == "screening_failed"
    job = client.post(f"/jobs/{job_id}/retry").json()["job"]
    assert (job["processingStatus"], job["statusDetail"]) == ("awaiting_screening", None)
    assert client.post(f"/jobs/{job_id}/retry").status_code == 422


def test_stale_result_does_not_overwrite_an_edit(cfg, rules, repo) -> None:
    """The user edits the JD while screening runs: the edit re-queues and the old result is dropped."""
    repo.ensure_default_settings(rules)
    job_id = repo.insert_job(
        JobDraft(title="ML Engineer", company="Acme Robotics", jdText=JD, source="manual"),
        datetime.now(UTC).isoformat(),
    )

    class EditingProvider(StubProvider):
        def structured(self, **kw):
            repo.set_status(job_id, "awaiting_screening")  # what PATCH /jobs does for a JD edit
            return super().structured(**kw)

    llm = Llm(repo, rules.pricing, repo.settings)
    llm._providers["anthropic"] = EditingProvider(result(**HIGH))
    run_screening(cfg, rules, repo, job_id, llm=llm)
    job = repo.get_job_model(job_id)
    assert (job.processingStatus, job.fitTotal) == ("awaiting_screening", None)


def test_restart_fails_orphaned_runs(cfg, rules, repo) -> None:
    repo.ensure_default_settings(rules)
    job_id = repo.insert_job(
        JobDraft(title="ML Engineer", company="Acme Robotics", source="manual"), datetime.now(UTC).isoformat()
    )
    run_id = repo.start_run(job_id, "screening")
    repo.set_status(job_id, "screening")
    create_app(cfg, start_worker=False)  # start-up recovery
    job = repo.get_job_model(job_id)
    assert (job.processingStatus, job.statusDetail) == ("screening_failed", "service restarted")
    run = repo.job_runs(job_id)[-1]
    assert (run.id, run.status, run.error) == (run_id, "failed", "service restarted")


def test_worker_dispatches_awaiting_jobs(cfg, rules, repo, monkeypatch) -> None:
    repo.ensure_default_settings(rules)
    job_id = repo.insert_job(
        JobDraft(title="ML Engineer", company="Acme Robotics", source="manual"), datetime.now(UTC).isoformat()
    )
    seen: list[int] = []

    def fake(cfg_, rules_, repo_, jid):
        seen.append(jid)
        repo_.set_status(jid, "needs_review")

    monkeypatch.setattr(loop, "run_screening", fake)

    async def run() -> None:
        w = loop.Worker(cfg, rules, repo)
        task = asyncio.create_task(w.run_forever())
        for _ in range(100):
            await asyncio.sleep(0.02)
            if seen:
                break
        w.stop()
        await task

    asyncio.run(run())
    assert seen == [job_id]


def test_spend_endpoint(client) -> None:
    body = client.get("/spend").json()
    assert body == {"monthUsd": 0.0, "capUsd": 15.0, "calls": 0, "byStep": []}


class repo_settings:
    """Temporarily change one settings row."""

    def __init__(self, repo, key: str, value: str):
        self.repo, self.key, self.value = repo, key, value

    def __enter__(self):
        from career_os.db.connection import connect

        with connect(self.repo.db_path) as conn:
            self.old = conn.execute("SELECT value FROM settings WHERE key = ?", (self.key,)).fetchone()[0]
            conn.execute("UPDATE settings SET value = ? WHERE key = ?", (self.value, self.key))

    def __exit__(self, *exc):
        from career_os.db.connection import connect

        with connect(self.repo.db_path) as conn:
            conn.execute("UPDATE settings SET value = ? WHERE key = ?", (self.old, self.key))


def test_reasons_are_json_lists(screen, repo) -> None:
    job, _ = screen(result("Direct", "Missing", **LOW))
    assert json.loads(repo.get_job(job.id)["review_reasons"]) == ["score_borderline:64"]


def test_captured_job_ends_visible_without_api_key(cfg, monkeypatch) -> None:
    """Done-when check: real app and worker loop, no API key → screening_failed with Retry, never stuck."""
    import time

    from fastapi.testclient import TestClient

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with TestClient(create_app(cfg, start_worker=True)) as c:
        c.headers["Authorization"] = f"Bearer {cfg.token}"
        job_id = c.post(
            "/jobs",
            json={"title": "ML Engineer", "company": "Acme Robotics", "jdText": JD, "source": "manual"},
        ).json()["job"]["id"]
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            job = c.get(f"/jobs/{job_id}").json()["job"]
            if job["processingStatus"] not in ("awaiting_screening", "screening"):
                break
            time.sleep(0.1)
        assert (job["processingStatus"], job["statusDetail"]) == (
            "screening_failed",
            "API key not set (ANTHROPIC_API_KEY)",
        )
        assert c.post(f"/jobs/{job_id}/retry").json()["job"]["processingStatus"] == "awaiting_screening"


# ---------- screening follows the switch ----------


def _job(repo) -> int:
    draft = JobDraft(title="ML Engineer", company="Acme Robotics", jdText="Remote (US).", source="manual")
    return repo.insert_job(draft, datetime.now(UTC).isoformat())


def test_screening_uses_openai_after_the_switch(client, cfg, monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    repo, rules = client.app.state.repo, client.app.state.rules
    client.patch("/settings", json={"provider.screening": "openai", "model.screening": "gpt-6-luna"})

    job_id = _job(repo)
    run_screening(cfg, rules, repo, job_id)  # real façade, real OpenAIProvider: no key
    job = repo.get_job_model(job_id)
    assert (job.processingStatus, job.statusDetail) == (
        "screening_failed",
        "API key not set (OPENAI_API_KEY)",
    )

    class Stub:
        name = "openai"

        def __init__(self) -> None:
            self.models: list[str] = []

        def structured(self, **kw):
            self.models.append(kw["model"])
            return result(**HIGH, wa=("silent", None)), Usage(6000, 900, 5000), "end_turn"

    stub = Stub()
    llm = Llm(repo, rules.pricing, repo.settings)
    llm._providers["openai"] = stub
    job_id = _job(repo)
    run_screening(cfg, rules, repo, job_id, llm=llm)
    assert stub.models == ["gpt-6-luna"]
    assert repo.get_job_model(job_id).processingStatus in ("awaiting_generation", "needs_review")
    p = rules.pricing.models["gpt-6-luna"]
    assert repo.month_spend() == (
        pytest.approx((6000 * p.input + 900 * p.output + 5000 * p.cacheRead) / 1e6),
        1,
    )


def test_a_job_is_screened_once_even_with_two_workers(cfg, rules, repo) -> None:
    """Two service copies may both see the job as awaiting; only the first claim runs it."""
    repo.ensure_default_settings(rules)
    job_id = _job(repo)
    assert repo.claim(job_id, "awaiting_screening", "screening") is True  # the other copy got there first
    provider = StubProvider(RuntimeError("model must not be called"))
    llm = Llm(repo, rules.pricing, repo.settings)
    llm._providers["anthropic"] = provider
    run_screening(cfg, rules, repo, job_id, llm=llm)
    assert provider.calls == [] and repo.job_runs(job_id) == []
