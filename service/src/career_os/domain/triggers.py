"""Trigger rules (TP §4.10). Pure."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from .decision import Decision


@dataclass(frozen=True)
class TriggerRow:
    id: int
    contact_id: int
    type: str  # date | job_opens | funded | ready
    params: dict[str, Any]
    status: str = "armed"


@dataclass(frozen=True)
class ContactRef:
    id: int
    status: str
    company_id: int | None
    company: str = ""


@dataclass(frozen=True)
class FireCause:
    kind: str  # date | job_opens | funded | ready
    job_title: str | None = None
    round: str | None = None


@dataclass(frozen=True)
class FireResult:
    new_status: str
    woke_reason: str
    step_kind: str
    decision: Decision


def company_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", name.lower())


def due_date_triggers(triggers: list[TriggerRow], today: date) -> list[TriggerRow]:
    out = []
    for t in triggers:
        if t.type != "date" or t.status != "armed":
            continue
        raw = t.params.get("date")
        if not raw:
            continue
        d = raw if isinstance(raw, date) else date.fromisoformat(str(raw)[:10])
        if today >= d:
            out.append(t)
    return out


def _company_matches(
    kind: str,
    triggers: list[TriggerRow],
    contacts_by_id: dict[int, ContactRef],
    company_id: int | None,
    key: str,
) -> list[TriggerRow]:
    want = company_key(key) if key else ""
    out = []
    for t in triggers:
        if t.type != kind or t.status != "armed":
            continue
        c = contacts_by_id.get(t.contact_id)
        if c is None:
            continue
        if (company_id is not None and c.company_id == company_id) or (
            want and company_key(c.company) == want
        ):
            out.append(t)
    return out


def job_opens_matches(
    triggers: list[TriggerRow],
    contacts_by_id: dict[int, ContactRef],
    company_id: int | None,
    company_key_: str,
) -> list[TriggerRow]:
    return _company_matches("job_opens", triggers, contacts_by_id, company_id, company_key_)


def funded_matches(
    triggers: list[TriggerRow],
    contacts_by_id: dict[int, ContactRef],
    company_id: int | None,
    company_key_: str,
) -> list[TriggerRow]:
    return _company_matches("funded", triggers, contacts_by_id, company_id, company_key_)


def woke_reason(cause: FireCause) -> str:
    if cause.kind == "job_opens":
        return f"Job opened: {cause.job_title or ''}".rstrip()
    if cause.kind == "funded":
        return f"Raised {cause.round or ''}".rstrip()
    if cause.kind == "date":
        return "Date reached"
    return "Marked ready"


def fire(
    trigger: TriggerRow,
    contact: ContactRef,
    cause: FireCause,
    *,
    now: datetime | None = None,
    rule_ref: str = "domain/triggers@v1",
) -> FireResult:
    new_status = "ready" if contact.status == "later" else contact.status
    reason = woke_reason(cause)
    step_kind = "referral_ask" if trigger.type == "job_opens" else "connection_note"
    decision = Decision(
        kind="trigger_fire",
        subject_type="contact",
        subject_id=contact.id,
        inputs={
            "triggerId": trigger.id,
            "triggerType": trigger.type,
            "cause": cause.kind,
            "jobTitle": cause.job_title,
            "round": cause.round,
            "status": contact.status,
            "now": now.isoformat() if now else None,
        },
        rule_ref=rule_ref,
        result={"newStatus": new_status, "wokeReason": reason, "stepKind": step_kind},
        result_key=f"trigger:{trigger.id}",
    )
    return FireResult(new_status, reason, step_kind, decision)
