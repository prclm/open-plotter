from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import AnyHttpUrl, BaseModel, Field

router = APIRouter(prefix="/api/v1/webhooks", tags=["webhooks"])


class WebhookIn(BaseModel):
    url: AnyHttpUrl
    events: str = Field("*", max_length=200, description="comma-separated topics, e.g. job.done,job.failed")
    secret: str | None = Field(None, max_length=200)


def _public(w: dict) -> dict:
    return {**{k: v for k, v in w.items() if k != "secret"}, "has_secret": bool(w["secret"])}


@router.get("")
async def list_webhooks(request: Request) -> list[dict]:
    return [_public(w) for w in await request.app.state.ctx.db.webhooks(enabled_only=False)]


@router.post("", status_code=201)
async def add_webhook(w: WebhookIn, request: Request) -> dict:
    db = request.app.state.ctx.db
    wid = await db.add_webhook(str(w.url), w.events, w.secret)
    return {"id": wid}


@router.delete("/{wid}", status_code=204)
async def delete_webhook(wid: int, request: Request) -> None:
    await request.app.state.ctx.db.delete_webhook(wid)
