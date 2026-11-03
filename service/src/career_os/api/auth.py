import secrets

from fastapi import Header, HTTPException, Request


async def require_token(request: Request, authorization: str = Header(default="")) -> None:
    expected = request.app.state.cfg.token
    supplied = authorization.removeprefix("Bearer ").strip()
    if not secrets.compare_digest(supplied.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="unauthorized")
