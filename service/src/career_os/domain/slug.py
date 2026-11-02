import re
from datetime import UTC, datetime


def slug(s: str) -> str:
    return re.sub(r"^_|_$", "", re.sub(r"[^a-zA-Z0-9]+", "_", s or ""))


def yyyymmdd(d: datetime) -> str:
    return d.astimezone(UTC).strftime("%Y%m%d")


def stem_for(d: datetime, company: str, title: str) -> str:
    return f"{yyyymmdd(d)}_{slug(company)}_{slug(title)}"
