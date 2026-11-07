"""Live plotter state derived from bus events (no direct coupling to serial or API)."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .events import EventBus

_SPEED = re.compile(r"\bVS\s*(\d+)")
_FORCE = re.compile(r"\bFS\s*(\d+)")


@dataclass
class PlotterState:
    connected: bool = False
    port: str | None = None
    baudrate: int | None = None
    speed: int | None = None
    force: int | None = None
    last_error: str | None = None
    active_job: str | None = None
    last_job: str | None = None
    queue_length: int = 0

    def snapshot(self) -> dict:
        return asdict(self)


class StateTracker:
    def __init__(self, bus: EventBus) -> None:
        self.bus = bus
        self.state = PlotterState()
        bus.subscribe("plotter.*", self._on_plotter)
        bus.subscribe("terminal.tx", self._on_tx)
        bus.subscribe("job.*", self._on_job)

    async def _on_plotter(self, topic: str, p: dict) -> None:
        s = self.state
        if topic == "plotter.connected":
            s.connected, s.port, s.baudrate, s.last_error = True, p.get("port"), p.get("baudrate"), None
        elif topic == "plotter.disconnected":
            s.connected, s.port, s.baudrate = False, None, None
        elif topic == "plotter.error":
            s.last_error = p.get("error")
        await self.bus.publish("state.changed", s.snapshot())

    async def _on_tx(self, topic: str, p: dict) -> None:
        data, changed = p.get("data", ""), False
        for rx, attr in ((_SPEED, "speed"), (_FORCE, "force")):
            m = rx.findall(data)
            if m:
                setattr(self.state, attr, int(m[-1]))
                changed = True
        if changed:
            await self.bus.publish("state.changed", self.state.snapshot())

    async def _on_job(self, topic: str, p: dict) -> None:
        if topic == "job.progress":
            return
        s = self.state
        s.queue_length = p.get("queue_length", s.queue_length)
        if topic in ("job.started", "job.paused", "job.resumed"):
            s.active_job = p.get("name")
        elif topic in ("job.done", "job.cancelled", "job.failed"):
            if p.get("started_at") is not None:
                s.active_job, s.last_job = None, p.get("name")
        await self.bus.publish("state.changed", s.snapshot())
