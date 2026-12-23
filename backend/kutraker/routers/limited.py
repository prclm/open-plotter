from fastapi import HTTPException, Request
from fastapi import APIRouter
from fastapi.routing import APIRoute

from ..auth import require_api_key

CHAT_REQUEST_BYTES = 128 * 1024


class LimitedBodyRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def limited(request: Request):
            await require_api_key(request)
            limit = (
                CHAT_REQUEST_BYTES if request.url.path.endswith(("/chat/completions", "/chat/theme-completions"))
                else max(0, request.app.state.ctx.max_upload_bytes) * 6 + 1024
            )
            chunks = []
            size = 0
            async for chunk in request.stream():
                size += len(chunk)
                if size > limit:
                    raise HTTPException(413, "request too large")
                chunks.append(chunk)
            request._body = b"".join(chunks)
            return await handler(request)

        return limited


router = APIRouter(prefix="/api/v1", tags=["limited"])


@router.get("/app-name")
def get_app_name(request: Request) -> dict[str, str]:
    return {"app_name": request.app.state.settings.app_name}


@router.post("/app-name")
def set_app_name(request: Request, payload: dict[str, str]) -> dict[str, str]:
    app_name = payload.get("app_name")
    if not isinstance(app_name, str) or not app_name or len(app_name) > 80:
        raise HTTPException(400, "app_name must be a non-empty string with max length 80")
    settings = request.app.state.settings
    settings.app_name = app_name
    return {"app_name": settings.app_name}
