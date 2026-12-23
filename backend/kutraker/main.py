from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from kutter.drivers import create_driver
from kutter.events import EventBus
from kutter.job_queue import JobQueue
from kutter.serial_manager import SerialManager, SerialTransport
from kutter.state import StateTracker

from .auth import require_api_key, ws_authorized
from .commands import handle_command
from .config import Settings, settings as default_settings
from .context import Context
from .db import Database
from .mqtt_bridge import MqttBridge
from .motif_provider import create_motif_provider
from .routers import chat, console, files, jobs, motifs, serial, themes, webhooks as webhooks_router
from .webhooks import WebhookDispatcher
from .ws import WebSocketHub


def create_app(settings: Settings = default_settings, transport_factory=SerialTransport) -> FastAPI:
    bus = EventBus()
    tracker = StateTracker(bus)
    db = Database(settings.db_path)
    ser, driver = SerialManager(bus, transport_factory), create_driver(settings.driver)
    queue = JobQueue(ser, driver, bus, store=db)
    ctx = Context(bus, ser, driver, tracker, db, Path(settings.upload_dir), settings.max_upload_bytes, queue)
    hub = WebSocketHub()
    bus.subscribe("*", hub)
    dispatcher = WebhookDispatcher(db)
    bus.subscribe("*", dispatcher)
    mqtt_bridge = MqttBridge(
        bus, host=settings.mqtt_host, port=settings.mqtt_port, prefix=settings.mqtt_prefix,
        username=settings.mqtt_username, password=settings.mqtt_password,
        ha_discovery=settings.mqtt_ha_discovery,
        initial_state=tracker.state.snapshot(),
        on_command=lambda cmd, payload: handle_command(ctx, cmd, payload),
    ) if settings.mqtt_enabled else None

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await ctx.db.fail_interrupted()
        queue._next_id = await ctx.db.max_job_id() + 1
        queue.last = await ctx.db.last_finished()
        ctx.tracker.state.last_job = queue.last.name if queue.last else None
        queue.start()
        if mqtt_bridge:
            await mqtt_bridge.start()
        yield
        if mqtt_bridge:
            await mqtt_bridge.stop()
        await queue.stop()
        await ctx.serial.disconnect()
        await dispatcher.drain()
        await dispatcher.client.aclose()

    app = FastAPI(title="Kutraker", version="0.1.0", lifespan=lifespan)
    app.state.ctx = ctx
    app.state.api_key = settings.api_key
    app.state.settings = settings
    app.state.motif_provider = create_motif_provider(settings.motif_provider, settings.shape_journey_url)
    guard = [Depends(require_api_key)]
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                       allow_methods=["*"], allow_headers=["*"])
    app.include_router(serial.router, dependencies=guard)
    app.include_router(console.router, dependencies=guard)
    app.include_router(files.router, dependencies=guard)
    app.include_router(files.preview_router, dependencies=guard)
    app.include_router(chat.router, dependencies=guard)
    app.include_router(motifs.router, dependencies=guard)
    app.include_router(jobs.router, dependencies=guard)
    app.include_router(themes.router, dependencies=guard)
    app.include_router(webhooks_router.router, dependencies=guard)

    @app.get("/api/v1/health", tags=["meta"])
    async def health() -> dict:
        return {"ok": True}

    @app.websocket("/ws")
    async def ws(sock: WebSocket) -> None:
        if not ws_authorized(sock, settings.api_key):
            await sock.close(code=4401)
            return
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
