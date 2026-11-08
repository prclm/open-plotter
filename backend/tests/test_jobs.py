import asyncio
import time

import pytest
from fastapi.testclient import TestClient

from kutraker.config import Settings
from kutraker.db import Database
from kutraker.main import create_app
from kutter.drivers import create_driver
from kutter.events import EventBus
from kutter.job_queue import Job, JobQueue, JobState
from kutter.state import StateTracker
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


def test_stop_waits_for_in_flight_write():
    async def go():
        class BlockingSerial(FakeSerial):
            def __init__(self):
                super().__init__()
                self.started, self.release = asyncio.Event(), asyncio.Event()

            async def write_line(self, line, term=b"\n"):
                self.started.set()
                await self.release.wait()
                self.sent.append(line)

        ser = BlockingSerial()
        q = JobQueue(ser, create_driver("hpgl"), EventBus())
        q.start()
        job = await q.submit("t", ["PD;"])
        await ser.started.wait()
        stopping = asyncio.create_task(q.stop())
        await asyncio.sleep(0.02)
        assert not stopping.done()
        ser.release.set()
        await stopping
        assert job.state == JobState.CANCELLED and q.active is None
        assert ser.sent[-1] == "PU;"

    asyncio.run(go())


def test_pause_resume_restores_pen_state():
    async def go():
        ser = FakeSerial(delay=0.01)
        q = JobQueue(ser, create_driver("hpgl"), EventBus())
        q.start()
        job = await q.submit("t", ["PD;", *["PA1,1;"] * 20])
        await wait_for(lambda: "PD;" in ser.sent)
        paused = await q.pause()
        assert paused is job and job.state == JobState.PAUSED
        assert ser.sent[-1] == "PU;"
        resumed = await q.resume()
        assert resumed is job and ser.sent[-1] == "PD;"
        await wait_for(lambda: job.state == JobState.DONE)
        await q.stop()

        ser = FakeSerial(delay=0.01)
        q = JobQueue(ser, create_driver("hpgl"), EventBus())
        q.start()
        job = await q.submit("pen-up", ["PU;", *["PA1,1;"] * 10])
        await wait_for(lambda: "PU;" in ser.sent)
        await q.pause()
        await q.resume()
        assert "PD;" not in ser.sent
        await wait_for(lambda: job.state == JobState.DONE)
        await q.stop()

    asyncio.run(go())


def test_job_lifecycle_is_persisted_and_restored():
    async def go():
        db = Database(":memory:")
        ser = FakeSerial(delay=0.005)
        q = JobQueue(ser, create_driver("hpgl"), EventBus(), store=db)
        q.start()
        job = await q.submit("t", ["PU;"] * 50)
        await wait_for(lambda: job.progress >= 10)
        await q.pause()
        history = await db.history()
        assert history[0]["state"] == "paused"
        assert history[0]["progress"] >= 10 and history[0]["started_at"] is not None
        await q.resume()
        await wait_for(lambda: job.state == JobState.DONE)
        restored = await db.last_finished()
        assert restored is not None
        assert restored.state == JobState.DONE
        assert restored.progress == job.progress and restored.total == job.total
        assert restored.started_at == job.started_at and restored.finished_at == job.finished_at
        await q.stop()

    asyncio.run(go())


def test_recovery_uses_last_started_job_and_dashboard_state(tmp_path):
    async def seed_database(path):
        db = Database(str(path))
        await db.save(Job(
            1, "started", ["PU;"], state=JobState.FAILED, progress=2, total=3,
            error="plot failure", started_at=10, finished_at=20))
        await db.save(Job(2, "removed queued", ["PU;"], state=JobState.CANCELLED))

    db_path = tmp_path / "jobs.sqlite"
    asyncio.run(seed_database(db_path))
    with TestClient(create_app(Settings(db_path=str(db_path), upload_dir=str(tmp_path)), FakeTransport)) as client:
        assert client.get("/api/v1/jobs").json()["last"]["name"] == "started"
        assert client.get("/api/v1/jobs").json()["last"]["state"] == "failed"
        restored = client.get("/api/v1/jobs").json()["last"]
        assert restored["progress"] == 2 and restored["total"] == 3
        assert restored["error"] == "plot failure"
        assert client.get("/api/v1/status").json()["last_job"] == "started"


def test_queued_cancellation_does_not_replace_active_job():
    async def go():
        bus = EventBus()
        tracker = StateTracker(bus)
        await bus.publish("job.started", {
            "name": "active", "started_at": 1, "queue_length": 1,
        })
        await bus.publish("job.cancelled", {
            "name": "removed", "started_at": None, "queue_length": 0,
        })
        assert tracker.state.active_job == "active"
        assert tracker.state.last_job is None
        assert tracker.state.queue_length == 0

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


def test_return_to_start_uses_first_pen_up_position():
    async def go():
        ser = FakeSerial()
        q = JobQueue(ser, create_driver("hpgl"), EventBus())
        job = await q.submit("position", ["VS30;", "PU-40,80;", "PD;"])
        q.last = job
        await q.return_to_start()
        assert ser.sent == ["PU;PA-40,80;"]

        q.active = job
        job.state = JobState.RUNNING
        with pytest.raises(RuntimeError, match="pause the active job"):
            await q.return_to_start()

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


def test_history_exposes_settings_and_deletes_finished_jobs(client):
    client.post("/api/v1/serial/connect", json={"port": "/dev/ttyUSB0"})
    f = client.post("/api/v1/files", files={"file": ("t.svg", SVG, "image/svg+xml")}).json()
    response = client.post("/api/v1/jobs", json={
        "file_id": f["id"], "params": {"scale": 2, "speed": 20, "force": 150},
    })
    assert response.status_code == 201
    history = _wait_done(client)
    assert history[0]["params"]["scale"] == 2
    assert history[0]["params"]["speed"] == 20
    assert history[0]["params"]["force"] == 150

    assert client.delete(f"/api/v1/jobs/history/{history[0]['id']}").status_code == 204
    assert client.get("/api/v1/jobs/history").json() == []
    assert client.delete(f"/api/v1/jobs/history/{history[0]['id']}").status_code == 404


def test_history_delete_only_removes_finished_jobs():
    async def go():
        db = Database(":memory:")
        await db.save(Job(1, "queued", ["PU;"]))
        assert not await db.delete_history_job(1)
        await db.save(Job(2, "finished", ["PU;"], state=JobState.DONE))
        assert await db.delete_history_job(2)
        assert [job["id"] for job in await db.history()] == [1]

    asyncio.run(go())


def test_api_return_to_start(client):
    client.post("/api/v1/serial/connect", json={"port": "/dev/ttyUSB0"})
    assert client.post("/api/v1/jobs/return-start").status_code == 404
    job = client.post("/api/v1/jobs", json={"lines": ["PU40,80;", "PD;"]})
    assert job.status_code == 201
    _wait_done(client)
    response = client.post("/api/v1/jobs/return-start")
    assert response.status_code == 204
    sent = [w.decode().strip() for w in FakeTransport.instances[0].written]
    assert sent[-1] == "PU;PA40,80;"


def test_job_requires_exactly_one_source(client):
    client.post("/api/v1/serial/connect", json={"port": "/dev/ttyUSB0"})
    assert client.post("/api/v1/jobs", json={}).status_code == 422
    assert client.post("/api/v1/jobs", json={"file_id": 1, "lines": ["PU;"]}).status_code == 422
