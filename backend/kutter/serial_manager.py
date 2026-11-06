"""Transport layer. SerialManager owns the port; protocol knowledge lives in drivers."""
from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass

import serial
import serial.tools.list_ports

from .events import EventBus


@dataclass
class SerialSettings:
    port: str
    baudrate: int = 9600
    bytesize: int = 8
    parity: str = "N"
    stopbits: int = 1
    xonxoff: bool = False
    rtscts: bool = False
    dsrdtr: bool = False


class Transport(ABC):
    @abstractmethod
    async def open(self) -> None: ...
    @abstractmethod
    async def close(self) -> None: ...
    @abstractmethod
    async def write(self, data: bytes) -> None: ...
    @abstractmethod
    async def read_available(self) -> bytes: ...
    @property
    @abstractmethod
    def is_open(self) -> bool: ...


class SerialTransport(Transport):
    def __init__(self, settings: SerialSettings) -> None:
        self.settings = settings
        self._ser: serial.Serial | None = None

    async def open(self) -> None:
        s = self.settings
        self._ser = await asyncio.to_thread(
            serial.Serial, s.port, s.baudrate, s.bytesize, s.parity, s.stopbits,
            timeout=0, write_timeout=5, xonxoff=s.xonxoff, rtscts=s.rtscts, dsrdtr=s.dsrdtr,
        )

    async def close(self) -> None:
        if self._ser:
            await asyncio.to_thread(self._ser.close)
            self._ser = None

    async def write(self, data: bytes) -> None:
        assert self._ser
        await asyncio.to_thread(self._ser.write, data)
        await asyncio.to_thread(self._ser.flush)

    async def read_available(self) -> bytes:
        if not self._ser or not self._ser.in_waiting:
            return b""
        return await asyncio.to_thread(self._ser.read, self._ser.in_waiting)

    @property
    def is_open(self) -> bool:
        return bool(self._ser and self._ser.is_open)


class SerialManager:
    """Connect/disconnect, serialised writes, RX/TX events for the terminal."""

    def __init__(self, bus: EventBus, transport_factory=SerialTransport) -> None:
        self.bus = bus
        self._factory = transport_factory
        self.transport: Transport | None = None
        self._lock = asyncio.Lock()
        self._rx_task: asyncio.Task | None = None

    @staticmethod
    def list_ports() -> list[dict]:
        return [
            {"device": p.device, "description": p.description, "hwid": p.hwid}
            for p in serial.tools.list_ports.comports()
        ]

    @property
    def connected(self) -> bool:
        return bool(self.transport and self.transport.is_open)

    async def connect(self, settings: SerialSettings) -> None:
        if self.connected:
            await self.disconnect()
        t = self._factory(settings)
        await t.open()
        self.transport = t
        self._rx_task = asyncio.create_task(self._rx_loop())
        await self.bus.publish("plotter.connected", {"port": settings.port, "baudrate": settings.baudrate})

    async def disconnect(self) -> None:
        if self._rx_task:
            self._rx_task.cancel()
            self._rx_task = None
        if self.transport:
            await self.transport.close()
            self.transport = None
        await self.bus.publish("plotter.disconnected")

    async def write_line(self, line: str, terminator: bytes = b"\n") -> None:
        if not self.connected:
            raise ConnectionError("plotter not connected")
        async with self._lock:
            await self.transport.write(line.encode("ascii") + terminator)  # type: ignore[union-attr]
        await self.bus.publish("terminal.tx", {"data": line})

    async def _rx_loop(self) -> None:
        try:
            while True:
                data = await self.transport.read_available()  # type: ignore[union-attr]
                if data:
                    await self.bus.publish("terminal.rx", {"data": data.decode("ascii", "replace")})
                await asyncio.sleep(0.05)
        except asyncio.CancelledError:
            pass
        except Exception as e:  # port vanished (USB unplugged)
            self.transport = None
            await self.bus.publish("plotter.error", {"error": str(e)})
            await self.bus.publish("plotter.disconnected")
