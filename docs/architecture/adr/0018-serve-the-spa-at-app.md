# 0018 — Serve the SPA at `/app/`

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

**Decision.**
- `web/vite.config.ts` sets `base: "/app/"` and `build.outDir: "dist"`.
- New `service/src/career_os/api/webapp.py` (mounted by `app.py`, **no token dependency**):

```python
"""Serves web/dist at /app/ (ADR-0018) and issues the session cookie (ADR-0019)."""
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse

from career_os.api.auth import COOKIE, session_value

router = APIRouter(include_in_schema=False)
LOCAL_HOSTS = {"127.0.0.1", "localhost"}
NOT_BUILT = (
    "<!doctype html><meta charset=utf-8><title>twin</title>"
    "<p>The web UI is not built yet. Run <code>npm run build</code> in <code>web/</code>.</p>"
)


def _dist(request: Request) -> Path:
    return request.app.state.cfg.repo / "web" / "dist"


@router.get("/app")
@router.get("/app/{path:path}")
def app_page(request: Request, path: str = ""):
    if request.url.hostname not in LOCAL_HOSTS:  # DNS-rebinding guard
        raise HTTPException(403, "twin only answers on 127.0.0.1 or localhost")
    dist = _dist(request)
    candidate = (dist / path).resolve()
    if path and candidate.is_file() and dist.resolve() in candidate.parents:
        return FileResponse(candidate)  # hashed assets, fonts
    index = dist / "index.html"
    if not index.is_file():
        resp = HTMLResponse(NOT_BUILT)
    else:
        resp = FileResponse(index, headers={"cache-control": "no-store"})
    resp.set_cookie(COOKIE, session_value(request.app.state.cfg.token),
                    httponly=True, samesite="strict", path="/")
    return resp
```

- The API keeps its current root paths (`/jobs`, `/settings`, …). UI routes all start with `/app/`, so there is no collision.
- Development: `cd web && npm run dev` serves on `http://127.0.0.1:5173/app/` and proxies every non-`/app` path to `http://127.0.0.1:4317` (Vite `server.proxy`). In dev, the cookie is obtained by opening `http://127.0.0.1:4317/app/` once (same host, cookie path `/`).
