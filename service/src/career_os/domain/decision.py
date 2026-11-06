"""Pure decision record returned by deterministic rules (TP ADR-0028)."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

DecisionKind = Literal[
    "today_rank",
    "triage",
    "tier_suggest",
    "routing",
    "followup_timing",
    "trigger_fire",
    "contact_queue_rank",
    "reply_match",
    "reply_class",
]
SubjectType = Literal[
    "job", "contact", "campaign", "scan_result", "followup", "reply", "today_item", "eval", "none"
]
FeedbackKind = Literal[
    "accepted",
    "edited",
    "regenerated",
    "change_requested",
    "gap_contested",
    "truth_fail",
    "resume_score",
    "copied",
    "outcome",
]
EventSource = Literal["worker", "bridge", "scan", "board_health", "twin", "housekeeping", "api", "import"]
EventStatus = Literal["started", "ok", "partial", "failed"]
LlmStatus = Literal["ok", "error", "refused", "schema_error", "cap_blocked"]


@dataclass(frozen=True)
class Decision:
    kind: DecisionKind
    subject_type: SubjectType
    subject_id: int | None
    inputs: Mapping[str, Any]
    rule_ref: str
    result: Mapping[str, Any]
    result_key: str
    extra: Mapping[str, Any] = field(default_factory=dict)  # never stored; for callers
