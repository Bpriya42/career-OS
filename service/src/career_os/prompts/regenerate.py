"""Regenerate one section (FR-15, plan §14 task 4.3). Instructions only; the output schema is ResumeFix."""

import json

from career_os.domain.models import Job
from career_os.prompts.screening import jd_block


def section_prompt(job: Job, lane_text: str, kit: dict, tex: str, section: str) -> str:
    return f"""Rewrite only the {section} section of this resume for the role below, with the same rules as the full resume (Appendix Phase 2: Pass A lane bullets with exact JD phrasing where truthful, Pass B Master Resume sweep, Pass C gold calibration, Resume_Standards.md). Every other section stays exactly as it is, byte for byte, and so does the preamble with its PAGE METRICS \\typeout line. Each entry keeps 2 to 5 bullets. No em-dashes (---) in prose; en-dashes (--) in date and number ranges are fine. Never invent a fact: every line must come from a ground-truth file with every number unchanged.

ROLE: {job.title} at {job.company}
Lane: {lane_text}

{jd_block(job.jdText)}

<application_kit>
{json.dumps(kit, ensure_ascii=False, indent=1)}
</application_kit>

Return the whole tex. CLAIMS: for every line on the page (each \\item, and each skills line, in every section, not only {section}), add a claims[] entry: resumeText is the line as plain text (no LaTeX), sourceQuote is the verbatim ground-truth line it comes from, sourceFile is that <file>'s path. The system checks every quote and every number. If no truthful improvement to {section} is possible, return the tex unchanged with its full claims list, set unchanged true and say why in note.

<resume_tex>
{tex}
</resume_tex>
"""  # noqa: E501


from career_os.obs.prompts import PromptSpec  # noqa: E402

PROMPT = PromptSpec(
    id="regenerate_section",
    version="1",
    module=__name__,
    includes=("career_os.prompts.preamble", "career_os.prompts.screening"),
)
