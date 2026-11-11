"""Readers for what career-ops produces (TP §4.20.4)."""

import json
import re
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

RECEIPT_VERSION = "careerops.scan.receipt@1"
SCAN_HISTORY_COLUMNS = (
    "url",
    "first_seen",
    "portal",
    "title",
    "company",
    "status",
    "location",
    "fingerprint",
    "posted_at",
    "trust_score",
    "trust_flags",
    "normalized_company",
    "requisition_id",
    "language",
    "listing_key",
)
_FORMULA = re.compile(r"^'*[=+\-@]")


@dataclass(frozen=True)
class ScanReceipt:
    version: str
    date: str
    scanned: int
    skipped: int
    found: int
    filtered: int
    duplicates: int
    added: int
    added_urls: list[str]
    errors: list[dict[str, str]]
    unverified_zero: Any
    dry_run: bool


@dataclass(frozen=True)
class ScanHistoryRow:
    url: str
    first_seen: str
    portal: str
    title: str
    company: str
    status: str
    location: str
    fingerprint: str
    posted_at: str
    trust_score: str
    trust_flags: str
    normalized_company: str
    requisition_id: str
    language: str
    listing_key: str


@dataclass(frozen=True)
class PortalHealthRow:
    timestamp: str
    company: str
    status: str


@dataclass(frozen=True)
class LivenessLine:
    url: str
    result: str  # active | expired | uncertain
    via_api: bool
    reason: str


@dataclass(frozen=True)
class DiscoverAtsResult:
    metadata: dict[str, Any]
    resolved: list[dict[str, Any]]
    unresolved: list[dict[str, Any]]
    blacklisted: list[Any]
    pending_entries: list[Any]


@dataclass(frozen=True)
class LinkedinJoinResult:
    targets: list[dict[str, Any]]
    totals: dict[str, Any]
    quality: Any
    filters: Any


@dataclass(frozen=True)
class LinkedinImportResult:
    added: int
    already: int
    found: int
    message: str
    error: str | None
    history_error: str | None


def unescape_cell(cell: str) -> str:
    """Port of career-ops lib/tsv-formula-escape.mjs unescapeFormulaCell."""
    return cell[1:] if cell.startswith("'") and _FORMULA.match(cell[1:]) else cell


def read_scan_history(path: Path, from_line: int = 0) -> tuple[list[ScanHistoryRow], int]:
    """Rows after `from_line` data lines, and the new offset (data lines in the file)."""
    if not path.exists():
        return [], 0
    lines = path.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    start = 1 if lines and lines[0].startswith("url\t") else 0
    data = [ln for ln in lines[start:] if ln.strip()]
    n = len(SCAN_HISTORY_COLUMNS)
    rows = []
    for ln in data[from_line:]:
        cells = [unescape_cell(c) for c in ln.split("\t")]
        cells += [""] * (n - len(cells))
        rows.append(ScanHistoryRow(*cells[:n]))
    return rows, len(data)


def parse_receipt(stdout: str) -> ScanReceipt:
    lines = stdout.strip().splitlines()
    if not lines:
        raise ValueError("career-ops printed no receipt")
    data = json.loads(lines[-1])
    if not isinstance(data, dict) or data.get("version") != RECEIPT_VERSION:
        raise ValueError("career-ops receipt version changed")
    return ScanReceipt(**{f.name: data.get(f.name) for f in fields(ScanReceipt)})


def read_portal_health(path: Path) -> list[PortalHealthRow]:
    """Latest row per company (later lines win)."""
    if not path.exists():
        return []
    latest: dict[str, PortalHealthRow] = {}
    for ln in path.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n"):
        cells = ln.split("\t")
        if len(cells) < 3 or cells[0] == "timestamp":
            continue
        latest[cells[1]] = PortalHealthRow(cells[0], cells[1], cells[2])
    return list(latest.values())


_LIVENESS = re.compile(r"^\S*\s*(active|expired|uncertain)\s+(\(api\)\s+)?(\S+)")


def parse_liveness(stdout: str) -> list[LivenessLine]:
    """`<icon> <result> [(api)] <url>` lines, each followed by an indented reason line."""
    out: list[LivenessLine] = []
    for ln in stdout.replace("\r\n", "\n").split("\n"):
        if ln[:1] in (" ", "\t"):
            if out and ln.strip() and not out[-1].reason:
                last = out[-1]
                out[-1] = LivenessLine(last.url, last.result, last.via_api, ln.strip())
            continue
        m = _LIVENESS.match(ln)
        if m:
            out.append(LivenessLine(url=m[3], result=m[1], via_api=bool(m[2]), reason=""))
    return out


def _json_object(stdout: str) -> dict[str, Any]:
    text = stdout.strip()
    try:
        data = json.loads(text)
    except ValueError:
        data = json.loads(text.splitlines()[-1])  # one-line JSON after stray output
    if not isinstance(data, dict):
        raise ValueError("career-ops printed JSON that is not an object")
    return data


def parse_discover_ats(stdout: str) -> DiscoverAtsResult:
    d = _json_object(stdout)
    return DiscoverAtsResult(
        metadata=d.get("metadata") or {},
        resolved=d.get("resolved") or [],
        unresolved=d.get("unresolved") or [],
        blacklisted=d.get("blacklisted") or [],
        pending_entries=d.get("pendingEntries") or [],
    )


def parse_linkedin_join(stdout: str) -> LinkedinJoinResult:
    d = _json_object(stdout)
    return LinkedinJoinResult(
        targets=d.get("targets") or [],
        totals=d.get("totals") or {},
        quality=d.get("quality"),
        filters=d.get("filters"),
    )


def parse_linkedin_import(stdout: str) -> LinkedinImportResult:
    d = _json_object(stdout)
    return LinkedinImportResult(
        added=int(d.get("added") or 0),
        already=int(d.get("already") or 0),
        found=int(d.get("found") or 0),
        message=str(d.get("message") or ""),
        error=d.get("error"),
        history_error=d.get("historyError"),
    )


def parse_json_result(stdout: str) -> Any:
    """Pretty-printed JSON result (discover-new-companies --json, company-funded --json)."""
    return json.loads(stdout.strip())
