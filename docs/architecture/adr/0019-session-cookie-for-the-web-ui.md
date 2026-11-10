# 0019 — Session cookie for the web UI

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

**Decision.** `api/auth.py` accepts either the extension's Bearer token or the web cookie. Cookie-authenticated **non-GET** requests must also carry `X-Twin: 1` (a custom header forces a CORS preflight from any other origin, which fails), on top of `SameSite=Strict`.

```python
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
```

`web/src/lib/api.ts` always sends `credentials: "same-origin"` and `X-Twin: 1`.
