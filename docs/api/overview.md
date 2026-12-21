# API overview (Kutraker)

- Base path: `/api/v1`, JSON everywhere. Interactive docs: `/docs` (Swagger) and `/redoc`.
- Errors: standard FastAPI `{"detail": "..."}` with `409` (wrong state, e.g. not connected), `422` (validation), `502` (device/port error).
- Configuration via environment (`KUTTER_*`, see `backend/kutraker/config.py`).

## Endpoints by area

| Area | Document |
|---|---|
| Serial, console, status, WebSocket | [serial-console.md](serial-console.md) |
| Files, conversion, materials | [files.md](files.md) |
| Jobs | [jobs.md](jobs.md) |
| Webhooks, health | [webhooks.md](webhooks.md) |
| MQTT / Home Assistant | [../integrations/mqtt.md](../integrations/mqtt.md) |

`GET /api/v1/themes` lists validated themes from the configured read-only
directory. It uses the normal API-key guard; see
[deployment.md](../deployment.md#server-themes) for the format and allowlist.

See the linked area documents for the current endpoints and their limitations.

## WebSocket `/ws`

The server pushes every EventBus event as `{"event": "<topic>", "data": {...}}`. On connect the client first receives the current `state.changed` snapshot. Client messages are ignored (used as keep-alive). Topics are listed in [../architecture.md](../architecture.md).
