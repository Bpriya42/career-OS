"""Script allowlist, argument builders and the high-level bridge functions (TP §4.20.1–4.20.2).

The high-level functions take `paths` first as in TP §4.20.1, plus keyword-only `cfg` and `src` (the event
sink for the runner span) and an optional `task_id`.
"""

import hashlib
import json
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from career_os.bridge import readers
from career_os.bridge.paths import RootPaths


@dataclass(frozen=True)
class Script:
    file: str
    timeout_s: int
    build_args: Callable[..., list[str]]


def _scan_args(*, since_days: int, verify: bool = False, company: str | None = None) -> list[str]:
    args = ["--since", str(since_days)]
    if verify:
        args.append("--verify")
    args += ["--json", "--quiet"]
    if company:
        args += ["--company", company]
    return args


SCRIPTS: dict[str, Script] = {
    "scan": Script("scan.mjs", 900, _scan_args),
    "fetch_jd": Script("fetch-jd.mjs", 30, lambda *, url: [url]),
    "discover_ats": Script("discover-ats.mjs", 300, lambda *, infile: ["--in", infile]),
    # --json (a documented flag) returns {metadata, companies[]}; simpler and safer than parsing YAML.
    "discover_new": Script(
        "discover-new-companies.mjs",
        120,
        lambda *, since=30, limit=40: ["--since", str(since), "--limit", str(limit), "--json"],
    ),
    "company_funded": Script(
        "company-funded.mjs", 300, lambda *, limit=40: ["--json", "--limit", str(limit)]
    ),
    "linkedin_join": Script("linkedin-join.mjs", 120, lambda *, csv: ["--csv", csv, "--portals-only"]),
    "linkedin_import": Script("linkedin-import.mjs", 60, lambda: ["--json"]),
    "liveness": Script("check-liveness.mjs", 600, lambda *, file: ["--no-record", "--file", file]),
    "validate": Script("validate-portals.mjs", 60, lambda *, file="portals.yml": ["--file", file]),
}


def _run(cfg, src, key: str, task_id: int | None, stdin: str | None = None, **kw: Any):
    from career_os.bridge import runner  # local: runner imports SCRIPTS from here

    s = SCRIPTS[key]
    return runner.run(cfg, src, key, s.build_args(**kw), timeout_s=s.timeout_s, stdin=stdin, task_id=task_id)


def _rel(paths: RootPaths, p: Path) -> str:
    return p.relative_to(paths.root).as_posix()


def run_scan(
    paths: RootPaths,
    *,
    cfg,
    src,
    since_days: int,
    verify: bool,
    company: str | None = None,
    task_id: int | None = None,
):
    """Exit 0/2 parse the receipt (ValueError on a bad one); exit 1 or -1 → (result, None)."""
    res = _run(cfg, src, "scan", task_id, since_days=since_days, verify=verify, company=company)
    if res.exit_code not in (0, 2):
        return res, None
    return res, readers.parse_receipt(res.stdout)


def fetch_jd(paths: RootPaths, url: str, *, cfg, src, task_id: int | None = None) -> str | None:
    res = _run(cfg, src, "fetch_jd", task_id, url=url)
    return res.stdout if res.exit_code == 0 and res.stdout.strip() else None


def discover_ats(paths: RootPaths, names: list[str], *, cfg, src, task_id: int | None = None):
    infile = paths.tmp_file("companies", ".yml")
    infile.write_text(json.dumps({"companies": [{"name": n} for n in names]}), encoding="utf-8")
    try:
        res = _run(cfg, src, "discover_ats", task_id, infile=_rel(paths, infile))
        if not res.ok:
            raise RuntimeError(f"discover-ats failed (exit {res.exit_code})")
        return readers.parse_discover_ats(res.stdout)
    finally:
        infile.unlink(missing_ok=True)


def discover_new_companies(paths: RootPaths, *, cfg, src, task_id: int | None = None) -> list[dict[str, Any]]:
    res = _run(cfg, src, "discover_new", task_id)
    if not res.ok:
        raise RuntimeError(f"discover-new-companies failed (exit {res.exit_code})")
    return readers.parse_json_result(res.stdout).get("companies") or []


def company_funded(paths: RootPaths, *, cfg, src, task_id: int | None = None) -> list[dict[str, Any]]:
    res = _run(cfg, src, "company_funded", task_id)
    if not res.ok:
        raise RuntimeError(f"company-funded failed (exit {res.exit_code})")
    data = readers.parse_json_result(res.stdout)
    return data if isinstance(data, list) else [data]


def linkedin_join(paths: RootPaths, csv_path: Path, *, cfg, src, task_id: int | None = None):
    digest = hashlib.sha256(csv_path.read_bytes()).hexdigest()[:12]
    dest = paths.root / "imports" / f"Connections-{digest}.csv"
    if not dest.exists():
        shutil.copyfile(csv_path, dest)
    res = _run(cfg, src, "linkedin_join", task_id, csv=_rel(paths, dest))
    if not res.ok:
        raise RuntimeError(f"linkedin-join failed (exit {res.exit_code})")
    return readers.parse_linkedin_join(res.stdout)


def linkedin_import(paths: RootPaths, alert_text: str, *, cfg, src, task_id: int | None = None):
    res = _run(cfg, src, "linkedin_import", task_id, stdin=alert_text)
    if not res.ok:
        raise RuntimeError(f"linkedin-import failed (exit {res.exit_code})")
    return readers.parse_linkedin_import(res.stdout)


def check_liveness(paths: RootPaths, urls: list[str], *, cfg, src, task_id: int | None = None):
    infile = paths.tmp_file("urls", ".txt")
    infile.write_text("\n".join(urls) + "\n", encoding="utf-8")
    try:
        res = _run(cfg, src, "liveness", task_id, file=_rel(paths, infile))
        return readers.parse_liveness(res.stdout)
    finally:
        infile.unlink(missing_ok=True)
