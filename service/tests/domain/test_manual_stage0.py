"""Stage 0 for manual edits (plan §11.5 step 5): no claims, so every line is matched to the ground truth."""

from career_os.domain.truth import FUZZY_MIN, manual_stage0
from career_os.latex.checks import entry_texts

FACTS = {
    "ground_truth/Master_Resume.md": """# Alex Example (synthetic)

### Globex Labs — Software Engineer (Jan 2025 – Present)
- Cut p95 API latency from 840 ms to 310 ms by adding a Redis cache in front of the search service.
- Wrote an evaluation harness with 250 labelled questions that caught 3 regressions before release.

### ETL Toy (github.com/alex-example/etl-toy)
- Moved ~40% of nightly loads onto incremental updates.
"""
}


def test_verbatim_lines_and_headings_pass() -> None:
    lines = [
        "Cut p95 API latency from 840 ms to 310 ms by adding a Redis cache in front of the search service.",
        "Globex Labs, Software Engineer Jan 2025 – Present",
        "ETL Toy",
    ]
    assert manual_stage0(lines, FACTS) == []


def test_small_rewording_passes_the_fuzzy_fallback() -> None:
    line = "Wrote an evaluation harness of 250 labelled questions that caught 3 regressions pre-release."
    assert manual_stage0([line], FACTS) == []
    assert FUZZY_MIN == 0.85


def test_changed_number_fails_even_when_wording_matches() -> None:
    line = "Cut p95 API latency from 840 ms to 210 ms by adding a Redis cache in front of the search service."
    assert manual_stage0([line], FACTS) == [f"{line} (number changed: 210)"]


def test_approximate_sign_must_be_kept() -> None:
    line = "Moved 40% of nightly loads onto incremental updates."
    assert manual_stage0([line], FACTS) == [f"{line} (number changed: 40%)"]


def test_invented_line_fails() -> None:
    line = "Led a team of 12 engineers to rebuild the billing platform."
    assert manual_stage0([line], FACTS) == [f"{line} (no matching line in ground truth)"]


def test_entry_texts_reads_headings_and_dates() -> None:
    tex = r"""\documentclass{article}
\begin{document}
\entry{Globex Labs, Software Engineer}{Jan 2025 -- Present}
% \entry{Commented Out}{2020}
\entry{\href{https://github.com/alex-example/etl-toy}{ETL Toy}}{}
\end{document}
"""
    assert entry_texts(tex) == ["Globex Labs, Software Engineer Jan 2025 – Present", "ETL Toy"]
