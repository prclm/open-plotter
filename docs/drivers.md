# Drivers

A driver translates device-independent geometry and settings into wire commands.
Some protocol-specific assumptions currently remain outside the driver; see
the [architecture review](architecture-review.md#p1-complete-protocol-and-device-boundaries)
and issues #41 and #48 before extending support.

## Interface (`PlotterDriver`)

| Member | Purpose |
|---|---|
| `capabilities` | `DeviceCapabilities`: model, protocol, `units_per_mm`, speed/force ranges, max width |
| `init_sequence()` | Lines sent before a job (HPGL: `IN;`, `PA;`) |
| `set_speed(v)` / `set_force(v)` | Single command line |
| `generate(paths, speed, force)` | Job body for polylines in millimetres |
| `end_sequence()` | Lines sent after a job (HPGL: `PU;`, `!PG;`) |
| `terminator()` | Bytes appended to every line (default `\n`) |

The job queue sends `init_sequence + job body + end_sequence`, so stored job bodies never contain framing.

## Adding a device or protocol

1. Subclass `PlotterDriver` in `kutter/drivers/<name>.py`.
2. Register it: `register("<name>", MyDriver)` in `drivers/__init__.py`.
3. Select it with `KUTTER_DRIVER=<name>`.
4. Add tests under `backend/tests/`.

```python
class MyDriver(PlotterDriver):
    name = "mine"
    def __init__(self):
        self.capabilities = DeviceCapabilities("Model X", "gpgl", units_per_mm=20.0)
    ...
```

## Built-in drivers

| Name | Protocol | Notes |
|---|---|---|
| `hpgl` | HPGL | Defaults match HELO HSP-720: 40 units/mm (0.025 mm), speed 1-80, force 0-500 |

See [hpgl-reference.md](hpgl-reference.md) for the HPGL subset.
