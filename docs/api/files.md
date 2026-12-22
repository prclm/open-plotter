# Files, conversion and materials API

| Method | Path | Description |
|---|---|---|
| POST | `/api/v1/files` | Upload SVG (multipart field `file`); returns file record (deduplicated by SHA-256) |
| POST | `/api/v1/files/code` | Store pasted SVG source (`{"name": "pasted.svg", "svg": "<svg>..."}`); returns file record (deduplicated by SHA-256) |
| POST | `/api/v1/files/preview-code` | Validate and preview SVG source (`{"svg": "<svg>..."}`) without saving it |
| GET | `/api/v1/files` | List files |
| GET | `/api/v1/files/{id}` | File metadata (`width_mm`, `height_mm`) |
| DELETE | `/api/v1/files/{id}` | Delete file and its stored upload |
| POST | `/api/v1/files/{id}/preview` | Transformed polylines in mm for rendering |
| POST | `/api/v1/files/{id}/convert` | Generate device commands (does not send anything) |
| GET/POST | `/api/v1/materials` | List / create material profiles |
| DELETE | `/api/v1/materials/{id}` | Delete a material |

## Transform / convert parameters (`preview`, `convert`)

| Field | Default | Notes |
|---|---|---|
| `scale` | 1.0 | > 0 |
| `rotate_deg` | 0 | about the design centre |
| `mirror_x`, `mirror_y` | false | |
| `offset_x_mm`, `offset_y_mm` | 0 | ≥ 0, applied after normalisation |
| `speed` | 30 | 1-80 (`VS`) |
| `force` | 100 | 0-500 (`FS`) |
| `material_id` | null | uses the material's width |
| `material_width_mm` | null | overrides the material width |
| `overcut_mm` | 0 | 0-10 |
| `tolerance_mm` | 0.2 | curve flattening |

## Responses

`preview`: `{"width_mm": 100.0, "height_mm": 50.0, "paths": [[[x, y], ...]]}`

`convert`: `{"driver": "hpgl", "width_mm": ..., "height_mm": ..., "lines": ["VS30;", ...], "count": 12}`

Errors: `404` unknown file/material, `413` uploaded or pasted SVG too large, `422` invalid SVG or design wider than the material.

## Optional AI chat

`GET /api/v1/chat/status` returns `{"enabled": true}` when configured.
`GET /api/v1/chat/settings` returns the effective model, prompts, timeout and
output token limit, plus booleans indicating whether the provider URL and key
are configured. It never returns the URL or key. `PUT /api/v1/chat/settings`
updates the model, both prompts, timeout (5–300 seconds) and output token limit
(1–2,048); these values are persisted in the backend settings database.
The settings request body is limited to 80 KiB. Environment values provide
initial defaults for these editable fields.
`KUTTER_AI_BASE_URL` and `KUTTER_AI_API_KEY` remain environment-only.
`POST /api/v1/chat/completions` accepts
`{"messages": [{"role": "user", "content": "Draw a flower"}]}` and returns
`{"content": "..."}`. Roles are `user` or `assistant`; the server supplies the
system prompt and calls the configured provider. These endpoints use the same
API-key authentication as the other `/api/v1` routes. See
[deployment.md](../deployment.md#optional-ai-chat) for configuration and privacy.
Requests are limited to 20 messages, 8,000 UTF-8 bytes per message and 64,000
bytes total; the chat request body is limited to 128 KiB. The provider is asked
for at most 2,048 output tokens; its response is limited to 256 KiB and the
returned message to 8,000 UTF-8 bytes. Requests time out after the configured
5–300 seconds (120 seconds by default). The dashboard sends the most recent
history that fits these limits.

`POST /api/v1/chat/theme-completions` accepts the same message format and
limits, but uses the separate theme system prompt. It returns `{"content":
"..."}` containing a JSON object of approved CSS variables and hex colors.
Malformed or invalid provider output is rejected with `502`. This endpoint
does not write or modify server themes.

## Material profile

```json
{"name": "Vinyl 500", "width_mm": 500, "speed": 30, "force": 120, "blade_offset_mm": 0.25, "overcut_mm": 0.5}
```
