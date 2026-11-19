"""Resume prompt (plan §16.4, Appendix A.5 Pass A / B / C / Assemble). Instructions only."""

import json

from career_os.domain.models import Job
from career_os.latex.order import SECTION_ORDER
from career_os.profile import ProfileSettings
from career_os.prompts.screening import jd_block


def resume_prompt(job: Job, lane_text: str, settings: ProfileSettings, kit: dict) -> str:
    optional = (
        f'\n   6. The entry "{settings.optionalOldestEntryLabel}" is optional: include it only if the page '
        "has room; it is dropped first on overflow and added first on underflow."
        if settings.optionalOldestEntryLabel
        else ""
    )
    section_order = ", ".join(SECTION_ORDER[:3]) + ", then PUBLICATION and SKILLS when present"
    soft_hint = (
        f" If Transferable proof exists, the usual surface is: {settings.defaultSoftProofHint}"
        if settings.defaultSoftProofHint
        else ""
    )
    return f"""Write the tailored one-page resume for this role (Appendix Phase 2). Return only the requested JSON.

ROLE: {job.title} at {job.company}
Lane: {lane_text}

{jd_block(job.jdText)}

<application_kit>
{json.dumps(kit, ensure_ascii=False, indent=1)}
</application_kit>
The kit's keyword map, soft-ask table and proof links are the tailoring target. Its coverage figures were checked by the system.

PASS A — lane bullets, ATS injection. Select the best-fit bullets from the matched lane file(s) (both files for a hybrid). Rewrite each so it carries the exact JD phrasing wherever truthful; the claim and every number stay identical (wording, not facts); never add a keyword a bullet does not genuinely demonstrate. Return passA: original | rewritten | keywords injected, for every changed bullet.
PASS B — Master Resume sweep. Pull from Master_Resume.md anything the lane file lacks (bullet, project, skill, coursework, publication) that raises coverage or lands harder; for each candidate state what it adds and whether it earns its space. Add winners, drop displaced items. Required transferable soft-JD sweep: every Transferable or soft ask from the kit gets the closest honest proof surfaced with truthful wording. Never invent "customer workshops"; prefer "usability testing / user studies / demos".{soft_hint} Return passB.
PASS C — Gold calibration. Compare with the gold resumes on quantification density (a number on nearly every line), outcome chaining (a short "so what" after the metric), and whether the proof that matches the role's theme leads. Adjust. Return passC.
ASSEMBLE.
   1. Build the .tex from Resume_Template.tex's formatting exactly: copy everything before \\begin{{document}} byte for byte (margins, fonts, section style unchanged) and keep its PAGE METRICS \\typeout line. The template is never a source of content.
   2. Section order is fixed: {section_order}. This overrides any section-order wording in Resume_Standards.md or the Role Variant files. Return the order in sectionOrder.
   3. Order everything by relevance: the top third of the page answers the JD's single biggest must-have.
   4. Hyperlink each project and publication title to its repo, demo or article using the kit's proof links.
   5. Categorise the skills lines and lead with the categories the JD emphasises; prune terms the JD ignores.{optional}
   7. Apply every rule in Resume_Standards.md. No em-dashes (---) in prose; en-dashes (--) in date and number ranges are fine. Each entry has 2 to 5 bullets.
CLAIMS. For every line you put on the page (each \\item, and each skills line), add a claims[] entry: resumeText is the line as plain text (no LaTeX), sourceQuote is the verbatim ground-truth line it comes from, sourceFile is that <file>'s path. The system checks every quote and every number; a line with no verifiable claim fails the resume.
"""  # noqa: E501


from career_os.obs.prompts import PromptSpec  # noqa: E402

PROMPT = PromptSpec(
    id="resume",
    version="2",
    module=__name__,
    includes=("career_os.prompts.preamble", "career_os.prompts.screening"),
)
