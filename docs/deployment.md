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

Server and deployment settings use environment variables prefixed `KUTTER_`
(see `.env.example` and `backend/kutraker/config.py`). AI runtime settings can
also be changed from dashboard Settings and are persisted in the backend
database:

| Variable | Default | Description |
|---|---|---|
| `KUTTER_API_KEY` | unset | Require `X-API-Key` (see [security.md](security.md)) |
| `KUTTER_DRIVER` | `hpgl` | Plotter driver ([drivers.md](drivers.md)) |
| `KUTTER_CORS_ORIGINS` | `["*"]` | JSON list |
| `KUTTER_MAX_UPLOAD_BYTES` | 10485760 | Upload limit; nginx allows 11 MiB for multipart overhead and must be adjusted if this limit is increased |
| `KUTTER_THEMES_DIR` | `/data/themes` | Backend directory for theme JSON files; Compose sets this to the read-only `/themes` mount |
| `KUTTER_AI_BASE_URL` | unset | OpenAI-compatible API base URL, including `/v1` |
| `KUTTER_AI_API_KEY` | unset | Provider API key, kept on the backend |
| `KUTTER_AI_MODEL` | unset | Initial model value; editable in dashboard Settings |
| `KUTTER_AI_SYSTEM_PROMPT` | built-in SVG prompt | Initial motif prompt; editable in dashboard Settings |
| `KUTTER_AI_THEME_SYSTEM_PROMPT` | built-in theme prompt | Initial theme prompt; editable in dashboard Settings |
| `KUTTER_AI_TIMEOUT_SECONDS` | `120` | Initial timeout in seconds (5–300); editable in dashboard Settings |
| `KUTTER_AI_MAX_OUTPUT_TOKENS` | `2048` | Initial output token limit (1–2048); editable in dashboard Settings |
| `KUTTER_MQTT_*` | | See [integrations/mqtt.md](integrations/mqtt.md) |

### Server themes

Compose mounts `./themes` into the backend at `/themes` read-only. Set
`KUTTER_THEMES_HOST_DIR` in `.env` to use another host directory. The backend
runs as UID 1000, so that directory and its files must be readable by it.
Outside Compose, set `KUTTER_THEMES_DIR` to a read-only mounted directory.
The directory may be absent or empty. Changes to files are reflected when
clients refresh the theme list; the API never writes to the directory.

Each theme is a UTF-8 JSON file, at most 16 KiB, named with a letter or digit
followed by up to 63 letters, digits, underscores or hyphens and `.json`.
For example, `ocean.json`:

```json
{
  "name": "Ocean",
  "variables": {
    "--app-bg": "#102030",
    "--app-surface": "#203850",
    "--app-accent": "#0088cc"
  }
}
```

Only `name` and a non-empty `variables` object are allowed. Names must be
non-blank and at most 80 characters. The allowed variables are `--app-bg`,
`--app-surface`, `--app-surface-raised`, `--app-border`, `--app-text`,
`--app-muted`, `--app-accent`, and `--app-accent-hover`. Each value must be a
hex color in `#RGB`, `#RGBA`, `#RRGGBB`, or `#RRGGBBAA` form. Missing
variables use the built-in defaults. Invalid files, duplicate keys, symlinks,
CSS rules, imports and URLs are not accepted. The authenticated
`GET /api/v1/themes` endpoint lists valid files, without exposing file paths.
See [frontend.md](frontend.md#appearance) for browser controls and recovery.

### Optional AI chat

Set `KUTTER_AI_BASE_URL` and `KUTTER_AI_API_KEY` in `.env` to configure the
provider, then restart the backend. Set the model, motif and theme prompts,
timeout and output token limit on the dashboard's Settings page. Those values
are persisted in the backend settings database and take effect immediately;
existing environment values provide their initial defaults. The provider URL
and key are never returned to the browser.

The backend sends the conversation and system prompt to the configured
provider; do not send confidential information unless you trust that provider.
Conversation history is stored in the browser's local storage and can be
cleared in the chat. Set `KUTTER_API_KEY` and use HTTPS to restrict access to
settings and chat and avoid unauthorized provider charges. See [security.md](security.md).

Generated SVG is untrusted: the preview uses the normal plotter geometry
importer without creating a file. Saving requires an explicit action; inspect
the preview before saving or plotting. Provider errors and invalid SVG are
shown in the dashboard.

The Appearance settings also offer a separate theme chat. Its system prompt is
editable on the dashboard Settings page; even with a custom prompt, responses
must be a non-empty JSON object of the approved variables and hex
colors listed above. Invalid responses are rejected. The generated colors are
previewed before explicit acceptance as browser-local overrides; server theme
files are never modified. The theme conversation is stored separately from
the dashboard chat and can be cleared independently.

## Notes

- No TLS in the bundled nginx; put a TLS reverse proxy in front for anything beyond a trusted LAN, and set an API key.
- The backend must run as a single process (job queue and serial port are in-memory singletons); do not scale it.
- Verified: both images build; the backend runs as non-root, writes to the `/data` volume, and the API, SPA routing and uploads work through nginx. The `docker compose` command itself and real serial hardware were not available for testing.
