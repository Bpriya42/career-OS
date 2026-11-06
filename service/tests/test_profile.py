"""The profile loader works on the synthetic "Alex Example" fixture (plan §5.6)."""

import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from career_os.profile import ProfileError, ProfileSettings, load_profile
from career_os.rules import load_rules

REPO = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "profile"
LANES = load_rules(REPO / "rules").lanes


def test_load_fixture() -> None:
    p = load_profile(FIXTURE, LANES)
    assert p.settings.candidateName == "Alex Example"
    assert p.settings.availableFrom == date(2027, 1, 4)
    assert set(p.lanes) == set(LANES.lanes)
    assert len(p.gold) == 1
    assert "PAGE METRICS" in p.template.text
    assert all(len(f.sha256) == 64 for f in [p.master, *p.lanes.values()])


def test_missing_file_is_reported(tmp_path: Path) -> None:
    root = tmp_path / "profile"
    shutil.copytree(FIXTURE, root)
    (root / "ground_truth" / "Master_Resume.md").unlink()
    with pytest.raises(ProfileError, match="Master_Resume.md is missing"):
        load_profile(root, LANES)


def test_template_without_page_metrics_is_rejected(tmp_path: Path) -> None:
    root = tmp_path / "profile"
    shutil.copytree(FIXTURE, root)
    (root / "rules" / "Resume_Template.tex").write_text("\\documentclass{article}\n", encoding="utf-8")
    with pytest.raises(ProfileError, match="PAGE METRICS"):
        load_profile(root, LANES)


def test_crlf_is_normalised(tmp_path: Path) -> None:
    root = tmp_path / "profile"
    shutil.copytree(FIXTURE, root)
    master = root / "ground_truth" / "Master_Resume.md"
    master.write_bytes(master.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert "\r" not in load_profile(root, LANES).master.text


def test_settings_template_validates() -> None:
    data = json.loads((REPO / "rules" / "profile-settings.template.json").read_text(encoding="utf-8"))
    assert ProfileSettings.model_validate(data).availableFrom is None


TWIN = Path(__file__).resolve().parent / "fixtures" / "twin"


def test_twin_fixture_matches_profile_fixture_texts() -> None:
    old, new = load_profile(FIXTURE, LANES), load_profile(FIXTURE, LANES, twin_root=TWIN)
    assert new.master.text == old.master.text
    assert {k: f.text for k, f in new.lanes.items()} == {k: f.text for k, f in old.lanes.items()}
    assert [f.text for f in new.gold] == [f.text for f in old.gold]
    assert (new.archetype.text, new.standards.text, new.rubric.text, new.template.text) == (
        old.archetype.text,
        old.standards.text,
        old.rubric.text,
        old.template.text,
    )
    assert new.settings == old.settings


def test_twin_rel_paths_are_twin_paths() -> None:
    p = load_profile(FIXTURE, LANES, twin_root=TWIN)
    assert p.master.rel_path == "02_Resume_System/Master_Resume.md"
    assert p.archetype.rel_path == "01_Profile/candidate_archetype.md"
    assert {f.rel_path for f in p.lanes.values()} == {
        f"02_Resume_System/Role_Variants/{v.file}" for v in LANES.lanes.values()
    }
    assert [f.rel_path for f in p.gold] == ["02_Resume_System/Gold_Resumes/Globex_Labs_Example.md"]


def test_twin_missing_master_is_a_plain_sentence(tmp_path: Path) -> None:
    twin = tmp_path / "twin"
    shutil.copytree(TWIN, twin)
    (twin / "02_Resume_System" / "Master_Resume.md").unlink()
    with pytest.raises(ProfileError) as e:
        load_profile(FIXTURE, LANES, twin_root=twin)
    assert str(e.value) == (
        "Twin file 02_Resume_System/Master_Resume.md is missing. Check Settings \u203a Twin folder."
    )
