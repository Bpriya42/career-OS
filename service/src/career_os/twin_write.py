"""The only writer of the Twin folder (TP ADR-0022): atomic replace, OneDrive-lock retries, git commit."""

from __future__ import annotations

import difflib
import hashlib
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from career_os.db.repos.twin import TwinRepo
from career_os.obs import events
from career_os.twin_paths import resolve

RETRY_DELAYS = (0.2, 0.6, 1.5)  # seconds between os.replace attempts (OneDrive locks)
GIT_TIMEOUT = 20


@dataclass(frozen=True)
class TwinWrite:
    rel_path: str  # Twin-relative, forward slashes
    new_text: str
    base_sha: str | None  # sha256 of the text the caller read; None for a new file
    source: Literal["contest", "edit", "answer_bank", "interview"]
    summary: str  # commit message tail, e.g. "add fact to Experience > Deloitte"
    section: str | None = None
    job_id: int | None = None


@dataclass(frozen=True)
class TwinWriteResult:
    after_sha: str
    git_status: Literal["committed", "not_committed_local_edits", "not_a_repo", "failed"]
    git_commit: str | None


class StaleTwinFile(Exception):
    """The file changed since the caller read it (API 409, code "stale")."""


def _sha(text: str | None) -> str | None:
    return None if text is None else hashlib.sha256(text.encode("utf-8")).hexdigest()


def _read_or_none(path: Path) -> str | None:
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def _diff(before: str, after: str) -> str:
    return "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), "before", "after"))


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        timeout=GIT_TIMEOUT,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def is_git_repo(root: Path, timeout: int = GIT_TIMEOUT) -> bool:
    try:
        r = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0 and r.stdout.strip() == "true"


def _replace(tmp: Path, target: Path) -> None:
    for i in range(len(RETRY_DELAYS) + 1):
        try:
            os.replace(tmp, target)
            return
        except PermissionError:
            if i == len(RETRY_DELAYS):
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(RETRY_DELAYS[i])


def write(root: Path, w: TwinWrite, *, commit: bool = True) -> TwinWriteResult:
    target = resolve(root, w.rel_path)
    current = _read_or_none(target)
    if _sha(current) != w.base_sha:
        raise StaleTwinFile(f"{w.rel_path} changed since it was read")

    git_status = "not_a_repo"
    git_commit: str | None = None
    use_git = commit and is_git_repo(root)
    dirty = False
    if use_git:
        try:
            dirty = bool(_git(root, "status", "--porcelain", "--", w.rel_path).stdout.strip())
        except (OSError, subprocess.TimeoutExpired):
            use_git, git_status = False, "failed"

    text = w.new_text.replace("\r\n", "\n")
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".twin-tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    _replace(tmp, target)
    after = _sha(text)

    if use_git:
        if dirty:
            git_status = "not_committed_local_edits"
        else:
            try:
                add = _git(root, "add", "--", w.rel_path)
                done = _git(
                    root,
                    "commit",
                    "-m",
                    f"twin(app): {w.summary}",
                    "--author",
                    "twin app <twin-app@localhost>",
                    "--",
                    w.rel_path,
                )
                if add.returncode == 0 and done.returncode == 0:
                    git_status = "committed"
                    git_commit = _git(root, "rev-parse", "HEAD").stdout.strip() or None
                else:
                    git_status = "failed"
            except (OSError, subprocess.TimeoutExpired):
                git_status = "failed"
    return TwinWriteResult(after_sha=after, git_status=git_status, git_commit=git_commit)  # type: ignore[arg-type]


def write_and_log(src, root: Path, w: TwinWrite, *, commit: bool) -> tuple[TwinWriteResult, int]:
    subject = "job" if w.job_id else None
    with events.span(src, "twin", "write", subject_type=subject, subject_id=w.job_id) as h:
        before = _read_or_none(resolve(root, w.rel_path))
        result = write(root, w, commit=commit)
        change_id = TwinRepo(src).insert_change(
            path=w.rel_path,
            source=w.source,
            section=w.section,
            summary=w.summary,
            before_sha=_sha(before),
            after_sha=result.after_sha,
            diff=_diff(before or "", w.new_text.replace("\r\n", "\n")),
            job_id=w.job_id,
            git_commit=result.git_commit,
            git_status=result.git_status,
        )
        h.detail.update(path=w.rel_path, git=result.git_status)
    return result, change_id
