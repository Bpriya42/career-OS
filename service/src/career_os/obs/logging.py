"""JSONL file logging (TP ADR-0027). configure() is called once by create_app (wired in WP A4)."""

import json
import logging
import os
from datetime import UTC, datetime
from pathlib import Path

from career_os.obs.redact import add_secret, redact

_configured = False
_handler: logging.Handler | None = None
EXTRA_KEYS = ("event", "run_uid", "job_id", "task_id", "duration_ms", "subject_type", "subject_id", "detail")


class JsonlHandler(logging.Handler):
    def __init__(self, folder: Path, max_mb: int = 20):
        super().__init__()
        self.folder, self.max_bytes = folder, max_mb * 1024 * 1024
        folder.mkdir(parents=True, exist_ok=True)

    def _path(self) -> Path:
        day = datetime.now().astimezone().strftime("%Y-%m-%d")
        p, n = self.folder / f"{day}.jsonl", 0
        while p.exists() and p.stat().st_size >= self.max_bytes:
            n += 1
            p = self.folder / f"{day}.{n}.jsonl"
        return p

    def emit(self, record: logging.LogRecord) -> None:
        try:
            row = {
                "ts": datetime.fromtimestamp(record.created, UTC).isoformat(),
                "level": record.levelname,
                "logger": record.name,
                "msg": record.getMessage(),
            }
            for k in EXTRA_KEYS:
                if hasattr(record, k):
                    row[k] = getattr(record, k)
            if record.exc_info:
                row["error"] = f"{record.exc_info[0].__name__}: {record.exc_info[1]}"
            line = json.dumps(redact(row), ensure_ascii=False, default=str)
            with self._path().open("a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:  # logging must never break the app
            self.handleError(record)


def configure(data_dir: Path, token: str, max_mb: int = 20) -> None:
    global _configured, _handler
    add_secret(token)
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "SERVICE_TOKEN"):
        add_secret(os.environ.get(k))
    if _configured:
        return
    root = logging.getLogger("career_os")
    root.setLevel(logging.INFO)
    _handler = JsonlHandler(data_dir / "logs", max_mb)
    root.addHandler(_handler)
    _configured = True


def reset_for_tests() -> None:
    """Remove the handler and clear the configured flag so a test can configure into its own folder."""
    global _configured, _handler
    if _handler is not None:
        logging.getLogger("career_os").removeHandler(_handler)
        _handler.close()
    _handler = None
    _configured = False
