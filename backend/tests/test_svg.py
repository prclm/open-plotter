import pytest
from fastapi.testclient import TestClient

from kutraker.config import Settings
from kutraker.main import create_app
from kutter.drivers import create_driver
from kutter.svg_importer import Transform, apply_overcut, apply_transform, bounds, import_svg

SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><path d="M0,0 L100,0 L100,100 L0,100 Z"/></svg>'
MM = 96 / 25.4


def test_import_normalises_to_origin_in_mm():
    r = import_svg(SVG)
    assert r.width_mm == pytest.approx(100 / MM, abs=0.01)
    assert bounds(r.paths)[:2] == (0, 0)


def test_empty_svg_rejected():
    with pytest.raises(ValueError):
        import_svg(b'<svg xmlns="http://www.w3.org/2000/svg"/>')


def test_scale_and_mirror_rotate():
    r = import_svg(SVG)
    w = r.width_mm
    s = apply_transform(r.paths, Transform(scale=2))
    assert bounds(s)[2] == pytest.approx(2 * w, abs=0.01)
    rot = apply_transform(import_svg(b'<svg xmlns="http://www.w3.org/2000/svg"><path d="M0,0 L100,0 L100,50"/></svg>').paths,
                          Transform(rotate_deg=90))
    x0, y0, x1, y1 = bounds(rot)
    assert (x1, y1) == (pytest.approx(50 / MM, abs=0.01), pytest.approx(100 / MM, abs=0.01))
    m = apply_transform(r.paths, Transform(mirror_x=True))
    assert bounds(m)[0] == pytest.approx(0, abs=1e-9)


def test_offset_and_material_width():
    r = import_svg(SVG)
    out = apply_transform(r.paths, Transform(offset_x_mm=10, offset_y_mm=5))
    assert bounds(out)[:2] == (pytest.approx(10), pytest.approx(5))
    with pytest.raises(ValueError):
        apply_transform(r.paths, Transform(), material_width_mm=r.width_mm - 1)


def test_overcut_extends_closed_paths_only():
    closed = [[(0, 0), (10, 0), (10, 10), (0, 0)]]
    assert apply_overcut(closed, 2)[0][-1] == pytest.approx((2, 0))
    open_ = [[(0, 0), (10, 0)]]
    assert apply_overcut(open_, 2) == open_


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Settings(db_path=":memory:", upload_dir=str(tmp_path)))) as c:
        yield c


def test_upload_convert_flow(client):
    r = client.post("/api/v1/files", files={"file": ("sq.svg", SVG, "image/svg+xml")})
    assert r.status_code == 201
    f = r.json()
    assert client.post("/api/v1/files", files={"file": ("sq.svg", SVG, "image/svg+xml")}).json()["id"] == f["id"]
    c = client.post(f"/api/v1/files/{f['id']}/convert", json={"speed": 30, "force": 200}).json()
    assert c["lines"][0] == "VS30;" and c["lines"][1] == "FS200;" and c["lines"][-1] == "PU;"
    p = client.post(f"/api/v1/files/{f['id']}/preview", json={"scale": 2}).json()
    assert p["width_mm"] == pytest.approx(2 * f["width_mm"], abs=0.01)
    mat = client.post("/api/v1/materials", json={"name": "narrow", "width_mm": 5}).json()
    r = client.post(f"/api/v1/files/{f['id']}/convert", json={"material_id": mat["id"]})
    assert r.status_code == 422
    assert client.delete(f"/api/v1/files/{f['id']}").status_code == 204
    assert client.get(f"/api/v1/files/{f['id']}").status_code == 404


def test_invalid_upload(client):
    assert client.post("/api/v1/files", files={"file": ("x.svg", b"not svg", "image/svg+xml")}).status_code == 422


def test_driver_generate_directly():
    paths = apply_transform(import_svg(SVG).paths, Transform())
    assert create_driver("hpgl").generate(paths, speed=10, force=10)[2].startswith("PU")
