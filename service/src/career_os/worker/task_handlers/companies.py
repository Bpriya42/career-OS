"""`discover_ats` task: resolve company names to ATS boards (preview only, never --write)."""

from career_os.bridge import scripts
from career_os.bridge.paths import RootPaths
from career_os.domain.contracts.companies import DiscoverBoardsResult, ResolvedBoard, UnresolvedBoard
from career_os.worker.task_handlers import Handler, TaskContext


def map_discover(parsed) -> DiscoverBoardsResult:
    """discover-ats resolved[] {name, vendor, careers_url, jobCount, api?} → TP §4.6 DiscoverBoardsResult."""
    resolved = [
        ResolvedBoard(
            name=str(r.get("name") or ""),
            provider=str(r.get("vendor") or ""),
            careersUrl=str(r.get("careers_url") or ""),
            apiUrl=r.get("api") or None,
            openRoles=r["jobCount"] if isinstance(r.get("jobCount"), int) else None,
        )
        for r in parsed.resolved
    ]
    unresolved = [
        UnresolvedBoard(name=str(u.get("name") or ""), reason=str(u.get("reason") or "No board found.")[:300])
        for u in parsed.unresolved
    ]
    return DiscoverBoardsResult(resolved=resolved, unresolved=unresolved)


def resolve_names(cfg, src, names: list[str], task_id: int | None = None) -> DiscoverBoardsResult:
    parsed = scripts.discover_ats(RootPaths.for_cfg(cfg), names, cfg=cfg, src=src, task_id=task_id)
    return map_discover(parsed)


def discover_ats(ctx: TaskContext) -> dict:
    names = [str(n).strip() for n in ctx.args.get("names", []) if str(n).strip()]
    return resolve_names(ctx.cfg, ctx.repo, names, ctx.task_id).model_dump()


HANDLERS: dict[str, Handler] = {"discover_ats": discover_ats}
