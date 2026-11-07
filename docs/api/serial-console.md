# Serial, console and status API

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/serial/ports` | List serial ports (`device`, `description`, `hwid`) |
| POST | `/api/v1/serial/connect` | Open a port; returns status |
| POST | `/api/v1/serial/disconnect` | Close the port; returns status |
| GET | `/api/v1/status` | Current plotter state |
| GET | `/api/v1/drivers` | Registered driver names |
| POST | `/api/v1/console/send` | Send raw command lines |
| WS | `/ws` | Live events (terminal TX/RX, state) |

## Connect

```json
POST /api/v1/serial/connect
{"port": "/dev/ttyUSB0", "baudrate": 9600, "bytesize": 8, "parity": "N", "stopbits": 1}
```

Defaults match the HSP-720 (9600 8N1, no flow control). Failure to open the port returns `502`.

## Status

```json
{"connected": true, "port": "/dev/ttyUSB0", "baudrate": 9600,
 "speed": 30, "force": 200, "last_error": null, "driver": "hpgl", "model": "HELO HSP-720"}
```

`speed`/`force` are the last `VS`/`FS` values sent; they are `null` until the first one is sent.

## Console

```json
POST /api/v1/console/send
{"command": "IN;\nVS30;\nFS200;"}
```

Each non-empty line is written separately with the driver's terminator. Returns `{"sent": 3}`. `409` if not connected, `422` for non-ASCII input.

## Terminal events (WebSocket)

`terminal.tx` / `terminal.rx` carry `{"data": "..."}`; the UI renders them as the HPGL terminal. If the USB adapter disappears, `plotter.error` and `plotter.disconnected` are emitted.
