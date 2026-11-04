"""Card recommendation (plan §7.6 under scoring v2, §9.5, D16): verdict, outlook, access badge, first move.

Computed in code from the inputs the kit step stored on the job, the contacts and the posted date.
Called after the kit step and again whenever contacts or the posted date change: no model call, ever.
"""

from datetime import UTC, datetime

from career_os.domain.card import ACCESS_LABEL, CardInputs, compute_card


def refresh_card(
    repo, rules, job_id: int, inputs: CardInputs | None = None, now: datetime | None = None
) -> bool:
    """Recompute and store the card. Returns False when the job has no kit yet (nothing to recompute)."""
    row = repo.get_job(job_id)
    if row is None:
        return False
    if inputs is None:
        stored = repo.card_inputs(job_id)
        if stored is None:
            return False
        inputs = CardInputs.from_json(stored)
    settings = repo.settings()
    posted = datetime.fromisoformat(row["posted_at"]) if row["posted_at"] else None
    card = compute_card(
        inputs,
        outlook_rules=rules.scoring.outlook,
        networking=rules.networking,
        contact_statuses=repo.contact_statuses_for(job_id),
        posted_at=posted,
        posted_date_only=bool(row["posted_at_date_only"]),
        now=now or datetime.now(UTC),
        fresh_hours=int(settings["verdict.freshPostingHours"]),
        pass_cutoff=int(settings["fit.passCutoff"]),
        review_floor=int(settings["fit.reviewBandFloor"]),
    )
    view = {
        "verdictReason": card.verdict.reason,
        "outlookBand": card.outlook.band,
        "outlookReasons": card.outlook.reasons,
        "access": card.access,
        "accessLabel": ACCESS_LABEL[card.access],
        "fresh": card.fresh,
        "companyType": inputs.company_type,
        "companyTypeLabel": rules.networking.companyTypes[inputs.company_type],
        "targetOrder": rules.networking.targetOrder,
        "outreachHook": inputs.outreach_hook,
        "pitch60s": inputs.pitch60s,
        "keywordCoverage": inputs.coverage_pct,
    }
    repo.save_card(
        job_id,
        verdict=card.verdict.verdict,
        outlook_band=card.outlook.band,
        inputs=inputs.to_json(),
        view=view,
        company_type=inputs.company_type,
        first_move=card.first_move.model_dump(),
        referral_helpful=card.referral_helpful,
    )
    return True


def refresh_cards(repo, rules, job_ids) -> int:
    return sum(refresh_card(repo, rules, j) for j in dict.fromkeys(job_ids))
