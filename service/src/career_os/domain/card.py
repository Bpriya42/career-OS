"""What the board card recommends after the kit step (plan §7.6 as amended by scoring v2, ADR 0015, D16).

The kit step stores `CardInputs` on the job (`likelihood_json`). Verdict, outlook, access badge and
first move are recomputed from them in code, with no model call, whenever contacts or the posted date change.
"""

from dataclasses import asdict, dataclass, field
from datetime import datetime

from career_os.domain.likelihood import (
    ACCESS_LABEL,
    Outlook,
    OutlookInputs,
    VerdictInputs,
    VerdictResult,
    access_from_contacts,
    decide_verdict,
    is_fresh,
    screening_outlook,
)
from career_os.rules import FirstMove, NetworkingRules, OutlookRules


@dataclass(frozen=True)
class CardInputs:
    cap_low: int
    cap_high: int
    insufficient: bool
    central_unsupported: bool
    gate_failed: bool
    gate_unclear: bool
    preferences_outside: list[str]
    coverage_pct: int
    coverage_target: int
    coverage_gap_closable: bool
    fix_keywords: list[str]
    direct_share: float | None
    scope: str
    competition: str
    company_type: str
    outreach_hook: str = ""
    pitch60s: str = ""
    extra: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return asdict(self)

    @classmethod
    def from_json(cls, d: dict) -> "CardInputs":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass(frozen=True)
class Card:
    verdict: VerdictResult
    outlook: Outlook
    access: str
    fresh: bool
    first_move: FirstMove
    referral_helpful: bool  # the "Referral helpful" badge (jobs.referral_first)


def card_verdict(i: CardInputs, pass_cutoff: int, review_floor: int) -> VerdictResult:
    return decide_verdict(
        VerdictInputs(
            gate_failed=i.gate_failed,
            gate_unclear=i.gate_unclear,
            cap_low=i.cap_low,
            cap_high=i.cap_high,
            insufficient=i.insufficient,
            central_unsupported=i.central_unsupported,
            pass_cutoff=pass_cutoff,
            review_floor=review_floor,
            preferences_outside=i.preferences_outside,
            coverage_pct=i.coverage_pct,
            coverage_target=i.coverage_target,
            coverage_gap_closable=i.coverage_gap_closable,
            fix_keywords=i.fix_keywords,
        )
    )


def card_outlook(r: OutlookRules, i: CardInputs, access: str) -> Outlook:
    return screening_outlook(r, OutlookInputs(i.direct_share, i.scope, access, i.competition))  # type: ignore[arg-type]


def first_move(rules: NetworkingRules, company_type: str, fresh: bool) -> FirstMove:
    """D16: the networking row for this company type and freshness."""
    want = "fresh" if fresh else "old"
    return next(m for m in rules.firstMoves if m.companyType == company_type and m.freshness in ("any", want))


def referral_helpful(move: FirstMove, access: str) -> bool:
    """The badge shows while the recommended first move goes through a referrer and none is committed yet.
    It is advice only: it never holds the job back or changes the verdict (ADR 0015)."""
    return move.frame == "Referrer" and access != "referral_committed"


def compute_card(
    i: CardInputs,
    *,
    outlook_rules: OutlookRules,
    networking: NetworkingRules,
    contact_statuses: list[str],
    posted_at: datetime | None,
    posted_date_only: bool,
    now: datetime,
    fresh_hours: int,
    pass_cutoff: int,
    review_floor: int,
) -> Card:
    access = access_from_contacts(contact_statuses)
    fresh = is_fresh(posted_at, now, fresh_hours, posted_date_only)
    move = first_move(networking, i.company_type, fresh)
    return Card(
        verdict=card_verdict(i, pass_cutoff, review_floor),
        outlook=card_outlook(outlook_rules, i, access),
        access=access,
        fresh=fresh,
        first_move=move,
        referral_helpful=referral_helpful(move, access),
    )


__all__ = ["ACCESS_LABEL", "Card", "CardInputs", "compute_card", "first_move", "referral_helpful"]
