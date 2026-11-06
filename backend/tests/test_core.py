import asyncio

from kutter.drivers import create_driver
from kutter.events import EventBus
from kutter.job_queue import JobQueue, JobState
from kutter.svg_importer import Transform, apply_transform, import_svg

SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><path d="M0,0 L100,0 L100,100 Z"/></svg>'


def test_svg_to_hpgl():
    res = import_svg(SVG)
    paths = apply_transform(res.paths, Transform(scale=1, mirror_x=True), material_width_mm=500)
    lines = create_driver("hpgl").generate(paths, speed=30, force=200)
    assert lines[0] == "VS30;" and lines[1] == "FS200;"
    assert lines[2].startswith("PU") and lines[3].startswith("PD") and lines[-1] == "PU;"


def test_material_width_exceeded():
    import pytest
    res = import_svg(SVG)
    with pytest.raises(ValueError):
        apply_transform(res.paths, Transform(), material_width_mm=10)


class FakeSerial:
    connected = True

    def __init__(self):
        self.sent = []

    async def write_line(self, line, term=b"\n"):
        self.sent.append(line)


def test_job_runs_framed():
    async def go():
        ser = FakeSerial()
        q = JobQueue(ser, create_driver("hpgl"), EventBus())
        q.start()
        job = await q.submit("t", ["VS30;", "PU;"])
        for _ in range(50):
            if job.state == JobState.DONE:
                break
            await asyncio.sleep(0.02)
        await q.stop()
        assert job.state == JobState.DONE
        assert ser.sent == ["IN;", "PA;", "VS30;", "PU;", "PU;", "!PG;"]
        assert q.last is job
    asyncio.run(go())
