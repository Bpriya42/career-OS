"""Page-fit edit prompt (plan §11.4, §16.5, Appendix A.6). Instructions only."""

OVERFLOW = """The page overflows. Use the first action that applies:
  1. drop_optional_entry: drop the entry "{optional}" if it is on the page.
  2. remove_bullet: remove the lowest-relevance bullet (per the keyword map and evidence map).
  3. tighten_bullet: shorten the wordiest bullet without changing its claim or any number.
Floor rule: never leave an entry with a single bullet; drop the whole entry instead (2 bullets per entry is the minimum, 5 the maximum)."""  # noqa: E501

UNDERFLOW = """The page has empty space at the bottom. Use the first action that applies:
  1. add_optional_entry: add the entry "{optional}" if it is absent.
  2. add_bullet: add the next most relevant verified bullet from the lane file(s) or Master_Resume.md.
  3. lengthen_bullet: lengthen a thin bullet from the same source line (more of its real detail).
  4. expand_skills: expand the skills line with skills the ground truth lists.
  5. add_certifications: add the certifications line, if the ground truth has one.
An entry holds at most 5 bullets."""

SYNTAX = """pdflatex reported errors. Fix only the LaTeX syntax (action syntax). Do not change any word, number or line of content: the system compares the text before and after and rejects any content change.
Errors:
{errors}"""  # noqa: E501


def fit_edit_prompt(kind: str, tex: str, report: str, errors: list[str], optional_label: str) -> str:
    optional = optional_label or "(none named)"
    if kind == "syntax":
        task = SYNTAX.format(errors="\n".join(f"- {e}" for e in errors[:10]))
    elif kind == "overflow":
        task = OVERFLOW.format(optional=optional)
    else:
        task = UNDERFLOW.format(optional=optional)
    return f"""Fit this resume to exactly one page, 95–100% full (Appendix Phase 3). Current PAGE METRICS: {report}

{task}

Never drop the font below 9pt or margins below 0.3in, and never change the preamble. Any content you add or cut must come from the ground-truth files — never invent. Return the whole tex, and in changes every line you put on the page (added true, with its verbatim source line) or took off it (added false). The system checks every added line against the ground truth and rejects the edit if one fails.

<resume_tex>
{tex}
</resume_tex>
"""  # noqa: E501


from career_os.obs.prompts import PromptSpec  # noqa: E402

PROMPT = PromptSpec(id="fit_edit", version="1", module=__name__, includes=("career_os.prompts.preamble",))
