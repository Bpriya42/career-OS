"""Stage 0 audit prompt (plan §16.5). Code has already checked quotes and numbers."""

MANUAL = (
    "This is the user's manual edit. There is no claims list: the system matched each \\item and entry line "
    "to a ground-truth line in code (verbatim, or at least 0.85 token overlap with numbers unchanged). "
    "Check each line yourself as well; a line you cannot trace fails."
)


GENERATED = (
    "The system has already checked that every quoted source line exists and that numbers are unchanged."
)


def audit_prompt(tex: str, manual: bool = False) -> str:
    checked = MANUAL if manual else GENERATED
    return f"""Run Resume_Scoring_Rubric.md Stage 0 on this .tex against the ground-truth files. Return PASS or a list of failures, each with the exact resume text and why. Fail closed: if you cannot trace something, it fails.

{checked} Check what it cannot: inflated scope, stretched or wrong dates, a permanently removed bullet reappearing, a non-peer-reviewed item under PUBLICATION, a missing or rescaled GPA, a skill or tool not in the ground truth, and any claim not supported by the files.

<resume_tex>
{tex}
</resume_tex>
"""  # noqa: E501


from career_os.obs.prompts import PromptSpec  # noqa: E402

PROMPT = PromptSpec(id="audit", version="1", module=__name__, includes=("career_os.prompts.preamble",))
