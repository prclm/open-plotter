import pytest
from fastapi.testclient import TestClient

from kutraker.config import Settings
from kutraker.main import create_app
from kutter.serial_manager import Transport


class FakeTransport(Transport):
    instances: list["FakeTransport"] = []

    def __init__(self, settings):
        self.settings, self.written, self._open = settings, [], False
        FakeTransport.instances.append(self)

    async def open(self):
        self._open = True

    async def close(self):
        self._open = False

    async def write(self, data):
        self.written.append(data)

    async def read_available(self):
        return b""

    @property
    def is_open(self):
        return self._open


@pytest.fixture
def client():
    FakeTransport.instances.clear()
    with TestClient(create_app(Settings(), FakeTransport)) as c:
        yield c


def test_status_initially_disconnected(client):
    s = client.get("/api/v1/status").json()
    assert s["connected"] is False and s["driver"] == "hpgl"


def test_connect_send_disconnect(client):
    r = client.post("/api/v1/serial/connect", json={"port": "/dev/ttyUSB0"})
    assert r.status_code == 200 and r.json()["connected"] is True
    assert r.json()["baudrate"] == 9600
    r = client.post("/api/v1/console/send", json={"command": "IN;\nVS30;\nFS200;"})
    assert r.json() == {"sent": 3}
    assert FakeTransport.instances[0].written == [b"IN;\n", b"VS30;\n", b"FS200;\n"]
    s = client.get("/api/v1/status").json()
    assert (s["speed"], s["force"]) == (30, 200)
    assert client.post("/api/v1/serial/disconnect").json()["connected"] is False


def test_send_requires_connection(client):
    assert client.post("/api/v1/console/send", json={"command": "IN;"}).status_code == 409


def test_websocket_receives_events(client):
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["event"] == "state.changed"
        client.post("/api/v1/serial/connect", json={"port": "/dev/ttyUSB0"})
        events = {ws.receive_json()["event"] for _ in range(2)}
        assert "plotter.connected" in events
