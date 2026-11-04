"""Stage 0 audit prompt (plan §16.5). Code has already checked quotes and numbers."""


def audit_prompt(tex: str) -> str:
    return f"""Run Resume_Scoring_Rubric.md Stage 0 on this .tex against the ground-truth files. Return PASS or a list of failures, each with the exact resume text and why. Fail closed: if you cannot trace something, it fails.

The system has already checked that every quoted source line exists and that numbers are unchanged. Check what it cannot: inflated scope, stretched or wrong dates, a permanently removed bullet reappearing, a non-peer-reviewed item under PUBLICATION, a missing or rescaled GPA, a skill or tool not in the ground truth, and any claim not supported by the files.

<resume_tex>
{tex}
</resume_tex>
"""  # noqa: E501
