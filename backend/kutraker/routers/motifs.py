from __future__ import annotations

import re

from fastapi import APIRouter, HTTPException, Request, Response

from ..motif_provider import MotifProviderError

router = APIRouter(prefix="/api/v1/motifs", tags=["motifs"])
REQUEST_LIMIT = 1024 * 1024
JSON_LIMIT = 1024 * 1024
ARTIFACT_LIMIT = 20 * 1024 * 1024
ID = r"[A-Za-z0-9_-]{1,128}"
ROUTES = {
    "GET": [
        rf"sessions/{ID}", rf"sessions/{ID}/brief-revisions/[1-9][0-9]*",
        rf"operations/{ID}", rf"generations/{ID}", rf"processing-runs/{ID}",
        rf"artifacts/{ID}", rf"deletion-operations/{ID}",
    ],
    "POST": [
        r"sessions", r"requests/lookup", rf"sessions/{ID}/refinement",
        rf"sessions/{ID}/brief-revisions/[1-9][0-9]*/approval",
        rf"sessions/{ID}/generations", rf"candidates/{ID}/processing-runs",
        rf"operations/{ID}/cancellation",
    ],
    "PATCH": [rf"sessions/{ID}/brief"],
    "DELETE": [rf"sessions/{ID}", rf"artifacts/{ID}"],
}


@router.get("/status")
async def status(request: Request) -> dict:
    settings = request.app.state.settings
    return {"enabled": bool(settings.motif_provider), "provider": settings.motif_provider}


@router.api_route("/{path:path}", methods=["GET", "POST", "PATCH", "DELETE"])
async def forward(path: str, request: Request) -> Response:
    method = request.method
    if not any(re.fullmatch(pattern, path) for pattern in ROUTES[method]):
        raise HTTPException(404, "motif endpoint not found")
    provider = request.app.state.motif_provider
    if provider is None:
        raise HTTPException(503, "Motif provider is not configured")
    if request.url.query:
        raise HTTPException(400, "query parameters are not supported")
    headers = {"Accept": "application/json" if not path.startswith("artifacts/") else "*/*"}
    if method != "GET":
        headers["Content-Type"] = "application/json"
        if path != "requests/lookup":
            key = request.headers.get("idempotency-key", "")
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", key):
                raise HTTPException(400, "A valid Idempotency-Key is required")
            headers["Idempotency-Key"] = key
        if path not in ("sessions", "requests/lookup"):
            etag = request.headers.get("if-match", "")
            if not re.fullmatch(r'"(?:session|operation)-[1-9][0-9]*"', etag):
                raise HTTPException(428, "A valid If-Match is required")
            headers["If-Match"] = etag
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > REQUEST_LIMIT:
            raise HTTPException(413, "request too large")
    try:
        result = await provider.request(
            method, path, bytes(body), headers,
            ARTIFACT_LIMIT if path.startswith("artifacts/") and method == "GET" else JSON_LIMIT,
        )
    except MotifProviderError as exc:
        message = str(exc)
        if method != "GET" and path != "requests/lookup":
            message += "; the request outcome may be unknown. Look up the idempotency key before proceeding."
        raise HTTPException(502, message) from exc
    response_headers = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
    if result.etag:
        response_headers["ETag"] = result.etag
    if path.startswith("artifacts/"):
        response_headers["Content-Disposition"] = "attachment"
    return Response(result.content, status_code=result.status, media_type=result.content_type, headers=response_headers)
