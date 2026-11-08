"""Job queue + executor with pause/resume/cancel. Persistence is injected (JobStore)."""
from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol

from .drivers.base import PlotterDriver
from .events import EventBus
from .serial_manager import SerialManager


class JobState(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    DONE = "done"
    CANCELLED = "cancelled"
    FAILED = "failed"


class JobCancelled(Exception):
    pass


@dataclass
class Job:
    id: int
    name: str
    lines: list[str]
    file_id: int | None = None
    params: dict = field(default_factory=dict)
    state: JobState = JobState.QUEUED
    progress: int = 0
    error: str | None = None
    started_at: float | None = None
    finished_at: float | None = None

    total: int = 0

    def public(self) -> dict:
        return {
            "id": self.id, "name": self.name, "state": self.state.value,
            "progress": self.progress, "total": self.total, "error": self.error,
            "file_id": self.file_id, "started_at": self.started_at, "finished_at": self.finished_at,
            "params": self.params,
        }


class JobStore(Protocol):
    async def save(self, job: Job) -> None: ...


class NullStore:
    async def save(self, job: Job) -> None:
        pass


class JobQueue:
    def __init__(self, serial: SerialManager, driver: PlotterDriver, bus: EventBus,
                 store: JobStore | None = None) -> None:
        self.serial, self.driver, self.bus = serial, driver, bus
        self.store = store or NullStore()
        self._queue: list[Job] = []
        self.active: Job | None = None
        self.last: Job | None = None
        self._resume = asyncio.Event()
        self._resume.set()
        self._wake = asyncio.Event()
        self._cancel = False
        self._task: asyncio.Task | None = None
        self._next_id = 1
        self._stopping = False
        self._pen_down = False
        self._resume_pen_down = False

    @property
    def pending(self) -> list[Job]:
        return list(self._queue)

    def start(self) -> None:
        self._stopping = False
        self._task = asyncio.create_task(self._worker())

    async def stop(self) -> None:
        task = self._task
        self._stopping = True
        self._resume.set()
        self._wake.set()
        if task:
            await task
            self._task = None

    async def submit(self, name: str, lines: list[str], file_id: int | None = None,
                     params: dict | None = None) -> Job:
        job = Job(self._next_id, name, lines, file_id, params or {})
        self._next_id += 1
        await self.store.save(job)
        self._queue.append(job)
        await self._emit("job.queued", job)
        self._wake.set()
        return job

    async def replot_last(self) -> Job:
        if not self.last:
            raise LookupError("no previous job")
        last = self.last
        return await self.submit(last.name + " (replot)", last.lines, last.file_id, last.params)

    async def return_to_start(self) -> None:
        job = self.active or self.last
        if not job:
            raise LookupError("no previous job")
        if job is self.active and job.state != JobState.PAUSED:
            raise RuntimeError("pause the active job before returning to start")
        match = re.search(r"\bPU\s*(-?\d+)\s*,\s*(-?\d+)\s*;", "\n".join(job.lines), re.IGNORECASE)
        if not match:
            raise LookupError("job has no start position")
        await self.serial.write_line(f"PU;PA{match.group(1)},{match.group(2)};", self.driver.terminator())

    async def remove(self, job_id: int) -> bool:
        for j in self._queue:
            if j.id == job_id:
                self._queue.remove(j)
                j.state = JobState.CANCELLED
                await self.store.save(j)
                await self._emit("job.cancelled", j)
                return True
        return False

    async def pause(self) -> Job | None:
        job = self.active
        if job and job.state == JobState.RUNNING:
            self._resume_pen_down = self._pen_down
            self._resume.clear()
            job.state = JobState.PAUSED
            await self._safe_pen_up()
            if self.active is job and job.state == JobState.PAUSED:
                await self.store.save(job)
                await self._emit("job.paused", job)
        return job

    async def resume(self) -> Job | None:
        job = self.active
        if job and job.state == JobState.PAUSED:
            if self._resume_pen_down and not self._stopping:
                command = self.driver.pen_down_command()
                await self.serial.write_line(command, self.driver.terminator())
                self._pen_down = self.driver.pen_state_after(command, self._pen_down)
            if self.active is not job or job.state != JobState.PAUSED:
                return job
            self._resume_pen_down = False
            job.state = JobState.RUNNING
            await self.store.save(job)
            if self.active is job and job.state == JobState.RUNNING:
                self._resume.set()
                await self._emit("job.resumed", job)
        return job

    async def cancel(self) -> None:
        if self.active:
            self._cancel = True
            self._resume.set()

    async def _worker(self) -> None:
        while not self._stopping:
            if not self._queue:
                self._wake.clear()
                await self._wake.wait()
                continue
            await self._run(self._queue.pop(0))

    async def _run(self, job: Job) -> None:
        self.active, self._cancel = job, False
        job.state, job.started_at = JobState.RUNNING, time.time()
        job.total, job.progress = len(self._framed(job)), 0
        self._pen_down = False
        await self.store.save(job)
        await self._emit("job.started", job)
        try:
            for line in self._framed(job):
                await self._resume.wait()
                if self._cancel or self._stopping:
                    raise JobCancelled
                await self.serial.write_line(line, self.driver.terminator())
                self._pen_down = self.driver.pen_state_after(line, self._pen_down)
                job.progress += 1
                if job.progress % 10 == 0 or job.progress == job.total:
                    await self.store.save(job)
                    await self._emit("job.progress", job)
            job.state = JobState.DONE
        except JobCancelled:
            await self._safe_pen_up()
            job.state = JobState.CANCELLED
        except asyncio.CancelledError:
            await self._safe_pen_up()
            job.state = JobState.CANCELLED
            raise
        except Exception as e:
            job.state, job.error = JobState.FAILED, str(e)
        finally:
            if job.state in (JobState.RUNNING, JobState.PAUSED):
                await self._safe_pen_up()
                job.state = JobState.CANCELLED
            job.finished_at = time.time()
            self.active, self.last = None, job
            self._resume.set()
            await self.store.save(job)
            await self._emit(f"job.{job.state.value}", job)

    def _framed(self, job: Job) -> list[str]:
        """Job lines are body only (no IN/!PG); framing is the driver's job."""
        return [*self.driver.init_sequence(), *job.lines, *self.driver.end_sequence()]

    async def _safe_pen_up(self) -> None:
        try:
            await self.serial.write_line(self.driver.pen_up_command(), self.driver.terminator())
        except Exception:
            pass
        self._pen_down = False

    async def _emit(self, topic: str, job: Job) -> None:
        await self.bus.publish(topic, {**job.public(), "queue_length": len(self._queue)})
