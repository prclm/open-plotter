# SVG to HPGL workflow

```
SVG upload ─▶ import_svg ─▶ apply_transform ─▶ apply_overcut ─▶ driver.generate ─▶ HPGL lines
              (flatten,     (scale, mirror,     (closed paths)   (units, PU/PD)
               mm, origin)   rotate, offset,
                             material width)
```

## Steps

The optional ShapeBuddy provider generates candidates without saving files
or starting jobs. Each candidate must pass the same cut-path preview and be
saved explicitly. Uploaded and pasted SVG files remain available independently.

1. **Import** (`kutter/svg_importer.py`): `svgpathtools` parses all paths; SVG transform attributes on shapes and groups are applied in nesting order, and curves are flattened to polylines using `tolerance_mm` (default 0.2 mm). SVG user units are converted to millimetres at 96 dpi, scaled to the physical root dimensions when a `viewBox` and absolute dimensions are provided. Geometry is moved so its bounding box starts at (0, 0).
2. **Transform**: scale → mirror → rotate (about the design centre) → flip Y (SVG is y-down, plotter y-up) → normalise to the origin → add offsets.
3. **Material width**: if the design plus X offset exceeds the material width (from a material profile or explicit `material_width_mm`), conversion fails with `422`.
4. **Overcut**: closed contours are extended by `overcut_mm` past their start point so blade swivel leaves no uncut corner. Full tangential blade-offset compensation is not implemented yet.
5. **Generate**: the active driver converts millimetres to device units ([hpgl-reference.md](hpgl-reference.md)).

## Limitations

- Only path-like geometry supported by `svgpathtools` (paths, lines, polylines, polygons, rects, circles, ellipses). Text must be converted to outlines.
- CSS transforms are rejected. For SVGs containing transform attributes, nested SVG viewports, style sheets, and `preserveAspectRatio="none"` or `slice` are not supported and are rejected rather than approximated. Review all generated cut paths before saving or cutting.
- Without a `viewBox` and absolute root dimensions, user units are assumed to be CSS pixels.
- Uploads are limited by `KUTTER_MAX_UPLOAD_BYTES` (default 10 MiB) and stored by SHA-256 under `KUTTER_UPLOAD_DIR`.
