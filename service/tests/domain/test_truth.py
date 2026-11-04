"""Code part of Stage 0 (plan §10.7): quotes, numbers and a claim for every resume line."""

from career_os.domain.truth import ClaimIn, added_line_problems, code_stage0

SRC = "Cut p95 API latency from 840 ms to 310 ms by adding a Redis cache in front of the search service."
FILES = {"ground_truth/Master_Resume.md": f"- {SRC}\n- Saved ~40% of nightly runs."}


def claim(text: str, quote: str = SRC) -> ClaimIn:
    return ClaimIn(text, quote, "ground_truth/Master_Resume.md")


def test_rewording_with_the_same_numbers_passes() -> None:
    text = "Reduced p95 API latency from 840 ms to 310 ms with a Redis cache."
    assert code_stage0([claim(text)], [text], FILES) == []


def test_golden_09_changed_number_fails() -> None:
    text = "Cut p95 API latency from 840 ms to 300 ms with a Redis cache."
    assert code_stage0([claim(text)], [text], FILES) == [f"{text} (number changed: 300)"]


def test_lost_approximation_fails() -> None:
    text = "Saved 40% of nightly runs."
    assert code_stage0([claim(text, "Saved ~40% of nightly runs.")], [text], FILES) == [
        f"{text} (number changed: 40%)"
    ]


def test_untraceable_quote_fails() -> None:
    text = "Led a team of five engineers."
    assert code_stage0([claim(text, text)], [text], FILES) == [f"{text} (no matching line in ground truth)"]


def test_resume_line_without_a_claim_fails() -> None:
    assert code_stage0([], ["Invented line."], FILES) == [
        "Invented line. (no claim names a ground-truth line for it)"
    ]


def test_added_line_problems() -> None:
    assert added_line_problems(SRC, SRC, None, FILES) is None
    assert added_line_problems("From 840 ms to 200 ms.", SRC, None, FILES) == (
        "From 840 ms to 200 ms. (number changed: 200)"
    )
