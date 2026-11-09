"""Contest match prompt (TP section 4.4): Master Resume lines that already state what the candidate says."""


def contest_match_prompt(what_you_did: str, section_hint: str | None) -> str:
    hint = section_hint or "none"
    return f"""The candidate says: {what_you_did}
Section hint: {hint}.
Return up to 3 lines **copied verbatim** from the Master Resume that state the same experience. Return an empty list if none does. Never paraphrase."""  # noqa: E501


from career_os.obs.prompts import PromptSpec  # noqa: E402

PROMPT = PromptSpec(
    id="contest_match", version="1", module=__name__, includes=("career_os.prompts.preamble",)
)
