from career_os.domain.types import Column, RejectionOutcome

# Manual moves the UI may offer. System moves (queue→to_apply, queue→removed) happen in the pipeline.
MANUAL_TRANSITIONS: dict[Column, tuple[Column, ...]] = {
    "queue": ("removed",),
    "to_apply": ("applied", "removed", "queue"),
    "applied": ("screening", "interview", "offer", "rejected", "to_apply"),
    "screening": ("interview", "offer", "rejected", "applied"),
    "interview": ("offer", "rejected", "screening"),
    "offer": ("interview", "rejected"),  # reopen or rescinded
    "rejected": ("applied", "screening", "interview"),  # reopen (mistake): history kept
    "removed": ("queue", "to_apply"),  # FR-18: re-screen, or "send anyway"
}
CLOSABLE_FROM: tuple[Column, ...] = ("applied", "screening", "interview", "offer")


def can_move(src: Column, dst: Column) -> bool:
    return dst in MANUAL_TRANSITIONS[src]


def derive_rejection_outcome(src: Column) -> RejectionOutcome:
    match src:
        case "applied":
            return "rejected_direct"
        case "screening":
            return "rejected_after_screen"
        case "interview" | "offer":
            return "rejected_after_interview"
        case _:
            raise ValueError(f"cannot reject from {src}")
