from __future__ import annotations

import asyncio
import json
from typing import Literal, TypedDict

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .limited import CHAT_SETTINGS_REQUEST_BYTES, LimitedBodyRoute
from .themes import _unique_object, valid_variables

router = APIRouter(prefix="/api/v1/chat", tags=["chat"], route_class=LimitedBodyRoute)
MAX_MESSAGES = 20
MAX_MESSAGE_BYTES = 8_000
MAX_TOTAL_MESSAGE_BYTES = 64_000
MAX_UPSTREAM_BYTES = 256 * 1024
MAX_CONTENT_BYTES = MAX_MESSAGE_BYTES


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_MESSAGE_BYTES)


class CompletionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    messages: list[Message] = Field(min_length=1, max_length=MAX_MESSAGES)


class AISettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: str = Field(min_length=1, max_length=200)
    system_prompt: str = Field(min_length=1, max_length=8_000)
    theme_system_prompt: str = Field(min_length=1, max_length=8_000)
    timeout_seconds: int = Field(ge=5, le=300)
    max_output_tokens: int = Field(ge=1, le=2048)


class AIConfiguration(TypedDict):
    base_url: str | None
    api_key: str | None
    model: str | None
    system_prompt: str
    theme_system_prompt: str
    timeout_seconds: int
    max_output_tokens: int


async def ai_configuration(request: Request) -> AIConfiguration:
    settings = request.app.state.settings
    stored = await request.app.state.ctx.db.get_setting("ai_configuration", {})
    return {
        "base_url": settings.ai_base_url,
        "api_key": settings.ai_api_key,
        "model": stored.get("model", settings.ai_model),
        "system_prompt": stored.get("system_prompt", settings.ai_system_prompt),
        "theme_system_prompt": stored.get("theme_system_prompt", settings.ai_theme_system_prompt),
        "timeout_seconds": stored.get("timeout_seconds", settings.ai_timeout_seconds),
        "max_output_tokens": stored.get("max_output_tokens", settings.ai_max_output_tokens),
    }


def enabled(configuration: AIConfiguration) -> bool:
    return all(value and value.strip() for value in (
        configuration["base_url"], configuration["api_key"], configuration["model"]
    ))


@router.get("/status")
async def status(request: Request) -> dict:
    return {"enabled": enabled(await ai_configuration(request))}


@router.get("/settings")
async def get_settings(request: Request) -> dict:
    configuration = await ai_configuration(request)
    return {
        "model": configuration["model"] or "",
        "system_prompt": configuration["system_prompt"],
        "theme_system_prompt": configuration["theme_system_prompt"],
        "timeout_seconds": configuration["timeout_seconds"],
        "max_output_tokens": configuration["max_output_tokens"],
        "base_url_configured": bool(configuration["base_url"]),
        "api_key_configured": bool(configuration["api_key"]),
    }


@router.put("/settings")
async def update_settings(payload: AISettingsUpdate, request: Request) -> dict:
    await request.app.state.ctx.db.set_setting("ai_configuration", payload.model_dump())
    return await get_settings(request)


@router.post("/completions")
async def completions(payload: CompletionIn, request: Request) -> dict:
    configuration = await ai_configuration(request)
    return {"content": await complete(payload, configuration)}


@router.post("/theme-completions")
async def theme_completions(payload: CompletionIn, request: Request) -> dict:
    configuration = await ai_configuration(request)
    content = await complete(payload, configuration, theme=True)
    try:
        variables = json.loads(content, object_pairs_hook=_unique_object)
        if not valid_variables(variables):
            raise ValueError("invalid variables")
    except (ValueError, RecursionError):
        raise HTTPException(502, "AI response is not a valid theme") from None
    return {"content": json.dumps(variables)}


async def complete(payload: CompletionIn, configuration: AIConfiguration, *, theme: bool = False) -> str:
    if not enabled(configuration):
        raise HTTPException(503, "AI chat is not configured")
    try:
        sizes = [len(message.content.encode("utf-8")) for message in payload.messages]
    except UnicodeEncodeError:
        raise HTTPException(422, "invalid message text") from None
    if max(sizes) > MAX_MESSAGE_BYTES or sum(sizes) > MAX_TOTAL_MESSAGE_BYTES:
        raise HTTPException(413, "messages too large")

    body = {
        "model": configuration["model"],
        "messages": [{"role": "system", "content": configuration[
            "theme_system_prompt" if theme else "system_prompt"
        ]}]
        + [message.model_dump() for message in payload.messages],
        "stream": False,
        "max_tokens": configuration["max_output_tokens"],
    }
    try:
        async with asyncio.timeout(configuration["timeout_seconds"]):
            async with httpx.AsyncClient(
                timeout=configuration["timeout_seconds"], follow_redirects=False
            ) as client:
                async with client.stream(
                    "POST", configuration["base_url"].rstrip("/") + "/chat/completions",
                    headers={"Authorization": "Bearer " + configuration["api_key"], "Accept-Encoding": "identity"},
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
