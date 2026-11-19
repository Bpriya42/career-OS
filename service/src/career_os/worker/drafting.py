"""Outreach drafting (TP §4.9): verified facts in, checked in code, one retry, never truncated."""

from dataclasses import dataclass
from typing import Literal

from career_os.domain import verify
from career_os.llm.client import Llm, Subject
from career_os.llm.context import ground_truth_system
from career_os.llm.schemas import OutreachDraft
from career_os.obs.trace import new_run_uid
from career_os.profile import Profile
from career_os.prompts.outreach_note import PROMPT, outreach_prompt, outreach_system

StepKind = Literal["connection_note", "question", "stay_in_touch", "referral_ask", "nudge", "reply"]


@dataclass(frozen=True)
class DraftRequest:
    kind: StepKind
    contact_name: str
    contact_title: str
    company: str
    why_them: str
    job_title: str | None
    frame: str  # frame text: rules/networking.json firstMoves or the Outreach_Message_Frames.md section
    char_limit: int
    facts: list[str]  # verified lines chosen by domain.facts
    instructions: str | None = None


@dataclass(frozen=True)
class DraftResult:
    text: str
    char_count: int
    over_limit: bool
    problems: list[str]
    llm_call_id: int
    run_uid: str


def check_draft(text: str, facts: list[str], limit: int, facts_used: list[str] | None = None) -> list[str]:
    """Plain-sentence problems with a draft; empty means it passes. Public: D5 reuses it."""
    problems: list[str] = []
    for f in facts_used or []:
        if f not in facts:
            problems.append(f"factsUsed has a line that is not one of the supplied facts: {f[:80]}")
    bad = verify.numbers_preserved(text, " ".join(facts))
    if bad:
        problems.append("These numbers are not in the supplied facts: " + ", ".join(bad))
    if len(text) > limit:
        problems.append(f"The message is {len(text)} characters; the limit is {limit}.")
    return problems


def draft_message(llm: Llm, profile: Profile, req: DraftRequest, subject: Subject) -> DraftResult:
    system, opened = ground_truth_system(profile, [])
    system = outreach_system(system)
    run_uid = new_run_uid()

    def attempt(problems: list[str] | None):
        return llm.structured(
            group="outreach",
            prompt=PROMPT,
            subject=subject,
            run_uid=run_uid,
            twin_hashes=opened,
            system_text=system,
            user=outreach_prompt(
                kind=req.kind,
                contact_name=req.contact_name,
                contact_title=req.contact_title,
                company=req.company,
                why_them=req.why_them,
                job_title=req.job_title,
                frame=req.frame,
                char_limit=req.char_limit,
                facts=req.facts,
                instructions=req.instructions,
                problems=problems,
            ),
            schema=OutreachDraft,
            max_tokens=2000,
        )

    traced = attempt(None)
    problems = check_draft(traced.value.text, req.facts, req.char_limit, traced.value.factsUsed)
    if problems:
        traced = attempt(problems)
        problems = check_draft(traced.value.text, req.facts, req.char_limit, traced.value.factsUsed)
    text = traced.value.text
    return DraftResult(
        text=text,
        char_count=len(text),
        over_limit=len(text) > req.char_limit,
        problems=problems,
        llm_call_id=traced.llm_call_id,
        run_uid=run_uid,
    )
