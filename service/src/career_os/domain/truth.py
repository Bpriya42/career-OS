"""Stage 0 truthfulness, the part code can check (plan §10.7, architecture §11). Pure.

Every resume line must come with a claim, every claim's source quote must be found verbatim in a fact file
loaded for this run, and every number on the line must appear unchanged (incl. "~") in that source line.
The model audit covers the rest; a failure from either is a FAIL (fail closed).
"""

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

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


# ---------- manual edits (§11.5 step 5): no claims list; each line is matched to the ground truth ----------

FUZZY_MIN = 0.85  # token overlap with one ground-truth line (difflib ratio on token lists)
_TOKEN = re.compile(r"~?\d(?:[\d,.]*\d)?%?|[a-z][a-z0-9+#']*")


def _tokens(s: str) -> list[str]:
    return _TOKEN.findall(normalise(s))


def _contains_run(hay: list[str], needle: list[str]) -> bool:
    n = len(needle)
    return n > 0 and any(hay[i : i + n] == needle for i in range(len(hay) - n + 1))


def manual_stage0(lines: list[str], fact_files: dict[str, str]) -> list[str]:
    """Failure lines, each `<resume text> (<why>)`, for a resume the user edited by hand. Empty means PASS.

    A line passes when it is found verbatim in a fact file (`verify_quote`), when its words are a contiguous
    run of one ground-truth line (short entry headings such as a project name), or when it overlaps one
    ground-truth line by at least 0.85 (difflib on token lists) with every number unchanged, `~` included.
    """
    truth = [(raw, _tokens(raw)) for text in fact_files.values() for raw in text.splitlines() if _tokens(raw)]
    failures: list[str] = []
    for line in lines:
        if verify_quote(line, None, fact_files) is not None:
            continue
        toks = _tokens(line)
        if not toks:
            continue
        if any(_contains_run(t, toks) for _, t in truth):
            continue
        best_raw, best = None, 0.0
        for raw, t in truth:
            r = SequenceMatcher(None, toks, t, autojunk=False).ratio()
            if r > best:
                best_raw, best = raw, r
        if best_raw is None or best < FUZZY_MIN:
            failures.append(f"{line} (no matching line in ground truth)")
            continue
        changed = numbers_preserved(line, best_raw)
        if changed:
            failures.append(f"{line} (number changed: {', '.join(changed)})")
    return failures
