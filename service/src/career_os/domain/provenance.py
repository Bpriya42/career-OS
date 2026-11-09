"""Per-line provenance of a resume (PRE-2): traced / reworded / no_source. Pure.

Every \\item of the resume is classified against the fact files (Master Resume and lane files). Generated
resumes bring a claims list (resume text + source quote); a manual edit has none and each line is matched by
the same rules as `truth.manual_stage0`. Nothing here asks a model.
"""

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Literal

# Shared on purpose so the two Stage 0 rules cannot drift apart. Underscore helpers imported by name:
# _key, _tokens, _contains_run (from career_os.domain.truth), plus FUZZY_MIN.
from career_os.domain.truth import FUZZY_MIN, ClaimIn, _contains_run, _key, _tokens
from career_os.domain.verify import normalise, numbers_preserved, verify_quote

LineClassName = Literal["traced", "reworded", "no_source"]


@dataclass(frozen=True)
class LineProv:
    line_no: int
    section: str
    text: str
    cls: LineClassName
    source_path: str | None
    source_text: str | None
    diff: list[dict] | None  # [{"op": "eq"|"del"|"ins", "text": "word "}]
    numbers_ok: bool
    keywords_added: list[str]


def word_diff(src: str, dst: str) -> list[dict]:
    a, b = src.split(), dst.split()
    out: list[dict] = []
    for op, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            out.append({"op": "eq", "text": " ".join(a[i1:i2])})
        if op in ("delete", "replace"):
            out.append({"op": "del", "text": " ".join(a[i1:i2])})
        if op in ("insert", "replace"):
            out.append({"op": "ins", "text": " ".join(b[j1:j2])})
    return out


def _has_word(hay: str, kw: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(kw) + r"(?!\w)", hay, flags=re.IGNORECASE) is not None


def keywords_added(text: str, source_text: str | None, jd_keywords: list[str]) -> list[str]:
    """JD keywords (case-insensitive, whole word) present in the line and absent from its source."""
    seen: set[str] = set()
    out: list[str] = []
    for kw in jd_keywords:
        k = kw.strip()
        if (
            k
            and k.lower() not in seen
            and _has_word(text, k)
            and not (source_text and _has_word(source_text, k))
        ):
            seen.add(k.lower())
            out.append(k)
    return out


def _fact_lines(fact_files: dict[str, str]) -> list[tuple[str, str, list[str]]]:
    return [
        (path, raw, toks)
        for path, text in fact_files.items()
        for raw in text.splitlines()
        if (toks := _tokens(raw))
    ]


def _clean(raw: str) -> str:
    return re.sub(r"^\s*[-*•◦]\s*", "", raw).strip()


def _source_line(path: str, quote: str, fact_files: dict[str, str]) -> str:
    q = normalise(quote)
    for raw in fact_files[path].splitlines():
        if q in normalise(raw):
            return _clean(raw)
    return quote.strip()


def classify(
    items: list[tuple[str, str]],
    claims: list[ClaimIn] | None,
    fact_files: dict[str, str],
    jd_keywords: list[str],
) -> list[LineProv]:
    by_key = {_key(c.resume_text): c for c in claims or []}
    facts = _fact_lines(fact_files)
    out: list[LineProv] = []

    def done(n, section, text, cls, path, src, diff=None, numbers_ok=True) -> None:
        out.append(
            LineProv(
                n, section, text, cls, path, src, diff, numbers_ok, keywords_added(text, src, jd_keywords)
            )
        )

    for n, (section, text) in enumerate(items):
        claim = by_key.get(_key(text))
        path = verify_quote(claim.source_quote, claim.source_file, fact_files) if claim else None
        if claim is not None and path is not None:
            src_line = _source_line(path, claim.source_quote, fact_files)
            if normalise(text) == normalise(claim.source_quote) or normalise(text) in normalise(src_line):
                done(n, section, text, "traced", path, src_line)
            elif not numbers_preserved(text, claim.source_quote):
                done(n, section, text, "reworded", path, src_line, word_diff(claim.source_quote, text))
            else:
                done(n, section, text, "no_source", path, src_line, None, False)
            continue
        # no usable claim (manual edit): the manual_stage0 rules, line by line
        path = verify_quote(text, None, fact_files)
        if path is not None:
            done(n, section, text, "traced", path, _source_line(path, text, fact_files))
            continue
        toks = _tokens(text)
        run = next((f for f in facts if _contains_run(f[2], toks)), None) if toks else None
        if run is not None:
            done(n, section, text, "traced", run[0], _clean(run[1]))
            continue
        best, best_ratio = None, 0.0
        for f in facts:
            r = SequenceMatcher(None, toks, f[2], autojunk=False).ratio() if toks else 0.0
            if r > best_ratio:
                best, best_ratio = f, r
        if best is None or best_ratio < FUZZY_MIN:
            done(n, section, text, "no_source", None, None)
        elif numbers_preserved(text, best[1]):
            done(n, section, text, "no_source", best[0], _clean(best[1]), None, False)
        else:
            done(n, section, text, "reworded", best[0], _clean(best[1]), word_diff(_clean(best[1]), text))
    return out


def candidate_lines(fact_files: dict[str, str], present: list[str]) -> list[tuple[str, str]]:
    """(path, text) of each bullet line (`- `/`* ` prefixed, or 40+ chars) not already in the resume."""
    have = {_key(p) for p in present}
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    for path, text in fact_files.items():
        for raw in text.splitlines():
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            clean = _clean(s)
            if not clean or not (s.startswith(("- ", "* ")) or len(clean) >= 40):
                continue
            k = _key(clean)
            if k in have or k in seen:
                continue
            seen.add(k)
            out.append((path, clean))
    return out


def rank_candidates(
    red_text: str, cands: list[tuple[str, str]], jd_keywords: list[str], limit: int = 5
) -> list[tuple[str, str, float]]:
    """score = token ratio vs the red line + 0.05 per JD keyword in the candidate; best first, top `limit`."""
    red = _tokens(red_text)
    scored = [
        (
            path,
            text,
            round(
                SequenceMatcher(None, red, _tokens(text), autojunk=False).ratio()
                + 0.05 * len(keywords_added(text, None, jd_keywords)),
                4,
            ),
        )
        for path, text in cands
    ]
    scored.sort(key=lambda x: (-x[2], x[1]))
    return scored[:limit]
