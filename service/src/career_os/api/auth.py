"""Bearer token (extension) or session cookie (web) auth (TP ADR-0019)."""

import hashlib
import secrets

from fastapi import Header, HTTPException, Request

COOKIE = "twin_session"


def session_value(token: str) -> str:
    return hashlib.sha256(f"twin-session:{token}".encode()).hexdigest()


async def require_token(request: Request, authorization: str = Header(default="")) -> None:
    expected = request.app.state.cfg.token
    supplied = authorization.removeprefix("Bearer ").strip()
    if supplied and secrets.compare_digest(supplied.encode(), expected.encode()):
        return
    cookie = request.cookies.get(COOKIE, "")
    if cookie and secrets.compare_digest(cookie.encode(), session_value(expected).encode()):
        if request.method != "GET" and request.headers.get("x-twin") != "1":
            raise HTTPException(status_code=403, detail="missing X-Twin header")
        return
    raise HTTPException(status_code=401, detail="unauthorized")
