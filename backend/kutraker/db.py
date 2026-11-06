"""Minimal SQLite access (stdlib sqlite3, executed in worker threads)."""
from __future__ import annotations

import asyncio
import json
import sqlite3
import threading
import time
from importlib.resources import files as pkg_files
from pathlib import Path


class Database:
    def __init__(self, path: str) -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self._conn.executescript(pkg_files("kutraker").joinpath("schema.sql").read_text())

    async def run(self, sql: str, args: tuple = ()) -> tuple[list[dict], int | None]:
        def go():
            with self._lock:
                cur = self._conn.execute(sql, args)
                self._conn.commit()
                rows = [dict(r) for r in cur.fetchall()] if cur.description else []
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
        rows, _ = await self.run("SELECT * FROM files WHERE sha256=?", (sha256,))
        if rows:
            return rows[0]
        _, fid = await self.run(
            "INSERT INTO files(name,path,sha256,width_mm,height_mm,created_at) VALUES(?,?,?,?,?,?)",
            (name, path, sha256, width_mm, height_mm, time.time()))
        return await self.get_file(fid)  # type: ignore[return-value]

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
            "INSERT INTO materials(name,width_mm,speed,force,blade_offset_mm,overcut_mm) VALUES(?,?,?,?,?,?)",
            (m["name"], m["width_mm"], m.get("speed"), m.get("force"),
             m.get("blade_offset_mm", 0), m.get("overcut_mm", 0)))
        return await self.get_material(mid)  # type: ignore[return-value]

    async def delete_material(self, mid: int) -> None:
        await self.run("DELETE FROM materials WHERE id=?", (mid,))
