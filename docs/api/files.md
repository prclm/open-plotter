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
| PATCH | `/api/v1/materials/{id}` | Set or clear a material's preview color |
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

## Optional AI theme chat

`GET /api/v1/chat/status` returns `{"enabled": true}` when configured.
`POST /api/v1/chat/theme-completions` accepts
`{"messages": [{"role": "user", "content": "Suggest a theme"}]}`.
Roles are `user` or `assistant`; the server supplies the theme system prompt.
Requests are limited to 20 messages, 8,000 UTF-8 bytes per message, 64,000
bytes total and a 128 KiB body. Provider responses are limited to 256 KiB,
messages to 8,000 UTF-8 bytes, and requests time out after 30 seconds.
The endpoint returns `{"content":
"..."}` containing a JSON object of approved CSS variables and hex colors.
Malformed or invalid provider output is rejected with `502`. This endpoint
does not write or modify server themes. See
[deployment.md](../deployment.md#optional-ai-theme-chat) for configuration.

The legacy `POST /api/v1/chat/completions` design-chat endpoint was removed;
clients must migrate to the optional motif provider or the manual SVG workflow.

## Material profile

```json
{"name": "Vinyl 500", "width_mm": 500, "speed": 30, "force": 120, "blade_offset_mm": 0.25, "overcut_mm": 0.5, "color": "#336699"}
```

`color` is optional and nullable; existing profiles remain uncolored. It must
be a six-digit RGB hex value (`#RRGGBB`). Use `PATCH /materials/{id}` with
`{"color": "#336699"}` or `{"color": null}` to change or clear it.
Color affects previews only, not conversion, jobs or the stored SVG.
