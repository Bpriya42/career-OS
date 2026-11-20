"""scripts/import_applications.py against a fixture TRACKER.md in tmp_path (never the real Twin)."""

import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest

from career_os.db.migrate import migrate

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "import_applications.py"

HEADER = (
    "| Folder date | Company and role | Kit | Resume PDF | Score | Networking | Status | Applied on"
    " | Last update | Notes |\n|---|---|---|---|---|---|---|---|---|---|\n"
)
ROWS = [
    ("2026-10-01", "Acme Robotics Machine Learning Engineer", "20261001_Acme_ML_Engineer", "92", "Unknown"),
    ("2026-10-02", "Globex Labs Applied Scientist", "20261002_Globex_Applied_Scientist", "88", "Applied"),
    (
        "2026-10-03",
        "Initech Data Platform Engineer",
        "20261003_Initech_Platform",
        "-",
        "Rejected after screen",
    ),
    ("2026-10-04", "Hooli Rotational Analyst", "20261004_Hooli_Analyst", "90", "Unknown"),
    ("2026-10-05", "Umbrella Example Co Backend Developer", "20261005_Umbrella_Backend", "86", "Interview"),
]


@pytest.fixture
def mod():
    spec = importlib.util.spec_from_file_location("import_applications", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m  # dataclasses look the module up by name
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def twin(tmp_path: Path) -> Path:
    root = tmp_path / "twin"
    apps = root / "03_Applications"
    apps.mkdir(parents=True)
    lines = [
        f"| {d} | [{text}]({folder}/) | yes | yes | {score} | none | {status} | | | |"
        for d, text, folder, score, status in ROWS
    ]
    (apps / "TRACKER.md").write_text(HEADER + "\n".join(lines) + "\n", encoding="utf-8")
    kit = apps / "20261004_Hooli_Analyst"
    kit.mkdir()
    (kit / "hooli_application_kit.md").write_text(
        "# Application kit: Hooli Example Group — Rotational Analyst\n\nbody\n", encoding="utf-8"
    )
    return root


def jobs(db: Path):
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute("SELECT * FROM jobs ORDER BY import_key").fetchall()
    finally:
        conn.close()


def test_dry_run_inserts_nothing(mod, twin: Path, tmp_path: Path) -> None:
    db = tmp_path / "db.sqlite"
    migrate(db)
    lines: list[str] = []
    counts = mod.run(twin, db, apply=False, out=lines.append)
    assert counts["rows"] == 5 and counts["inserted"] == 0
    assert jobs(db) == []
    assert any("dry run" in x for x in lines)


def test_apply_inserts_five_with_splits_and_statuses_then_second_run_inserts_none(
    mod, twin: Path, tmp_path: Path
) -> None:
    db = tmp_path / "db.sqlite"
    migrate(db)
    counts = mod.run(twin, db, apply=True, out=lambda _: None)
    assert (counts["rows"], counts["inserted"], counts["kit"], counts["heuristic"]) == (5, 5, 1, 4)
    by_key = {r["import_key"]: r for r in jobs(db)}
    acme = by_key["20261001_Acme_ML_Engineer"]
    assert (acme["company"], acme["title"]) == ("Acme Robotics", "Machine Learning Engineer")
    assert (acme["import_status"], acme["column_key"], acme["source"]) == (
        "unknown",
        "applied",
        "twin_import",
    )
    assert acme["resume_score"] == 92 and acme["processing_status"] == "none"
    hooli = by_key["20261004_Hooli_Analyst"]  # from the kit heading
    assert (hooli["company"], hooli["title"]) == ("Hooli Example Group", "Rotational Analyst")
    assert hooli["import_status"] == "unknown"
    assert by_key["20261002_Globex_Applied_Scientist"]["import_status"] is None
    assert by_key["20261002_Globex_Applied_Scientist"]["column_key"] == "applied"
    rej = by_key["20261003_Initech_Platform"]
    assert (rej["column_key"], rej["rejection_outcome"], rej["import_status"]) == (
        "rejected",
        "rejected_after_screen",
        None,
    )
    assert rej["resume_score"] is None
    assert by_key["20261005_Umbrella_Backend"]["column_key"] == "interview"

    again = mod.run(twin, db, apply=True, out=lambda _: None)
    assert again["inserted"] == 0 and again["skipped"] == 5
    assert len(jobs(db)) == 5


def test_main_needs_a_tracker(mod, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("TWIN_ROOT", raising=False)
    assert mod.main(["--twin", str(tmp_path / "nothing")]) == 2


@pytest.mark.parametrize(
    ("heading", "link", "expected"),
    [
        ("# Application kit: Hooli Example Group — Rotational Analyst", "Hooli Rotational Analyst",
         ("Hooli Example Group", "Rotational Analyst")),
        ("# Application Kit — Globex / Software Engineer, Widget Developer Platform",
         "Globex SoftwareEngineerWidgetDeveloperPlatform",
         ("Globex", "Software Engineer, Widget Developer Platform")),
        ("# Application Kit — Widget Engineer @ Initech", "Initech Widget Engineer",
         ("Initech", "Widget Engineer")),
        ("# Application Kit — Associate Widget Engineer, Umbrella", "Umbrella Careers Sign In Associate",
         ("Umbrella", "Associate Widget Engineer")),
        ("# Vandelay, Engineer II - Data/Ops Engineering", "Vandelay Engineer II Data Ops Engineering",
         ("Vandelay", "Engineer II - Data/Ops Engineering")),
        ("# Pied Piper | Junior Widget Engineer (SQL)", "Pied Piper Junior Widget Engineer SQL",
         ("Pied Piper", "Junior Widget Engineer (SQL)")),
        ("# Cyberdyne - Widget Engineer (L2) Application kit", "Cyberdyne Widget Engineer L2",
         ("Cyberdyne", "Widget Engineer (L2)")),
        ("# Application Kit — Software Engineer", "Acme Software Engineer", None),  # no company in it
    ],
)  # fmt: skip
def test_kit_headings_in_every_shape_split_only_on_the_folder_company(mod, heading, link, expected) -> None:
    assert mod.heading_split(heading, link) == expected
