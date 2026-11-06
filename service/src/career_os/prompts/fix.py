"""Fix prompts (plan §16.5): one truth fix, one rubric auto-fix. Never invent facts."""

import json


def _claims(claims: list[dict]) -> str:
    return json.dumps(claims, ensure_ascii=False, indent=1)


def truth_fix_prompt(tex: str, claims: list[dict], failures: list[str]) -> str:
    listed = "\n".join(f"- {f}" for f in failures)
    return f"""Fix only these Stage 0 failures in the resume. Remove the failing line, or rewrite it so it is exactly supported by a verbatim ground-truth line with every number unchanged. Do not change any other number, date, employer, title or claim. Keep the preamble byte for byte. Each entry keeps 2 to 5 bullets: drop a whole entry rather than leave it with one. If fixing would require inventing facts, return it unchanged, set unchanged true and say so in note.

Return the whole tex and the full, updated claims list (one claim per line on the page).

FAILURES:
{listed}

<resume_tex>
{tex}
</resume_tex>

<claims>
{_claims(claims)}
</claims>
"""  # noqa: E501


def autofix_prompt(tex: str, claims: list[dict], criterion: str, note: str) -> str:
    return f"""Fix only the named rubric criterion: {criterion}. {note}
Allowed: metric-first reorder of a bullet, deduplicating repeated verbs, reordering bullets or entries by relevance, using the JD's exact wording where a real bullet already shows it. Do not change any number, date, employer, title or claim. Keep the preamble byte for byte and every entry at 2 to 5 bullets. If fixing would require inventing facts, return it unchanged, set unchanged true and say so in note.

Return the whole tex and the full, updated claims list (one claim per line on the page).

<resume_tex>
{tex}
</resume_tex>

<claims>
{_claims(claims)}
</claims>
"""  # noqa: E501


from career_os.obs.prompts import PromptSpec  # noqa: E402

PROMPT_TRUTH_FIX = PromptSpec(
    id="truth_fix", version="1", module=__name__, includes=("career_os.prompts.preamble",)
)

PROMPT_AUTOFIX = PromptSpec(
    id="autofix", version="1", module=__name__, includes=("career_os.prompts.preamble",)
)
