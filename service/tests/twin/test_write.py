import hashlib
import os
import subprocess
from pathlib import Path

import pytest

from career_os import twin_write
from career_os.db.repos.twin import TwinRepo
from career_os.twin_write import StaleTwinFile, TwinWrite, write, write_and_log

REL = "02_Resume_System/Master_Resume.md"


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def tw(new_text: str, base: str | None, rel: str = REL, **kw) -> TwinWrite:
    return TwinWrite(
        rel_path=rel, new_text=new_text, base_sha=base, source="edit", summary="test change", **kw
    )


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


@pytest.fixture
def root(tmp_path: Path) -> Path:
    r = tmp_path / "twin_w"
    (r / "02_Resume_System").mkdir(parents=True)
    (r / REL).write_text("old\n", encoding="utf-8", newline="\n")
    return r


@pytest.fixture
def git_root(root: Path) -> Path:
    git(root, "init", "-q")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "tester")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init")
    return root


def test_stale_base_sha_is_refused(root: Path) -> None:
    with pytest.raises(StaleTwinFile):
        write(root, tw("new\n", sha("something else\n")), commit=False)
    assert (root / REL).read_text(encoding="utf-8") == "old\n"


def test_new_file_and_crlf_normalised(root: Path) -> None:
    rel = "10_twin_app/Answer_Bank.md"
    res = write(root, tw("a\r\nb\r\n", None, rel), commit=False)
    assert (root / rel).read_bytes() == b"a\nb\n"
    assert res.after_sha == sha("a\nb\n")
    assert res.git_status == "not_a_repo" and res.git_commit is None
    assert not list(root.rglob("*.twin-tmp"))


def test_existing_file_with_crlf_source_matches_base_sha(root: Path) -> None:
    (root / REL).write_bytes(b"old\r\n")
    write(root, tw("new\n", sha("old\n")), commit=False)
    assert (root / REL).read_text(encoding="utf-8") == "new\n"


def test_outside_root_is_refused(root: Path) -> None:
    with pytest.raises(ValueError):
        write(root, tw("x", None, "../evil.md"), commit=False)


def test_permission_error_retried(root: Path, monkeypatch) -> None:
    real, calls = os.replace, []

    def flaky(src, dst):
        calls.append(1)
        if len(calls) < 3:
            raise PermissionError("locked")
        real(src, dst)

    monkeypatch.setattr(twin_write.os, "replace", flaky)
    monkeypatch.setattr(twin_write.time, "sleep", lambda s: None)
    write(root, tw("new\n", sha("old\n")), commit=False)
    assert len(calls) == 3
    assert (root / REL).read_text(encoding="utf-8") == "new\n"


def test_permission_error_gives_up_after_retries(root: Path, monkeypatch) -> None:
    def locked(src, dst):
        raise PermissionError("locked")

    monkeypatch.setattr(twin_write.os, "replace", locked)
    monkeypatch.setattr(twin_write.time, "sleep", lambda s: None)
    with pytest.raises(PermissionError):
        write(root, tw("new\n", sha("old\n")), commit=False)
    assert (root / REL).read_text(encoding="utf-8") == "old\n"
    assert not list(root.rglob("*.twin-tmp"))


def test_git_commit_per_change(git_root: Path) -> None:
    res = write(git_root, tw("new\n", sha("old\n"), section="Experience"), commit=True)
    assert res.git_status == "committed"
    assert res.git_commit == git(git_root, "rev-parse", "HEAD")
    assert git(git_root, "log", "-1", "--format=%s").startswith("twin(app): ")
    assert "twin app" in git(git_root, "log", "-1", "--format=%an")
    assert git(git_root, "status", "--porcelain") == ""


def test_local_edits_skip_commit_but_write(git_root: Path) -> None:
    (git_root / REL).write_text("hand edit\n", encoding="utf-8", newline="\n")
    head = git(git_root, "rev-parse", "HEAD")
    res = write(git_root, tw("new\n", sha("hand edit\n")), commit=True)
    assert res.git_status == "not_committed_local_edits" and res.git_commit is None
    assert (git_root / REL).read_text(encoding="utf-8") == "new\n"
    assert git(git_root, "rev-parse", "HEAD") == head


def test_commit_false_does_not_touch_git(git_root: Path) -> None:
    head = git(git_root, "rev-parse", "HEAD")
    res = write(git_root, tw("new\n", sha("old\n")), commit=False)
    assert res.git_status == "not_a_repo" and git(git_root, "rev-parse", "HEAD") == head


def test_non_repo_folder(root: Path) -> None:
    assert write(root, tw("new\n", sha("old\n")), commit=True).git_status == "not_a_repo"


def test_write_and_log_inserts_change_and_event(cfg, repo, root: Path) -> None:
    result, change_id = write_and_log(repo, root, tw("new\n", sha("old\n"), section="S"), commit=False)
    row = TwinRepo(repo).changes_for(REL, 5)[0]
    assert row["id"] == change_id
    assert row["before_sha"] == sha("old\n") and row["after_sha"] == result.after_sha
    assert row["git_status"] == "not_a_repo" and row["source"] == "edit" and row["section"] == "S"
    assert "-old" in row["diff"] and "+new" in row["diff"]
    assert TwinRepo(repo).recent(1)[0]["id"] == change_id
    from career_os.db.connection import connect

    with connect(repo.db_path) as conn:
        ev = conn.execute(
            "SELECT status, detail FROM pipeline_events WHERE source = 'twin' AND kind = 'write' ORDER BY id"
        ).fetchall()
    assert [e["status"] for e in ev] == ["started", "ok"]
    assert REL in ev[1]["detail"]
