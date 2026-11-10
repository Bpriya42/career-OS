"""Error body {detail, code} (TP §4.0.4). HTTPException responses stay valid (no `code`)."""

from typing import Any, Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

ErrorCode = Literal[
    "spend_cap",
    "stale",
    "duplicate",
    "busy",
    "truth_blocked",
    "cap_daily_notes",
    "not_allowed",
    "dev_disabled",
    "dependency_missing",
    "not_implemented",
]


class ApiError(Exception):
    def __init__(self, status: int, detail: str, code: ErrorCode | None = None, **extra: Any):
        super().__init__(detail)
        self.status, self.detail, self.code, self.extra = status, detail, code, extra


def install(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _handle(_: Request, e: ApiError) -> JSONResponse:
        return JSONResponse(status_code=e.status, content={"detail": e.detail, "code": e.code, **e.extra})
