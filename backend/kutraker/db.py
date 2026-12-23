"""Minimal SQLite access (stdlib sqlite3, executed in worker threads)."""
from __future__ import annotations

import asyncio
import json
import sqlite3
import threading
import time
from importlib.resources import files as pkg_files
from pathlib import Path

from kutter.job_queue import Job, JobState


class Database:
    def __init__(self, path: str) -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self._conn.executescript(pkg_files("kutraker").joinpath("schema.sql").read_text())
        with self._conn:
            self._conn.execute("BEGIN IMMEDIATE")
            columns = {row["name"] for row in self._conn.execute("PRAGMA table_info(materials)")}
            if "color" not in columns:
                self._conn.execute("ALTER TABLE materials ADD COLUMN color TEXT")

    async def run(self, sql: str, args: tuple = ()) -> tuple[list[dict], int | None]:
        def go():
            with self._lock:
                cur = self._conn.execute(sql, args)
                rows = [dict(r) for r in cur.fetchall()] if cur.description else []
                self._conn.commit()
                return rows, cur.lastrowid
        return await asyncio.to_thread(go)

    # settings
    async def get_setting(self, key: str, default=None):
        rows, _ = await self.run("SELECT value FROM settings WHERE key=?", (key,))
        return json.loads(rows[0]["value"]) if rows else default

    async def set_setting(self, key: str, value) -> None:
        await self.run("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                       (key, json.dumps(value)))

    async def all_settings(self) -> dict:
        rows, _ = await self.run("SELECT key,value FROM settings")
        return {r["key"]: json.loads(r["value"]) for r in rows}

    # files
    async def add_file(self, name: str, path: str, sha256: str, width_mm: float, height_mm: float) -> dict:
        await self.run(
            "INSERT INTO files(name,path,sha256,width_mm,height_mm,created_at) VALUES(?,?,?,?,?,?) "
            "ON CONFLICT(sha256) DO NOTHING",
            (name, path, sha256, width_mm, height_mm, time.time()))
        rows, _ = await self.run("SELECT * FROM files WHERE sha256=?", (sha256,))
        return rows[0]

    async def get_file(self, fid: int) -> dict | None:
        rows, _ = await self.run("SELECT * FROM files WHERE id=?", (fid,))
        return rows[0] if rows else None

    async def list_files(self) -> list[dict]:
        rows, _ = await self.run("SELECT * FROM files ORDER BY id DESC")
        return rows

    async def delete_file(self, fid: int) -> None:
        await self.run("DELETE FROM files WHERE id=?", (fid,))

    # materials
    async def list_materials(self) -> list[dict]:
        rows, _ = await self.run("SELECT * FROM materials ORDER BY name")
        return rows

    async def get_material(self, mid: int) -> dict | None:
        rows, _ = await self.run("SELECT * FROM materials WHERE id=?", (mid,))
        return rows[0] if rows else None

    async def add_material(self, m: dict) -> dict:
        _, mid = await self.run(
            "INSERT INTO materials(name,width_mm,speed,force,blade_offset_mm,overcut_mm,color) VALUES(?,?,?,?,?,?,?)",
            (m["name"], m["width_mm"], m.get("speed"), m.get("force"),
             m.get("blade_offset_mm", 0), m.get("overcut_mm", 0), m.get("color")))
        return await self.get_material(mid)  # type: ignore[return-value]

    async def set_material_color(self, mid: int, color: str | None) -> dict | None:
        rows, _ = await self.run("UPDATE materials SET color=? WHERE id=? RETURNING *", (color, mid))
        return rows[0] if rows else None

    async def delete_material(self, mid: int) -> None:
        await self.run("DELETE FROM materials WHERE id=?", (mid,))

    # jobs (implements kutter.job_queue.JobStore)
    async def save(self, job: Job) -> None:
        rows, _ = await self.run("SELECT id FROM jobs WHERE id=?", (job.id,))
        if rows:
            await self.run(
                """UPDATE jobs SET state=?, progress=?, total=?, error=?,
                   started_at=?, finished_at=? WHERE id=?""",
                (job.state.value, job.progress, job.total, job.error,
                 job.started_at, job.finished_at, job.id))
            return
        await self.run(
            """INSERT INTO jobs(id,name,file_id,state,params,hpgl,progress,total,error,created_at,started_at,finished_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
            (job.id, job.name, job.file_id, job.state.value, json.dumps(job.params), "\n".join(job.lines),
             job.progress, job.total, job.error, time.time(), job.started_at, job.finished_at))

    async def history(self, limit: int = 50) -> list[dict]:
        rows, _ = await self.run(
            "SELECT id,name,file_id,params,state,progress,total,error,created_at,started_at,finished_at "
            "FROM jobs ORDER BY id DESC LIMIT ?", (limit,))
        return [{**row, "params": json.loads(row["params"])} for row in rows]

    async def delete_history_job(self, job_id: int) -> bool:
        def delete() -> bool:
            with self._lock:
                cur = self._conn.execute(
                    "DELETE FROM jobs WHERE id=? AND state IN ('done','cancelled','failed')",
                    (job_id,))
                self._conn.commit()
                return cur.rowcount > 0
        return await asyncio.to_thread(delete)

    async def last_finished(self) -> Job | None:
        rows, _ = await self.run(
            "SELECT * FROM jobs WHERE started_at IS NOT NULL "
            "AND state IN ('done','cancelled','failed') "
            "ORDER BY finished_at DESC, started_at DESC, id DESC LIMIT 1")
        if not rows:
            return None
        r = rows[0]
        return Job(
            r["id"], r["name"], r["hpgl"].split("\n"), r["file_id"], json.loads(r["params"]),
            state=JobState(r["state"]), progress=r["progress"], error=r["error"],
            started_at=r["started_at"], finished_at=r["finished_at"], total=r["total"])

    async def max_job_id(self) -> int:
        rows, _ = await self.run("SELECT COALESCE(MAX(id),0) AS m FROM jobs")
        return rows[0]["m"]

    async def fail_interrupted(self) -> None:
        await self.run("UPDATE jobs SET state='failed', error='interrupted by restart', finished_at=? "
                       "WHERE state IN ('queued','running','paused')", (time.time(),))

    # webhooks
    async def webhooks(self, enabled_only: bool = True) -> list[dict]:
        sql = "SELECT * FROM webhooks" + (" WHERE enabled=1" if enabled_only else "") + " ORDER BY id"
        rows, _ = await self.run(sql)
        return rows

    async def add_webhook(self, url: str, events: str, secret: str | None) -> int:
        _, wid = await self.run("INSERT INTO webhooks(url,events,secret) VALUES(?,?,?)", (url, events, secret))
        return wid  # type: ignore[return-value]

    async def delete_webhook(self, wid: int) -> None:
        await self.run("DELETE FROM webhooks WHERE id=?", (wid,))
