"""Tiny async pub/sub bus. Kutter publishes; Kutraker (API/WS/MQTT) subscribes.

Kutter never imports Kutraker, which keeps the controller reusable.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any, Awaitable, Callable

Handler = Callable[[str, dict[str, Any]], Awaitable[None] | None]


class EventBus:
    def __init__(self) -> None:
        self._subs: dict[str, list[Handler]] = defaultdict(list)

    def subscribe(self, topic: str, handler: Handler) -> None:
        """Topic '*' receives everything; 'job.*' receives a prefix."""
        self._subs[topic].append(handler)

    async def publish(self, topic: str, payload: dict[str, Any] | None = None) -> None:
        payload = payload or {}
        for key, handlers in list(self._subs.items()):
            if key == "*" or key == topic or (key.endswith(".*") and topic.startswith(key[:-1])):
                for h in handlers:
                    res = h(topic, payload)
                    if asyncio.iscoroutine(res):
                        await res
