"""Minimal SQLite access (stdlib, run in threads)."""
from __future__ import annotations

import asyncio
import json
import sqlite3
import time
from importlib.resources import files
from pathlib import Path

from kutter.job_queue import Job


class Database:
    def __init__(self, path: str) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(files("kutraker").joinpath("schema.sql").read_text())

    async def _run(self, sql: str, args: tuple = (), many: bool = False):
        def go():
            cur = self._conn.execute(sql, args)
            self._conn.commit()
            rows = [dict(r) for r in cur.fetchall()] if cur.description else []
            return rows, cur.lastrowid
        return await asyncio.to_thread(go)

    # JobStore protocol
    async def save(self, job: Job) -> None:
        await self._run(
            """INSERT INTO jobs(id,name,state,hpgl,progress,total,error,created_at,started_at,finished_at)
               VALUES(?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(id) DO UPDATE SET state=excluded.state, progress=excluded.progress,
                 total=excluded.total, error=excluded.error,
                 started_at=excluded.started_at, finished_at=excluded.finished_at""",
            (job.id, job.name, job.state.value, "\n".join(job.lines), job.progress, job.total,
             job.error, time.time(), job.started_at, job.finished_at),
        )

    async def history(self, limit: int = 50) -> list[dict]:
        rows, _ = await self._run(
            "SELECT id,name,state,progress,total,error,created_at,started_at,finished_at "
            "FROM jobs ORDER BY id DESC LIMIT ?", (limit,))
        return rows

    async def max_job_id(self) -> int:
        rows, _ = await self._run("SELECT COALESCE(MAX(id),0) m FROM jobs")
        return rows[0]["m"]

    async def get_setting(self, key: str, default=None):
        rows, _ = await self._run("SELECT value FROM settings WHERE key=?", (key,))
        return json.loads(rows[0]["value"]) if rows else default

    async def set_setting(self, key: str, value) -> None:
        await self._run("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                        (key, json.dumps(value)))

    async def webhooks(self) -> list[dict]:
        rows, _ = await self._run("SELECT * FROM webhooks WHERE enabled=1")
        return rows

    async def add_webhook(self, url: str, events: str, secret: str | None) -> int:
        _, rid = await self._run("INSERT INTO webhooks(url,events,secret) VALUES(?,?,?)", (url, events, secret))
        return rid

    async def delete_webhook(self, wid: int) -> None:
        await self._run("DELETE FROM webhooks WHERE id=?", (wid,))
