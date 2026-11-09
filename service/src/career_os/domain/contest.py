"""Contest a gap (TP section 4.4, PRE-3). Pure: numbers rule, Master Resume sections, local match.

The numeric-claim rule (every number the candidate states must appear in the source text) is ported from
career-ops story-provenance-check.mjs @35b7c53 (career-ops-hq/career-ops); only that rule is used here.
"""

import re
from datetime import date

from career_os.domain.slug import slug
from career_os.domain.truth import _contains_run, _tokens
from career_os.domain.verify import normalise

_NUM = re.compile(r"~?\d(?:[\d,.]*\d)?\s*%?")  # same as verify._NUM; ported from story-provenance-check.mjs
_HEADING = re.compile(r"^(#{2,3})\s+(.*\S)\s*$")
_MARKER = re.compile(r"^\s*[-*•◦]\s*")
_STOP = frozenset(
    ["a","an","the","and","or","of","to","in","on","at","for","with","by","from","as","is","are","was",
     "were","be","been","that","this","it","its","i","my","we","our","me","into","over","under","via",
     "using","use","used","also","than","then","so","but","not","no"]
)  # fmt: skip
ADDITIONAL = "Additional experience"


def numbers_in(text: str) -> list[str]:
    return [n.replace(" ", "") for n in _NUM.findall(text)]


def unsupported_numbers(user_text: str, source_text: str) -> list[str]:
    src = set(numbers_in(source_text))
    return [n for n in numbers_in(user_text) if n not in src]


def _headings(master_text: str) -> list[tuple[int, int, str]]:
    """(line index, level 2 or 3, heading text) in order."""
    out = []
    for i, line in enumerate(master_text.split("\n")):
        m = _HEADING.match(line)
        if m:
            out.append((i, len(m.group(1)), m.group(2).strip()))
    return out


def _kind(parent: str, level: int, heading: str) -> str:
    p, h = parent.lower(), heading.lower()
    if level == 3 and ("experience" in p or "employment" in p or "work" in p):
        return "role"
    if level == 3 and "project" in p:
        return "project"
    if (level == 3 and "education" in p) or "coursework" in h:
        return "coursework"
    return "other"


def sections(master_text: str) -> list[tuple[str, str, str]]:
    """(key, heading, kind) for each '## '/'### ' heading in the Master Resume. kind: 'role' under an
    Experience-like '## ' parent, 'project' under Projects, 'coursework' under Education/Coursework, else
    'other'.
    key = 'master:' + slug(heading)."""
    out: list[tuple[str, str, str]] = []
    seen: dict[str, int] = {}
    parent = ""
    for _, level, heading in _headings(master_text):
        if level == 2:
            parent = heading
        base = "master:" + slug(heading).lower()
        seen[base] = seen.get(base, 0) + 1
        key = base if seen[base] == 1 else f"{base}-{seen[base]}"
        out.append((key, heading, _kind(parent, level, heading)))
    return out


def section_lines(master_text: str, key: str) -> list[str]:
    """The non-blank, non-heading lines of the section (a '## ' section includes its '### ' children)."""
    keys = [k for k, _, _ in sections(master_text)]
    if key not in keys:
        return []
    lines = master_text.split("\n")
    heads = _headings(master_text)
    n = keys.index(key)
    start, level, _ = heads[n]
    end = next((j for j, lv, _h in heads[n + 1 :] if lv <= level), len(lines))
    return [ln for ln in lines[start + 1 : end] if ln.strip() and not _HEADING.match(ln)]


def section_heading(master_text: str, key: str) -> str | None:
    return next((h for k, h, _ in sections(master_text) if k == key), None)


def _content_tokens(text: str) -> list[str]:
    return [t for t in _tokens(text) if t not in _STOP]


def best_local_match(user_text: str, lines: list[str], min_overlap: float = 0.6) -> str | None:
    """A line sharing ≥ 60% of the user's content tokens (stop words removed), best first."""
    want = set(_content_tokens(user_text))
    if not want:
        return None
    all_tokens = _tokens(user_text)
    best: tuple[float, str] | None = None
    for raw in lines:
        line = _MARKER.sub("", raw).strip()
        toks = _tokens(line)
        if not toks:
            continue
        score = 1.0 if _contains_run(toks, all_tokens) else len(want & set(toks)) / len(want)
        if score >= min_overlap and (best is None or score > best[0]):
            best = (score, line)
    return best[1] if best else None


def first_sentence(text: str) -> str:
    one = " ".join(text.split())
    m = re.search(r"[.!?](?=\s|$)", one)
    return (one[: m.start()] if m else one).strip()


def addition_text(user_text: str, today: date, proof_url: str | None) -> str:
    """'- <first sentence, trimmed> _(added by you YYYY-MM-DD)_' + ' [proof](url)' when given."""
    out = f"- {first_sentence(user_text)} _(added by you {today.isoformat()})_"
    return out + (f" [proof]({proof_url})" if proof_url else "")


def insert_under(master_text: str, heading: str, bullet: str) -> str:
    """Insert the bullet after the last bullet of that heading's block (or right under the heading).
    A missing heading → append '## Additional experience' at the end with the bullet."""
    lines = master_text.split("\n")
    heads = _headings(master_text)
    for n, (i, _lv, text) in enumerate(heads):
        if text.lower() != heading.strip().lower():
            continue
        end = heads[n + 1][0] if n + 1 < len(heads) else len(lines)
        at = i + 1
        for j in range(i + 1, end):
            if _MARKER.match(lines[j]):
                at = j + 1
        lines.insert(at, bullet)
        return "\n".join(lines)
    body = master_text if master_text.endswith("\n") else master_text + "\n"
    return f"{body}\n## {ADDITIONAL}\n{bullet}\n"


def line_of(master_text: str, quote: str) -> str:
    """The whole Master Resume line (marker stripped) containing `quote`; the quote itself when none does."""
    q = normalise(quote)
    for raw in master_text.split("\n"):
        if q and q in normalise(raw):
            return _MARKER.sub("", raw).strip()
    return quote.strip()
