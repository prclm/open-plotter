"""Polylines (mm) -> HPGL command lines."""
from __future__ import annotations

from typing import TYPE_CHECKING

from .svg_importer import Polyline

if TYPE_CHECKING:
    from .drivers.base import PlotterDriver

UNITS_PER_MM = 40.0  # HPGL: 0.025 mm / unit
MAX_COORDS_PER_PD = 100


def generate_hpgl(
    paths: list[Polyline],
    *,
    speed: int,
    force: int,
    drv: "PlotterDriver | None" = None,
    wrap: bool = True,
    units_per_mm: float = UNITS_PER_MM,
) -> list[str]:
    """Return HPGL lines. With wrap=True include IN/PA/VS/FS header and !PG footer."""
    u = lambda v: int(round(v * units_per_mm))  # noqa: E731
    lines: list[str] = []
    if wrap:
        lines += ["IN;", "PA;"]
    lines += [f"VS{speed};", f"FS{force};"]
    for pl in paths:
        if len(pl) < 2:
            continue
        lines.append(f"PU{u(pl[0][0])},{u(pl[0][1])};")
        rest = pl[1:]
        for i in range(0, len(rest), MAX_COORDS_PER_PD):
            chunk = rest[i : i + MAX_COORDS_PER_PD]
            lines.append("PD" + ",".join(f"{u(x)},{u(y)}" for x, y in chunk) + ";")
    lines.append("PU;")
    if wrap:
        lines.append("!PG;")
    return lines
