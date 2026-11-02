import re
from urllib.parse import parse_qsl, urlencode, urlsplit

# gh_src and lever-* are the trackers Greenhouse and Lever append to shared links (plan §7.11).
TRACKING = re.compile(r"^(utm_|ref|trk|refId|trackingId|src|gh_src|lever-)", re.IGNORECASE)


def norm_url(u: str | None) -> str:
    if not u:
        return ""
    p = urlsplit(u)
    host = p.netloc.lower().removeprefix("www.")
    path = p.path.rstrip("/")
    m = re.search(r"currentJobId=(\d+)", p.query)
    if "linkedin.com" in host and m:
        return f"linkedin.com/jobs/view/{m.group(1)}"
    query = urlencode([(k, v) for k, v in parse_qsl(p.query) if not TRACKING.match(k)])
    return f"{host}{path}{'?' + query if query else ''}".lower()


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def company_key(company: str) -> str:
    """Company match for "Also at {company}" (D12) and contacts by company (§9.5)."""
    return _norm(company)


def dup_key(company: str, title: str, location: str) -> str:
    return f"{_norm(company)}|{_norm(title)}|{_norm(location)}"
