from __future__ import annotations

import hmac

from fastapi import HTTPException, Request, WebSocket


def _ok(expected: str | None, given: str | None) -> bool:
    return expected is None or (
        given is not None
        and hmac.compare_digest(expected.encode("utf-8"), given.encode("utf-8"))
    )


async def require_api_key(request: Request) -> None:
    if not _ok(request.app.state.api_key, request.headers.get("x-api-key")):
        raise HTTPException(401, "invalid or missing API key")


def ws_authorized(ws: WebSocket, expected: str | None) -> bool:
    return _ok(expected, ws.headers.get("x-api-key") or ws.query_params.get("api_key"))
