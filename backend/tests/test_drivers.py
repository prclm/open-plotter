import pytest

from kutter.drivers import PlotterDriver, available, create_driver, register
from kutter.hpgl_generator import generate_hpgl


def test_hpgl_example_job():
    lines = generate_hpgl([[(25.0, 25.0), (125.0, 25.0), (125.0, 125.0)]], speed=30, force=200)
    assert lines == ["IN;", "PA;", "VS30;", "FS200;", "PU1000,1000;", "PD5000,1000,5000,5000;", "PU;", "!PG;"]


def test_long_polyline_is_chunked():
    pts = [(float(i), 0.0) for i in range(250)]
    lines = [ln for ln in generate_hpgl([pts], speed=10, force=50, wrap=False) if ln.startswith("PD")]
    assert len(lines) == 3


def test_hpgl_driver_sequences():
    d = create_driver("hpgl")
    assert d.init_sequence() == ["IN;", "PA;"]
    assert d.end_sequence() == ["PU;", "!PG;"]
    assert d.set_speed(30) == "VS30;" and d.set_force(200) == "FS200;"
    assert d.capabilities.units_per_mm == 40.0


def test_hpgl_driver_uses_device_coordinate_scale():
    d = create_driver("hpgl")
    d.capabilities.units_per_mm = 20.0
    assert d.generate([[(10.0, 10.0), (20.0, 20.0)]], speed=10, force=50) == [
        "VS10;",
        "FS50;",
        "PU200,200;",
        "PD400,400;",
        "PU;",
    ]


def test_registry():
    assert "hpgl" in available()
    with pytest.raises(ValueError):
        create_driver("nope")

    class Dummy(PlotterDriver):
        name = "dummy"
    register("dummy", Dummy)
    assert "dummy" in available()

    class Broken:
        def __init__(self):
            raise KeyError("device setting")

    register("broken", Broken)
    with pytest.raises(KeyError, match="device setting"):
        create_driver("broken")
