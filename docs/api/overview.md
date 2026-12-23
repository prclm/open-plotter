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

## Optional motif provider

`GET /api/v1/motifs/status` reports the configured adapter, not provider
readiness. The authenticated `/api/v1/motifs/` routes forward the supported
ShapeBuddy v1 session, brief revision, refinement, approval, generation,
candidate processing, operation cancellation, deletion and artifact
operations. Their paths, payloads, response bodies, `Idempotency-Key` and
`If-Match` semantics follow the
[ShapeBuddy HTTP API](https://github.com/prclm/shape-journey/blob/main/docs/api.md).
The adapter exposes only an allowlist, does not forward arbitrary URLs or
query parameters, and does not expose the upstream operator-resolution
endpoint. Upstream errors retain their `{"error": ...}` shape; adapter errors
use `{"detail": ...}`. A 502 on a mutation may mean the outcome is unknown;
use request lookup and never automatically repeat paid work.

JSON request and response bodies are limited to 1 MiB and downloaded
artifacts to 20 MiB. Artifact responses are attachments with `nosniff`;
SVGs still go through the ordinary Open Plotter preview and import checks.
See [deployment.md](../deployment.md#optional-shape-buddy-provider) for
configuration and trust boundaries.

See the linked area documents for the current endpoints and their limitations.

## WebSocket `/ws`

The server pushes every EventBus event as `{"event": "<topic>", "data": {...}}`. On connect the client first receives the current `state.changed` snapshot. Client messages are ignored (used as keep-alive). Topics are listed in [../architecture.md](../architecture.md).
