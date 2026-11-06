from __future__ import annotations

import logging

from fastapi import WebSocket

log = logging.getLogger(__name__)


class WebSocketHub:
    """Broadcasts every bus event to all connected clients as {"event", "data"}."""

    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()

    async def __call__(self, topic: str, payload: dict) -> None:
        dead = []
        for ws in list(self.clients):
            try:
                await ws.send_json({"event": topic, "data": payload})
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)
