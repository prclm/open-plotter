import asyncio
import sqlite3
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from fastapi.testclient import TestClient

from kutraker.config import Settings
from kutraker.db import Database
from kutraker.main import create_app
from kutter.drivers import create_driver
from kutter.svg_importer import Transform, apply_overcut, apply_transform, bounds, import_svg

SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><path d="M0,0 L100,0 L100,100 L0,100 Z"/></svg>'
MM = 96 / 25.4


def test_import_normalises_to_origin_in_mm():
    r = import_svg(SVG)
    assert r.width_mm == pytest.approx(100 / MM, abs=0.01)
    assert bounds(r.paths)[:2] == (0, 0)


def test_import_respects_viewbox_and_physical_dimensions():
    svg = b'''<svg xmlns="http://www.w3.org/2000/svg"
        width="100mm" height="100mm" viewBox="0 0 100 100">
      <circle cx="50" cy="50" r="50" fill="none" stroke="black" stroke-width="0.1"/>
    </svg>'''
    r = import_svg(svg)
    assert r.width_mm == pytest.approx(100, abs=0.01)
    assert r.height_mm == pytest.approx(100, abs=0.01)


def test_empty_svg_rejected():
    with pytest.raises(ValueError):
        import_svg(b'<svg xmlns="http://www.w3.org/2000/svg"/>')


def test_import_nested_svg_transforms_in_order():
    svg = b'''<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100">
      <g transform="translate(0,100) scale(0.1,-0.1)">
        <path transform="translate(20,30)" d="M0 0 L100 0 L100 50"/>
      </g>
    </svg>'''
    result = import_svg(svg)
    assert result.width_mm == pytest.approx(10)
    assert result.height_mm == pytest.approx(5)
    for point, expected in zip(result.paths[0], [(0, 5), (10, 5), (10, 0)]):
        assert point == pytest.approx(expected)


def test_transform_keeps_separate_shapes_in_relative_position():
    svg = b'''<svg width="100mm" height="100mm" viewBox="0 0 100 100">
      <path d="M0 0 L10 0"/>
      <g transform="translate(30, 20)">
        <path transform="rotate(90)" d="M0 0 L10 0"/>
      </g>
    </svg>'''
    result = import_svg(svg)
    assert result.width_mm == pytest.approx(30)
    assert result.height_mm == pytest.approx(30)
    assert result.paths[1][0] == pytest.approx((30, 20))
    assert result.paths[1][-1] == pytest.approx((30, 30))


@pytest.mark.parametrize("transform", [
    "scale(2) rubbish", "scale(2,,3)", "scale(2),,translate(1)",
    "scale(1e999)", "rotate(1,2)", "unknown(1)",
])
def test_invalid_svg_transforms_rejected(transform):
    svg = f'<svg><path transform="{transform}" d="M0,0 L10,0"/></svg>'.encode()
    with pytest.raises(ValueError, match="transform"):
        import_svg(svg)


def test_nested_svg_viewport_with_transform_rejected():
    svg = b'<svg><g transform="scale(2)"><svg viewBox="0 0 10 10"><path d="M0 0 L10 0"/></svg></g></svg>'
    with pytest.raises(ValueError, match="nested SVG"):
        import_svg(svg)


@pytest.mark.parametrize("svg", [
    b'<svg><path style="transform: scale(2)" d="M0 0 L10 0"/></svg>',
    b'<svg><style>path { transform: scale(2) }</style><path d="M0 0 L10 0"/></svg>',
    b'<svg preserveAspectRatio="none"><path transform="scale(2)" d="M0 0 L10 0"/></svg>',
])
def test_unsupported_transform_contexts_rejected(svg):
    with pytest.raises(ValueError):
        import_svg(svg)


def test_scaled_curve_and_reflected_arc_are_flattened_after_transform():
    svg = b'''<svg width="100mm" height="100mm" viewBox="0 0 100 100">
      <g transform="translate(0,100) scale(2,-2)">
        <path d="M0 0 C0 10 10 10 10 0"/>
        <path d="M20 0 A10 10 0 0 1 40 0"/>
      </g></svg>'''
    result = import_svg(svg, tolerance_mm=0.2)
    assert result.width_mm == pytest.approx(80)
    assert result.height_mm == pytest.approx(35, abs=0.05)
    assert len(result.paths[0]) > 100


@pytest.mark.parametrize(
    "path",
    [
        "M0,0 C0,0 1000000000,0 1000000000,0",
        "M0,0 C0,0 1e999,0 1e999,0",
    ],
)
def test_excessive_or_non_finite_svg_geometry_rejected(path):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg"><path d="{path}"/></svg>'.encode()
    with pytest.raises(ValueError):
        import_svg(svg)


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


def test_overcut_larger_than_contour_is_rejected():
    with pytest.raises(ValueError, match="overcut exceeds"):
        apply_overcut([[(0, 0), (1, 0), (1, 1), (0, 0)]], 5)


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


def test_material_color_is_optional_editable_and_validated(client):
    legacy = client.post("/api/v1/materials", json={"name": "legacy", "width_mm": 500})
    assert legacy.status_code == 201
    assert legacy.json()["color"] is None
    mid = legacy.json()["id"]
    updated = client.patch(f"/api/v1/materials/{mid}", json={"color": "#12aBcF"})
    assert updated.status_code == 200
    assert updated.json()["color"] == "#12aBcF"
    assert client.get("/api/v1/materials").json()[0]["color"] == "#12aBcF"
    assert client.patch(f"/api/v1/materials/{mid}", json={"color": "red"}).status_code == 422
    assert client.patch(f"/api/v1/materials/{mid}", json={}).status_code == 422
    assert client.post("/api/v1/materials", json={"name": "bad", "width_mm": 500, "color": "#fff"}).status_code == 422
    assert client.patch(f"/api/v1/materials/{mid}", json={"color": None}).json()["color"] is None
    assert client.patch("/api/v1/materials/9999", json={"color": "#000000"}).status_code == 404


@pytest.mark.asyncio
async def test_existing_material_database_is_migrated_without_changing_profiles(tmp_path):
    path = tmp_path / "legacy.sqlite"
    with sqlite3.connect(path) as conn:
        conn.execute("""CREATE TABLE materials (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE,
            width_mm REAL NOT NULL, speed INTEGER, force INTEGER,
            blade_offset_mm REAL NOT NULL DEFAULT 0, overcut_mm REAL NOT NULL DEFAULT 0)""")
        conn.execute("INSERT INTO materials(name,width_mm,speed) VALUES('legacy',500,23)")
    db = Database(str(path))
    assert (await db.get_material(1))["color"] is None
    assert (await db.get_material(1))["speed"] == 23
    await db.set_material_color(1, "#abcdef")
    reopened = Database(str(path))
    assert (await reopened.get_material(1))["color"] == "#abcdef"


def test_paste_svg_code_flow(client):
    r = client.post("/api/v1/files/code", json={"name": "pasted.svg", "svg": SVG.decode()})
    assert r.status_code == 201
    f = r.json()
    assert f["name"] == "pasted.svg"
    assert Path(f["path"]).read_bytes() == SVG
    assert client.post(f"/api/v1/files/{f['id']}/preview", json={}).status_code == 200


def test_potrace_style_svg_preview_and_save(client):
    svg = '''<svg xmlns="http://www.w3.org/2000/svg" width="120mm" height="100mm"
      viewBox="0 0 1254 1254" preserveAspectRatio="xMidYMid meet">
      <g transform="translate(0,1254) scale(0.1,-0.1)">
        <path d="M1000 1000 L3000 1000 L3000 2000 Z"/>
      </g></svg>'''
    preview = client.post("/api/v1/files/preview-code", json={"svg": svg})
    assert preview.status_code == 200
    assert preview.json()["width_mm"] == pytest.approx(200 / 12.54)
    assert preview.json()["height_mm"] == pytest.approx(100 / 12.54)
    saved = client.post("/api/v1/files/code", json={"name": "shape.svg", "svg": svg})
    assert saved.status_code == 201
    assert client.post(f"/api/v1/files/{saved.json()['id']}/preview", json={}).json() == preview.json()


def test_invalid_or_oversized_pasted_svg(client):
    assert client.post("/api/v1/files/code", json={"svg": "not svg"}).status_code == 422
    client.app.state.ctx.max_upload_bytes = len(SVG) - 1
    assert client.post("/api/v1/files/code", json={"svg": SVG.decode()}).status_code == 413


@pytest.mark.parametrize(
    ("endpoint", "payload"),
    [
        ("/api/v1/materials", {"name": "infinite", "width_mm": "Infinity"}),
        ("/api/v1/files/1/preview", {"rotate_deg": "NaN"}),
        ("/api/v1/files/1/convert", {"offset_x_mm": "Infinity"}),
    ],
)
def test_non_finite_request_values_rejected(client, endpoint, payload):
    assert client.post(endpoint, json=payload).status_code == 422
    assert client.get("/api/v1/materials").json() == []


@pytest.mark.asyncio
async def test_concurrent_file_insertions_return_the_same_record():
    db = Database(":memory:")
    records = await asyncio.gather(
        db.add_file("a.svg", "/a.svg", "same-sha", 1, 1),
        db.add_file("b.svg", "/b.svg", "same-sha", 1, 1),
    )
    assert records[0]["id"] == records[1]["id"]
    assert len(await db.list_files()) == 1


@pytest.mark.asyncio
async def test_upload_waits_until_delete_finishes(tmp_path):
    app = create_app(Settings(db_path=":memory:", upload_dir=str(tmp_path)))
    client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
    uploaded = await client.post("/api/v1/files", files={"file": ("sq.svg", SVG, "image/svg+xml")})
    fid = uploaded.json()["id"]
    ctx = app.state.ctx
    delete_started = asyncio.Event()
    finish_delete = asyncio.Event()
    delete_file = ctx.db.delete_file

    async def blocked_delete(file_id):
        delete_started.set()
        await finish_delete.wait()
        await delete_file(file_id)

    ctx.db.delete_file = blocked_delete
    deleting = asyncio.create_task(client.delete(f"/api/v1/files/{fid}"))
    await delete_started.wait()
    uploading = asyncio.create_task(
        client.post("/api/v1/files", files={"file": ("sq.svg", SVG, "image/svg+xml")})
    )
    await asyncio.sleep(0.01)
    assert not uploading.done()
    finish_delete.set()
    deleted, reuploaded = await asyncio.gather(deleting, uploading)
    assert deleted.status_code == 204
    assert reuploaded.status_code == 201
    assert Path(reuploaded.json()["path"]).is_file()
    await client.aclose()


def test_invalid_upload(client):
    assert client.post("/api/v1/files", files={"file": ("x.svg", b"not svg", "image/svg+xml")}).status_code == 422


def test_driver_generate_directly():
    paths = apply_transform(import_svg(SVG).paths, Transform())
    assert create_driver("hpgl").generate(paths, speed=10, force=10)[2].startswith("PU")
