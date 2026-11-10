"""The one map from logical files to Twin paths (TP ADR-0022, PL-D13). Pure: no I/O besides `resolve`."""

from __future__ import annotations

from pathlib import Path

TWIN_FILES: dict[str, str] = {
    "master": "02_Resume_System/Master_Resume.md",
    "lane:agentic": "02_Resume_System/Role_Variants/Role_1_Agentic_AI_Engineer.md",
    "lane:aiml": "02_Resume_System/Role_Variants/Role_2_AIML_Engineer.md",
    "lane:fullstackai": "02_Resume_System/Role_Variants/Role_3_FullStack_AI_Engineer.md",
    "lane:applied": "02_Resume_System/Role_Variants/Role_4_Applied_GenAI_Engineer.md",
    "lane:swe": "02_Resume_System/Role_Variants/Role_5_Software_Engineer_FullStack.md",
    "lane:research": "02_Resume_System/Role_Variants/Role_6_Research_Engineer.md",
    "lane:data": "02_Resume_System/Role_Variants/Role_7_Data_Engineer.md",
    "archetype": "01_Profile/candidate_archetype.md",
    "standards": "02_Resume_System/Resume_Standards.md",
    "rubric": "02_Resume_System/Resume_Scoring_Rubric.md",
    "template": "02_Resume_System/Resume_Template.tex",
    "networking_strategy": "06_Networking/Networking_Strategy.md",
    "outreach_frames": "06_Networking/Outreach_Message_Frames.md",
    "followup_guide": "06_Networking/Application_Follow_Up_Email_Guide.md",
}
TWIN_DIRS: dict[str, str] = {
    "gold": "02_Resume_System/Gold_Resumes",
    "general_resumes": "02_Resume_System/General_Resume",
    "applications": "03_Applications",
}
APP_FILES: dict[str, str] = {  # files the app creates in Twin ("Built by the app")
    "answer_bank": "10_twin_app/Answer_Bank.md",  # PL-D13
    "interview_records": "10_twin_app/Interview_Records.md",
}


def lane_path(file_name: str) -> str:
    return f"02_Resume_System/Role_Variants/{file_name}"


def resolve(root: Path, rel: str) -> Path:
    p = (root / rel).resolve()
    if root.resolve() not in p.parents and p != root.resolve():
        raise ValueError(f"{rel} is outside the Twin folder")
    return p


def effective_twin_root(cfg, settings: dict[str, str]) -> Path | None:
    """The `twin.root` setting (Settings > Twin folder) wins over the TWIN_ROOT env value in `cfg`."""
    value = (settings.get("twin.root") or "").strip()
    return Path(value) if value else cfg.twin_root
