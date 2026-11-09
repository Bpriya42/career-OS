"""items_with_sections, remove_item, replace_item (WP A9): synthetic resume only."""

from pathlib import Path

import pytest

from career_os.latex.checks import item_texts, items_with_sections, remove_item, replace_item

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "resume" / "Alex_Example_Resume.tex"


@pytest.fixture
def tex() -> str:
    return FIXTURE.read_text(encoding="utf-8")


def test_items_with_sections_agrees_with_item_texts(tex) -> None:
    pairs = items_with_sections(tex)
    assert [t for _, t in pairs] == item_texts(tex)
    assert len(pairs) == 17
    assert [s for s, _ in pairs][0] == "EXPERIENCE"
    assert {s for s, _ in pairs} == {"EXPERIENCE", "PROJECTS"}


def test_items_before_any_section_are_header() -> None:
    body = "\\begin{document}\n\\begin{itemize}\n  \\item Lead line here.\n\\end{itemize}\n\\end{document}\n"
    assert items_with_sections(body) == [("HEADER", "Lead line here.")]


def test_remove_item_drops_the_whole_line(tex) -> None:
    before = item_texts(tex)
    out = remove_item(tex, 4)
    assert item_texts(out) == before[:4] + before[5:]
    assert "Reviewed 60 pull requests" not in out
    assert out.count("\n") == tex.count("\n") - 1  # the line went, no blank line left


def test_remove_first_and_last_items(tex) -> None:
    before = item_texts(tex)
    assert item_texts(remove_item(tex, 0)) == before[1:]
    assert item_texts(remove_item(tex, len(before) - 1)) == before[:-1]
    with pytest.raises(IndexError):
        remove_item(tex, len(before))


def test_replace_item_round_trip(tex) -> None:
    before = item_texts(tex)
    out = replace_item(tex, 2, "Wrote a new harness with 250 labelled questions.")
    after = item_texts(out)
    assert after[2] == "Wrote a new harness with 250 labelled questions."
    assert after[:2] + after[3:] == before[:2] + before[3:]
    assert out.replace("Wrote a new harness with 250 labelled questions.", "X") != tex


def test_replace_item_escapes_latex_characters(tex) -> None:
    text = "Cut cost 22% & saved $5 in a_b #1 {x} ~y ^z"
    out = replace_item(tex, 0, text)
    assert r"22\% \& saved \$5 in a\_b \#1 \{x\} " in out
    assert item_texts(out)[0].startswith("Cut cost 22% & saved")  # latex_text drops $ and braces by design
