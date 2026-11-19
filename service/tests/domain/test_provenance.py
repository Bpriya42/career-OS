"""Per-line provenance (WP A9): traced, reworded, no_source. Synthetic facts only ("Alex Example")."""

from career_os.domain.provenance import candidate_lines, classify, keywords_added, rank_candidates, word_diff
from career_os.domain.truth import ClaimIn

MASTER = "02_Resume_System/Master_Resume.md"
LANE = "02_Resume_System/Role_Variants/Role_2_AIML_Engineer.md"
RAG = "Built a retrieval-augmented support assistant in Python and FastAPI that answered 1,200 tickets/week."
LAT = "Cut p95 API latency from 840 ms to 310 ms by adding a Redis cache in front of the search service."
FACTS = {MASTER: f"## Globex\n- {RAG}\n- {LAT}\n", LANE: "- Wrote 120 pytest cases covering tool errors.\n"}
KW = ["Python", "Kubernetes", "retrieval"]


def one(text: str, claims=None, facts=FACTS, kw=KW):
    (line,) = classify([("EXPERIENCE", text)], claims, facts, kw)
    return line


def test_claim_with_verbatim_text_is_traced() -> None:
    line = one(RAG, [ClaimIn(RAG, RAG, MASTER)])
    assert (line.cls, line.source_path, line.diff, line.numbers_ok) == ("traced", MASTER, None, True)
    assert line.source_text == RAG and line.section == "EXPERIENCE" and line.line_no == 0


def test_claim_reworded_keeps_numbers_and_gets_a_word_diff() -> None:
    text = RAG.replace("FastAPI", "Kubernetes")
    line = one(text, [ClaimIn(text, RAG, MASTER)])
    assert line.cls == "reworded" and line.source_path == MASTER and line.source_text == RAG
    ops = {t["op"] for t in line.diff}
    assert ops == {"eq", "del", "ins"}
    assert "".join(t["text"] for t in line.diff if t["op"] == "ins").startswith("Kubernetes")
    assert line.keywords_added == ["Kubernetes"]  # in the line, not in the source


def test_claim_with_a_changed_number_is_no_source() -> None:
    text = RAG.replace("1,200", "1,500")
    line = one(text, [ClaimIn(text, RAG, MASTER)])
    assert (line.cls, line.numbers_ok, line.diff) == ("no_source", False, None)


def test_no_claim_verbatim_and_contiguous_run_are_traced() -> None:
    assert one(LAT).cls == "traced"
    run = one("Redis cache in front of the search service")
    assert (run.cls, run.source_path) == ("traced", MASTER)


def test_no_claim_fuzzy_match_is_reworded_with_diff() -> None:
    text = LAT.replace("Cut", "Reduced")
    line = one(text)
    assert line.cls == "reworded" and line.source_text == LAT
    assert {"op": "del", "text": "Cut"} in line.diff and {"op": "ins", "text": "Reduced"} in line.diff


def test_no_claim_fuzzy_with_changed_number_is_no_source() -> None:
    line = one(LAT.replace("Cut", "Reduced").replace("310", "210"))
    assert (line.cls, line.numbers_ok) == ("no_source", False)


def test_nothing_in_the_facts_is_no_source() -> None:
    line = one("Invented 99% metric across 40 teams.")
    assert (line.cls, line.source_path, line.source_text, line.numbers_ok) == ("no_source", None, None, True)


def test_keywords_added_are_whole_word_and_case_insensitive() -> None:
    assert keywords_added("Ran PYTHON jobs", None, ["python", "Py", "Kubernetes"]) == ["python"]
    assert keywords_added("Ran python jobs", "python jobs", ["python"]) == []


def test_word_diff_ops() -> None:
    assert word_diff("a b c", "a x c") == [
        {"op": "eq", "text": "a"},
        {"op": "del", "text": "b"},
        {"op": "ins", "text": "x"},
        {"op": "eq", "text": "c"},
    ]


def test_candidates_skip_lines_already_in_the_resume_and_rank_by_closeness() -> None:
    cands = candidate_lines(FACTS, [RAG])
    assert [t for _, t in cands] == [LAT, "Wrote 120 pytest cases covering tool errors."]
    ranked = rank_candidates("Cut latency with a cache in the search service", cands, ["pytest"])
    assert ranked[0][1] == LAT and ranked[0][2] > ranked[1][2]
    assert len(rank_candidates("x", cands * 5, [], limit=3)) == 3


def test_reordered_line_is_reworded_with_the_right_source_line() -> None:  # was no_source before FIX-B-P-1
    qa = (
        "Built an intent-aware QA pipeline that classified queries as leading, lagging, or exploratory, "
        "improving Bench top-1 accuracy by +8.1 points over BM25 and +11.2 over LocAgent. `#retrieval`"
    )
    facts = {MASTER: f"- {qa}\n- {LAT}\n"}
    text = (
        "Lifted Bench top-1 accuracy by +8.1 points over BM25 and +11.2 points over LocAgent through an "
        "intent-aware QA pipeline classifying queries as leading, lagging, or exploratory."
    )
    line = one(text, facts=facts)
    assert (line.cls, line.source_path, line.source_text, line.numbers_ok) == ("reworded", MASTER, qa, True)
    assert line.diff
    invented = text.replace("through an", "through a Kubernetes-based Terraform Airflow")
    assert one(invented, facts=facts).cls == "no_source"
