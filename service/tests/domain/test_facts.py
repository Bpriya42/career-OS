from career_os.domain.facts import bullet_lines, pick_facts

MASTER = """# Master
- Built a retrieval pipeline in Python that answered 1,200 tickets per week.
- Ran the on-call rota for a Go service.
Plain line, not a bullet.
"""
LANE = """- Built a retrieval pipeline in Python that answered 1,200 tickets per week.
- Wrote a Python evaluation harness with 250 questions.
"""


def test_bullet_lines_strip_markers_only() -> None:
    assert bullet_lines(MASTER) == [
        "Built a retrieval pipeline in Python that answered 1,200 tickets per week.",
        "Ran the on-call rota for a Go service.",
    ]


def test_scores_by_overlap_and_is_verbatim() -> None:
    got = pick_facts(MASTER, [LANE], ["python", "evaluation"])
    assert got[0] == "Wrote a Python evaluation harness with 250 questions."
    assert all(g in bullet_lines(MASTER) + bullet_lines(LANE) for g in got)


def test_ties_master_first_and_duplicates_dropped() -> None:
    got = pick_facts(MASTER, [LANE], ["retrieval", "go"])
    assert got.count("Built a retrieval pipeline in Python that answered 1,200 tickets per week.") == 1
    assert got == [
        "Built a retrieval pipeline in Python that answered 1,200 tickets per week.",
        "Ran the on-call rota for a Go service.",
    ]


def test_no_overlap_gives_nothing_and_n_limits() -> None:
    assert pick_facts(MASTER, [LANE], ["kubernetes"]) == []
    assert len(pick_facts(MASTER, [LANE], ["python", "go"], n=1)) == 1
