"""Stage 0 truthfulness, the part code can check (plan §10.7, architecture §11). Pure.

Every resume line must come with a claim, every claim's source quote must be found verbatim in a fact file
loaded for this run, and every number on the line must appear unchanged (incl. "~") in that source line.
The model audit covers the rest; a failure from either is a FAIL (fail closed).
"""

import re
from dataclasses import dataclass

from career_os.domain.verify import normalise, numbers_preserved, verify_quote


@dataclass(frozen=True)
class ClaimIn:
    resume_text: str
    source_quote: str
    source_file: str | None


def _key(s: str) -> str:
    return re.sub(r"[\s.;,]+$", "", normalise(s))


def code_stage0(claims: list[ClaimIn], resume_lines: list[str], fact_files: dict[str, str]) -> list[str]:
    """Failure lines, each `<resume text> (<why>)`, in resume order. Empty means PASS."""
    failures: list[str] = []
    for c in claims:
        if verify_quote(c.source_quote, c.source_file, fact_files) is None:
            failures.append(f"{c.resume_text} (no matching line in ground truth)")
            continue
        changed = numbers_preserved(c.resume_text, c.source_quote)
        if changed:
            failures.append(f"{c.resume_text} (number changed: {', '.join(changed)})")
    claimed = {_key(c.resume_text) for c in claims}
    for line in resume_lines:
        if _key(line) not in claimed:
            failures.append(f"{line} (no claim names a ground-truth line for it)")
    return failures


def added_line_problems(
    text: str, source_quote: str, source_file: str | None, fact_files: dict[str, str]
) -> str | None:
    """A line the fit loop wants to add must pass the same two checks (§11.4)."""
    if verify_quote(source_quote, source_file, fact_files) is None:
        return f"{text} (no matching line in ground truth)"
    changed = numbers_preserved(text, source_quote)
    if changed:
        return f"{text} (number changed: {', '.join(changed)})"
    return None
