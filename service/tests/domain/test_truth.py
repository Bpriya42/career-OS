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


# ---------- manual_stage0: order-insensitive pass (FIX-B-P-1), synthetic data ----------

from career_os.domain.truth import manual_stage0  # noqa: E402

QA = (
    "Built an intent-aware QA pipeline that classified queries as leading, lagging, or exploratory, "
    "improving Bench top-1 accuracy by +8.1 points over BM25 and +11.2 over LocAgent. `#retrieval`"
)
QA_REORDERED = (
    "Lifted Bench top-1 accuracy by +8.1 points over BM25 and +11.2 points over LocAgent through an "
    "intent-aware QA pipeline classifying queries as leading, lagging, or exploratory."
)
OTHER = (
    "Shipped an on-call dashboard that tracked alert noise, paging load, and mean time to recover across "
    "twelve services at Initech. `#observability` `#code-review`"
)
QA_FILES = {"gt/Master.md": f"- {QA}\n- {OTHER}\n"}


def test_reordered_true_line_passes() -> None:  # failed before: order-sensitive ratio only
    assert manual_stage0([QA_REORDERED], QA_FILES) == []


def test_tag_noise_does_not_dilute() -> None:  # failed before: `#tag` words counted as ground-truth tokens
    line = (
        "Built an on-call dashboard tracking alert noise, paging load, and mean time to recover "
        "across twelve services at Initech."
    )
    assert manual_stage0([line], QA_FILES) == []


def test_invented_tool_word_fails() -> None:
    bad = QA_REORDERED.replace("through an", "through a Kubernetes-based Terraform Airflow")
    assert manual_stage0([bad], QA_FILES) == [f"{bad} (no matching line in ground truth)"]


def test_reordered_line_with_changed_number_fails() -> None:
    bad = QA_REORDERED.replace("+8.1", "+9.1")
    assert len(manual_stage0([bad], QA_FILES)) == 1  # fails: the number is not in the source


def test_line_merging_two_ground_truth_lines_fails() -> None:
    merged = (
        "Built an intent-aware QA pipeline that classified queries as leading, lagging, or exploratory and "
        "shipped an on-call dashboard that tracked alert noise, paging load, and mean time to recover."
    )
    assert manual_stage0([merged], QA_FILES) == [f"{merged} (no matching line in ground truth)"]


def test_line_with_no_source_fails() -> None:
    bad = "Negotiated vendor contracts worth 3 million dollars for the procurement team."
    assert manual_stage0([bad], QA_FILES) == [f"{bad} (no matching line in ground truth)"]
