from __future__ import annotations

import hashlib
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from pydantic import BaseModel

from career_os.rules import LanesRules
from career_os.twin_paths import TWIN_DIRS, TWIN_FILES, lane_path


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


def _read(root: Path, rel: str, *, twin: bool = False) -> LoadedFile:
    path = root.joinpath(*rel.split("/"))
    if not path.is_file():
        if twin:
            raise ProfileError(f"Twin file {rel} is missing. Check Settings › Twin folder.")
        raise ProfileError(f"profile/{rel} is missing.")
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    return LoadedFile(rel, text, hashlib.sha256(text.encode("utf-8")).hexdigest())


def _gold(base: Path, rel_dir: str, *, twin: bool) -> list[LoadedFile]:
    gold_dir = base.joinpath(*rel_dir.split("/"))
    if not gold_dir.is_dir():
        return []
    return [
        _read(base, p.relative_to(base).as_posix(), twin=twin)
        for p in sorted(gold_dir.rglob("*"))
        if p.is_file() and p.suffix.lower() in {".md", ".tex", ".txt"}
    ]


def load_profile(root: Path, lanes: LanesRules, *, twin_root: Path | None = None) -> Profile:
    """`root` is the profile/ folder (settings.json). With `twin_root`, every other file is read from the Twin
    folder by Twin path (TP ADR-0022); without it, from the legacy profile/ copy."""
    settings = ProfileSettings.model_validate_json(_read(root, "settings.json").text)
    if twin_root is not None:
        t = twin_root
        r = lambda rel: _read(t, rel, twin=True)  # noqa: E731
        lane_files = {k: r(lane_path(v.file)) for k, v in lanes.lanes.items()}
        gold = _gold(t, TWIN_DIRS["gold"], twin=True)
        master, archetype = r(TWIN_FILES["master"]), r(TWIN_FILES["archetype"])
        standards, rubric, template = (
            r(TWIN_FILES["standards"]),
            r(TWIN_FILES["rubric"]),
            r(TWIN_FILES["template"]),
        )
    else:
        r = lambda rel: _read(root, rel)  # noqa: E731
        lane_files = {k: r(f"ground_truth/role_variants/{v.file}") for k, v in lanes.lanes.items()}
        gold = _gold(root, "ground_truth/gold_resumes", twin=False)
        master, archetype = r("ground_truth/Master_Resume.md"), r("rules/candidate_archetype.md")
        standards, rubric = r("rules/Resume_Standards.md"), r("rules/Resume_Scoring_Rubric.md")
        template = r("rules/Resume_Template.tex")
    p = Profile(
        root=root,
        settings=settings,
        master=master,
        lanes=lane_files,
        gold=gold,
        archetype=archetype,
        standards=standards,
        rubric=rubric,
        template=template,
    )
    if "PAGE METRICS" not in p.template.text:
        raise ProfileError(f"{p.template.rel_path} has no PAGE METRICS \\typeout line.")
    return p


def check_main() -> None:
    """`career-os-check-profile`: load everything, print what loaded, exit non-zero on any problem."""
    from career_os.config import load_config
    from career_os.rules import load_rules

    cfg = load_config()
    rules = load_rules(cfg.rules_dir)
    try:
        prof = load_profile(cfg.profile_dir, rules.lanes, twin_root=cfg.twin_root)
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
