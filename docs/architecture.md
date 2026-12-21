# Architecture

```
┌────────────┐  REST + WS   ┌────────────────────────────┐   Python API   ┌─────────────────────────┐
│  Kutsail   │ ───────────▶ │  Kutraker                  │ ─────────────▶ │  Kutter                 │
│  (Vue 3)   │ ◀─────────── │  FastAPI, MQTT, webhooks   │ ◀───────────── │  Drivers, serial, jobs  │
└────────────┘    events    └────────────────────────────┘    EventBus    └───────────┬─────────────┘
                                                                                      │ Transport
                                                                                 USB serial (CH341)
                                                                                      ▼
                                                                                HELO HSP-720
```

## Layers

- **Kutter** (`backend/kutter`): device controller. Knows transport (serial), protocol drivers (HPGL), geometry (SVG → polylines) and job execution. It has **no** dependency on FastAPI, the database or MQTT.
- **Kutraker** (`backend/kutraker`): API layer. Wires Kutter, the database and integrations together; exposes REST/WebSocket; subscribes to the EventBus.
- **Kutsail** (`frontend`): pure SPA. Talks only to the Kutraker API.

## Loose coupling

1. **EventBus** (`kutter/events.py`): Kutter publishes events (`plotter.connected`, `job.progress`, `terminal.rx`, ...). WebSocket, MQTT and webhooks are equal subscribers.
2. **Protocols instead of implementations**: persistence is injected into `JobQueue` as a `JobStore`; the transport is injected into `SerialManager` as a factory.
3. **Driver abstraction** (`kutter/drivers`): geometry is device-independent (millimetres), and drivers generate protocol commands. Some units and command assumptions still exist outside drivers; see the [architecture review](architecture-review.md#p1-complete-protocol-and-device-boundaries).
4. **Versioned API** (`/api/v1`): frontend and integrations are isolated from backend internals.

## Event topics

| Topic | Payload |
|---|---|
| `plotter.connected` / `plotter.disconnected` / `plotter.error` | port, baudrate / error text |
| `terminal.tx` / `terminal.rx` | `data` |
| `state.changed` | status snapshot |
| `job.queued/started/progress/paused/resumed/done/cancelled/failed` | job object |

## Extensibility (other plotters / protocols)

A driver subclass and registry entry are the current starting point for a new
protocol ([drivers.md](drivers.md)); they do not yet isolate all device
assumptions. The transport is injectable through the `Transport` ABC, although
connection configuration currently uses serial-specific settings.

## Technology

Python 3.12, FastAPI, uvicorn, pydantic v2, pyserial, svgpathtools, paho-mqtt; Vue 3, TypeScript, Vite, TailwindCSS; SQLite; Docker Compose (`frontend`, `backend`).
