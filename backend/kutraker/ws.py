from __future__ import annotations

import asyncio
import logging

from fastapi import WebSocket

log = logging.getLogger(__name__)

QUEUE_SIZE = 100


class WebSocketHub:
    """Broadcasts every bus event to all connected clients as {"event", "data"}."""

    def __init__(self, queue_size: int = QUEUE_SIZE) -> None:
        self.queue_size = queue_size
        self.clients: dict[WebSocket, asyncio.Queue[dict]] = {}
        self._senders: dict[WebSocket, asyncio.Task] = {}

    def connect(self, ws: WebSocket, initial_event: dict) -> None:
        queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=self.queue_size)
        queue.put_nowait(initial_event)
        self.clients[ws] = queue
        self._senders[ws] = asyncio.create_task(self._sender(ws, queue))

    def disconnect(self, ws: WebSocket) -> None:
        self.clients.pop(ws, None)
        task = self._senders.pop(ws, None)
        if task and task is not asyncio.current_task():
            task.cancel()

    async def __call__(self, topic: str, payload: dict) -> None:
        event = {"event": topic, "data": payload}
        for ws, queue in list(self.clients.items()):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                self.disconnect(ws)
                asyncio.create_task(self._close_slow_client(ws))

    async def _sender(self, ws: WebSocket, queue: asyncio.Queue[dict]) -> None:
        try:
            while True:
                await ws.send_json(await queue.get())
        except asyncio.CancelledError:
            raise
        except Exception:
            self.disconnect(ws)

    async def _close_slow_client(self, ws: WebSocket) -> None:
        try:
            await ws.close(code=1013, reason="WebSocket client is too slow")
        except Exception:
            log.debug("Failed to close slow WebSocket client", exc_info=True)
