# Database schema

SQLite, defined in `backend/kutraker/schema.sql` (applied at startup via `CREATE TABLE IF NOT EXISTS`).

```mermaid
erDiagram
  files ||--o{ jobs : "file_id"
  files { int id PK
          text name
          text path
          text sha256 UK
          real width_mm
          real height_mm
          real created_at }
  jobs { int id PK
         text name
         int file_id FK
         text state
         text params
         text hpgl
         int progress
         int total
         text error
         real created_at
         real started_at
         real finished_at }
  materials { int id PK
              text name UK
              real width_mm
              int speed
              int force
              real blade_offset_mm
              real overcut_mm }
  webhooks { int id PK
             text url
             text events
             text secret
             int enabled }
  settings { text key PK
             text value }
  terminal_log { int id PK
                 real ts
                 text direction
                 text data }
```

| Table | Purpose |
|---|---|
| `settings` | Key/JSON configuration (port, baudrate, driver, default speed/force) |
| `files` | Uploaded SVGs (deduplicated by SHA-256) |
| `jobs` | Job history including generated HPGL (enables replot) |
| `materials` | Material profiles (width, speed, force, blade offset, overcut) |
| `webhooks` | Webhook targets with event filter and HMAC secret |
| `terminal_log` | Optional terminal history |

Job states: `queued`, `running`, `paused`, `done`, `cancelled`, `failed`.
