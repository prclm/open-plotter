from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from kutter.drivers import available
from kutter.serial_manager import SerialManager, SerialSettings

router = APIRouter(prefix="/api/v1", tags=["serial"])


class ConnectRequest(BaseModel):
    port: str
    baudrate: int = Field(9600, ge=300, le=1_000_000)
    bytesize: int = Field(8, ge=5, le=8)
    parity: str = Field("N", pattern="^[NEOMS]$")
    stopbits: int = Field(1, ge=1, le=2)
    xonxoff: bool = False
    rtscts: bool = False
    dsrdtr: bool = False


@router.get("/serial/ports")
async def ports() -> list[dict]:
    return SerialManager.list_ports()


@router.post("/serial/connect")
async def connect(req: ConnectRequest, request: Request) -> dict:
    ctx = request.app.state.ctx
    try:
        await ctx.serial.connect(SerialSettings(**req.model_dump()))
    except Exception as e:
        raise HTTPException(502, f"cannot open {req.port}: {e}") from e
    return ctx.status()


@router.post("/serial/disconnect")
async def disconnect(request: Request) -> dict:
    ctx = request.app.state.ctx
    await ctx.serial.disconnect()
    return ctx.status()


@router.get("/status")
async def status(request: Request) -> dict:
    return request.app.state.ctx.status()


@router.get("/drivers")
async def drivers() -> list[str]:
    return available()
