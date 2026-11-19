"""Contact status machine (TP §4.8). Pure."""

from __future__ import annotations

TRANSITIONS: dict[str, set[str]] = {
    "later": {"ready"},
    "ready": {"note_sent", "later"},
    "note_sent": {"connected", "replied", "later"},
    "connected": {"replied", "referral_asked", "later"},
    "replied": {"warm", "referral_asked"},
    "warm": {"referral_asked"},
    "referral_asked": {"referred", "warm"},
    "referred": set(),
}
STEP_SENT_TO_STATUS = {"connection_note": "note_sent", "referral_ask": "referral_asked"}


def can_change(src: str, dst: str) -> bool:
    return dst in TRANSITIONS.get(src, set())


def after_step_sent(status: str, kind: str) -> str:
    """Status after the user marks a step sent. Other step kinds keep the status."""
    target = STEP_SENT_TO_STATUS.get(kind)
    return target if target and (status == target or can_change(status, target)) else status
