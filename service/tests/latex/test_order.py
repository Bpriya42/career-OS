r"""Fixed section order: `reorder_sections` (Priya's decision, 2026-11-10)."""

import re

from career_os.latex.order import SECTION_ORDER, reorder_sections

PRE = (
    "\\documentclass{article}\n\\AtEndDocument{\\typeout{=== PAGE METRICS ===}}\n"
    "\\begin{document}\nHEADER\n\n"
)
POST = "\\typeout{=== PAGE METRICS: x ===}\n\\end{document}\n"


def doc(*blocks: str, pre: str = PRE, post: str = POST) -> str:
    return pre + "\n\n".join(blocks) + "\n" + post


def titles(tex: str) -> list[str]:
    return re.findall(r"\\(?:resume)?section\*?\{([^}]*)\}", tex)


def test_projects_first_comes_out_in_the_fixed_order() -> None:
    tex = doc(
        "\\section{PROJECTS}\nP",
        "\\section{SKILLS}\nS",
        "\\section{PUBLICATION}\nU",
        "\\section{EDUCATION}\nD",
        "\\section{EXPERIENCE}\nE",
    )
    assert titles(reorder_sections(tex)) == list(SECTION_ORDER)


def test_template_macro_and_starred_and_case_insensitive() -> None:
    tex = doc("\\resumesection{Projects}\nP", "\\section*{education}\nD", "\\section{Experience}\nE")
    assert titles(reorder_sections(tex)) == ["Experience", "education", "Projects"]


def test_unknown_sections_follow_known_ones_in_relative_order() -> None:
    tex = doc(
        "\\section{AWARDS}\nA",
        "\\section{PROJECTS}\nP",
        "\\section{VOLUNTEERING}\nV",
        "\\section{EXPERIENCE}\nE",
    )
    assert titles(reorder_sections(tex)) == ["EXPERIENCE", "PROJECTS", "AWARDS", "VOLUNTEERING"]


def test_preamble_and_trailer_are_byte_identical_and_blocks_stay_whole() -> None:
    tex = doc("\\section{PROJECTS}\nP1\nP2", "\\section{EXPERIENCE}\nE1")
    out = reorder_sections(tex)
    assert out.startswith(PRE) and out.endswith(POST)
    assert out == PRE + "\\section{EXPERIENCE}\nE1\n\n\\section{PROJECTS}\nP1\nP2\n" + POST


def test_idempotent() -> None:
    tex = doc("\\section{SKILLS}\nS", "\\section{EDUCATION}\nD", "\\section{EXPERIENCE}\nE")
    once = reorder_sections(tex)
    assert reorder_sections(once) == once


def test_ordered_input_is_returned_unchanged() -> None:
    tex = doc("\\section{EXPERIENCE}\nE", "\\section{EDUCATION}\nD", "\\section{PROJECTS}\nP")
    assert reorder_sections(tex) == tex


def test_no_section_input_is_unchanged() -> None:
    tex = PRE + "just text\n" + POST
    assert reorder_sections(tex) == tex
    assert reorder_sections("") == ""


def test_last_block_without_a_trailing_blank_line_moves_cleanly() -> None:
    tex = PRE + "\\section{SKILLS}\nS\n\n\\section{EXPERIENCE}\nE\n\\end{document}\n"
    assert (
        reorder_sections(tex) == PRE + "\\section{EXPERIENCE}\nE\n\n\\section{SKILLS}\nS\n\\end{document}\n"
    )
