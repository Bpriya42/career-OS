"""Smoke runner (implementation plan §6.4).

Starts the fake service on a fresh temp data folder, sets fake secrets in the environment, runs every module in
scripts/smoke/ named `<letter>_*.py` in name order (each defines `check(ctx) -> list[str]`), then the common
observability assertions, and prints SMOKE GREEN or the list of problems.

Usage: uv run --project service python scripts/smoke/run.py     (SMOKE_PORT picks the port; default: a free one)
No phase module ships with this file; each phase's last WP adds one (a_core.py, b_discover.py, ...).
"""

import gzip
import importlib
import json
import os
import pkgutil
import re
import socket
import sqlite3
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import httpx  # noqa: E402

import scripts.smoke as smoke  # noqa: E402

LOCK = REPO / "service/src/career_os/prompts/registry.lock.json"
SMOKE_ANTHROPIC_KEY = "sk-ant-SMOKETEST000000000000"
SMOKE_OPENAI_KEY = "sk-SMOKETEST00000000000000000"
SPAN_END = ("ok", "partial", "failed")
FORBIDDEN_IN_SERVICE = ("smtplib", "sendmail", "linkedin.com/voyager")


@dataclass
class Ctx:
    base: str
    token: str
    data_dir: Path
    db: Path
    started_at: str
    http: httpx.Client | None = None  # base_url=base, Bearer token, 30 s timeout
    repo: Path = REPO
    lock: Path = LOCK
    secrets: tuple[str, ...] = field(default_factory=tuple)  # smoke keys; the token is always added

    def wait_for(self, path: str, pred: Callable[[dict], bool], timeout_s: int = 60) -> dict:
        import time

        assert self.http is not None
        deadline = time.time() + timeout_s
        last: dict = {}
        while time.time() < deadline:
            r = self.http.get(path)
            if r.status_code == 200:
                last = r.json()
                if pred(last):
                    return last
            time.sleep(0.5)
        raise TimeoutError(f"{path} did not reach the expected state within {timeout_s} s")


def smoke_port() -> int:
    if os.environ.get("SMOKE_PORT"):
        return int(os.environ["SMOKE_PORT"])
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _rows(db: Path, sql: str, params: dict | None = None) -> list[sqlite3.Row]:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        return con.execute(sql, params or {}).fetchall()
    finally:
        con.close()


def _leaks(text: str, secrets: Iterable[str]) -> list[str]:
    return [s for s in secrets if s and s in text]


def common_observability(ctx: Ctx) -> list[str]:
    """The §6.4 table. Every problem is a plain sentence naming the row or file (never a secret value)."""
    problems: list[str] = []
    secrets = tuple(ctx.secrets) + (ctx.token,)
    since = {"start": ctx.started_at}

    # 1. Every model call traced.
    calls = _rows(
        ctx.db,
        "SELECT id, prompt_id, prompt_version, prompt_hash, run_uid, settings_group, status, latency_ms,"
        " payload_path FROM llm_calls WHERE at >= :start",
        since,
    )
    for r in calls:
        blocked = r["status"] == "cap_blocked"
        for col in ("prompt_id", "prompt_version", "prompt_hash", "run_uid", "settings_group", "status"):
            if r[col] is None:
                problems.append(f"llm_calls {r['id']}: {col} is NULL")
        if not blocked:
            for col in ("latency_ms", "payload_path"):
                if r[col] is None:
                    problems.append(f"llm_calls {r['id']}: {col} is NULL")
        if r["prompt_version"] == "legacy":
            problems.append(f"llm_calls {r['id']}: prompt_version is 'legacy'")

    # 2. Prompt versions match the lock.
    lock = json.loads(ctx.lock.read_text(encoding="utf-8")) if ctx.lock.is_file() else {}
    for r in calls:
        pid, ver, h = r["prompt_id"], r["prompt_version"], r["prompt_hash"]
        if pid is None or ver is None:
            continue
        entry = lock.get(pid)
        if entry is None or entry.get("version") != ver:
            problems.append(f"llm_calls {r['id']}: {pid}@{ver} is not in registry.lock.json")
        elif h != entry.get("hash"):
            problems.append(f"llm_calls {r['id']}: prompt_hash for {pid}@{ver} differs from the lock")

    # 3. prompt_versions populated.
    known = {
        (r["prompt_id"], r["version"])
        for r in _rows(ctx.db, "SELECT prompt_id, version FROM prompt_versions")
    }
    for pid, ver in sorted({(r["prompt_id"], r["prompt_version"]) for r in calls if r["prompt_id"]}):
        if (pid, ver) not in known:
            problems.append(f"prompt_versions: {pid}@{ver} was used but has no row")

    # 4. Payload files exist and are redacted.
    for r in calls:
        rel = r["payload_path"]
        if rel is None:
            continue
        path = ctx.data_dir / rel
        if not path.is_file():
            problems.append(f"llm_calls {r['id']}: payload file is missing")
            continue
        try:
            with gzip.open(path, "rt", encoding="utf-8") as f:
                body = f.read()
        except (OSError, EOFError):
            problems.append(f"llm_calls {r['id']}: payload file is not readable gzip")
            continue
        if _leaks(body, secrets):
            problems.append(f"llm_calls {r['id']}: a secret appears in its payload file")

    # 5. Decisions carry a rule version.
    for r in _rows(ctx.db, "SELECT id, kind, rule_ref FROM decision_log WHERE at >= :start", since):
        if "@" not in (r["rule_ref"] or ""):
            problems.append(f"decision_log {r['id']} ({r['kind']}): rule_ref has no '@' version")

    # 6. Feedback links resolve.
    for r in _rows(
        ctx.db,
        "SELECT f.id, f.kind FROM feedback_events f WHERE f.at >= :start AND f.llm_call_id IS NOT NULL"
        " AND NOT EXISTS (SELECT 1 FROM llm_calls c WHERE c.id = f.llm_call_id)",
        since,
    ):
        problems.append(f"feedback_events {r['id']} ({r['kind']}): llm_call_id does not exist")
    for r in _rows(
        ctx.db,
        "SELECT f.id, f.kind FROM feedback_events f WHERE f.at >= :start AND f.decision_id IS NOT NULL"
        " AND NOT EXISTS (SELECT 1 FROM decision_log d WHERE d.id = f.decision_id)",
        since,
    ):
        problems.append(f"feedback_events {r['id']} ({r['kind']}): decision_id does not exist")

    # 7. Spans close.
    open_spans: dict[tuple, int] = {}
    for r in _rows(
        ctx.db,
        "SELECT source, kind, subject_id, task_id, status FROM pipeline_events WHERE at >= :start ORDER BY id",
        since,
    ):
        key = (r["source"], r["kind"], r["subject_id"], r["task_id"])
        if r["status"] == "started":
            open_spans[key] = open_spans.get(key, 0) + 1
        elif r["status"] in SPAN_END and open_spans.get(key, 0) > 0:
            open_spans[key] -= 1
    for (source, kind, subject_id, task_id), n in sorted(open_spans.items(), key=str):
        if n > 0:
            problems.append(
                f"pipeline_events: {source}.{kind} (subject {subject_id}, task {task_id}) started but never ended"
            )

    # 8. Logs parse and hold no secrets.
    for log_file in sorted((ctx.data_dir / "logs").glob("*.jsonl")):
        for n, line in enumerate(log_file.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                json.loads(line)
            except ValueError:
                problems.append(f"{log_file.name} line {n}: not JSON")
                continue
            if _leaks(line, secrets):
                problems.append(f"{log_file.name} line {n}: a secret appears in the log")

    # 9. Nothing sent.
    problems += _nothing_sent(ctx.repo)
    return problems


def _nothing_sent(repo: Path) -> list[str]:
    problems: list[str] = []
    for path in sorted((repo / "service/src").rglob("*.py")):
        text = path.read_text(encoding="utf-8", errors="replace")
        for needle in FORBIDDEN_IN_SERVICE:
            if needle in text:
                problems.append(f"{path.relative_to(repo).as_posix()}: contains '{needle}'")
    apply_dir = repo / "extension/src/content/apply"
    if apply_dir.is_dir():
        for path in sorted(apply_dir.rglob("*")):
            if not path.is_file() or "submitGuard" in path.name:
                continue
            if ".click()" in path.read_text(encoding="utf-8", errors="replace"):
                problems.append(f"{path.relative_to(repo).as_posix()}: contains '.click()'")
    return problems


def _modules() -> list[str]:
    names = [m.name for m in pkgutil.iter_modules(smoke.__path__) if re.match(r"^[a-z]_", m.name)]
    return sorted(names)


def main() -> int:
    from scripts.run_fake_service import start

    started_at = datetime.now(UTC).isoformat()
    base, token, data_dir, stop = start(
        smoke_port(), {"ANTHROPIC_API_KEY": SMOKE_ANTHROPIC_KEY, "OPENAI_API_KEY": SMOKE_OPENAI_KEY}
    )
    problems: list[str] = []
    try:
        http = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {token}"}, timeout=30)
        ctx = Ctx(
            base=base,
            token=token,
            data_dir=data_dir,
            db=data_dir / "career-os.sqlite",
            started_at=started_at,
            http=http,
            secrets=(SMOKE_ANTHROPIC_KEY, SMOKE_OPENAI_KEY),
        )
        for name in _modules():
            problems += [f"{name}: {p}" for p in importlib.import_module(f"scripts.smoke.{name}").check(ctx)]
        problems += common_observability(ctx)
    finally:
        stop()
    print("SMOKE GREEN" if not problems else "\n".join(["SMOKE FAILED", *problems]))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
