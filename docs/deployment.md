# Deployment (Docker Compose)

The default deployment has two services; ShapeBuddy is optional:

| Service | Image | Role |
|---|---|---|
| `frontend` | nginx serving the built Kutsail SPA | Public entry point; proxies `/api/` and `/ws` to the backend |
| `backend` | Python 3.12 + uvicorn (Kutraker + Kutter) | Not published; reachable only from `frontend` |
| `shapebuddy` | built from the separate source checkout | Optional motif service; private network plus loopback-only development port |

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
| `KUTTER_THEMES_DIR` | `/data/themes` | Backend directory for theme JSON files; Compose sets this to the read-only `/themes` mount |
| `KUTTER_AI_BASE_URL` | unset | OpenAI-compatible API base URL, including `/v1` |
| `KUTTER_AI_API_KEY` | unset | Provider API key, kept on the backend |
| `KUTTER_AI_MODEL` | unset | Provider model name |
| `KUTTER_AI_THEME_SYSTEM_PROMPT` | built-in theme prompt | Override the separate prompt for theme generation |
| `KUTTER_MOTIF_PROVIDER` | unset | Optional motif adapter; currently `shape_journey` |
| `KUTTER_SHAPE_JOURNEY_URL` | unset | ShapeBuddy API origin on a trusted private network (legacy configuration name) |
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

### Optional AI theme chat

Set the AI base URL, API key and model in `.env` to enable the theme chat,
then restart the backend. The backend sends the conversation and system prompt
to the configured provider; do not send confidential information unless you
trust that provider. Conversation history is stored in the browser's local
storage and can be cleared in the chat. The provider key is never sent to the
browser. Set `KUTTER_API_KEY` and use HTTPS to restrict access to the chat and
avoid unauthorized provider charges. See [security.md](security.md).

The Appearance settings offer a theme chat. Its system prompt can
be overridden with `KUTTER_AI_THEME_SYSTEM_PROMPT`; even with a custom prompt,
responses must be a non-empty JSON object of the approved variables and hex
colors listed above. Invalid responses are rejected. The generated colors are
previewed before explicit acceptance as browser-local overrides; server theme
files are never modified. The theme conversation can be cleared independently.
The legacy design chat and its API have been removed. Existing browser-local
design-chat history is not automatically deleted, but is no longer shown.
`KUTTER_AI_SYSTEM_PROMPT` is accepted for existing configurations and ignored.

### Optional ShapeBuddy provider

ShapeBuddy is disabled by default. The `shapebuddy` Compose profile builds
the separate service from its [source repository](https://github.com/prclm/shape-journey)
and starts it alongside Open Plotter. No published image is assumed. The
default source directory is `../shape-journey`; set `SHAPEBUDDY_SOURCE_DIR`
to use another checkout. Set `KUTTER_MOTIF_PROVIDER=shape_journey` and
`KUTTER_SHAPE_JOURNEY_URL=http://shapebuddy:8000` in the backend environment.
These legacy identifiers remain unchanged for compatibility.

The backend and ShapeBuddy share a dedicated Compose network. ShapeBuddy has
no token or per-user authorization; trust every network participant and the
Docker host. Its port is also bound to `127.0.0.1:18001` for local development:
local users and processes can access it without authentication. Change the
host port with `SHAPEBUDDY_HOST_PORT`; do not forward or expose it publicly.
Open Plotter's optional shared API key protects its adapter, not direct access
to ShapeBuddy.

Set these variables in the environment used to launch Compose. Use Codespaces
secrets or another secret manager, not tracked files, for credentials:

| Launch environment | ShapeBuddy container |
|---|---|
| `SHAPEBUDDY_AI_BASE_URL` | `LITELLM_BASE_URL` |
| `SHAPEBUDDY_AI_API_KEY` | `LITELLM_API_KEY` |
| `SHAPEBUDDY_AI_MODEL_IMAGE` | `LITELLM_IMAGE_MODEL` |
| `SHAPEBUDDY_AI_MODEL_REFINE` | `LITELLM_REFINEMENT_MODEL` |

All four values are required when the profile starts. The base URL must be
reachable from the ShapeBuddy container, normally include `/v1`, and
provide the upstream chat and image endpoints. The image model must support
the requested batch size. Do not commit credentials or include them in
images. Avoid printing the resolved Compose configuration, which includes
the key.

From the Open Plotter checkout, for example:

```sh
mise run shape-buddy-install
mise exec -- docker compose --profile shapebuddy up -d --build
```

The install task clones the source if absent and builds the service; it does
not update an existing checkout. Compose stores service data in a new
`shapebuddy-data` named volume. It does not automatically migrate volumes
from separately deployed services. Back up or explicitly migrate such data
before switching, if it must be retained. Changing provider settings requires
recreating the service; changing backend settings requires restarting it.
The adapter can still point to a separately deployed compatible service.

The fixed, authenticated `/api/v1/motifs` adapter exposes only the supported
session, operation, generation, processing, deletion and artifact endpoints,
not arbitrary upstream URLs. Bodies and responses are bounded; redirects and
automatic retries are disabled. The provider interface is independent of
Kutter, files and device control. Additional providers must implement this
session/brief/generation contract and be explicitly registered; this is not
a general-purpose runtime plugin loader.

The configured service stores ideas and sends refinement and generation
requests to its provider. Those requests may be billable. ShapeBuddy records
keys in browser local storage before sending, looks them up after interruption,
and does not automatically retry. If storage is unavailable, it cannot start
a request. Unknown outcomes and deletion blockers require reconciliation;
do not assume that cancellation or a timeout avoided provider execution or
charges. Only explicit confirmation saves a candidate, after the existing
Open Plotter preview. No action in this workflow starts a plotter job.

## Notes

- No TLS in the bundled nginx; put a TLS reverse proxy in front for anything beyond a trusted LAN, and set an API key.
- The backend must run as a single process (job queue and serial port are in-memory singletons); do not scale it.
- Verified: both images build; the backend runs as non-root, writes to the `/data` volume, and the API, SPA routing and uploads work through nginx. The `docker compose` command itself and real serial hardware were not available for testing.
