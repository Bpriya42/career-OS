"""Sequence planning (TP §4.10, CAM-5). Pure."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from ..rules import SequenceStepRule

CONNECTED_OR_LATER = {"connected", "replied", "warm", "referral_asked", "referred"}
REPLIED_OR_LATER = {"replied", "warm", "referred"}


@dataclass(frozen=True)
class SentStep:
    seq_no: int
    sent_at: datetime


@dataclass(frozen=True)
class PlannedStep:
    seq_no: int
    kind: str
    due_at: datetime | None  # None: waiting for `waiting_for`
    char_limit: int | None
    ask: bool
    waiting_for: str | None = None  # "connected" | "job_opens"


def _plan(s: SequenceStepRule, due: datetime | None, waiting: str | None = None) -> PlannedStep:
    return PlannedStep(s.seqNo, s.kind, due, s.charLimit, s.ask, waiting if due is None else None)


def first_step(seq: list[SequenceStepRule], start: datetime) -> PlannedStep:
    s = min(seq, key=lambda x: x.seqNo)
    return _plan(s, start + timedelta(days=s.offsetDays))


def next_step(seq: list[SequenceStepRule], sent: SentStep, status: str, job_open: bool) -> PlannedStep | None:
    """The step after `sent`, or None when the sequence is over. due_at None = waiting for a event."""
    cur = next((s for s in seq if s.seqNo == sent.seq_no), None)
    if cur is not None and cur.stopIfNoReply:
        return None
    later = sorted((s for s in seq if s.seqNo > sent.seq_no), key=lambda x: x.seqNo)
    if not later:
        return None
    nxt = later[0]
    if nxt.stopIfNoReply and status in REPLIED_OR_LATER:
        return None  # a nudge only chases silence
    if nxt.after == "connected" and status not in CONNECTED_OR_LATER:
        return _plan(nxt, None, "connected")
    if nxt.after == "job_opens" and not job_open:
        return _plan(nxt, None, "job_opens")
    return _plan(nxt, sent.sent_at + timedelta(days=nxt.offsetDays))
