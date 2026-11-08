"""SVG -> device-independent polylines (millimetres) with transforms."""
from __future__ import annotations

import io
import math
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from svgpathtools import svg2paths2

from .types import Polyline

PX_PER_MM = 96 / 25.4
MAX_SVG_POINTS = 100_000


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


def _svg_length_mm(value: str | None) -> float | None:
    if value is None:
        return None
    match = re.fullmatch(
        r"\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*([a-zA-Z]*)\s*",
        value,
    )
    if not match:
        return None
    length = float(match.group(1))
    unit = match.group(2).lower()
    mm_per_unit = {
        "": 25.4 / 96,
        "px": 25.4 / 96,
        "mm": 1.0,
        "cm": 10.0,
        "in": 25.4,
        "pt": 25.4 / 72,
        "pc": 25.4 / 6,
    }.get(unit)
    if mm_per_unit is None or not math.isfinite(length) or length <= 0:
        return None
    length_mm = length * mm_per_unit
    return length_mm if math.isfinite(length_mm) and length_mm > 0 else None


def _svg_units_per_mm(root: ET.Element) -> float:
    view_box = root.get("viewBox")
    if not view_box:
        return PX_PER_MM
    try:
        _, _, view_width, view_height = map(float, re.split(r"[\s,]+", view_box.strip()))
    except ValueError:
        return PX_PER_MM
    if not math.isfinite(view_width) or not math.isfinite(view_height) or view_width <= 0 or view_height <= 0:
        return PX_PER_MM

    scales = []
    width_mm = _svg_length_mm(root.get("width"))
    height_mm = _svg_length_mm(root.get("height"))
    if width_mm is not None:
        scales.append(view_width / width_mm)
    if height_mm is not None:
        scales.append(view_height / height_mm)
    units_per_mm = max(scales, default=PX_PER_MM)
    return units_per_mm if math.isfinite(units_per_mm) and units_per_mm > 0 else PX_PER_MM


def _flatten(paths, tolerance_mm: float, units_per_mm: float = PX_PER_MM) -> list[Polyline]:
    if not math.isfinite(tolerance_mm) or tolerance_mm <= 0:
        raise ValueError("tolerance must be finite and greater than zero")
    polys: list[Polyline] = []
    point_count = 0
    for path in paths:
        for sub in path.continuous_subpaths():
            pts: Polyline = []
            for seg in sub:
                length_mm = seg.length() / units_per_mm
                if not math.isfinite(length_mm) or length_mm < 0:
                    raise ValueError("SVG contains non-finite geometry")
                samples = length_mm / tolerance_mm
                if not math.isfinite(samples):
                    raise ValueError("SVG contains excessive geometry")
                n = 1 if seg.__class__.__name__ == "Line" else max(2, int(samples))
                required = n + (not pts)
                if point_count + required > MAX_SVG_POINTS:
                    raise ValueError("SVG exceeds the point limit")
                point_count += required
                if not pts:
                    p = seg.point(0)
                    point = (p.real / units_per_mm, p.imag / units_per_mm)
                    if not all(map(math.isfinite, point)):
                        raise ValueError("SVG contains non-finite geometry")
                    pts.append(point)
                for i in range(1, n + 1):
                    p = seg.point(i / n)
                    point = (p.real / units_per_mm, p.imag / units_per_mm)
                    if not all(map(math.isfinite, point)):
                        raise ValueError("SVG contains non-finite geometry")
                    pts.append(point)
            if len(pts) > 1:
                polys.append(pts)
    return polys


def bounds(paths: list[Polyline]) -> tuple[float, float, float, float]:
    xs = [p[0] for pl in paths for p in pl]
    ys = [p[1] for pl in paths for p in pl]
    return min(xs), min(ys), max(xs), max(ys)


def import_svg(data: bytes, tolerance_mm: float = 0.2) -> ImportResult:
    root = ET.fromstring(data)
    if any("transform" in element.attrib for element in root.iter()):
        raise ValueError("SVG transforms are not supported")
    paths, _, _ = svg2paths2(io.StringIO(data.decode("utf-8")))
    polys = _flatten(paths, tolerance_mm, _svg_units_per_mm(root))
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
            perimeter = sum(math.dist(a, b) for a, b in zip(pl, pl[1:]))
            if perimeter == 0:
                res.append(pl)
                continue
            if overcut_mm > perimeter:
                raise ValueError("overcut exceeds the closed contour perimeter")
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
