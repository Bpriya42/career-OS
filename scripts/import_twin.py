"""One-time, read-only copy of the allowlisted Twin files into profile/.

Usage (from the repo root):
    uv run --project service python scripts/import_twin.py [--force]
TWIN_ROOT must be set in .env or the environment.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv

REPO = Path(__file__).resolve().parents[1]
RV = "02_Resume_System/Role_Variants/"
LANE_FILES = [
    "Role_1_Agentic_AI_Engineer.md",
    "Role_2_AIML_Engineer.md",
    "Role_3_FullStack_AI_Engineer.md",
    "Role_4_Applied_GenAI_Engineer.md",
    "Role_5_Software_Engineer_FullStack.md",
    "Role_6_Research_Engineer.md",
    "Role_7_Data_Engineer.md",
]
PLAN: list[tuple[str, str]] = [
    ("02_Resume_System/Master_Resume.md", "ground_truth/Master_Resume.md"),
    *[(RV + f, "ground_truth/role_variants/" + f) for f in LANE_FILES],
    ("02_Resume_System/Gold_Resumes", "ground_truth/gold_resumes"),
    ("01_Profile/candidate_archetype.md", "rules/candidate_archetype.md"),
    ("02_Resume_System/Resume_Standards.md", "rules/Resume_Standards.md"),
    ("02_Resume_System/Resume_Scoring_Rubric.md", "rules/Resume_Scoring_Rubric.md"),
    ("02_Resume_System/Resume_Template.tex", "rules/Resume_Template.tex"),
    ("06_Networking/Networking_Strategy.md", "networking/Networking_Strategy.md"),
    ("06_Networking/Outreach_Message_Frames.md", "networking/Outreach_Message_Frames.md"),
]


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def files_under(p: Path) -> list[Path]:
    return sorted(x for x in p.rglob("*") if x.is_file()) if p.is_dir() else [p]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="overwrite files already in profile/")
    args = parser.parse_args()

    load_dotenv(REPO / ".env")
    twin_env = os.environ.get("TWIN_ROOT", "").strip()
    twin = Path(twin_env)
    if not twin_env or not twin.is_dir():  # Path("") is ".", so test the raw string
        print("TWIN_ROOT is not set or does not exist.", file=sys.stderr)
        return 1

    profile = REPO / "profile"
    manifest: dict = {"importedAt": datetime.now(UTC).isoformat(), "twinRoot": str(twin), "files": []}
    missing = 0

    for src_rel, dst_rel in PLAN:
        src = twin.joinpath(*src_rel.split("/"))
        dst = profile.joinpath(*dst_rel.split("/"))
        if not src.exists():
            print(f"MISSING in Twin: {src_rel}", file=sys.stderr)
            missing += 1
            continue
        if dst.exists() and not args.force:
            print(f"skip (exists, use --force): {dst_rel}")
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_dir():
                shutil.copytree(src, dst, dirs_exist_ok=True)  # reads src only
            else:
                shutil.copy2(src, dst)  # reads src only
            print(f"copied: {src_rel} -> profile/{dst_rel}")
        for f in files_under(src):
            manifest["files"].append({"from": f.relative_to(twin).as_posix(), "sha256": sha256(f)})

    profile.mkdir(exist_ok=True)
    (profile / "IMPORT_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    settings = profile / "settings.json"
    if not settings.exists():
        shutil.copy2(REPO / "rules" / "profile-settings.template.json", settings)
        print("created profile/settings.json from template — fill it in.")

    print(f"\n{missing} source(s) missing." if missing else "\nImport complete.")
    print(
        "NEXT: update profile/rules/candidate_archetype.md "
        "(graduation and work-authorisation lines are stale)."
    )
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
