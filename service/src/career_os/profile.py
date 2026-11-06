from __future__ import annotations

import hashlib
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from pydantic import BaseModel

from career_os.rules import LanesRules


class WorkAuthorization(BaseModel):
    needsSponsorshipNow: bool
    needsSponsorshipLater: bool
    notes: str


class ProfileSettings(BaseModel):
    candidateName: str
    salaryFloorUsd: int
    salaryTargetUsd: int
    targetMetros: list[str]
    workAuthorization: WorkAuthorization
    availableFrom: date | None = None  # D20 start-date soft flag
    optionalOldestEntryLabel: str = ""
    defaultSoftProofHint: str = ""
    proofLinkCandidates: list[str] = []


class ProfileError(Exception):
    pass


@dataclass(frozen=True)
class LoadedFile:
    rel_path: str
    text: str
    sha256: str


@dataclass(frozen=True)
class Profile:
    root: Path
    settings: ProfileSettings
    master: LoadedFile
    lanes: dict[str, LoadedFile]  # lane key -> file
    gold: list[LoadedFile]
    archetype: LoadedFile
    standards: LoadedFile
    rubric: LoadedFile
    template: LoadedFile
    hashes: dict[str, str] = field(default_factory=dict)


def _read(root: Path, rel: str) -> LoadedFile:
    path = root.joinpath(*rel.split("/"))
    if not path.is_file():
        raise ProfileError(f"profile/{rel} is missing. Run scripts/import_twin.py.")
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    return LoadedFile(rel, text, hashlib.sha256(text.encode("utf-8")).hexdigest())


def load_profile(root: Path, lanes: LanesRules, *, twin_root: Path | None = None) -> Profile:
    settings = ProfileSettings.model_validate_json(_read(root, "settings.json").text)
    lane_files = {k: _read(root, f"ground_truth/role_variants/{v.file}") for k, v in lanes.lanes.items()}
    gold_dir = root / "ground_truth" / "gold_resumes"
    gold = (
        [
            _read(root, p.relative_to(root).as_posix())
            for p in sorted(gold_dir.rglob("*"))
            if p.is_file() and p.suffix.lower() in {".md", ".tex", ".txt"}
        ]
        if gold_dir.is_dir()
        else []
    )
    p = Profile(
        root=root,
        settings=settings,
        master=_read(root, "ground_truth/Master_Resume.md"),
        lanes=lane_files,
        gold=gold,
        archetype=_read(root, "rules/candidate_archetype.md"),
        standards=_read(root, "rules/Resume_Standards.md"),
        rubric=_read(root, "rules/Resume_Scoring_Rubric.md"),
        template=_read(root, "rules/Resume_Template.tex"),
    )
    if "PAGE METRICS" not in p.template.text:
        raise ProfileError("profile/rules/Resume_Template.tex has no PAGE METRICS \\typeout line.")
    return p


def check_main() -> None:
    """`career-os-check-profile`: load everything, print what loaded, exit non-zero on any problem."""
    from career_os.config import load_config
    from career_os.rules import load_rules

    cfg = load_config()
    rules = load_rules(cfg.rules_dir)
    try:
        prof = load_profile(cfg.profile_dir, rules.lanes)
    except (ProfileError, ValueError) as e:
        print(f"PROFILE ERROR: {e}", file=sys.stderr)
        raise SystemExit(1) from e
    for f in [
        prof.master,
        *prof.lanes.values(),
        prof.archetype,
        prof.standards,
        prof.rubric,
        prof.template,
        *prof.gold,
    ]:
        print(f"ok  {f.rel_path}  ({len(f.text):,} chars)")
    cap = rules.scoring.capability
    print(
        f"\nrules/scoring.json {rules.scoring.policyVersion} ({rules.rulesVersion}): capability = "
        f"requirements {cap.requirements.max} + central work {cap.centralWork.max} + scope {cap.scope.max}"
    )
    print("Screening prompts render bucket definitions from rules/scoring.json; the archetype explains them.")
