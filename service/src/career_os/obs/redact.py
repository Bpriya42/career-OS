"""Secret redaction (TP ADR-0034). Applied to logs, event details, trace payloads and stored errors."""

import re
from typing import Any

SECRET_KEY = re.compile(r"(key|token|secret|password|authorization|cookie)", re.I)
SECRET_VAL = [
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{10,}"),
    re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._\-]{8,}", re.I),
]
_literals: set[str] = set()
MASK = "[redacted]"


def add_secret(value: str | None) -> None:
    """Register a literal secret (service token, API keys from the environment). Ignores values < 8 chars."""
    if value and len(value) >= 8:
        _literals.add(value)


def redact(value: Any) -> Any:
    if isinstance(value, str):
        for lit in _literals:
            value = value.replace(lit, MASK)
        for rx in SECRET_VAL:
            value = rx.sub(MASK, value)
        return value
    if isinstance(value, dict):
        return {
            k: (MASK if isinstance(k, str) and SECRET_KEY.search(k) else redact(v)) for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return type(value)(redact(v) for v in value)
    return value
