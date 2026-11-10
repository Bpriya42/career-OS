"""Discover task handlers and the evaluate-one function the API shares (TP §4.5)."""

import logging
from datetime import UTC, datetime

from career_os.bridge import scripts
from career_os.bridge.env import BridgeUnavailable
from career_os.bridge.paths import RootPaths
from career_os.db.repos.discover import NEEDS_REVIEW_JD, DiscoverRepo
from career_os.domain.dedupe import dup_key, norm_url
from career_os.domain.models import JobDraft
from career_os.obs import decisions
from career_os.worker.task_handlers import Handler, TaskContext

log = logging.getLogger("career_os.discover")


class ResultNotFound(Exception):
    pass


class ResultDuplicate(Exception):
    def __init__(self, job_id: int):
        super().__init__("duplicate")
        self.job_id = job_id


def evaluate_result(cfg, repo, result_id: int, *, task_id: int | None = None) -> int:
    """Create a job from a scan result and return its id.

    A missing or empty JD, or no Node, still creates the job, as needs review (PL-D11)."""
    disc = DiscoverRepo(repo)
    row = disc.get_result(result_id)
    if row is None:
        raise ResultNotFound(result_id)
    if row["job_id"] is not None:
        raise ResultDuplicate(row["job_id"])
    dups = repo.find_duplicates(norm_url(row["url"]), dup_key(row["company"], row["title"], row["location"]))
    if dups:
        raise ResultDuplicate(dups[0].id)
    try:
        jd = scripts.fetch_jd(RootPaths.for_cfg(cfg), row["url"], cfg=cfg, src=repo, task_id=task_id)
    except BridgeUnavailable:
        jd = None
    jd = (jd or "").strip()
    draft = JobDraft(
        title=row["title"],
        company=row["company"],
        location=row["location"],
        url=row["url"] or None,
        jdText=jd,
        postedAt=row["posted_at"],
        source="scan",
    )
    job_id = repo.insert_job(draft, datetime.now(UTC).isoformat())
    disc.link_job(result_id, job_id, row["company_id"], review_reason=None if jd else NEEDS_REVIEW_JD)
    decisions.user_chose(repo, "triage", "scan_result", result_id, "evaluate")
    return job_id


def evaluate_batch(ctx: TaskContext) -> dict:
    created: list[int] = []
    duplicates: list[int] = []
    failed: list[dict] = []
    for rid in ctx.args.get("ids", []):
        try:
            created.append(evaluate_result(ctx.cfg, ctx.repo, rid, task_id=ctx.task_id))
        except ResultDuplicate:
            duplicates.append(rid)
        except ResultNotFound:
            failed.append({"id": rid, "reason": "Result not found."})
        except Exception as e:  # one bad item never stops the batch
            log.warning("evaluate %s failed: %s", rid, type(e).__name__)
            failed.append({"id": rid, "reason": f"{type(e).__name__}: {e}"[:200]})
    return {"created": created, "duplicates": duplicates, "failed": failed}


HANDLERS: dict[str, Handler] = {"evaluate_batch": evaluate_batch}
