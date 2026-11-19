r"""Fixed resume section order (Priya's decision, 2026-11-10): the system, not the model, decides it.

`reorder_sections` moves whole top-level section blocks (`\section{..}` or the template's
`\resumesection{..}`, starred or not) into SECTION_ORDER. A block runs from its heading to the next heading,
or to the end-of-document material (a `\typeout` line or `\end{document}`). Everything before the first
heading and after the last block stays byte for byte; the whitespace that separated blocks stays in its
slot, so an ordered document is returned unchanged (idempotent). Pure function, no I/O.
"""

import re

SECTION_ORDER = ("EXPERIENCE", "EDUCATION", "PROJECTS", "PUBLICATION", "SKILLS")

_HEADING = re.compile(r"^[ \t]*\\(?:resume)?section\*?\s*\{([^}]*)\}", re.MULTILINE)
_TRAILER = re.compile(r"^[ \t]*\\typeout\b|\\end\{document\}", re.MULTILINE)
_ALIASES = {"PUBLICATIONS": "PUBLICATION"}


def _rank(title: str) -> int:
    key = re.sub(r"\s+", " ", title).strip().upper()
    key = _ALIASES.get(key, key)
    return SECTION_ORDER.index(key) if key in SECTION_ORDER else len(SECTION_ORDER)


def reorder_sections(tex: str) -> str:
    heads = list(_HEADING.finditer(tex))
    if not heads:
        return tex
    start = heads[0].start()
    trailer = _TRAILER.search(tex, heads[-1].end())
    end = trailer.start() if trailer else len(tex)
    bounds = [h.start() for h in heads] + [end]
    blocks = [tex[bounds[i] : bounds[i + 1]] for i in range(len(heads))]
    contents = [b.rstrip() for b in blocks]
    gaps = [b[len(c) :] for b, c in zip(blocks, contents, strict=True)]
    order = sorted(range(len(heads)), key=lambda i: (_rank(heads[i].group(1)), i))  # stable
    body = "".join(contents[i] + gaps[slot] for slot, i in enumerate(order))
    return tex[:start] + body + tex[end:]
