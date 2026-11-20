"""Ingest career-ops scan-history rows into scan_results (TP §4.5, §4.20.4; WP B4)."""

from __future__ import annotations

import dataclasses
import json
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING, Any

from career_os.bridge import readers
from career_os.db.repos.scans import ScansRepo
from career_os.domain.dedupe import company_key, norm_url
from career_os.domain.reposts import repost_counts
from career_os.domain.settings import SCAN_DEFAULTS
from career_os.domain.triage import TriageSettings, triage
from career_os.obs import decisions
from career_os.rules import rule_ref
from career_os.worker import hooks

if TYPE_CHECKING:
    from career_os.bridge.paths import RootPaths
    from career_os.rules import Rules

STRETCH_YEARS = 1  # career-ops experience_filter default: a JD minimum up to years + 1 is in band
_YRS = re.compile(r"^\s*(\d+)")


def triage_settings(settings: dict[str, str]) -> TriageSettings:
    def lst(key: str) -> tuple[str, ...]:
        try:
            data = json.loads(settings.get(key) or SCAN_DEFAULTS[key])
        except ValueError:
            data = json.loads(SCAN_DEFAULTS[key])
        return tuple(str(x) for x in data) if isinstance(data, list) else ()

    return TriageSettings(
        titles_exclude=lst("scan.titlesExclude"),
        locations=lst("scan.locations"),
        above_band=settings.get("scan.aboveBand") or "label",
    )


def pipeline_years(text: str) -> dict[str, str]:
    """url_norm → the `yrs:` label career-ops writes on each Pending line of pipeline.md (live finding:
    this is the only place the experience verdict appears in label mode)."""
    out: dict[str, str] = {}
    for line in text.replace("\r\n", "\n").split("\n"):
        if not line.startswith("- ["):
            continue
        parts = [p.strip() for p in line.split(" | ")]
        url = parts[0].split("] ", 1)[-1].strip()
        for seg in parts[1:]:
            if seg.startswith("yrs:"):
                out[norm_url(url)] = seg[4:].strip()
    return out


def above_band(label: str | None, years: str) -> bool:
    if not label or not years.strip():
        return False
    m = _YRS.match(label)
    return bool(m) and int(m[1]) > int(years) + STRETCH_YEARS


def _posted(text: str) -> datetime | None:
    try:
        d = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def _float(text: str) -> float | None:
    try:
        return float(text)
    except ValueError:
        return None


def ingest_new_history_rows(
    src,
    paths: RootPaths,
    rules: Rules,
    settings: dict[str, str],
    *,
    scan_run_id: int | None,
    source_label: str,
) -> list[int]:
    """Read scan-history.tsv from the stored cursor, insert new scan_results (triaged), advance the cursor,
    call worker.hooks.after_scan, return the new scan_results ids.

    `source_label` names where the rows came from ("Company board", "LinkedIn alert"); it is derived again at
    read time from `portal`, so it is not stored."""
    repo = ScansRepo(src)
    try:
        cursor = int(settings.get("bridge.scanHistoryOffset") or 0)
    except ValueError:
        cursor = 0
    history, new_offset = readers.read_scan_history(paths.scan_history, cursor)
    if not history:
        repo.insert_results([], new_offset)
        return []
    everything, _ = readers.read_scan_history(paths.scan_history, 0)
    reposts = repost_counts(everything, date.today())
    yrs = pipeline_years(paths.pipeline.read_text(encoding="utf-8")) if paths.pipeline.exists() else {}
    years_setting = settings.get("scan.yearsOfExperience", "")
    ts = triage_settings(settings)
    ref = rule_ref(rules, "lanes.json")
    known = repo.known_url_norms()
    company_ids = repo.company_ids_by_norm()
    now = datetime.now(UTC)

    rows: list[dict[str, Any]] = []
    decisions_by_url: dict[str, Any] = {}
    for h in history:
        url_norm = norm_url(h.url)
        if not url_norm or url_norm in known:
            continue
        known.add(url_norm)
        label = yrs.get(url_norm)
        over = above_band(label, years_setting) or h.status == "skipped_experience"
        posted = _posted(h.posted_at)
        if h.status == "added":
            group, _reason, decision = triage(
                h.title, h.location, posted, now, ts, rules.lanes, rules.gates, ref, above_band=over
            )
            decisions_by_url[url_norm] = decision
        else:
            group = "filtered"
        rows.append(
            {
                "scan_run_id": scan_run_id,
                "url": h.url,
                "url_norm": url_norm,
                "listing_key": h.listing_key or None,
                "fingerprint": h.fingerprint or None,
                "title": h.title,
                "company": h.company,
                "company_id": company_ids.get(company_key(h.normalized_company or h.company))
                or company_ids.get(company_key(h.company)),
                "location": h.location,
                "portal": h.portal,
                "posted_at": h.posted_at or None,
                "first_seen": h.first_seen,
                "trust_score": _float(h.trust_score),
                "trust_flags": h.trust_flags or None,
                "co_status": h.status or "added",
                "triage_group": group,
                "signals": {
                    "warmCount": 0,
                    "repostCount": reposts.get(h.url, 0),
                    "aboveBand": over,
                    "triggerContactIds": [],
                },
            }
        )
    ids = repo.insert_results(rows, new_offset)
    _record_decisions(src, repo, rows, decisions_by_url)
    hooks.after_scan(src, ids)
    return ids


def _record_decisions(src, repo: ScansRepo, rows: list[dict[str, Any]], by_url: dict[str, Any]) -> None:
    for r in rows:
        decision = by_url.get(r["url_norm"])
        if decision is not None and r.get("_id"):
            did = decisions.record(src, dataclasses.replace(decision, subject_id=r["_id"]), dedup_hours=0)
            repo.set_decision(r["_id"], did)


@dataclass(frozen=True)
class ExternalPosting:
    """A posting from a source outside career-ops (Remote Rocketship), already filtered by that source."""

    url: str
    title: str
    company: str
    location: str
    portal: str
    posted_at: str | None = None
    listing_key: str | None = None


def ingest_external_postings(
    src,
    rules: Rules,
    settings: dict[str, str],
    postings: list[ExternalPosting],
    *,
    scan_run_id: int | None,
) -> tuple[list[int], int]:
    """Triage and store postings that did not come through scan-history.tsv (the history cursor is not
    touched). Returns (new scan_results ids, postings already known)."""
    repo = ScansRepo(src)
    ts = triage_settings(settings)
    ref = rule_ref(rules, "lanes.json")
    known = repo.known_url_norms()
    company_ids = repo.company_ids_by_norm()
    now = datetime.now(UTC)
    today = date.today().isoformat()
    rows: list[dict[str, Any]] = []
    decisions_by_url: dict[str, Any] = {}
    duplicates = 0
    for p in postings:
        url_norm = norm_url(p.url)
        if not url_norm:
            continue
        if url_norm in known:
            duplicates += 1
            continue
        known.add(url_norm)
        posted = _posted(p.posted_at or "")
        group, _reason, decision = triage(p.title, p.location, posted, now, ts, rules.lanes, rules.gates, ref)
        decisions_by_url[url_norm] = decision
        rows.append(
            {
                "scan_run_id": scan_run_id,
                "url": p.url,
                "url_norm": url_norm,
                "listing_key": p.listing_key,
                "fingerprint": None,
                "title": p.title,
                "company": p.company,
                "company_id": company_ids.get(company_key(p.company)),
                "location": p.location,
                "portal": p.portal,
                "posted_at": p.posted_at,
                "first_seen": today,
                "trust_score": None,
                "trust_flags": None,
                "co_status": "added",
                "triage_group": group,
                "signals": {"warmCount": 0, "repostCount": 0, "aboveBand": False, "triggerContactIds": []},
            }
        )
    ids = repo.insert_results(rows, None)
    _record_decisions(src, repo, rows, decisions_by_url)
    hooks.after_scan(src, ids)
    return ids, duplicates
