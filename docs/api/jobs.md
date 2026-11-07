# Jobs API

| Method | Path | Description |
|---|---|---|
| POST | `/api/v1/jobs` | Create and enqueue a job (`201`) |
| GET | `/api/v1/jobs` | `{active, queued[], last}` |
| GET | `/api/v1/jobs/history?limit=50` | Persisted job history (newest first, max 500) |
| POST | `/api/v1/jobs/pause` | Pause the active job |
| POST | `/api/v1/jobs/resume` | Resume the paused job |
| POST | `/api/v1/jobs/cancel` | Cancel the active job |
| POST | `/api/v1/jobs/replot` | Enqueue a copy of the last finished job |
| DELETE | `/api/v1/jobs/{id}` | Remove a queued (not yet running) job |

## Create

Exactly one source is required.

From an uploaded file (conversion parameters as in [files.md](files.md)):

```json
{"file_id": 3, "name": "Sticker", "params": {"scale": 1.5, "speed": 30, "force": 120, "material_id": 1}}
```

Raw commands (body only, without framing):

```json
{"lines": ["VS30;", "FS200;", "PU1000,1000;", "PD5000,1000;", "PU;"]}
```

Errors: `409` plotter not connected (or no active job for pause/resume/cancel), `404` unknown file/material/replot target, `422` invalid input.

## Job object

```json
{"id": 7, "name": "Sticker", "state": "running", "progress": 12, "total": 40,
 "error": null, "file_id": 3, "started_at": 1730000000.0, "finished_at": null}
```
