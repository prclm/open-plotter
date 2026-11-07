from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from ..types import Polyline


@dataclass
class DeviceCapabilities:
    model: str
    protocol: str
    units_per_mm: float
    speed_range: tuple[int, int] | None = None
    force_range: tuple[int, int] | None = None
    max_width_mm: float | None = None
    extras: dict = field(default_factory=dict)


class PlotterDriver(ABC):
    """A driver turns device-independent geometry/settings into wire commands.

    Add a new plotter/protocol by subclassing and registering in drivers/__init__.py.
    """

    name: str
    capabilities: DeviceCapabilities

    @abstractmethod
    def init_sequence(self) -> list[str]: ...

    @abstractmethod
    def set_speed(self, value: int) -> str: ...

    @abstractmethod
    def set_force(self, value: int) -> str: ...

    @abstractmethod
    def end_sequence(self) -> list[str]: ...

    @abstractmethod
    def generate(self, paths: list[Polyline], *, speed: int, force: int) -> list[str]:
        """Return a list of command lines (one write unit each)."""

    def terminator(self) -> bytes:
        return b"\n"

    def pen_state_after(self, line: str, pen_down: bool) -> bool:
        return pen_down

    def pen_up_command(self) -> str:
        return "PU;"

    def pen_down_command(self) -> str:
        return "PD;"
