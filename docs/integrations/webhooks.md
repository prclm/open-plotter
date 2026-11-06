# Webhooks

Kutraker POSTs JSON to registered URLs when matching events occur.

## Manage

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/webhooks` | List (secrets are never returned; `has_secret` flag instead) |
| POST | `/api/v1/webhooks` | `{"url": "https://...", "events": "job.done,job.failed", "secret": "optional"}` |
| DELETE | `/api/v1/webhooks/{id}` | Remove |

`events` is a comma-separated list: exact topics (`job.done`), prefixes (`job.*`, `plotter.*`) or `*`.

## Delivery

```json
POST <url>
Content-Type: application/json
X-Kutter-Signature: <hex HMAC-SHA256 of the raw body, only if a secret is set>

{"event": "job.done", "data": {"id": 7, "name": "Sticker", "state": "done", "queue_length": 0}}
```

- Delivered in the background (5 s timeout); failures are logged, not retried.
- `terminal.*`, `job.progress` and `state.*` events are not sent.
- Verify the signature on the receiver: `hmac.new(secret, body, sha256).hexdigest()` compared in constant time.
- URLs are configured by an authenticated admin; do not expose the API to untrusted users (a webhook can target internal hosts).
