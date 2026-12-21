import json
import os

import pytest
from fastapi.testclient import TestClient

from kutraker.config import Settings
from kutraker.main import create_app
from kutraker.routers import themes


def client_for(path, **kwargs):
    settings = Settings(db_path=":memory:", themes_dir=str(path), **kwargs)
    return TestClient(create_app(settings))


def write_theme(path, name="Theme", variables=None, **extra):
    path.write_text(json.dumps({
        "name": name, "variables": variables if variables is not None else {"--app-bg": "#123"},
        **extra,
    }), encoding="utf-8")


def test_list_valid_themes_and_hex_formats(tmp_path):
    variables = {
        "--app-bg": "#123", "--app-surface": "#1234", "--app-surface-raised": "#aBcDeF",
        "--app-border": "#12345678", "--app-text": "#fff", "--app-muted": "#000",
        "--app-accent": "#abcdef", "--app-accent-hover": "#01234567",
    }
    write_theme(tmp_path / "z.json", variables=variables)
    write_theme(tmp_path / "a.json", name="First")
    with client_for(tmp_path) as client:
        assert client.get("/api/v1/themes").json() == [
            {"id": "a", "name": "First", "variables": {"--app-bg": "#123"}},
            {"id": "z", "name": "Theme", "variables": variables},
        ]
        assert client.post("/api/v1/themes", json={}).status_code == 405
        assert client.get("/api/v1/themes/../z").status_code == 404


@pytest.mark.parametrize("value", [
    "red", "#12", "#12345", "#123456789", "#ggg", " #123", "#123\n",
    "#123; color: red", "#123} body {color:red", "url(https://example.com)",
    "@import 'x'", "var(--other)", "#123/*x*/", 123, None, ["#123"],
])
def test_invalid_values_reject_whole_theme(tmp_path, value):
    write_theme(tmp_path / "bad.json", variables={"--app-bg": value})
    with client_for(tmp_path) as client:
        assert client.get("/api/v1/themes").json() == []


def test_invalid_documents_and_unsafe_entries_are_skipped(tmp_path):
    root = tmp_path / "themes"
    root.mkdir()
    write_theme(root / "good.json")
    write_theme(root / "unknown.json", variables={"--app-bg": "#fff", "--evil": "#000"})
    write_theme(root / "empty.json", variables={})
    write_theme(root / "extra.json", rules="body { display: none }")
    write_theme(root / ".hidden.json")
    write_theme(root / "bad.name.json")
    (root / "broken.json").write_text("{")
    (root / "duplicate.json").write_text('{"name":"a","name":"b","variables":{"--app-bg":"#fff"}}')
    (root / "duplicate-var.json").write_text(
        '{"name":"a","variables":{"--app-bg":"#fff","--app-bg":"#000"}}'
    )
    (root / "surrogate.json").write_text('{"name":"\\ud800","variables":{"--app-bg":"#fff"}}')
    (root / "oversize.json").write_bytes(b" " * (themes._MAX_THEME_BYTES + 1))
    (root / "invalid-utf8.json").write_bytes(b"\xff")
    (root / "dir.json").mkdir()
    os.mkfifo(root / "pipe.json")
    outside = tmp_path / "outside.json"
    write_theme(outside, name="Secret")
    (root / "link.json").symlink_to(outside)
    with client_for(root) as client:
        assert client.get("/api/v1/themes").json() == [
            {"id": "good", "name": "Theme", "variables": {"--app-bg": "#123"}}
        ]


def test_missing_symlinked_directory_and_auth(tmp_path):
    missing = tmp_path / "missing"
    with client_for(missing, api_key="secret") as client:
        assert client.get("/api/v1/themes").status_code == 401
        assert client.get("/api/v1/themes", headers={"X-API-Key": "secret"}).json() == []
    root = tmp_path / "real"
    root.mkdir()
    write_theme(root / "secret.json")
    link = tmp_path / "link"
    link.symlink_to(root, target_is_directory=True)
    with client_for(link) as client:
        assert client.get("/api/v1/themes").json() == []


def test_file_swap_to_symlink_is_not_followed(tmp_path, monkeypatch):
    root = tmp_path / "themes"
    root.mkdir()
    candidate = root / "theme.json"
    write_theme(candidate)
    outside = tmp_path / "outside.json"
    write_theme(outside, name="Secret")
    original_open = themes.os.open

    def swap_then_open(path, flags, *args, **kwargs):
        if path == "theme.json":
            candidate.unlink()
            candidate.symlink_to(outside)
        return original_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(themes.os, "open", swap_then_open)
    with client_for(root) as client:
        assert client.get("/api/v1/themes").json() == []
