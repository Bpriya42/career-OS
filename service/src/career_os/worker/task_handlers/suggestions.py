"""`discover_new` and `company_funded` tasks: refresh company_suggestions (TP §4.6)."""

from career_os.bridge import scripts
from career_os.bridge.paths import RootPaths
from career_os.db.repos.companies import CompaniesRepo
from career_os.worker.task_handlers import Handler, TaskContext


def _funded_entries(data: list) -> list[dict]:
    """company-funded --json is one object {…, companies: [...]}; tolerate a bare list of entries too."""
    out: list[dict] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        if isinstance(item.get("companies"), list):
            out += [c for c in item["companies"] if isinstance(c, dict)]
        elif item.get("company"):
            out.append(item)
    return out


def discover_new(ctx: TaskContext) -> dict:
    paths = RootPaths.for_cfg(ctx.cfg)
    if not paths.scan_history.exists():
        return {"seen": 0, "added": 0, "note": "Run a scan first; there is nothing to suggest yet."}
    found = scripts.discover_new_companies(paths, cfg=ctx.cfg, src=ctx.repo, task_id=ctx.task_id)
    repo, added = CompaniesRepo(ctx.repo), 0
    for c in found:
        name = str(c.get("name") or "").strip()
        if not name:
            continue
        detail = {
            "rows": c.get("rows"),
            "added": c.get("added"),
            "lastSeen": c.get("lastSeen"),
            "hosts": c.get("hosts") or [],
            "sampleTitles": c.get("sampleTitles") or [],
        }
        added += repo.upsert_suggestion(name, "seen", detail)
    return {"seen": len(found), "added": added}


def company_funded(ctx: TaskContext) -> dict:
    paths = RootPaths.for_cfg(ctx.cfg)
    found = _funded_entries(scripts.company_funded(paths, cfg=ctx.cfg, src=ctx.repo, task_id=ctx.task_id))
    repo, added = CompaniesRepo(ctx.repo), 0
    for c in found:
        name = str(c.get("company") or "").strip()
        if not name:
            continue
        src0 = ((c.get("funding") or {}).get("sources") or [{}])[0]
        detail = {
            "round": c.get("round") or None,
            "amount": c.get("amount") or None,
            "date": src0.get("observed_date"),
            "sourceUrl": src0.get("url"),
        }
        added += repo.upsert_suggestion(name, "funded", detail)
    return {"seen": len(found), "added": added}


HANDLERS: dict[str, Handler] = {"discover_new": discover_new, "company_funded": company_funded}
