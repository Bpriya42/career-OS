"""Retention purge for payload files, log files and pipeline events (TP ADR-0034)."""

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

from career_os.db.repos.obs import ObsRepo

DEFAULTS = {
    "obs.payloadRetentionDays": 90,
    "obs.logRetentionDays": 30,
    "obs.eventsRetentionDays": 180,
    "obs.maxDiskMb": 500,
}
LOG_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})(\.\d+)?\.jsonl$")


def _num(settings: dict[str, str], key: str) -> int:
    try:
        return int(settings[key])
    except (KeyError, TypeError, ValueError):
        return DEFAULTS[key]


def _unlink(path: Path) -> bool:
    try:
        path.unlink()
        return True
    except OSError:
        return False


def purge(data_dir: Path, src, settings: dict[str, str], now: datetime | None = None) -> dict[str, int]:
    """Delete expired payload files, log files and pipeline_events; then enforce obs.maxDiskMb on
    data/traces + data/logs (oldest files first).
    Returns counts {"payloads":…, "logs":…, "events":…, "capped":…}."""
    now = now or datetime.now(UTC)
    repo = ObsRepo(src)
    counts = {"payloads": 0, "logs": 0, "events": 0, "capped": 0}

    # Payload files older than the retention window (by llm_calls.at).
    cutoff = (now - timedelta(days=_num(settings, "obs.payloadRetentionDays"))).isoformat()
    expired = repo.payload_paths_before(cutoff)
    root = data_dir.resolve()
    for _, rel in expired:
        path = (data_dir / rel).resolve()
        if root in path.parents and path.is_file() and _unlink(path):
            counts["payloads"] += 1
    repo.clear_payload_path([i for i, _ in expired])

    # Log files whose date prefix is older than the retention window.
    log_cutoff = (now.astimezone() - timedelta(days=_num(settings, "obs.logRetentionDays"))).date()
    logs = data_dir / "logs"
    if logs.is_dir():
        for p in logs.iterdir():
            m = LOG_NAME.match(p.name)
            if m and datetime.strptime(m.group(1), "%Y-%m-%d").date() < log_cutoff and _unlink(p):
                counts["logs"] += 1

    # Pipeline events.
    events_cutoff = (now - timedelta(days=_num(settings, "obs.eventsRetentionDays"))).isoformat()
    counts["events"] = repo.purge_events(events_cutoff)

    # Disk cap on traces + logs, oldest files first.
    cap = _num(settings, "obs.maxDiskMb") * 1024 * 1024
    files = [
        (p.stat().st_mtime, p.stat().st_size, p)
        for sub in ("traces", "logs")
        for p in (data_dir / sub).rglob("*")
        if p.is_file()
    ]
    total = sum(size for _, size, _ in files)
    deleted_traces: set[str] = set()
    for _, size, p in sorted(files, key=lambda f: (f[0], str(f[2]))):
        if total <= cap:
            break
        if _unlink(p):
            total -= size
            counts["capped"] += 1
            if "traces" in p.relative_to(data_dir).parts[:1]:
                deleted_traces.add(p.relative_to(data_dir).as_posix())
    if deleted_traces:
        repo.clear_payload_path([i for i, rel in repo.payload_paths() if rel in deleted_traces])
    return counts
