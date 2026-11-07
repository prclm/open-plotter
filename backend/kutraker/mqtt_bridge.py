"""MQTT bridge + Home Assistant discovery. Pure bus subscriber; no Kutter imports besides the bus."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Callable

import paho.mqtt.client as mqtt

from kutter.events import EventBus

log = logging.getLogger(__name__)


class MqttBridge:
    def __init__(self, bus: EventBus, *, host: str, port: int, prefix: str,
                 username: str | None = None, password: str | None = None,
                 ha_discovery: bool = True,
                 initial_state: dict | None = None,
                 on_command: Callable[[str, dict], Any] | None = None) -> None:
        self.bus, self.prefix, self.ha = bus, prefix, ha_discovery
        self.on_command = on_command
        self.host, self.port = host, port
        self._state = initial_state
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        if username:
            self.client.username_pw_set(username, password)
        self.client.will_set(f"{prefix}/availability", "offline", retain=True)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self._loop: asyncio.AbstractEventLoop | None = None

    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self.bus.subscribe("*", self._on_event)
        self.client.connect_async(self.host, self.port)
        self.client.loop_start()

    async def stop(self) -> None:
        self.client.publish(f"{self.prefix}/availability", "offline", retain=True)
        self.client.loop_stop()
        self.client.disconnect()

    def _on_connect(self, client, userdata, flags, rc, props=None) -> None:
        if rc != 0:
            return
        client.publish(f"{self.prefix}/availability", "online", retain=True)
        if self._state is not None:
            client.publish(f"{self.prefix}/state", json.dumps(self._state), retain=True)
        client.subscribe(f"{self.prefix}/cmd/#")
        if self.ha:
            self._discovery()

    def _on_message(self, client, userdata, msg) -> None:
        if not self.on_command or not self._loop:
            return
        cmd = msg.topic.rsplit("/", 1)[-1]
        try:
            payload = json.loads(msg.payload or b"{}")
        except ValueError:
            payload = {"raw": msg.payload.decode(errors="replace")}
        res = self.on_command(cmd, payload)
        if asyncio.iscoroutine(res):
            asyncio.run_coroutine_threadsafe(res, self._loop)

    async def _on_event(self, topic: str, payload: dict) -> None:
        if topic.startswith("terminal."):
            return
        self.client.publish(f"{self.prefix}/event/{topic.replace('.', '/')}", json.dumps(payload))
        if topic.startswith("state"):
            self._state = payload
            self.client.publish(f"{self.prefix}/state", json.dumps(payload), retain=True)

    def _discovery(self) -> None:
        dev = {"identifiers": ["kutter"], "name": "Kutter Plotter", "manufacturer": "open-plotter"}
        base = {"device": dev, "availability_topic": f"{self.prefix}/availability",
                "state_topic": f"{self.prefix}/state"}
        entities = {
            "binary_sensor/kutter_connected": {"name": "Connected", "value_template": "{{ value_json.connected }}",
                                               "payload_on": True, "payload_off": False},
            "sensor/kutter_queue": {"name": "Queue length", "value_template": "{{ value_json.queue_length }}"},
            "sensor/kutter_job": {"name": "Active job", "value_template": "{{ value_json.active_job or 'idle' }}"},
            "sensor/kutter_speed": {"name": "Speed", "value_template": "{{ value_json.speed }}"},
            "sensor/kutter_force": {"name": "Pressure", "value_template": "{{ value_json.force }}"},
        }
        for key, cfg in entities.items():
            comp, oid = key.split("/")
            self.client.publish(f"homeassistant/{comp}/{oid}/config",
                                json.dumps({**base, **cfg, "unique_id": oid}), retain=True)
        for cmd in ("pause", "resume", "cancel"):
            self.client.publish(
                f"homeassistant/button/kutter_{cmd}/config",
                json.dumps({"device": dev, "availability_topic": f"{self.prefix}/availability",
                            "name": cmd.title(), "unique_id": f"kutter_{cmd}",
                            "command_topic": f"{self.prefix}/cmd/{cmd}", "payload_press": "{}"}), retain=True)
