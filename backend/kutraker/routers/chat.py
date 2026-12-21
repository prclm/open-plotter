from __future__ import annotations

import asyncio
import json
from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .limited import LimitedBodyRoute
from .themes import _unique_object, valid_variables

router = APIRouter(prefix="/api/v1/chat", tags=["chat"], route_class=LimitedBodyRoute)
MAX_MESSAGES = 20
MAX_MESSAGE_BYTES = 8_000
MAX_TOTAL_MESSAGE_BYTES = 64_000
MAX_UPSTREAM_BYTES = 256 * 1024
MAX_CONTENT_BYTES = MAX_MESSAGE_BYTES
MAX_OUTPUT_TOKENS = 2048
TIMEOUT_SECONDS = 30


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_MESSAGE_BYTES)


class CompletionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    messages: list[Message] = Field(min_length=1, max_length=MAX_MESSAGES)


def enabled(settings) -> bool:
    return all(value and value.strip() for value in (
        settings.ai_base_url, settings.ai_api_key, settings.ai_model
    ))


@router.get("/status")
async def status(request: Request) -> dict:
    return {"enabled": enabled(request.app.state.settings)}


@router.post("/completions")
async def completions(payload: CompletionIn, request: Request) -> dict:
    return {"content": await complete(payload, request, request.app.state.settings.ai_system_prompt)}


@router.post("/theme-completions")
async def theme_completions(payload: CompletionIn, request: Request) -> dict:
    content = await complete(payload, request, request.app.state.settings.ai_theme_system_prompt)
    try:
        variables = json.loads(content, object_pairs_hook=_unique_object)
        if not valid_variables(variables):
            raise ValueError("invalid variables")
    except (ValueError, RecursionError):
        raise HTTPException(502, "AI response is not a valid theme") from None
    return {"content": json.dumps(variables)}


async def complete(payload: CompletionIn, request: Request, system_prompt: str) -> str:
    settings = request.app.state.settings
    if not enabled(settings):
        raise HTTPException(503, "AI chat is not configured")
    try:
        sizes = [len(message.content.encode("utf-8")) for message in payload.messages]
    except UnicodeEncodeError:
        raise HTTPException(422, "invalid message text") from None
    if max(sizes) > MAX_MESSAGE_BYTES or sum(sizes) > MAX_TOTAL_MESSAGE_BYTES:
        raise HTTPException(413, "messages too large")

    body = {
        "model": settings.ai_model,
        "messages": [{"role": "system", "content": system_prompt}]
        + [message.model_dump() for message in payload.messages],
        "stream": False,
        "max_tokens": MAX_OUTPUT_TOKENS,
    }
    try:
        async with asyncio.timeout(TIMEOUT_SECONDS):
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS, follow_redirects=False) as client:
                async with client.stream(
                    "POST", settings.ai_base_url.rstrip("/") + "/chat/completions",
                    headers={"Authorization": "Bearer " + settings.ai_api_key, "Accept-Encoding": "identity"},
                    json=body,
                ) as response:
                    response.raise_for_status()
                    if response.headers.get("content-encoding", "identity").lower() != "identity":
                        raise ValueError("unsupported encoding")
                    data = bytearray()
                    async for chunk in response.aiter_raw():
                        if len(data) + len(chunk) > MAX_UPSTREAM_BYTES:
                            raise ValueError("response too large")
                        data.extend(chunk)
        result = json.loads(data)
        choice = result["choices"][0]
        content = choice["message"]["content"]
        if not isinstance(content, str) or not content:
            raise ValueError("invalid content")
        if choice.get("finish_reason") == "length":
            raise HTTPException(502, "AI response was incomplete")
        if len(content.encode("utf-8")) > MAX_CONTENT_BYTES:
            raise HTTPException(502, "AI response exceeds the message limit")
    except (TimeoutError, httpx.TimeoutException):
        raise HTTPException(504, "AI service timed out") from None
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, TypeError, KeyError, IndexError, UnicodeError, RecursionError):
        raise HTTPException(502, "AI service unavailable") from None
    return content
