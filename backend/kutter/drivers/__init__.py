from __future__ import annotations

from .base import DeviceCapabilities, PlotterDriver
from .hpgl import HPGLDriver

_REGISTRY: dict[str, type[PlotterDriver]] = {"hpgl": HPGLDriver}


def register(name: str, cls: type[PlotterDriver]) -> None:
    _REGISTRY[name] = cls


def create_driver(name: str, **kw) -> PlotterDriver:
    try:
        return _REGISTRY[name](**kw)
    except KeyError:
        raise ValueError(f"unknown driver '{name}'") from None


def available() -> list[str]:
    return sorted(_REGISTRY)


__all__ = ["DeviceCapabilities", "PlotterDriver", "HPGLDriver", "create_driver", "register", "available"]
