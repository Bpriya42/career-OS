"""Static LaTeX checks (plan §11.2) and the plain text of resume lines used by Stage 0."""

from career_os.latex.checks import item_texts, latex_text, restore_preamble, static_checks

TEMPLATE = r"""\documentclass[11pt]{article}
\usepackage[margin=0.5in]{geometry}
\AtEndDocument{\typeout{=== PAGE METRICS: pagetotal=\the\pagetotal, pagegoal=\the\pagegoal ===}}
\begin{document}
\end{document}
"""


def doc(body: str, head: str = TEMPLATE.split(r"\begin{document}")[0]) -> str:
    return head + "\\begin{document}\n" + body + "\n\\end{document}\n"


TWO = "\\begin{itemize}\n\\item One line.\n\\item Two line.\n\\end{itemize}"


def test_clean_document_passes() -> None:
    assert static_checks(doc(TWO), TEMPLATE) == []


def test_comment_and_whitespace_changes_in_the_preamble_are_ignored() -> None:
    head = TEMPLATE.split(r"\begin{document}")[0].replace("\n", "\n\n") + "% a comment\n"
    assert static_checks(doc(TWO, head), TEMPLATE) == []


def test_each_problem_is_reported() -> None:
    smaller = TEMPLATE.split(r"\begin{document}")[0].replace("11pt", "10pt")
    assert "preamble differs from the template" in static_checks(doc(TWO, smaller), TEMPLATE)
    pkg = smaller.replace("10pt", "11pt") + "\\usepackage{enumitem}\n"
    assert "forbidden package (enumitem/titlesec/array/tabularx)" in static_checks(doc(TWO, pkg), TEMPLATE)
    no_metrics = r"\documentclass[11pt]{article}" + "\n"
    assert "PAGE METRICS \\typeout line missing" in static_checks(doc(TWO, no_metrics), no_metrics + "x")
    assert "em-dash (---) in prose" in static_checks(doc(TWO + "\nBuilt it --- fast."), TEMPLATE)
    one = "\\begin{itemize}\n\\item Alone.\n\\end{itemize}"
    assert "entry with 1 bullets (allowed 2–5)" in static_checks(doc(one), TEMPLATE)
    six = "\\begin{itemize}\n" + "\\item x.\n" * 6 + "\\end{itemize}"
    assert "entry with 6 bullets (allowed 2–5)" in static_checks(doc(six), TEMPLATE)


def test_en_dash_ranges_and_commented_em_dashes_are_fine() -> None:
    assert static_checks(doc(TWO + "\nJan 2025 -- Present % not --- prose"), TEMPLATE) == []


def test_restore_preamble_puts_the_template_back() -> None:
    changed = doc(TWO, r"\documentclass[8pt]{article}" + "\n\\usepackage[margin=0.1in]{geometry}\n")
    fixed = restore_preamble(changed, TEMPLATE)
    assert static_checks(fixed, TEMPLATE) == []
    assert "\\item Two line." in fixed and "8pt" not in fixed


def test_latex_text() -> None:
    assert (
        latex_text(r"Cut spend by 22\% with \textbf{Redis} \& Celery")
        == "Cut spend by 22% with Redis & Celery"
    )
    assert latex_text(r"Saved $\sim$40\% of~runs") == "Saved ~40% of runs"
    assert latex_text(r"\href{https://x.example}{Agent Sandbox} -- 2024") == "Agent Sandbox – 2024"


def test_item_texts_reads_every_bullet_in_order() -> None:
    tex = doc(TWO + "\n\\begin{itemize}\n\\item Third, 40\\% faster. % note\n\\item Fourth.\n\\end{itemize}")
    assert item_texts(tex) == ["One line.", "Two line.", "Third, 40% faster.", "Fourth."]
