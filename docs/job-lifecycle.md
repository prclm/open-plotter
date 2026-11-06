# Job lifecycle

```
queued ──▶ running ──▶ done
              │  ▲
        pause │  │ resume
              ▼  │
            paused
running/paused ──▶ cancelled      running ──▶ failed
queued ──(DELETE /jobs/{id})──▶ cancelled
```

## Execution

- A single worker (`kutter/job_queue.py`) runs one job at a time, FIFO.
- The driver frames each job: `init_sequence + job body + end_sequence` (HPGL: `IN; PA; ... PU; !PG;`). `total` and `progress` count these framed lines.
- Lines are written one by one; pause/cancel take effect between lines.
- **Pause** sends `PU;` (pen up) best-effort and stops sending. **Resume** continues with the next line.
- **Cancel** stops sending and sends `PU;`. The plotter may still process commands already buffered in the device; HPGL gives no feedback to flush them.
- A write error (e.g. USB unplugged) marks the job `failed` with the error text.

## Persistence

Every state change is saved through the injected `JobStore` (SQLite `jobs` table, see [database-schema.md](database-schema.md)), including the generated body for replot. On startup, jobs left `queued`/`running`/`paused` by a previous run are marked `failed` (`interrupted by restart`), and the last finished job is restored so `replot` works after a restart.

## Events

`job.queued`, `job.started`, `job.progress` (every 10 lines), `job.paused`, `job.resumed`, `job.done`, `job.cancelled`, `job.failed`. Each payload is the job object plus `queue_length`. The status snapshot exposes `active_job`, `last_job` and `queue_length` for dashboards.
