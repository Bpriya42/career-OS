"""Task handlers `scan`, `retry_board`, `retry_all` (TP §4.5, §4.20, ADR-0026; WP B4)."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from career_os import remote_rocketship
from career_os.bridge import ingest, readers, scripts, writers
from career_os.bridge.paths import RootPaths
from career_os.db.repos.scans import ScansRepo
from career_os.obs import events
from career_os.worker.task_handlers import Handler, TaskContext

HEALTHY = {"reachable", "empty"}
FAILING_STATUSES = {"slug_gone", "network", "auth", "server", "unknown", "unverified_zero"}
STATUS_TEXT = {
    "slug_gone": "The job board link no longer works.",
    "network": "The job board did not respond.",
    "auth": "The job board refused the request.",
    "server": "The job board had a server error.",
    "unknown": "The job board returned an error.",
    "unverified_zero": "The job board returned no jobs and could not be checked.",
}


class ScanFailed(Exception):
    """A plain-sentence failure of the scan (the scan_runs row has the details)."""


def _profile_bits(cfg) -> tuple[str, str]:
    try:
        data = json.loads((Path(cfg.profile_dir) / "settings.json").read_text(encoding="utf-8"))
        metros = data.get("targetMetros") or []
        return str(data.get("candidateName") or "Candidate"), str(metros[0] if metros else "United States")
    except (OSError, ValueError):
        return "Candidate", "United States"


def _write_inputs(ctx: TaskContext, paths: RootPaths, settings: dict[str, str], only_failing: bool) -> list:
    """Write portals.yml and profile.yml; returns the company rows that are in this run."""
    rows = ScansRepo(ctx.repo).companies_for_scan()
    companies = [
        writers.CompanyForScan(
            name=r["name"],
            careers_url=r["careers_url"],
            enabled=bool(r["enabled"]) and (r["health"] == "failing" if only_failing else True),
            api_url=r["api_url"],
            provider=r["provider"],
        )
        for r in rows
    ]
    ts = ingest.triage_settings(settings)
    include = json.loads(settings.get("scan.titlesInclude") or "[]")
    lane_titles = [ctx.rules.lanes.lanes[k].label for k in ctx.rules.lanes.order]
    writers.write_portals(
        paths,
        companies,
        writers.ScanSettings(include, list(ts.titles_exclude), list(ts.locations), ts.above_band),
        lane_titles,
    )
    name, location = _profile_bits(ctx.cfg)
    years = settings.get("scan.yearsOfExperience", "").strip()
    writers.write_profile(paths, name, location, int(years) if years else None, lane_titles)
    in_run = {c.name for c in companies if c.enabled and (c.careers_url or "").strip()}
    return [r for r in rows if r["name"] in in_run]


def _update_health(ctx: TaskContext, paths: RootPaths, scanned: list, receipt, started: datetime) -> None:
    repo = ScansRepo(ctx.repo)
    errors = {e.get("company"): str(e.get("error") or "") for e in (receipt.errors or [])}
    fresh: dict[str, str] = {}
    for h in readers.read_portal_health(paths.portal_health):
        try:
            at = datetime.fromisoformat(h.timestamp.replace("Z", "+00:00"))
        except ValueError:
            continue
        if at >= started - timedelta(seconds=60):
            fresh[h.company] = h.status
    now = datetime.now(UTC).isoformat()
    for row in scanned:
        name = row["name"]
        status = fresh.get(name, "")
        if name in errors:
            new, reason = "failing", errors[name] or STATUS_TEXT.get(status, STATUS_TEXT["unknown"])
        elif status in FAILING_STATUSES:
            new, reason = "failing", STATUS_TEXT[status]
        else:
            new, reason = "ok", None
        old = row["health"]
        since = (row["failing_since"] or now) if new == "failing" else None
        repo.set_health(row["id"], new, reason, since)
        if new != old:
            events.emit(
                ctx.repo,
                "board_health",
                "changed",
                "ok",
                task_id=ctx.task_id,
                detail={"company": name, "from": old, "to": new, "reason": reason},
            )


def run_scan_task(ctx: TaskContext, kind: str) -> dict:
    repo = ScansRepo(ctx.repo)
    settings = ctx.repo.settings()
    trigger = "retry" if kind in ("retry_board", "retry_all") else ctx.args.get("trigger") or "manual"
    paths = RootPaths.for_cfg(ctx.cfg)
    company: str | None = None
    if kind == "retry_board":
        row = next(
            (
                r
                for r in repo.companies_for_scan()
                if r["id"] == ctx.args.get("companyId") or r["name"] == ctx.args.get("company")
            ),
            None,
        )
        if row is None:
            raise ScanFailed("That company is not in your tracked list.")
        company = row["name"]
    run_id = repo.create_run(trigger, ctx.task_id)
    try:
        scanned = _write_inputs(ctx, paths, settings, only_failing=kind == "retry_all")
        if company:
            scanned = [r for r in scanned if r["name"] == company]
        started = datetime.now(UTC)
        with events.span(ctx.repo, "scan", "run", task_id=ctx.task_id) as h:
            h.detail.update(scanRunId=run_id, trigger=trigger, kind=kind)
            res, receipt = scripts.run_scan(
                paths,
                cfg=ctx.cfg,
                src=ctx.repo,
                since_days=int(settings.get("scan.sinceDays") or 3),
                verify=(settings.get("scan.verify") or "true") == "true",
                company=company,
                task_id=ctx.task_id,
            )
            if receipt is None:
                repo.finish_run(
                    run_id,
                    "failed",
                    exit_code=res.exit_code,
                    stderr_tail=res.stderr_tail,
                    duration_ms=res.duration_ms,
                )
                if res.exit_code == -1:
                    raise ScanFailed("The scan took too long and was stopped. Try again.")
                raise ScanFailed("The scan could not run. Check the career-ops setup in Developer › Health.")
            new_ids = ingest.ingest_new_history_rows(
                ctx.repo,
                paths,
                ctx.rules,
                ctx.repo.settings(),
                scan_run_id=run_id,
                source_label="Company board",
            )
            rr = run_remote_rocketship(ctx, run_id) if kind == "scan" else RR_EMPTY
            board_errors = len(receipt.errors or []) + (1 if rr["error"] else 0)
            status = "partial" if res.exit_code == 2 or rr["error"] else "ok"
            added = (receipt.added or 0) + rr["added"]
            repo.finish_run(
                run_id,
                status,
                exit_code=res.exit_code,
                receipt=json.dumps(receipt.__dict__),
                scanned=receipt.scanned or 0,
                found=(receipt.found or 0) + rr["found"],
                filtered=receipt.filtered or 0,
                duplicates=(receipt.duplicates or 0) + rr["duplicates"],
                added=added,
                closed_dropped=repo.count_status(run_id, "skipped_expired"),
                board_errors=board_errors,
                stderr_tail=res.stderr_tail,
                duration_ms=res.duration_ms,
            )
            _update_health(ctx, paths, scanned, receipt, started)
            h.status = status
            h.detail.update(
                scanned=receipt.scanned,
                found=receipt.found,
                filtered=receipt.filtered,
                duplicates=receipt.duplicates,
                added=added,
                boardErrors=board_errors,
                ingested=len(new_ids) + rr["added"],
                remoteRocketship=rr,
                exitCode=res.exit_code,
            )
    except BaseException as e:  # Node missing, a bad receipt, a crash: the run row must not stay "running"
        repo.fail_if_running(run_id, str(e))
        raise
    return {
        "scanRunId": run_id,
        "added": added,
        "filtered": receipt.filtered or 0,
        "boardErrors": board_errors,
    }


RR_EMPTY = {"found": 0, "added": 0, "duplicates": 0, "error": None}


def run_remote_rocketship(ctx: TaskContext, run_id: int) -> dict:
    """The saved Remote Rocketship search, when it is switched on and set up. A failure is recorded and
    counted as one board error; it never fails the scan."""
    out = dict(RR_EMPTY)
    if (ctx.repo.settings().get("scan.remoteRocketship") or "true") != "true":
        return out
    key, filters = remote_rocketship.api_key(), remote_rocketship.saved_filters()
    if not key or filters is None:
        events.emit(
            ctx.repo,
            "scan",
            "remote_rocketship",
            "skipped",
            task_id=ctx.task_id,
            detail={"reason": "no API key" if not key else "no saved search"},
        )
        return out
    with events.span(ctx.repo, "scan", "remote_rocketship", task_id=ctx.task_id) as h:
        try:
            postings = remote_rocketship.fetch(key, filters)
        except remote_rocketship.RemoteRocketshipError as e:
            out["error"] = str(e)
            h.status = "failed"
        else:
            ids, dupes = ingest.ingest_external_postings(
                ctx.repo, ctx.rules, ctx.repo.settings(), postings, scan_run_id=run_id
            )
            out.update(found=len(postings), added=len(ids), duplicates=dupes)
        h.detail.update(out)
    return out


def _handler(kind: str) -> Handler:
    return lambda ctx: run_scan_task(ctx, kind)


HANDLERS: dict[str, Handler] = {k: _handler(k) for k in ("scan", "retry_board", "retry_all")}
