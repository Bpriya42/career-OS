from datetime import UTC, date, datetime

import pytest

from career_os.domain.triggers import (
    ContactRef,
    FireCause,
    TriggerRow,
    due_date_triggers,
    fire,
    funded_matches,
    job_opens_matches,
)
from career_os.rules import rule_ref

NOW = datetime(2026, 3, 2, 9, 0, tzinfo=UTC)
CONTACTS = {
    1: ContactRef(1, "later", 10, "Acme Corp."),
    2: ContactRef(2, "ready", None, "Globex"),
    3: ContactRef(3, "later", 99, "Other"),
}


def test_due_date_triggers():
    ts = [
        TriggerRow(1, 1, "date", {"date": "2026-03-01"}),
        TriggerRow(2, 2, "date", {"date": "2026-03-02"}),
        TriggerRow(3, 3, "date", {"date": "2026-03-03"}),
        TriggerRow(4, 1, "date", {"date": "2026-01-01"}, status="fired"),
        TriggerRow(5, 1, "job_opens", {}),
    ]
    assert [t.id for t in due_date_triggers(ts, date(2026, 3, 2))] == [1, 2]


def test_job_opens_matches_by_id_or_name():
    ts = [
        TriggerRow(1, 1, "job_opens", {}),
        TriggerRow(2, 2, "job_opens", {}),
        TriggerRow(3, 3, "job_opens", {}),
        TriggerRow(4, 1, "funded", {}),
    ]
    assert [t.id for t in job_opens_matches(ts, CONTACTS, 10, "")] == [1]
    assert [t.id for t in job_opens_matches(ts, CONTACTS, None, "GLOBEX")] == [2]
    assert [t.id for t in job_opens_matches(ts, CONTACTS, 10, "acme corp")] == [1]
    assert job_opens_matches(ts, CONTACTS, 5, "nobody") == []


def test_funded_matches():
    ts = [TriggerRow(1, 1, "funded", {}), TriggerRow(2, 1, "job_opens", {})]
    assert [t.id for t in funded_matches(ts, CONTACTS, 10, "x")] == [1]


def test_fire_job_opens_records_decision(rules):
    ref = rule_ref(rules, "networking.json")
    t = TriggerRow(7, 1, "job_opens", {})
    r = fire(t, CONTACTS[1], FireCause("job_opens", job_title="AI Engineer"), now=NOW, rule_ref=ref)
    assert (r.new_status, r.woke_reason, r.step_kind) == ("ready", "Job opened: AI Engineer", "referral_ask")
    d = r.decision
    assert d.kind == "trigger_fire" and d.subject_type == "contact" and d.subject_id == 1
    assert d.rule_ref == ref and d.rule_ref.startswith("networking.json@")
    assert d.result_key == "trigger:7"
    assert d.inputs["triggerType"] == "job_opens" and d.inputs["status"] == "later"
    assert d.inputs["jobTitle"] == "AI Engineer"
    assert d.result == {
        "newStatus": "ready",
        "wokeReason": "Job opened: AI Engineer",
        "stepKind": "referral_ask",
    }


def test_fire_other_causes(rules):
    ref = rule_ref(rules, "networking.json")
    r = fire(TriggerRow(1, 1, "funded", {}), CONTACTS[1], FireCause("funded", round="Series B"), rule_ref=ref)
    assert (r.woke_reason, r.step_kind) == ("Raised Series B", "connection_note")
    r = fire(TriggerRow(2, 1, "date", {}), CONTACTS[1], FireCause("date"), rule_ref=ref)
    assert r.woke_reason == "Date reached"
    r = fire(TriggerRow(3, 1, "ready", {}), CONTACTS[1], FireCause("ready"), rule_ref=ref)
    assert r.woke_reason == "Marked ready"


def test_fire_keeps_non_later_status(rules):
    ref = rule_ref(rules, "networking.json")
    r = fire(
        TriggerRow(1, 2, "job_opens", {}), CONTACTS[2], FireCause("job_opens", job_title="X"), rule_ref=ref
    )
    assert r.new_status == "ready"
    c = ContactRef(5, "connected", None)
    assert (
        fire(
            TriggerRow(1, 5, "job_opens", {}), c, FireCause("job_opens", job_title="X"), rule_ref=ref
        ).new_status
        == "connected"
    )


def test_rule_ref_is_required():
    with pytest.raises(TypeError):
        fire(TriggerRow(1, 1, "ready", {}), CONTACTS[1], FireCause("ready"))
