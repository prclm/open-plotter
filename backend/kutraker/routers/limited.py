from fastapi import HTTPException, Request
from fastapi.routing import APIRoute

from ..auth import require_api_key

CHAT_REQUEST_BYTES = 128 * 1024
CHAT_SETTINGS_REQUEST_BYTES = 80 * 1024


class LimitedBodyRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def limited(request: Request):
            await require_api_key(request)
            if request.url.path.endswith(("/chat/completions", "/chat/theme-completions")):
                limit = CHAT_REQUEST_BYTES
            elif request.url.path.endswith("/chat/settings"):
                limit = CHAT_SETTINGS_REQUEST_BYTES
            else:
                limit = max(0, request.app.state.ctx.max_upload_bytes) * 6 + 1024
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
