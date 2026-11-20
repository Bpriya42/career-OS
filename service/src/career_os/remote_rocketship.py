"""Remote Rocketship as a second scan source: the saved remote-jobs-finder search, run on every scan.

The API key and the saved search live where the remote-jobs-finder skill keeps them
(`~/.config/remoterocketship/api-key` and `preferences.json` → `lastQueryFilters`), so a search refined in
chat is the search the Scan button runs. `REMOTE_ROCKETSHIP_API_KEY` overrides the key file and
`REMOTE_ROCKETSHIP_CONFIG_DIR` the folder. The key is never logged or returned.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

from career_os.bridge.ingest import ExternalPosting

API_URL = "https://www.remoterocketship.com/api/openclaw/jobs/"
PORTAL = "remoterocketship"
MAX_PAGES = 2  # 100 postings a scan; two scans a day stays far below the 3,000-postings daily quota
PER_PAGE = 50
TIMEOUT_S = 30

Post = Callable[[dict[str, Any], str], dict[str, Any]]


class RemoteRocketshipError(Exception):
    """A plain sentence the scan records; it never contains the key."""


def config_dir() -> Path:
    override = os.environ.get("REMOTE_ROCKETSHIP_CONFIG_DIR", "").strip()
    return Path(override) if override else Path.home() / ".config" / "remoterocketship"


def api_key() -> str | None:
    env = os.environ.get("REMOTE_ROCKETSHIP_API_KEY", "").strip()
    if env:
        return env
    try:
        text = (config_dir() / "api-key").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return text.split()[0] if text else None


def saved_filters() -> dict[str, Any] | None:
    """`lastQueryFilters` from preferences.json, or None when there is no saved search."""
    try:
        data = json.loads((config_dir() / "preferences.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    filters = data.get("lastQueryFilters") if isinstance(data, dict) else None
    return filters if isinstance(filters, dict) and filters else None


def location_text(job: dict[str, Any], filters: dict[str, Any]) -> str:
    """The job's own location when the API gives one; otherwise the searched locations (the API only returns
    postings that hire there), so triage can read it."""
    own = str(job.get("location") or "").strip()
    if own:
        return own
    places = [str(x) for x in filters.get("locationFilters") or [] if str(x).strip()]
    return f"Remote ({', '.join(places)})" if places else "Remote"


def parse(payload: dict[str, Any], filters: dict[str, Any]) -> list[ExternalPosting]:
    out: list[ExternalPosting] = []
    for job in payload.get("jobOpenings") or []:
        url = str(job.get("url") or "").strip()
        title = str(job.get("roleTitle") or "").strip()
        company = str((job.get("company") or {}).get("name") or "").strip()
        if not (url and title and company):
            continue
        out.append(
            ExternalPosting(
                url=url,
                title=title,
                company=company,
                location=location_text(job, filters),
                portal=PORTAL,
                posted_at=str(job.get("created_at") or "") or None,
                listing_key=f"rr:{job['id']}" if job.get("id") is not None else None,
            )
        )
    return out


def _post(body: dict[str, Any], key: str) -> dict[str, Any]:
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "career-os",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RemoteRocketshipError(_http_text(e.code)) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise RemoteRocketshipError("Remote Rocketship did not respond.") from None
    except ValueError:
        raise RemoteRocketshipError("Remote Rocketship sent a reply that could not be read.") from None


def _http_text(code: int) -> str:
    return {
        401: "Remote Rocketship refused the API key. Generate a new key and save it again.",
        403: "Your Remote Rocketship membership is not active.",
        429: "Remote Rocketship's daily limit is used up; it resets tomorrow.",
    }.get(code, f"Remote Rocketship returned an error (HTTP {code}).")


def fetch(
    key: str, filters: dict[str, Any], *, post: Post = _post, max_pages: int = MAX_PAGES
) -> list[ExternalPosting]:
    postings: list[ExternalPosting] = []
    for page in range(1, max_pages + 1):
        body = {
            "filters": {**filters, "page": page, "itemsPerPage": PER_PAGE},
            "includeJobDescription": False,
        }
        data = post(body, key)
        postings.extend(parse(data, filters))
        if not (data.get("pagination") or {}).get("hasNextPage"):
            break
    return postings
