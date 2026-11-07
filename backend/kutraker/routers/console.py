from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1/console", tags=["console"])


class SendRequest(BaseModel):
    command: str = Field(min_length=1, max_length=65536)


@router.post("/send")
async def send(req: SendRequest, request: Request) -> dict:
    """Send raw commands, one write per non-empty line."""
    ctx = request.app.state.ctx
    lines = [ln.strip() for ln in req.command.splitlines() if ln.strip()]
    if not req.command.isascii():
        raise HTTPException(422, "command must be ASCII")
    if not ctx.serial.connected:
        raise HTTPException(409, "plotter not connected")
    for ln in lines:
        try:
            await ctx.serial.write_line(ln, ctx.driver.terminator())
        except ConnectionError as e:
            raise HTTPException(409, "plotter not connected") from e
        except Exception as e:
            raise HTTPException(502, f"serial write failed: {e}") from e
    return {"sent": len(lines)}
