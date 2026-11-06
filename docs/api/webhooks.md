# Webhooks API

See [../integrations/webhooks.md](../integrations/webhooks.md) for payloads, filters and signatures.

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/webhooks` | List webhooks |
| POST | `/api/v1/webhooks` | Create (`url` must be http/https) |
| DELETE | `/api/v1/webhooks/{id}` | Delete |
| GET | `/api/v1/health` | Unauthenticated liveness check, `{"ok": true}` |

Authentication: see [../security.md](../security.md).
