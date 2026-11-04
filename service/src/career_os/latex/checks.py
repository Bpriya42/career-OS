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
