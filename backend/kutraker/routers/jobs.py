from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, model_validator

from .files import ConvertParams, prepare_conversion

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


class JobCreate(BaseModel):
    """Either `file_id` (+ `params`) or raw `lines`."""
    name: str | None = Field(None, max_length=120)
    file_id: int | None = None
    params: ConvertParams = ConvertParams()
    lines: list[str] | None = Field(None, max_length=200_000)

    @model_validator(mode="after")
    def _one_source(self):
        if (self.file_id is None) == (self.lines is None):
            raise ValueError("provide exactly one of file_id or lines")
        return self


def _require_connected(ctx) -> None:
    if not ctx.serial.connected:
        raise HTTPException(409, "plotter not connected")


@router.post("", status_code=201)
async def create_job(req: JobCreate, request: Request) -> dict:
    ctx = request.app.state.ctx
    _require_connected(ctx)
    if req.file_id is not None:
        f = await ctx.db.get_file(req.file_id)
        _, paths = await prepare_conversion(request, req.file_id, req.params)
        lines = ctx.driver.generate(paths, speed=req.params.speed, force=req.params.force)
        job = await ctx.queue.submit(req.name or f["name"], lines, req.file_id, req.params.model_dump())
    else:
        lines = [ln.strip() for ln in req.lines if ln.strip()]  # type: ignore[union-attr]
        if not lines or not all(ln.isascii() for ln in lines):
            raise HTTPException(422, "lines must be non-empty ASCII")
        job = await ctx.queue.submit(req.name or "raw job", lines)
    return job.public()


@router.get("")
async def queue_state(request: Request) -> dict:
    q = request.app.state.ctx.queue
    return {"active": q.active.public() if q.active else None,
            "queued": [j.public() for j in q.pending],
            "last": q.last.public() if q.last else None}


@router.get("/history")
async def history(request: Request, limit: int = 50) -> list[dict]:
    return await request.app.state.ctx.db.history(max(1, min(limit, 500)))


@router.delete("/history/{job_id}", status_code=204)
async def delete_history_job(job_id: int, request: Request) -> None:
    if not await request.app.state.ctx.db.delete_history_job(job_id):
        raise HTTPException(404, "job not in history")


@router.post("/pause")
async def pause(request: Request) -> dict:
    q = request.app.state.ctx.queue
    job = await q.pause()
    if not job:
        raise HTTPException(409, "no active job")
    return job.public()


@router.post("/resume")
async def resume(request: Request) -> dict:
    q = request.app.state.ctx.queue
    job = await q.resume()
    if not job:
        raise HTTPException(409, "no active job")
    return job.public()


@router.post("/cancel")
async def cancel(request: Request) -> dict:
    q = request.app.state.ctx.queue
    if not q.active:
        raise HTTPException(409, "no active job")
    await q.cancel()
    return {"cancelling": q.active.id}


@router.post("/replot", status_code=201)
async def replot(request: Request) -> dict:
    ctx = request.app.state.ctx
    _require_connected(ctx)
    try:
        return (await ctx.queue.replot_last()).public()
    except LookupError as e:
        raise HTTPException(404, str(e)) from e


@router.post("/return-start", status_code=204)
async def return_to_start(request: Request) -> None:
    ctx = request.app.state.ctx
    _require_connected(ctx)
    try:
        await ctx.queue.return_to_start()
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    except RuntimeError as e:
        raise HTTPException(409, str(e)) from e


@router.delete("/{job_id}", status_code=204)
async def remove(job_id: int, request: Request) -> None:
    if not await request.app.state.ctx.queue.remove(job_id):
        raise HTTPException(404, "job not in queue")
