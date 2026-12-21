# Security

## API key

Set `KUTTER_API_KEY` to require the key on every `/api/v1` endpoint (except `/api/v1/health`) and on `/ws`.

- REST: header `X-API-Key: <key>`
- WebSocket: header `X-API-Key` or query `?api_key=<key>` (browsers cannot set headers on WebSocket)

Comparison is constant-time. Without a key the API is open: only run it on a trusted network or behind a reverse proxy with TLS and authentication.

## Notes

- The key is a shared secret, not per-user auth. Keep it out of the repository (use `.env`, see `.gitignore`).
- Query-string keys can end up in proxy logs.
- `KUTTER_CORS_ORIGINS` defaults to `*`; restrict it in production.
- Uploads are size-limited and stored under their SHA-256 name; original filenames are only stored as metadata.
- Webhooks can reach internal URLs; only trusted users should be able to register them.
- Server themes are read from a read-only mount and restricted to allowlisted hex-color variables. Browsers revalidate theme data and local overrides before applying them; arbitrary CSS and URLs are not supported. Theme authors can still choose inaccessible color combinations, so use the recovery instructions in [frontend.md](frontend.md#appearance).
