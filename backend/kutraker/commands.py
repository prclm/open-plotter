"""Remote commands (MQTT) mapped onto Kutter operations."""
from __future__ import annotations

import logging

from .context import Context

log = logging.getLogger(__name__)


async def handle_command(ctx: Context, cmd: str, payload: dict) -> None:
    try:
        if cmd == "pause":
            await ctx.queue.pause()
        elif cmd == "resume":
            await ctx.queue.resume()
        elif cmd == "cancel":
            await ctx.queue.cancel()
        elif cmd == "replot":
            await ctx.queue.replot_last()
        elif cmd == "send":
            for ln in str(payload.get("command", "")).splitlines():
                if ln.strip():
                    await ctx.serial.write_line(ln.strip(), ctx.driver.terminator())
        else:
            log.warning("unknown MQTT command %r", cmd)
    except Exception as e:
        log.warning("MQTT command %s failed: %s", cmd, e)
