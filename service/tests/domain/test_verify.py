"""Quote and number verification (plan §10.7) against realistic synthetic text."""

import pytest

from career_os.domain.verify import normalise, numbers_preserved, verify_quote

MASTER = """# Alex Example — Master Resume

### Globex Labs — Software Engineer (Jan 2025 – Present)
- Built a retrieval-augmented support assistant in Python and FastAPI that answered 1,200 tickets per week.
- Cut p95 API latency from 840 ms to 310 ms by adding a Redis cache in front of the search service.
* Wrote an **evaluation harness** with 250 labelled questions that caught 3 regressions before release.
• Shipped the team’s “self-serve” onboarding flow — used by ~40% of new accounts.
"""
LANE = """## Acme Robotics — Software Engineering Intern
- Ported a sensor-logging pipeline from cron scripts to Airflow, reducing failed nightly runs by 40%.
"""
FILES = {"ground_truth/Master_Resume.md": MASTER, "ground_truth/role_variants/Role_2_AIML_Engineer.md": LANE}


def test_normalise_strips_markers_emphasis_and_whitespace() -> None:
    assert normalise("  - **Built**   a\tthing\n") == "built a thing"
    assert normalise("• `FastAPI` service") == "fastapi service"
    assert normalise("Team’s “best” 3–5 years — now") == 'team\'s "best" 3-5 years - now'
    assert normalise("a b") == "a b"  # NFKC: non-breaking space


def test_exact_quote_in_named_file() -> None:
    q = "Cut p95 API latency from 840 ms to 310 ms by adding a Redis cache in front of the search service."
    assert verify_quote(q, "ground_truth/Master_Resume.md", FILES) == "ground_truth/Master_Resume.md"


def test_quote_found_in_another_file_than_named() -> None:
    q = "Ported a sensor-logging pipeline from cron scripts to Airflow"
    assert (
        verify_quote(q, "ground_truth/Master_Resume.md", FILES)
        == "ground_truth/role_variants/Role_2_AIML_Engineer.md"
    )


def test_markdown_emphasis_in_source_is_ignored() -> None:
    q = "Wrote an evaluation harness with 250 labelled questions"
    assert verify_quote(q, None, FILES) == "ground_truth/Master_Resume.md"


@pytest.mark.parametrize(
    "q",
    [
        'Shipped the team\'s "self-serve" onboarding flow - used by ~40% of new accounts.',  # straight quotes
        "Shipped the team’s “self-serve” onboarding flow — used by ~40% of new accounts.",  # curly
        '• Shipped the team\'s "self-serve" onboarding flow',  # quote carries its own bullet
    ],
)
def test_curly_quotes_dashes_and_bullets(q: str) -> None:
    assert verify_quote(q, "ground_truth/Master_Resume.md", FILES) == "ground_truth/Master_Resume.md"


@pytest.mark.parametrize(
    "q",
    [
        None,
        "",
        "Python",  # shorter than 12 characters
        "Built a retrieval-augmented support assistant that answered 2,000 tickets per week.",  # inflated
        "Led a team of five engineers building a support assistant.",  # invented
    ],
)
def test_unverifiable_quotes(q: str | None) -> None:
    assert verify_quote(q, "ground_truth/Master_Resume.md", FILES) is None


def test_unknown_source_file_still_searches_loaded_files_only() -> None:
    q = "reducing failed nightly runs by 40%"
    assert verify_quote(q, "ground_truth/gold_resumes/x.md", FILES) is not None
    assert verify_quote(q, None, {"ground_truth/Master_Resume.md": MASTER}) is None


# ---------- numbers_preserved ----------

SRC = "Shipped the team's onboarding flow, used by ~40% of 1,200 new accounts in 2024."


def test_identical_numbers_pass() -> None:
    assert numbers_preserved("Shipped onboarding used by ~40% of 1,200 accounts.", SRC) == []


def test_tilde_dropped_is_a_change() -> None:
    assert numbers_preserved("Used by 40% of new accounts", SRC) == ["40%"]


def test_percent_changed() -> None:
    assert numbers_preserved("Used by ~45% of new accounts", SRC) == ["~45%"]


def test_comma_number_rounded_up() -> None:
    assert numbers_preserved("Onboarded 1,500 accounts", SRC) == ["1,500"]
    assert numbers_preserved("Onboarded 1200 accounts", SRC) == ["1200"]  # format changed counts as changed


def test_sentence_punctuation_is_not_part_of_a_number() -> None:
    assert numbers_preserved("Shipped it in 2024.", SRC) == []
    assert numbers_preserved("In 2024, onboarded 1,200.", SRC) == []


def test_space_before_percent_is_ignored() -> None:
    assert numbers_preserved("Used by ~40 % of accounts", SRC) == []


def test_decimals() -> None:
    assert numbers_preserved("Cut latency 2.5x", "Cut latency 2.5x on search") == []
    assert numbers_preserved("Cut latency 3x", "Cut latency 2.5x on search") == ["3"]


def test_tokens_like_p95_compare_their_digits() -> None:
    src = "Cut p95 API latency from 840 ms to 310 ms."
    assert numbers_preserved("Reduced p95 latency from 840 ms to 310 ms", src) == []
    assert numbers_preserved("Reduced p99 latency from 840 ms to 300 ms", src) == ["99", "300"]


def test_markdown_escapes_in_fact_files_do_not_hide_a_quote() -> None:
    files = {"m.md": r"* Cut manual review time by \>90% across 100% of submissions."}
    assert verify_quote("Cut manual review time by >90% across 100% of submissions.", "m.md", files) == "m.md"
