"""Step states for the job stepper (TP §4.3). Pure: later phases only add facts."""

from dataclasses import dataclass

DONE_PREPARE = {"ready"}
SCREENED = {
    "awaiting_generation",
    "generating",
    "ready",
    "needs_attention",
    "generation_failed",
    "spend_cap_reached",
}
AFTER_APPLY = {"applied", "screening", "interview", "offer", "rejected"}
AFTER_SCREEN = {"screening", "interview", "offer", "rejected"}
ORDER = ("decide", "prepare", "reach", "apply", "followup")


@dataclass(frozen=True)
class StepFacts:
    column: str
    processing_status: str
    resume_score: int | None
    threshold: int
    tier: str | None
    base_resume_path: str | None
    applied_at: str | None
    reach_sent: bool = False  # Phase C fills
    followup_closed: bool = False  # Phase D fills


def steps(f: StepFacts) -> tuple[dict[str, str], str]:
    """Return ({step: done|now|todo}, nextStep).

    Reach is skippable: when Prepare is done, Reach and Apply are both `now`; nextStep is the first `now`.
    """
    done = {
        "decide": f.column != "queue" or f.processing_status in SCREENED,
        "prepare": (f.processing_status in DONE_PREPARE and (f.resume_score or 0) >= f.threshold)
        or (f.tier == "B" and bool(f.base_resume_path))
        or f.column in AFTER_APPLY,
        "reach": f.reach_sent,
        "apply": f.column in AFTER_APPLY and f.applied_at is not None,
        "followup": f.followup_closed or f.column in AFTER_SCREEN,
    }
    out: dict[str, str] = {}
    for k in ORDER:
        if done[k]:
            out[k] = "done"
        elif k == "decide":
            out[k] = "now"
        elif k == "prepare":
            out[k] = "now" if done["decide"] else "todo"
        elif k == "reach":  # outreach is only useful before applying; skippable
            out[k] = "now" if done["prepare"] and not done["apply"] else "todo"
        elif k == "apply":
            out[k] = "now" if done["prepare"] else "todo"
        else:  # followup
            out[k] = "now" if done["apply"] else "todo"
    next_step = next((k for k in ORDER if out[k] == "now"), "followup")
    return out, next_step
