"""Application context: the single place where Kutter objects are wired together."""
from __future__ import annotations

from dataclasses import dataclass

from kutter.drivers import PlotterDriver
from kutter.events import EventBus
from kutter.serial_manager import SerialManager
from kutter.state import StateTracker


@dataclass
class Context:
    bus: EventBus
    serial: SerialManager
    driver: PlotterDriver
    tracker: StateTracker

    def status(self) -> dict:
        return {**self.tracker.state.snapshot(), "driver": self.driver.name,
                "model": self.driver.capabilities.model}
