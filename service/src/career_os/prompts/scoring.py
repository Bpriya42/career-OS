"""Scoring prompt (plan §16.5). Code renders the scorecard and computes the format row."""


def scoring_prompt(tex: str, jd: str, coverage_pct: int) -> str:
    return f"""Score this resume against Resume_Scoring_Rubric.md for the job below. Return the five judged criteria (ats, evidence, impact, relevance, verbs) as integers within each band, the keyword match % you observed, uncovered must-haves, soft gaps surfaced vs unsourced, and the weakest criterion with one line on what would raise it. The format row is computed by the system. Truthfulness has already passed Stage 0.

The system measured must-have keyword coverage of the kit's keyword map at {coverage_pct}% before tailoring.

<job_description>
{jd.strip()}
</job_description>

<resume_tex>
{tex}
</resume_tex>
"""  # noqa: E501
