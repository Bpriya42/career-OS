"""Payload files and the llm_calls row shape (TP ADR-0029). The Llm client (WP A5) is the only caller."""

import gzip
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from career_os.obs.redact import redact


def new_run_uid() -> str:
    return uuid.uuid4().hex


def write_payload(data_dir: Path, call_uid: str, payload: dict) -> str:
    """Write data/traces/YYYY/MM/DD/<call_uid>.json.gz; return the path relative to data_dir."""
    now = datetime.now(UTC)
    rel = Path("traces", f"{now:%Y}", f"{now:%m}", f"{now:%d}", f"{call_uid}.json.gz")
    path = data_dir / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(redact(payload), f, ensure_ascii=False, default=str)
    return rel.as_posix()


def read_payload(data_dir: Path, rel: str | None) -> dict | None:
    if not rel:
        return None
    path = (data_dir / rel).resolve()
    if data_dir.resolve() not in path.parents or not path.is_file():
        return None
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


@dataclass(frozen=True)
class LlmCallRow:
    call_uid: str
    run_id: int | None
    run_uid: str | None
    provider: str
    model: str
    effort: str | None
    settings_group: str | None
    prompt_id: str
    prompt_version: str
    prompt_hash: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    web_searches: int
    cost_usd: float
    latency_ms: int | None
    status: str
    error: str | None
    retries: int
    stop_reason: str | None
    subject_type: str | None
    subject_id: int | None
    twin_hashes: str | None  # JSON
    payload_path: str | None
    at: str
