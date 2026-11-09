"""Static checks before compiling (plan §11.2), plus the plain text of resume lines for Stage 0."""

import re

FORBIDDEN_PKGS = re.compile(r"\\usepackage(?:\[[^\]]*\])?\{[^}]*\b(enumitem|titlesec|array|tabularx)\b")
BEGIN = r"\begin{document}"


def preamble(tex: str) -> str:
    head = tex.split(r"\begin{document}", 1)[0]
    return re.sub(r"\s+", " ", re.sub(r"(?m)%.*$", "", head)).strip()


def static_checks(tex: str, template: str, min_bullets: int = 2, max_bullets: int = 5) -> list[str]:
    problems: list[str] = []
    if preamble(tex) != preamble(template):
        problems.append("preamble differs from the template")
    if FORBIDDEN_PKGS.search(tex):
        problems.append("forbidden package (enumitem/titlesec/array/tabularx)")
    if "PAGE METRICS" not in tex:
        problems.append("PAGE METRICS \\typeout line missing")
    body = re.sub(r"(?m)%.*$", "", tex.split(r"\begin{document}", 1)[-1])
    if "---" in body:
        problems.append("em-dash (---) in prose")
    for block in re.findall(r"\\begin\{itemize\}(.*?)\\end\{itemize\}", body, flags=re.DOTALL):
        n = block.count(r"\item")
        if n < min_bullets or n > max_bullets:
            problems.append(f"entry with {n} bullets (allowed {min_bullets}–{max_bullets})")
    return problems


def restore_preamble(tex: str, template: str) -> str:
    """Put the template's preamble back in front of the model's body, byte for byte.

    The model is told to copy it; code makes sure, so fonts, margins and macros can never drift (A.7: the
    preamble changes only as a unit, and only by the user). A tex with no \\begin{document} is left as is
    and fails the static checks.
    """
    if BEGIN not in tex or BEGIN not in template:
        return tex
    return template.split(BEGIN, 1)[0] + BEGIN + tex.split(BEGIN, 1)[1]


# ---------- plain text of resume lines ----------

_UNWRAP = re.compile(r"\\(?:textbf|textit|emph|underline|textsc|mbox|small|footnotesize)\s*\{([^{}]*)\}")
_HREF = re.compile(r"\\href\s*\{[^{}]*\}\s*\{([^{}]*)\}")
_ESCAPES = {r"\%": "%", r"\&": "&", r"\$": "$", r"\#": "#", r"\_": "_", r"\{": "{", r"\}": "}"}


def latex_text(s: str) -> str:
    """Plain text of a LaTeX fragment: wrappers unwrapped, escapes undone, other commands dropped."""
    s = re.sub(r"(?<!\\)%.*$", "", s, flags=re.MULTILINE)
    for _ in range(3):  # nested wrappers
        s = _HREF.sub(r"\1", s)
        s = _UNWRAP.sub(r"\1", s)
    s = s.replace("~", " ")  # a tie is a space
    s = re.sub(r"\$\\sim\$|\\textasciitilde(\{\})?|\\sim\b", "~", s)  # an approximate sign is "~"
    s = s.replace("--", "–")
    for k, v in _ESCAPES.items():
        s = s.replace(k, v)
    s = s.replace("$", "")
    s = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?", " ", s)  # any other command
    s = s.replace("{", "").replace("}", "").replace("\\\\", " ")
    return re.sub(r"\s+", " ", s).strip()


def item_texts(tex: str) -> list[str]:
    """Plain text of every \\item in the document body, in order."""
    body = tex.split(BEGIN, 1)[-1].split(r"\end{document}", 1)[0]
    out: list[str] = []
    for block in re.findall(r"\\begin\{itemize\}(.*?)\\end\{itemize\}", body, flags=re.DOTALL):
        for raw in block.split(r"\item")[1:]:
            text = latex_text(raw)
            if text:
                out.append(text)
    return out


_ARG = r"\{((?:[^{}]|\{[^{}]*\})*)\}"  # one brace group, one level of nesting (\href{…}{…} inside)
_ENTRY = re.compile(r"\\entry\s*" + _ARG + r"\s*" + _ARG)


def entry_texts(tex: str) -> list[str]:
    r"""Plain text of every \entry{heading}{dates} line in the document body, in order."""
    body = tex.split(BEGIN, 1)[-1].split(r"\end{document}", 1)[0]
    body = re.sub(r"(?<!\\)%.*$", "", body, flags=re.MULTILINE)
    out = [latex_text(f"{a} {b}") for a, b in _ENTRY.findall(body)]
    return [t for t in out if t]


# ---------- items with their sections, and line surgery (WP A9) ----------

_SECTION = re.compile(r"\\(?:resume)?section\*?\{([^}]*)\}")
_ITEMIZE = re.compile(r"\\begin\{itemize\}(.*?)\\end\{itemize\}", flags=re.DOTALL)
_LATEX_ESCAPES = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def _body_range(tex: str) -> tuple[int, int]:
    """[start, end) of the document body inside `tex`, the same region `item_texts` reads."""
    start = tex.index(BEGIN) + len(BEGIN) if BEGIN in tex else 0
    end = tex.find(r"\end{document}", start)
    return start, len(tex) if end < 0 else end


def _item_spans(tex: str) -> list[tuple[int, int]]:
    r"""Character spans [start, end) of each \item's raw text inside itemize blocks, in order.

    Same items, same order as `item_texts` (items with no text are skipped). A span starts at `\item` and ends
    before the next `\item` or the end of the block, trailing whitespace excluded."""
    lo, hi = _body_range(tex)
    spans: list[tuple[int, int]] = []
    for m in _ITEMIZE.finditer(tex, lo, hi):
        block, base = m.group(1), m.start(1)
        starts = [i for i in range(len(block)) if block.startswith(r"\item", i)]
        for n, s in enumerate(starts):
            e = starts[n + 1] if n + 1 < len(starts) else len(block)
            raw = block[s + len(r"\item") : e]
            if latex_text(raw):
                spans.append((base + s, base + s + len(block[s:e].rstrip())))
    return spans


def items_with_sections(tex: str) -> list[tuple[str, str]]:
    r"""(section, plain text) for every \item in body order; section = the nearest preceding \section title,
    upper-cased; 'HEADER' before the first section."""
    marks = [(m.start(), m.group(1).strip().upper()) for m in _SECTION.finditer(tex)]
    out: list[tuple[str, str]] = []
    for (start, _), text in zip(_item_spans(tex), item_texts(tex), strict=True):
        section = "HEADER"
        for pos, title in marks:
            if pos < start:
                section = title
            else:
                break
        out.append((section, text))
    return out


def remove_item(tex: str, index: int) -> str:
    """The tex without item `index` (0-based among `item_texts`); its line goes when nothing else is on it."""
    spans = _item_spans(tex)
    if not 0 <= index < len(spans):
        raise IndexError(f"no item {index}")
    s, e = spans[index]
    line_start = tex.rfind("\n", 0, s) + 1
    line_end = tex.find("\n", e)
    line_end = len(tex) if line_end < 0 else line_end
    if not tex[line_start:s].strip() and not tex[e:line_end].strip():
        return tex[:line_start] + tex[line_end + 1 :]
    return tex[:s] + tex[e:]


def escape_latex(s: str) -> str:
    return "".join(_LATEX_ESCAPES.get(ch, ch) for ch in s)


def replace_item(tex: str, index: int, plain_text: str) -> str:
    r"""Replace item `index` with `\item <latex-escaped plain_text>` (escape & % $ # _ { } ~ ^ \)."""
    spans = _item_spans(tex)
    if not 0 <= index < len(spans):
        raise IndexError(f"no item {index}")
    s, e = spans[index]
    return tex[:s] + r"\item " + escape_latex(" ".join(plain_text.split())) + tex[e:]
