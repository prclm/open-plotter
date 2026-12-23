CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL                -- JSON
);
CREATE TABLE IF NOT EXISTS files (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  path TEXT NOT NULL,
  sha256 TEXT NOT NULL UNIQUE,
  width_mm REAL, height_mm REAL,
  created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  file_id INTEGER REFERENCES files(id) ON DELETE SET NULL,
  state TEXT NOT NULL CHECK (state IN ('queued','running','paused','done','cancelled','failed')),
  params TEXT NOT NULL DEFAULT '{}', -- JSON: scale/rotate/mirror/offset/speed/force
  hpgl TEXT NOT NULL,                -- generated commands (enables replot)
  progress INTEGER NOT NULL DEFAULT 0,
  total INTEGER NOT NULL DEFAULT 0,
  error TEXT,
  created_at REAL NOT NULL,
  started_at REAL, finished_at REAL
);
CREATE INDEX IF NOT EXISTS idx_jobs_state ON jobs(state);
CREATE TABLE IF NOT EXISTS materials (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  width_mm REAL NOT NULL,
  speed INTEGER, force INTEGER,
  blade_offset_mm REAL NOT NULL DEFAULT 0, overcut_mm REAL NOT NULL DEFAULT 0,
  color TEXT
);
CREATE TABLE IF NOT EXISTS webhooks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  url TEXT NOT NULL,
  events TEXT NOT NULL DEFAULT '*',  -- comma-separated topics, e.g. job.done,job.failed
  secret TEXT,
  enabled INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS terminal_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts REAL NOT NULL, direction TEXT NOT NULL CHECK (direction IN ('tx','rx')), data TEXT NOT NULL
);
