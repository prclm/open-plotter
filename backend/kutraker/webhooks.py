"""Outgoing webhooks: HMAC-signed POST on matching bus events."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging

import httpx

from .db import Database

log = logging.getLogger(__name__)


def _match(spec: str, topic: str) -> bool:
    return any(s in ("*", topic) or (s.endswith(".*") and topic.startswith(s[:-1]))
               for s in (x.strip() for x in spec.split(",")))


class WebhookDispatcher:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.client = httpx.AsyncClient(timeout=5)
        self._tasks: set[asyncio.Task] = set()

    async def __call__(self, topic: str, payload: dict) -> None:
        """Deliver in the background so slow receivers never stall the event bus."""
        if topic.startswith(("terminal.", "job.progress", "state.")):
            return
        task = asyncio.create_task(self._deliver(topic, payload))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def drain(self) -> None:
        await asyncio.gather(*self._tasks, return_exceptions=True)

    async def _deliver(self, topic: str, payload: dict) -> None:
        body = json.dumps({"event": topic, "data": payload})
        for hook in await self.db.webhooks():
            if not _match(hook["events"], topic):
                continue
            headers = {"Content-Type": "application/json"}
            if hook["secret"]:
                headers["X-Kutter-Signature"] = hmac.new(
                    hook["secret"].encode(), body.encode(), hashlib.sha256).hexdigest()
            try:
                response = await self.client.post(hook["url"], content=body, headers=headers)
                response.raise_for_status()
            except httpx.HTTPError as e:
                log.warning("webhook %s failed: %s", hook["url"], e)
