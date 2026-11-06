import asyncio
import time

import pytest
from fastapi.testclient import TestClient

from kutraker.config import Settings
from kutraker.main import create_app
from kutter.drivers import create_driver
from kutter.events import EventBus
from kutter.job_queue import JobQueue, JobState
from test_api_serial import FakeTransport


class FakeSerial:
    connected = True

    def __init__(self, delay=0.0):
        self.sent, self.delay = [], delay

    async def write_line(self, line, term=b"\n"):
        await asyncio.sleep(self.delay)
        self.sent.append(line)


async def wait_for(cond, timeout=3.0):
    end = time.time() + timeout
    while not cond() and time.time() < end:
        await asyncio.sleep(0.01)
    assert cond()


def test_job_runs_framed():
    async def go():
        ser = FakeSerial()
        q = JobQueue(ser, create_driver("hpgl"), EventBus())
        q.start()
        job = await q.submit("t", ["VS30;", "PU;"])
        await wait_for(lambda: job.state == JobState.DONE)
        await q.stop()
        assert ser.sent == ["IN;", "PA;", "VS30;", "PU;", "PU;", "!PG;"]
        assert q.last is job and job.progress == job.total == 6
    asyncio.run(go())


def test_pause_resume_cancel():
    async def go():
        ser = FakeSerial(delay=0.02)
        q = JobQueue(ser, create_driver("hpgl"), EventBus())
        q.start()
        job = await q.submit("t", ["PD1,1;"] * 50)
        await wait_for(lambda: job.progress > 2)
        await q.pause()
        await asyncio.sleep(0.1)
        frozen = job.progress
        await asyncio.sleep(0.1)
        assert job.state == JobState.PAUSED and job.progress == frozen
        await q.resume()
        await wait_for(lambda: job.progress > frozen + 2)
        await q.cancel()
        await wait_for(lambda: job.state == JobState.CANCELLED)
        assert ser.sent[-1] == "PU;"
        await q.stop()
    asyncio.run(go())


def test_queue_order_and_replot():
    async def go():
        ser = FakeSerial()
        q = JobQueue(ser, create_driver("hpgl"), EventBus())
        a = await q.submit("a", ["PU;"])
        b = await q.submit("b", ["PU;"])
        assert [j.id for j in q.pending] == [a.id, b.id]
        assert await q.remove(b.id) and b.state == JobState.CANCELLED
        q.start()
        await wait_for(lambda: a.state == JobState.DONE)
        r = await q.replot_last()
        await wait_for(lambda: r.state == JobState.DONE)
        assert r.name == "a (replot)"
        await q.stop()
    asyncio.run(go())


SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><path d="M0,0 L100,0 L100,100 Z"/></svg>'


@pytest.fixture
def client(tmp_path):
    FakeTransport.instances.clear()
    with TestClient(create_app(Settings(db_path=":memory:", upload_dir=str(tmp_path)), FakeTransport)) as c:
        yield c


def _wait_done(client, n=1):
    for _ in range(200):
        h = client.get("/api/v1/jobs/history").json()
        if len(h) >= n and h[0]["state"] in ("done", "failed", "cancelled"):
            return h
        time.sleep(0.01)
    raise AssertionError("job did not finish")


def test_api_job_lifecycle(client):
    assert client.post("/api/v1/jobs", json={"lines": ["PU;"]}).status_code == 409
    client.post("/api/v1/serial/connect", json={"port": "/dev/ttyUSB0"})
    f = client.post("/api/v1/files", files={"file": ("t.svg", SVG, "image/svg+xml")}).json()
    r = client.post("/api/v1/jobs", json={"file_id": f["id"], "params": {"speed": 20, "force": 150}})
    assert r.status_code == 201
    h = _wait_done(client)
    assert h[0]["state"] == "done" and h[0]["file_id"] == f["id"]
    sent = [w.decode().strip() for w in FakeTransport.instances[0].written]
    assert sent[:4] == ["IN;", "PA;", "VS20;", "FS150;"] and sent[-1] == "!PG;"
    s = client.get("/api/v1/status").json()
    assert s["last_job"] == "t.svg" and s["active_job"] is None and s["queue_length"] == 0
    assert client.post("/api/v1/jobs/replot").status_code == 201
    assert len(_wait_done(client, 2)) == 2
    assert client.post("/api/v1/jobs/pause").status_code == 409


def test_job_requires_exactly_one_source(client):
    client.post("/api/v1/serial/connect", json={"port": "/dev/ttyUSB0"})
    assert client.post("/api/v1/jobs", json={}).status_code == 422
    assert client.post("/api/v1/jobs", json={"file_id": 1, "lines": ["PU;"]}).status_code == 422
