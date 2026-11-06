import asyncio

import pytest
from fastapi.testclient import TestClient

from kutraker.config import Settings
from kutraker.main import create_app
from kutter.events import EventBus
from kutter.serial_manager import SerialManager, SerialSettings, Transport
from kutraker.ws import WebSocketHub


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
def client(tmp_path):
    FakeTransport.instances.clear()
    with TestClient(create_app(Settings(db_path=":memory:", upload_dir=str(tmp_path)), FakeTransport)) as c:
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


class DeviceErrorTransport(FakeTransport):
    async def write(self, data):
        raise OSError("device write failed")


class DisconnectedTransport(FakeTransport):
    async def write(self, data):
        self._open = False
        raise ConnectionError("plotter disconnected")


@pytest.mark.parametrize(
    ("transport", "expected_status"),
    [
        (DeviceErrorTransport, 502),
        (DisconnectedTransport, 409),
    ],
)
def test_send_translates_serial_write_failures(transport, expected_status):
    with TestClient(create_app(Settings(), transport)) as c:
        assert c.post("/api/v1/serial/connect", json={"port": "/dev/ttyUSB0"}).status_code == 200
        response = c.post("/api/v1/console/send", json={"command": "IN;"})
        assert response.status_code == expected_status
        assert "detail" in response.json()


def test_websocket_receives_events(client):
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["event"] == "state.changed"
        client.post("/api/v1/serial/connect", json={"port": "/dev/ttyUSB0"})
        events = {ws.receive_json()["event"] for _ in range(2)}
        assert "plotter.connected" in events


@pytest.mark.asyncio
async def test_concurrent_connects_close_the_replaced_transport():
    created = []
    open_started = asyncio.Event()
    release_open = asyncio.Event()

    class BlockingOpenTransport(FakeTransport):
        async def open(self):
            if self is created[0]:
                open_started.set()
                await release_open.wait()
            self._open = True

    def factory(settings):
        transport = BlockingOpenTransport(settings)
        created.append(transport)
        return transport

    manager = SerialManager(EventBus(), factory)
    first = asyncio.create_task(manager.connect(SerialSettings("/dev/first")))
    await open_started.wait()
    second = asyncio.create_task(manager.connect(SerialSettings("/dev/second")))
    await asyncio.sleep(0)
    assert len(created) == 1

    release_open.set()
    await asyncio.gather(first, second)
    assert manager.transport is created[1]
    assert not created[0].is_open and created[1].is_open
    await manager.disconnect()


@pytest.mark.asyncio
async def test_disconnect_waits_for_an_in_progress_write():
    write_started = asyncio.Event()
    release_write = asyncio.Event()

    class BlockingWriteTransport(FakeTransport):
        async def write(self, data):
            write_started.set()
            await release_write.wait()

    manager = SerialManager(EventBus(), BlockingWriteTransport)
    await manager.connect(SerialSettings("/dev/ttyUSB0"))
    write = asyncio.create_task(manager.write_line("IN;"))
    await write_started.wait()
    disconnect = asyncio.create_task(manager.disconnect())
    await asyncio.sleep(0)
    assert manager.connected

    release_write.set()
    await asyncio.gather(write, disconnect)
    assert not manager.connected


@pytest.mark.asyncio
async def test_slow_websocket_client_does_not_block_broadcasts():
    class SlowWebSocket:
        def __init__(self):
            self.sending = asyncio.Event()
            self.closed = asyncio.Event()

        async def send_json(self, event):
            self.sending.set()
            await asyncio.Event().wait()

        async def close(self, code, reason):
            self.closed.set()

    hub = WebSocketHub(queue_size=1)
    socket = SlowWebSocket()
    hub.connect(socket, {"event": "initial", "data": {}})
    await socket.sending.wait()
    await asyncio.wait_for(hub("one", {}), 0.1)
    await asyncio.wait_for(hub("two", {}), 0.1)
    assert socket not in hub.clients
    await asyncio.wait_for(socket.closed.wait(), 0.1)
