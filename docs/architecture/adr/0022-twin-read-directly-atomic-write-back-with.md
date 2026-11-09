# 0022 — Twin read directly; atomic write-back with git commits (amends ADR 0002)

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

**Context.** PRE-3 (contest), MEM-3 (edit) and PRE-5 (answer bank) write facts; the next run must read them. The Twin folder is a git repo inside OneDrive.

**Decision.**
- `service/src/career_os/twin_paths.py` owns the **one** map from logical files to Twin paths (today's `import_twin.py` allowlist plus new entries):

```python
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
    "answer_bank": "10_twin_app/Answer_Bank.md",          # PL-D13
    "interview_records": "10_twin_app/Interview_Records.md",
}
```

- `profile.py` reads from `Path(settings["twin.root"])` through `TWIN_FILES`. `profile/settings.json` stays where it is. `scripts/import_twin.py` and `profile/ground_truth`, `profile/rules`, `profile/networking` are retired (the scripts are deleted; the folders are left alone on disk and stay git-ignored). Every run keeps snapshotting `{path: sha256}`.
- `service/src/career_os/twin_write.py` is the **only** writer:

```python
@dataclass(frozen=True)
class TwinWrite:
    rel_path: str            # Twin-relative, forward slashes
    new_text: str
    base_sha: str | None     # sha256 of the text the caller read; None for a new file
    source: Literal["contest", "edit", "answer_bank", "interview"]
    summary: str             # commit message tail, e.g. "add fact to Experience › Deloitte"
    section: str | None = None
    job_id: int | None = None


@dataclass(frozen=True)
class TwinWriteResult:
    after_sha: str
    git_status: Literal["committed", "not_committed_local_edits", "not_a_repo", "failed"]
    git_commit: str | None


class StaleTwinFile(Exception): ...   # file changed since read → API 409 code "stale"


def write(root: Path, w: TwinWrite) -> TwinWriteResult: ...
```

  Steps inside `write()`: resolve the path and refuse anything outside `root` → read the current bytes, normalise CRLF→LF, compare the sha with `base_sha` (mismatch → `StaleTwinFile`) → write `<file>.twin-tmp` → `os.replace` with 3 retries at 0.2 s, 0.6 s, 1.5 s on `PermissionError` (OneDrive locks) → git step → return.

- **Git step (PL-D5 = commit per change):** `git -C <root> status --porcelain -- <rel_path>` *before* writing. If the file already had uncommitted edits, skip the commit and return `not_committed_local_edits`. Otherwise, after writing: `git -C <root> add -- <rel_path>` and `git -C <root> commit -m "twin(app): <summary>" --author "twin app <twin-app@localhost>" -- <rel_path>`. A non-zero exit returns `failed` (the file is still written). `git` runs with a 20 s timeout and `CREATE_NO_WINDOW`.
- The caller records a `twin_changes` row (§3) with the result.
