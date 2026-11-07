import asyncio
import hashlib
import hmac
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from kutraker import mqtt_bridge as mb
from kutraker.config import Settings
from kutraker.db import Database
from kutraker.main import create_app
from kutraker.webhooks import WebhookDispatcher
from kutter.events import EventBus


class FakeMqtt:
    CallbackAPIVersion = type("V", (), {"VERSION2": 2})

    def __init__(self, *a, **k):
        self.published, self.subscribed = [], []

    def Client(self, *a, **k):
        return self

    def username_pw_set(self, *a): ...
    def will_set(self, *a, **k): ...
    def publish(self, topic, payload=None, retain=False): self.published.append((topic, payload, retain))
    def subscribe(self, t): self.subscribed.append(t)


def make_bridge(monkeypatch, on_command=None, **kw):
    fake = FakeMqtt()
    monkeypatch.setattr(mb, "mqtt", fake)
    bridge = mb.MqttBridge(EventBus(), host="h", port=1, prefix="kutter", on_command=on_command, **kw)
    return bridge, fake


def test_mqtt_connect_publishes_availability_and_ha_discovery(monkeypatch):
    bridge, fake = make_bridge(monkeypatch, initial_state={"connected": False, "queue_length": 0})
    bridge._on_connect(fake, None, None, 0)
    topics = {t for t, _, _ in fake.published}
    assert "kutter/availability" in topics
    assert ("kutter/state", json.dumps({"connected": False, "queue_length": 0}), True) in fake.published
    assert "homeassistant/sensor/kutter_queue/config" in topics
    assert "homeassistant/button/kutter_pause/config" in topics
    assert fake.subscribed == ["kutter/cmd/#"]
    cfg = json.loads(next(p for t, p, _ in fake.published if t.endswith("kutter_queue/config")))
    assert cfg["state_topic"] == "kutter/state" and cfg["device"]["identifiers"] == ["kutter"]
    button = json.loads(next(p for t, p, _ in fake.published if t.endswith("kutter_pause/config")))
    assert button["availability_topic"] == "kutter/availability"


def test_mqtt_reconnect_publishes_latest_state(monkeypatch):
    async def go():
        bridge, fake = make_bridge(monkeypatch, initial_state={"connected": False})
        await bridge._on_event("state.changed", {"connected": True})
        bridge._on_connect(fake, None, None, 0)
        states = [p for t, p, _ in fake.published if t == "kutter/state"]
        assert states[-1] == json.dumps({"connected": True})
    asyncio.run(go())


def test_mqtt_events_and_commands(monkeypatch):
    got = []

    async def go():
        async def cmd(c, p): got.append((c, p))
        bridge, fake = make_bridge(monkeypatch, on_command=cmd, ha_discovery=False)
        bridge._loop = asyncio.get_running_loop()
        await bridge._on_event("job.done", {"id": 1})
        await bridge._on_event("state.changed", {"connected": True})
        await bridge._on_event("terminal.rx", {"data": "x"})
        topics = [t for t, _, _ in fake.published]
        assert topics == ["kutter/event/job/done", "kutter/event/state/changed", "kutter/state"]
        msg = type("M", (), {"topic": "kutter/cmd/pause", "payload": b""})()
        bridge._on_message(None, None, msg)
        await asyncio.sleep(0.05)
    asyncio.run(go())
    assert got == [("pause", {})]


def test_webhook_signature_and_filter():
    async def go():
        db = Database(":memory:")
        await db.add_webhook("http://example.test/hook", "job.done", "s3cret")
        await db.add_webhook("http://example.test/other", "plotter.*", None)
        seen = []

        def handler(req: httpx.Request):
            seen.append(req)
            return httpx.Response(200)
        d = WebhookDispatcher(db)
        d.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        await d("job.done", {"id": 1})
        await d("job.progress", {"id": 1})
        await d.drain()
        assert len(seen) == 1
        body = seen[0].content
        sig = hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
        assert seen[0].headers["x-kutter-signature"] == sig
        assert json.loads(body) == {"event": "job.done", "data": {"id": 1}}
    asyncio.run(go())


def test_webhook_http_error_is_logged(caplog):
    async def go():
        db = Database(":memory:")
        await db.add_webhook("http://example.test/hook", "job.done", None)
        d = WebhookDispatcher(db)
        d.client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda req: httpx.Response(500)))
        await d("job.done", {"id": 1})
        await d.drain()
        assert "webhook http://example.test/hook failed" in caplog.text
        await d.client.aclose()
    asyncio.run(go())


def client_for(tmp_path, **kw):
    return TestClient(create_app(Settings(db_path=":memory:", upload_dir=str(tmp_path), **kw)))


def test_api_key_enforced(tmp_path):
    with client_for(tmp_path, api_key="k1") as c:
        assert c.get("/api/v1/health").status_code == 200
        assert c.get("/api/v1/status").status_code == 401
        assert c.get("/api/v1/status", headers={"X-API-Key": "bad"}).status_code == 401
        assert c.get("/api/v1/status", headers={"X-API-Key": "k1"}).status_code == 200
        with pytest.raises(Exception):
            with c.websocket_connect("/ws"):
                pass
        with c.websocket_connect("/ws?api_key=k1") as ws:
            assert ws.receive_json()["event"] == "state.changed"


def test_non_ascii_api_key_websocket_query(tmp_path):
    with client_for(tmp_path, api_key="clé-é") as c:
        with c.websocket_connect("/ws?api_key=cl%C3%A9-%C3%A9") as ws:
            assert ws.receive_json()["event"] == "state.changed"
        with pytest.raises(Exception):
            with c.websocket_connect("/ws?api_key=bad%C3%A9"):
                pass


def test_webhook_crud_hides_secret(tmp_path):
    with client_for(tmp_path) as c:
        r = c.post("/api/v1/webhooks", json={"url": "https://example.test/h", "events": "job.*", "secret": "x"})
        assert r.status_code == 201
        listed = c.get("/api/v1/webhooks").json()
        assert listed[0]["has_secret"] is True and "secret" not in listed[0]
        assert c.post("/api/v1/webhooks", json={"url": "ftp://x"}).status_code == 422
        assert c.delete(f"/api/v1/webhooks/{r.json()['id']}").status_code == 204
        assert c.get("/api/v1/webhooks").json() == []
