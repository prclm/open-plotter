from __future__ import annotations

from ..hpgl_generator import generate_hpgl
from ..types import Polyline
from .base import DeviceCapabilities, PlotterDriver


class HPGLDriver(PlotterDriver):
    """Generic HPGL driver; defaults match the HELO HSP-720."""

    name = "hpgl"

    def __init__(self, model: str = "HELO HSP-720") -> None:
        self.capabilities = DeviceCapabilities(
            model=model,
            protocol="hpgl",
            units_per_mm=40.0,  # 1 HPGL unit = 0.025 mm
            speed_range=(1, 80),
            force_range=(0, 500),
        )

    def init_sequence(self) -> list[str]:
        return ["IN;", "PA;"]

    def set_speed(self, value: int) -> str:
        return f"VS{value};"

    def set_force(self, value: int) -> str:
        return f"FS{value};"

    def end_sequence(self) -> list[str]:
        return ["PU;", "!PG;"]

    def generate(self, paths: list[Polyline], *, speed: int, force: int) -> list[str]:
        return generate_hpgl(
            paths,
            speed=speed,
            force=force,
            drv=self,
            wrap=False,
            units_per_mm=self.capabilities.units_per_mm,
        )
