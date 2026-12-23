"""Optional motif-provider boundary; no file, queue or device operations."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import httpx


@dataclass(frozen=True)
class ProviderResponse:
    status: int
    content: bytes
    content_type: str
    etag: str | None


class MotifProviderError(Exception):
    pass


class MotifProvider(Protocol):
    async def request(
        self, method: str, path: str, body: bytes, headers: dict[str, str],
        limit: int,
    ) -> ProviderResponse: ...


class ShapeJourneyProvider:
    def __init__(self, base_url: str):
        url = httpx.URL(base_url)
        if (url.scheme not in ("http", "https") or not url.host or url.username
                or url.password or url.query or url.fragment or url.path not in ("", "/")):
            raise ValueError("ShapeBuddy URL must be an HTTP(S) origin without credentials or a path")
        self.base_url = str(url).rstrip("/")

    async def request(
        self, method: str, path: str, body: bytes, headers: dict[str, str],
        limit: int,
    ) -> ProviderResponse:
        try:
            async with httpx.AsyncClient(
                follow_redirects=False, trust_env=False,
                timeout=httpx.Timeout(30.0, connect=5.0),
            ) as client:
                async with client.stream(
                    method, f"{self.base_url}/api/v1/{path}",
                    content=body if method != "GET" else None,
                    headers={**headers, "Accept-Encoding": "identity"},
                ) as response:
                    if 300 <= response.status_code < 400:
                        raise MotifProviderError("Provider returned an unexpected redirect")
                    if response.headers.get("content-encoding", "identity").lower() != "identity":
                        raise MotifProviderError("Provider returned unsupported content encoding")
                    content = bytearray()
                    async for chunk in response.aiter_raw(chunk_size=65536):
                        content.extend(chunk)
                        if len(content) > limit:
                            raise MotifProviderError("Provider response exceeds the size limit")
                    return ProviderResponse(
                        response.status_code, bytes(content),
                        response.headers.get("content-type", "application/octet-stream"),
                        response.headers.get("etag"),
                    )
        except httpx.HTTPError as exc:
            raise MotifProviderError("Provider connection failed") from exc


def create_motif_provider(name: str | None, url: str | None) -> MotifProvider | None:
    if not name:
        return None
    if name != "shape_journey":
        raise ValueError(f"Unknown motif provider: {name}")
    if not url:
        raise ValueError("ShapeBuddy URL is required when the provider is enabled")
    return ShapeJourneyProvider(url)
