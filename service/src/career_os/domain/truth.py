"""Stage 0 truthfulness, the part code can check (plan §10.7, architecture §11). Pure.

Every resume line must come with a claim, every claim's source quote must be found verbatim in a fact file
loaded for this run, and every number on the line must appear unchanged (incl. "~") in that source line.
The model audit covers the rest; a failure from either is a FAIL (fail closed).
"""

import re
from collections import Counter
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


_TAG = re.compile(r"(?<!\w)#[\w-]+")  # `#observability`, `#code-review` tag words in ground-truth lines
_STOP = frozenset(
    [
        "a",
        "an",
        "the",
        "and",
        "or",
        "of",
        "to",
        "for",
        "in",
        "on",
        "with",
        "by",
        "through",
        "using",
        "via",
        "as",
        "at",
        "from",
        "into",
        "over",
    ]
)


@dataclass(frozen=True)
class TruthLine:
    path: str
    raw: str
    toks: list[str]  # tokens with tag words dropped


@dataclass(frozen=True)
class LineMatch:
    kind: str  # "verbatim" | "run" | "reworded" | "number_changed" | "none"
    path: str | None = None
    raw: str | None = None  # the single ground-truth line (not set for "verbatim")
    changed: tuple[str, ...] = ()


def truth_lines(fact_files: dict[str, str]) -> list[TruthLine]:
    out: list[TruthLine] = []
    for path, text in fact_files.items():
        for raw in text.splitlines():
            if toks := _tokens(_TAG.sub(" ", raw)):
                out.append(TruthLine(path, raw, toks))
    return out


def _content(toks: list[str]) -> Counter:
    return Counter(t for t in toks if t not in _STOP)


def _coverage(need: Counter, have: Counter) -> float:
    total = sum(need.values())
    return round(sum(min(n, have[t]) for t, n in need.items()) / total, 6) if total else 0.0


def match_line(line: str, fact_files: dict[str, str], truth: list[TruthLine] | None = None) -> LineMatch:
    """The one Stage 0 rule for a hand-edited line, shared by `manual_stage0` and `provenance.classify`.

    Passes, in order: verbatim in a fact file; contiguous token run of ONE ground-truth line; order-sensitive
    difflib ratio >= FUZZY_MIN; order-insensitive coverage (content words, multiset, stopwords ignored) >=
    FUZZY_MIN. The last two need every number unchanged against that one line. No match: "none" (fail closed).
    """
    path = verify_quote(line, None, fact_files)
    if path is not None:
        return LineMatch("verbatim", path)
    toks = _tokens(line)
    if not toks:
        return LineMatch("none")
    truth = truth if truth is not None else truth_lines(fact_files)
    for t in truth:
        if _contains_run(t.toks, toks):
            return LineMatch("run", t.path, t.raw)
    ordered, best = None, 0.0
    for t in truth:
        r = SequenceMatcher(None, toks, t.toks, autojunk=False).ratio()
        if r > best:
            ordered, best = t, r
    need = _content(toks)
    bag, bag_best = None, 0.0
    for t in truth:
        c = _coverage(need, _content(t.toks))
        if c > bag_best:
            bag, bag_best = t, c
    candidates = []
    if ordered is not None and best >= FUZZY_MIN:
        candidates.append(ordered)
    if bag is not None and bag_best >= FUZZY_MIN and bag not in candidates:
        candidates.append(bag)
    first_changed: tuple[str, ...] = ()
    first = None
    for t in candidates:
        changed = numbers_preserved(line, t.raw)
        if not changed:
            return LineMatch("reworded", t.path, t.raw)
        if first is None:
            first, first_changed = t, tuple(changed)
    if first is not None:
        return LineMatch("number_changed", first.path, first.raw, first_changed)
    return LineMatch("none")


def manual_stage0(lines: list[str], fact_files: dict[str, str]) -> list[str]:
    """Failure lines, each `<resume text> (<why>)`, for a resume the user edited by hand. Empty means PASS.

    Each line is matched against ONE ground-truth line with `match_line`; every number must be unchanged.
    """
    truth = truth_lines(fact_files)
    failures: list[str] = []
    for line in lines:
        if not _tokens(line):
            continue
        m = match_line(line, fact_files, truth)
        if m.kind == "none":
            failures.append(f"{line} (no matching line in ground truth)")
        elif m.kind == "number_changed":
            failures.append(f"{line} (number changed: {', '.join(m.changed)})")
    return failures
