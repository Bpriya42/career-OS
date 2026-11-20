"""Pick verified facts for outreach drafting (TP §4.9). Pure: verbatim bullet lines only, never rewritten."""

import re

_BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+(\S.*?)\s*$")
_WORD = re.compile(r"[a-z0-9+#.]+")


def bullet_lines(text: str) -> list[str]:
    """Bullet lines of a markdown text, marker stripped, in file order."""
    return [m.group(1) for line in text.splitlines() if (m := _BULLET.match(line))]


def _words(s: str) -> set[str]:
    return {w.strip(".") for w in _WORD.findall(s.lower()) if len(w.strip(".")) > 1}


def pick_facts(master_text: str, lane_texts: list[str], keywords: list[str], n: int = 6) -> list[str]:
    """Bullet lines from the Master Resume and lane files, scored by keyword overlap; ties: Master first.

    Lines with no overlap are not picked, so an unrelated company gets no facts rather than filler.
    """
    kw: set[str] = set()
    for k in keywords:
        kw |= _words(k)
    seen: set[str] = set()
    scored: list[tuple[int, int, int, str]] = []
    for src_no, text in enumerate([master_text, *lane_texts]):
        for pos, line in enumerate(bullet_lines(text)):
            if line in seen:
                continue
            seen.add(line)
            score = len(_words(line) & kw)
            if score:
                scored.append((-score, src_no, pos, line))
    scored.sort()
    return [line for _, _, _, line in scored[:n]]
