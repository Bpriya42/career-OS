"""Contest rules (pure): numbers, Master Resume sections, local match, the dated addition."""

from datetime import date
from pathlib import Path

from career_os.domain import contest as dc

MASTER = (
    Path(__file__).parents[1] / "fixtures" / "twin" / "02_Resume_System" / "Master_Resume.md"
).read_text(encoding="utf-8")
GLOBEX = "master:globex_labs_software_engineer_jan_2025_present"
DAY = date(2026, 3, 4)


def test_numbers_rule_flags_a_number_absent_from_the_source() -> None:
    src = "Cut p95 API latency from 840 ms to 310 ms and saved 22% of spend."
    assert dc.unsupported_numbers("I cut latency by 40%", src) == ["40%"]
    assert dc.unsupported_numbers("I cut latency from 840 ms to 310 ms", src) == []
    assert dc.unsupported_numbers("I saved ~22%", src) == ["~22%"]  # "~" must match too
    assert dc.unsupported_numbers("No numbers here at all", src) == []


def test_sections_of_the_fixture_master_resume() -> None:
    secs = dc.sections(MASTER)
    keys = [k for k, _, _ in secs]
    assert len(keys) == len(set(keys)) and all(k.startswith("master:") for k in keys)
    kinds = {h: kd for _, h, kd in secs}
    assert kinds["Experience"] == "other" and kinds["Skills"] == "other"
    assert kinds["Globex Labs — Software Engineer (Jan 2025 – Present)"] == "role"
    assert kinds["Agent Sandbox (github.com/alex-example/agent-sandbox)"] == "project"
    assert dict((k, h) for k, h, _ in secs)[GLOBEX].startswith("Globex Labs — Software Engineer")
    lines = dc.section_lines(MASTER, GLOBEX)
    assert len(lines) == 5 and lines[0].startswith("- Built a retrieval-augmented")
    assert dc.section_lines(MASTER, "master:nope") == []
    assert len(dc.section_lines(MASTER, "master:experience")) == 11  # a '## ' section includes its roles


def test_best_local_match() -> None:
    lines = dc.section_lines(MASTER, GLOBEX)
    got = dc.best_local_match(
        "I reviewed 60 pull requests every quarter and wrote the API style guide", lines
    )
    assert got == "Reviewed 60 pull requests a quarter and wrote the team's API style guide."
    assert dc.best_local_match("Organised a hackathon for 200 students", lines) is None
    assert dc.best_local_match("the of and", lines) is None  # only stop words


def test_addition_text_with_and_without_proof() -> None:
    text = "Mentored 3 interns on code review. They shipped two features."
    assert (
        dc.addition_text(text, DAY, None) == "- Mentored 3 interns on code review _(added by you 2026-03-04)_"
    )
    assert dc.addition_text(text, DAY, "https://example.com/p").endswith(
        "_(added by you 2026-03-04)_ [proof](https://example.com/p)"
    )


def test_insert_under_an_existing_heading_goes_after_its_last_bullet() -> None:
    bullet = "- New fact _(added by you 2026-03-04)_"
    out = dc.insert_under(MASTER, "Globex Labs — Software Engineer (Jan 2025 – Present)", bullet).split("\n")
    i = out.index(bullet)
    assert out[i - 1].startswith("- Reviewed 60 pull requests") and out[i + 1] == ""
    assert len(out) == len(MASTER.split("\n")) + 1


def test_insert_under_a_heading_without_bullets_goes_right_under_it() -> None:
    text = "## Experience\n\n## Skills\n- Python\n"
    assert dc.insert_under(text, "Experience", "- X") == "## Experience\n- X\n\n## Skills\n- Python\n"


def test_insert_under_a_missing_heading_appends_additional_experience() -> None:
    out = dc.insert_under(MASTER, "Nowhere", "- New fact")
    assert out.startswith(MASTER.rstrip("\n")) and out.endswith("\n## Additional experience\n- New fact\n")


def test_line_of_returns_the_whole_line() -> None:
    assert dc.line_of(MASTER, "reviewed 60 pull requests a quarter").endswith("API style guide.")
    assert dc.line_of(MASTER, "text that is nowhere") == "text that is nowhere"
