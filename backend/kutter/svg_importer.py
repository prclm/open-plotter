"""SVG -> device-independent polylines (millimetres) with transforms."""
from __future__ import annotations

import io
import math
from dataclasses import dataclass

from svgpathtools import svg2paths2

from .types import Polyline

PX_PER_MM = 96 / 25.4


@dataclass
class Transform:
    scale: float = 1.0
    rotate_deg: float = 0.0
    mirror_x: bool = False
    mirror_y: bool = False
    offset_x_mm: float = 0.0
    offset_y_mm: float = 0.0


@dataclass
class ImportResult:
    paths: list[Polyline]
    width_mm: float
    height_mm: float


def _flatten(path, tolerance_mm: float) -> list[Polyline]:
    polys: list[Polyline] = []
    for sub in path.continuous_subpaths():
        pts: Polyline = []
        for seg in sub:
            length_mm = seg.length() / PX_PER_MM
            n = 1 if seg.__class__.__name__ == "Line" else max(2, int(length_mm / tolerance_mm))
            if not pts:
                p = seg.point(0)
                pts.append((p.real / PX_PER_MM, p.imag / PX_PER_MM))
            for i in range(1, n + 1):
                p = seg.point(i / n)
                pts.append((p.real / PX_PER_MM, p.imag / PX_PER_MM))
        if len(pts) > 1:
            polys.append(pts)
    return polys


def bounds(paths: list[Polyline]) -> tuple[float, float, float, float]:
    xs = [p[0] for pl in paths for p in pl]
    ys = [p[1] for pl in paths for p in pl]
    return min(xs), min(ys), max(xs), max(ys)


def import_svg(data: bytes, tolerance_mm: float = 0.2) -> ImportResult:
    paths, _, _ = svg2paths2(io.StringIO(data.decode("utf-8")))
    polys = [pl for p in paths for pl in _flatten(p, tolerance_mm)]
    if not polys:
        raise ValueError("SVG contains no drawable paths")
    x0, y0, x1, y1 = bounds(polys)
    polys = [[(x - x0, y - y0) for x, y in pl] for pl in polys]
    return ImportResult(polys, x1 - x0, y1 - y0)


def apply_transform(paths: list[Polyline], t: Transform, material_width_mm: float | None = None) -> list[Polyline]:
    """Scale, mirror, rotate (about centre), then normalise to origin + offset.

    Y axis is flipped so SVG (y down) maps to plotter (y up). Raises if the
    result exceeds material_width_mm along the plotter's X axis.
    """
    cx, cy = (v / 2 for v in bounds(paths)[2:])
    ang = math.radians(t.rotate_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    out: list[Polyline] = []
    for pl in paths:
        new: Polyline = []
        for x, y in pl:
            x, y = (x - cx) * t.scale, (y - cy) * t.scale
            if t.mirror_x:
                x = -x
            if t.mirror_y:
                y = -y
            x, y = x * ca - y * sa, x * sa + y * ca
            new.append((x, -y))
        out.append(new)
    x0, y0, x1, _ = bounds(out)
    out = [[(x - x0 + t.offset_x_mm, y - y0 + t.offset_y_mm) for x, y in pl] for pl in out]
    if material_width_mm is not None and (x1 - x0) + t.offset_x_mm > material_width_mm + 1e-6:
        raise ValueError(f"design ({x1 - x0 + t.offset_x_mm:.1f} mm) exceeds material width {material_width_mm} mm")
    return out


def apply_overcut(paths: list[Polyline], overcut_mm: float) -> list[Polyline]:
    """Extend closed contours past their start point so the blade swivel leaves no uncut corner."""
    if overcut_mm <= 0:
        return paths
    res: list[Polyline] = []
    for pl in paths:
        if len(pl) > 2 and math.dist(pl[0], pl[-1]) < 1e-6:
            extra: Polyline = []
            remaining = overcut_mm
            for a, b in zip(pl, pl[1:]):
                d = math.dist(a, b)
                if d == 0:
                    continue
                if d >= remaining:
                    t = remaining / d
                    extra.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
                    remaining = 0
                    break
                extra.append(b)
                remaining -= d
            pl = pl + extra
        res.append(pl)
    return res
