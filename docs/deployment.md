# Deployment (Docker Compose)

Two services:

| Service | Image | Role |
|---|---|---|
| `frontend` | nginx serving the built Kutsail SPA | Public entry point; proxies `/api/` and `/ws` to the backend |
| `backend` | Python 3.12 + uvicorn (Kutraker + Kutter) | Not published; reachable only from `frontend` |

## Quick start

```
cp .env.example .env      # adjust values
docker compose up -d --build
```

Open `http://<host>:8080` (`KUTTER_HTTP_PORT`).

## Serial device

The CH341 adapter is passed through with `devices:` as `/dev/ttyUSB0` inside the container. Set `KUTTER_SERIAL_DEVICE` in `.env` if the host path differs (check `ls /dev/ttyUSB*`). Set `KUTTER_SERIAL_GID` to the group ID that owns the host device, reported by `stat -c %g "$KUTTER_SERIAL_DEVICE"`; Compose adds that group to the backend container. The default is `20` (`dialout` on Debian). Select `/dev/ttyUSB0` in the UI. If you replug the adapter, the device node may change; restart the backend (`docker compose restart backend`).

## Data

The named volume `kutter-data` is mounted at `/data` (SQLite database `kutter.db`, uploads in `uploads/`). Back up the volume mounted by the running backend container with:

```
docker run --rm --volumes-from "$(docker compose ps -q backend):ro" -v "$PWD:/backup" busybox tar czf /backup/kutter-data.tgz -C /data .
```

## Configuration

All settings are environment variables prefixed `KUTTER_` (see `.env.example` and `backend/kutraker/config.py`):

| Variable | Default | Description |
|---|---|---|
| `KUTTER_API_KEY` | unset | Require `X-API-Key` (see [security.md](security.md)) |
| `KUTTER_DRIVER` | `hpgl` | Plotter driver ([drivers.md](drivers.md)) |
| `KUTTER_CORS_ORIGINS` | `["*"]` | JSON list |
| `KUTTER_MAX_UPLOAD_BYTES` | 10485760 | Upload limit; nginx allows 11 MiB for multipart overhead and must be adjusted if this limit is increased |
| `KUTTER_MQTT_*` | | See [integrations/mqtt.md](integrations/mqtt.md) |

## Notes

- No TLS in the bundled nginx; put a TLS reverse proxy in front for anything beyond a trusted LAN, and set an API key.
- The backend must run as a single process (job queue and serial port are in-memory singletons); do not scale it.
- Verified: both images build; the backend runs as non-root, writes to the `/data` volume, and the API, SPA routing and uploads work through nginx. The `docker compose` command itself and real serial hardware were not available for testing.
