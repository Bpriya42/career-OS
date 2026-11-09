"""Contest rewrite prompt (TP section 4.4): one resume line from a supporting source line."""


def contest_rewrite_prompt(
    current_line: str, keywords: list[str], source_line: str, what_you_did: str
) -> str:
    kw = ", ".join(keywords) if keywords else "none"
    return f"""Rewrite one resume line so it states what the candidate did, using only the supporting source line.

Current resume line: {current_line}
Job keywords: {kw}
Supporting source line: {source_line}
The candidate's own wording: {what_you_did}

Rules:
- Keep the candidate's wording where possible.
- Every number in your line must appear in the supporting source line. Never add or change a number.
- One line, plain text, at most 20% longer than the current resume line.
- Return the supporting source line copied verbatim as sourceQuote."""  # noqa: E501


from career_os.obs.prompts import PromptSpec  # noqa: E402

PROMPT = PromptSpec(
    id="contest_rewrite", version="1", module=__name__, includes=("career_os.prompts.preamble",)
)
