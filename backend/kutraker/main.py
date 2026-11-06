from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from kutter.drivers import create_driver
from kutter.events import EventBus
from kutter.serial_manager import SerialManager, SerialTransport
from kutter.state import StateTracker

from .config import Settings, settings as default_settings
from .context import Context
from .db import Database
from .routers import console, files, serial
from .ws import WebSocketHub


def create_app(settings: Settings = default_settings, transport_factory=SerialTransport) -> FastAPI:
    bus = EventBus()
    tracker = StateTracker(bus)
    ctx = Context(bus, SerialManager(bus, transport_factory), create_driver(settings.driver), tracker,
                  Database(settings.db_path), Path(settings.upload_dir), settings.max_upload_bytes)
    hub = WebSocketHub()
    bus.subscribe("*", hub)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        await ctx.serial.disconnect()

    app = FastAPI(title="Kutraker", version="0.1.0", lifespan=lifespan)
    app.state.ctx = ctx
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                       allow_methods=["*"], allow_headers=["*"])
    app.include_router(serial.router)
    app.include_router(console.router)
    app.include_router(files.router)

    @app.websocket("/ws")
    async def ws(sock: WebSocket) -> None:
        await sock.accept()
        hub.connect(sock, {"event": "state.changed", "data": ctx.status()})
        try:
            while True:
                await sock.receive_text()  # keep-alive; the server only pushes
        except WebSocketDisconnect:
            pass
        finally:
            hub.disconnect(sock)

    return app


app = create_app()
