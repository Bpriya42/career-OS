"""LinkedIn URL helpers.

The job-URL parsing is a port of career-ops lib/linkedin-url.mjs @35b7c53
(https://github.com/career-ops-hq/career-ops). `normalize` (profile URLs) is
specific to this project. Pure: no I/O.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, unquote, urlsplit

_HOST = re.compile(r"(^|\.)linkedin\.com$")
_JOB_PATH = re.compile(r"^/(?:jobs/view/(?:.*-)?|comm/jobs/view/)(\d+)/?$")
_PROFILE_PATH = re.compile(r"^/in/([^/]+)/?$")
_DIGITS = re.compile(r"^\d+$")


def _split(url: str):
    try:
        u = urlsplit(url.strip())
        return u, (u.hostname or "").lower()
    except ValueError:
        return None


def linkedin_path_job_id(path: str, query: str) -> str | None:
    m = _JOB_PATH.match(path)
    if m:
        return m.group(1)
    vals = parse_qs(query, keep_blank_values=True).get("currentJobId")
    cur = vals[0] if vals else None
    return cur if cur and _DIGITS.match(cur) else None


def linkedin_job_id(url: str) -> str | None:
    """The numeric job id carried by a LinkedIn posting URL, or None."""
    parts = _split(url)
    if not parts or not _HOST.search(parts[1]):
        return None
    return linkedin_path_job_id(parts[0].path, parts[0].query)


def linkedin_guest_url(job_id: str) -> str:
    return f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}"


def normalize(url: str) -> str | None:
    """https://www.linkedin.com/in/<slug> (lower-case slug, no query, no trailing slash), or None."""
    if not url or not url.strip():
        return None
    candidate = url.strip()
    if "://" not in candidate:
        candidate = "https://" + candidate
    parts = _split(candidate)
    if not parts:
        return None
    u, host = parts
    if not _HOST.search(host) or u.scheme not in ("http", "https"):
        return None
    m = _PROFILE_PATH.match(u.path)
    if not m:
        return None
    slug = unquote(m.group(1)).strip().lower()
    return f"https://www.linkedin.com/in/{slug}" if slug else None
