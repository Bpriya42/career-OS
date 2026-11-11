"""Liveness re-check of saved jobs (TP ADR-0026): `check_liveness` for jobs in queue/to_apply posted within
30 days; an expired posting gets status_detail "Posting closed" (no column change; the UI shows it)."""

from __future__ import annotations

from career_os.bridge import scripts
from career_os.bridge.paths import RootPaths
from career_os.db.repos.scans import ScansRepo
from career_os.domain.dedupe import norm_url
from career_os.obs import events
from career_os.worker.task_handlers import Handler, TaskContext

CLOSED = "Posting closed"


def run(cfg, repo, task_id: int | None = None) -> dict[str, int]:
    scans = ScansRepo(repo)
    candidates = scans.liveness_candidates(30)
    if not candidates:
        return {"checked": 0, "closed": 0}
    with events.span(repo, "housekeeping", "liveness", task_id=task_id) as h:
        lines = scripts.check_liveness(
            RootPaths.for_cfg(cfg), [c["url"] for c in candidates], cfg=cfg, src=repo, task_id=task_id
        )
        result = {norm_url(line.url): line.result for line in lines}
        closed = 0
        for c in candidates:
            if result.get(norm_url(c["url"])) == "expired" and c["status_detail"] != CLOSED:
                scans.mark_posting_closed(c["id"])
                closed += 1
        h.detail.update(checked=len(candidates), closed=closed)
    return {"checked": len(candidates), "closed": closed}


def _handle(ctx: TaskContext) -> dict:
    return run(ctx.cfg, ctx.repo, ctx.task_id)


HANDLERS: dict[str, Handler] = {"liveness": _handle}
