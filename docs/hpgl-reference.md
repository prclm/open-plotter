# HPGL reference (subset)

Supported by the HELO HSP-720 and emitted by `generate_hpgl`.

| Command | Meaning |
|---|---|
| `IN;` | Initialise |
| `PA;` | Absolute plot mode |
| `PU x,y;` / `PU;` | Pen up (optionally move) |
| `PD x,y,...;` | Pen down, draw through coordinates |
| `VS n;` | Velocity/speed |
| `FS n;` | Force/pressure |
| `!PG;` | Eject page / end job |

Coordinates are integers in plotter units (1 unit = 0.025 mm, i.e. 40 units/mm).

## Example

```
IN;
PA;
VS30;
FS200;
PU1000,1000;
PD5000,1000,5000,5000,1000,5000,1000,1000;
PU;
!PG;
```

## Generator behaviour

- One `PU x,y;` per polyline, then `PD` lines.
- `PD` lines are chunked to at most 100 coordinate pairs to stay within device buffer limits.
- `wrap=True` adds `IN;PA;` header and `!PG;` footer (standalone use); drivers use `wrap=False` and the queue frames the job.

## Serial parameters

9600 baud, 8 data bits, no parity, 1 stop bit, no flow control.
