from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from kutter.svg_importer import Transform, apply_overcut, apply_transform, bounds, import_svg

from .limited import LimitedBodyRoute

router = APIRouter(prefix="/api/v1", tags=["files"])
preview_router = APIRouter(prefix="/api/v1", tags=["files"], route_class=LimitedBodyRoute)


class ConvertParams(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    scale: float = Field(1.0, gt=0, le=1000)
    rotate_deg: float = 0.0
    mirror_x: bool = False
    mirror_y: bool = False
    offset_x_mm: float = Field(0.0, ge=0)
    offset_y_mm: float = Field(0.0, ge=0)
    speed: int = Field(30, ge=1, le=80)
    force: int = Field(100, ge=0, le=500)
    material_id: int | None = None
    material_width_mm: float | None = Field(None, gt=0)
    overcut_mm: float = Field(0.0, ge=0, le=10)
    tolerance_mm: float = Field(0.2, ge=0.01, le=5)


class SvgCodeIn(BaseModel):
    name: str = Field("pasted.svg", min_length=1, max_length=255)
    svg: str = Field(min_length=1)


class SvgPreviewIn(BaseModel):
    svg: str = Field(min_length=1)


class MaterialIn(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    name: str = Field(min_length=1, max_length=80)
    width_mm: float = Field(gt=0)
    speed: int | None = Field(None, ge=1, le=80)
    force: int | None = Field(None, ge=0, le=500)
    blade_offset_mm: float = Field(0.0, ge=0)
    overcut_mm: float = Field(0.0, ge=0, le=10)
    color: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")


class MaterialColorIn(BaseModel):
    color: str | None = Field(pattern=r"^#[0-9a-fA-F]{6}$")


async def prepare_conversion(request: Request, fid: int, p: ConvertParams):
    ctx = request.app.state.ctx
    f = await ctx.db.get_file(fid)
    if not f:
        raise HTTPException(404, "file not found")
    width, overcut = p.material_width_mm, p.overcut_mm
    if p.material_id is not None:
        m = await ctx.db.get_material(p.material_id)
        if not m:
            raise HTTPException(404, "material not found")
        width = width or m["width_mm"]
    try:
        def prepare():
            res = import_svg(Path(f["path"]).read_bytes(), p.tolerance_mm)
            t = Transform(p.scale, p.rotate_deg, p.mirror_x, p.mirror_y, p.offset_x_mm, p.offset_y_mm)
            return apply_overcut(apply_transform(res.paths, t, width), overcut)

        paths = await asyncio.to_thread(prepare)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return ctx, paths


async def store_svg(ctx, data: bytes, name: str) -> dict:
    if len(data) > ctx.max_upload_bytes:
        raise HTTPException(413, "file too large")
    try:
        res = await asyncio.to_thread(import_svg, data)
    except Exception as e:
        raise HTTPException(422, f"invalid SVG: {e}") from e
    sha = hashlib.sha256(data).hexdigest()
    name = Path(name.strip()).name or "pasted.svg"
    async with ctx.file_lock:
        await asyncio.to_thread(ctx.upload_dir.mkdir, parents=True, exist_ok=True)
        path = ctx.upload_dir / f"{sha}.svg"
        await asyncio.to_thread(path.write_bytes, data)
        return await ctx.db.add_file(name, str(path), sha, res.width_mm, res.height_mm)


@router.post("/files", status_code=201)
async def upload(request: Request, file: UploadFile = File(...)) -> dict:
    ctx = request.app.state.ctx
    data = await file.read(ctx.max_upload_bytes + 1)
    return await store_svg(ctx, data, file.filename or "upload.svg")


@router.post("/files/code", status_code=201)
async def create_from_code(payload: SvgCodeIn, request: Request) -> dict:
    return await store_svg(request.app.state.ctx, payload.svg.encode("utf-8"), payload.name)


@preview_router.post("/files/preview-code")
async def preview_code(payload: SvgPreviewIn, request: Request) -> dict:
    try:
        data = payload.svg.encode("utf-8")
    except UnicodeEncodeError:
        raise HTTPException(422, "invalid SVG") from None
    if len(data) > request.app.state.ctx.max_upload_bytes:
        raise HTTPException(413, "file too large")
    try:
        def prepare():
            return apply_transform(import_svg(data).paths, Transform())

        paths = await asyncio.to_thread(prepare)
        _, _, x1, y1 = await asyncio.to_thread(bounds, paths)
    except Exception:
        raise HTTPException(422, "invalid SVG") from None
    return {"width_mm": x1, "height_mm": y1, "paths": paths}


@router.get("/files")
async def list_files(request: Request) -> list[dict]:
    return await request.app.state.ctx.db.list_files()


@router.get("/files/{fid}")
async def get_file(fid: int, request: Request) -> dict:
    f = await request.app.state.ctx.db.get_file(fid)
    if not f:
        raise HTTPException(404, "file not found")
    return f


@router.delete("/files/{fid}", status_code=204)
async def delete_file(fid: int, request: Request) -> None:
    ctx = request.app.state.ctx
    async with ctx.file_lock:
        f = await ctx.db.get_file(fid)
        if f:
            await ctx.db.delete_file(fid)
            await asyncio.to_thread(Path(f["path"]).unlink, missing_ok=True)


@router.post("/files/{fid}/preview")
async def preview(fid: int, p: ConvertParams, request: Request) -> dict:
    _, paths = await prepare_conversion(request, fid, p)
    x0, y0, x1, y1 = await asyncio.to_thread(bounds, paths)
    return {"width_mm": x1, "height_mm": y1, "paths": paths}


@router.post("/files/{fid}/convert")
async def convert(fid: int, p: ConvertParams, request: Request) -> dict:
    ctx, paths = await prepare_conversion(request, fid, p)
    lines = await asyncio.to_thread(ctx.driver.generate, paths, speed=p.speed, force=p.force)
    x0, y0, x1, y1 = await asyncio.to_thread(bounds, paths)
    return {"driver": ctx.driver.name, "width_mm": x1, "height_mm": y1, "lines": lines, "count": len(lines)}


@router.get("/materials")
async def list_materials(request: Request) -> list[dict]:
    return await request.app.state.ctx.db.list_materials()


@router.post("/materials", status_code=201)
async def add_material(m: MaterialIn, request: Request) -> dict:
    try:
        return await request.app.state.ctx.db.add_material(m.model_dump())
    except Exception as e:
        raise HTTPException(409, f"cannot create material: {e}") from e


@router.patch("/materials/{mid}")
async def update_material_color(mid: int, payload: MaterialColorIn, request: Request) -> dict:
    material = await request.app.state.ctx.db.set_material_color(mid, payload.color)
    if not material:
        raise HTTPException(404, "material not found")
    return material


@router.delete("/materials/{mid}", status_code=204)
async def delete_material(mid: int, request: Request) -> None:
    await request.app.state.ctx.db.delete_material(mid)
