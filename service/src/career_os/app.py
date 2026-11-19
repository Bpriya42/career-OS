import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from career_os.api import (
    artifacts,
    boards,
    campaigns,
    capture,
    companies,
    contacts,
    contests,
    discover,
    errors,
    estimate,
    funnel,
    health,
    imports,
    jobs,
    meta,
    people,
    reach,
    resume,
    scans,
    settings,
    signals,
    status,
    steps,
    suggestions,
    tasks,
    triggers,
    truth,
    webapp,
)
from career_os.api.auth import require_token
from career_os.config import Config, load_config
from career_os.db.migrate import migrate
from career_os.db.repo import Repo
from career_os.obs import logging as obs_logging
from career_os.rules import load_rules
from career_os.worker.loop import Worker


class _DropQueryString(logging.Filter):
    """Access logs keep method, path and status only (plan §9.3): `?q=` may carry search text."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) == 5:
            client, method, path, version, status = record.args
            record.args = (client, method, str(path).split("?", 1)[0], version, status)
        return True


def create_app(cfg: Config | None = None, start_worker: bool = True) -> FastAPI:
    cfg = cfg or load_config()
    obs_logging.configure(cfg.data_dir, cfg.token)  # JSONL logs under data/logs, once per process
    rules = load_rules(cfg.rules_dir)  # invalid rules → exception → process exits
    migrate(cfg.db_path)
    repo = Repo(cfg.db_path, {k: v.label for k, v in rules.lanes.lanes.items()})
    repo.ensure_default_settings(rules)
    repo.fail_orphaned_runs()  # 'running' → failed("service restarted")
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, _DropQueryString) for f in access.filters):
        access.addFilter(_DropQueryString())

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        worker = Worker(cfg, rules, repo)
        task = asyncio.create_task(worker.run_forever()) if start_worker else None
        yield
        if task:
            worker.stop()
            await task

    app = FastAPI(title="career-OS", version="0.1.0", lifespan=lifespan)
    app.state.cfg, app.state.rules, app.state.repo = cfg, rules, repo
    app.state.llm = None  # built per request; tests put an Llm with a stub provider here
    app.state.compiler = None  # real pdflatex; tests put a fake here

    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^chrome-extension://[a-p]{32}$",
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["authorization", "content-type"],
    )
    errors.install(app)
    app.include_router(health.router)  # no auth
    app.include_router(webapp.router)  # no token: it issues the session cookie
    protected = [Depends(require_token)]
    for r in (
        capture.router,  # POST /jobs/check must match before /jobs/{id}
        jobs.router,
        contacts.router,
        people.router,
        steps.router,
        campaigns.router,
        triggers.router,
        imports.router,
        reach.router,
        artifacts.router,
        resume.router,
        funnel.router,
        settings.router,
        meta.router,
        status.router,
        estimate.router,
        signals.router,
        tasks.router,
        truth.router,
        contests.router,
        discover.router,
        scans.router,
        companies.router,
        boards.router,
        suggestions.router,
    ):
        app.include_router(r, dependencies=protected)
    return app
