"""Artifact versions (plan §8, ADR 0003): the four files in `{stem}/` are always the current version; older
versions live in `{stem}/.versions/`, and each artifact row's path follows its file."""

import hashlib
import os
from datetime import UTC, datetime
from pathlib import Path

RESUME_KINDS = ("tex", "pdf", "scorecard")
ALL_KINDS = ("kit", "tex", "pdf", "scorecard")


def versioned_name(name: str, version: int) -> str:
    """`X_Resume.tex` → `X_Resume.v1.tex`; `X_Resume_scorecard.md` → `X_Resume.v1_scorecard.md`."""
    for suffix in ("_scorecard.md", ".tex", ".pdf", ".md"):
        if name.endswith(suffix):
            return f"{name[: -len(suffix)]}.v{version}{suffix}"
    return f"{name}.v{version}"


def archive_current(cfg, repo, job_id: int, kinds: tuple[str, ...]) -> None:
    """Move the current file of each kind into `.versions/`; its artifact row follows it."""
    current = repo.current_artifacts(job_id)
    for kind in kinds:
        a = current.get(kind)
        if a is None:
            continue
        src = cfg.data_dir / a["path"]
        if src.parent.name == ".versions" or not src.is_file():
            continue  # already archived (or gone): nothing on disk is the current version any more
        dest = src.parent / ".versions" / versioned_name(src.name, a["version"])
        dest.parent.mkdir(exist_ok=True)
        os.replace(src, dest)
        repo.set_artifact_path(job_id, kind, a["version"], dest.relative_to(cfg.data_dir).as_posix())


def record(cfg, repo, job_id: int, kind: str, path: Path, origin: str) -> int:
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    rel = path.relative_to(cfg.data_dir).as_posix()
    return repo.add_artifact(job_id, kind, rel, origin, sha, datetime.now(UTC).isoformat())
