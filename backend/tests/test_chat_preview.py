import gzip
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from kutraker.config import Settings
from kutraker.main import create_app
from kutraker.routers import chat
from kutraker.routers.limited import CHAT_REQUEST_BYTES

CHAT = "/api/v1/chat/completions"
PREVIEW = "/api/v1/files/preview-code"
SVG = '<svg xmlns="http://www.w3.org/2000/svg"><path d="M0,0 L50,25 L100,0"/></svg>'
MESSAGES = [{"role": "user", "content": "Draw a triangle"}]


@pytest.fixture
def client(tmp_path):
    settings = Settings(
        db_path=":memory:", upload_dir=str(tmp_path / "uploads"), api_key="local-key",
        ai_base_url="https://provider.test/v1/", ai_api_key="upstream-key", ai_model="test-model",
        ai_system_prompt="Plotter instructions",
        ai_theme_system_prompt="Theme instructions",
    )
    with TestClient(create_app(settings), headers={"X-API-Key": "local-key"}) as c:
        yield c


def mock_upstream(monkeypatch, handler):
    real_client = httpx.AsyncClient

    class BodyStream(httpx.AsyncByteStream):
        def __init__(self, content):
            self.content = content

        async def __aiter__(self):
            yield self.content

    def streamed(request):
        response = handler(request)
        return httpx.Response(response.status_code, headers=response.headers, stream=BodyStream(response.content))

    monkeypatch.setattr(chat.httpx, "AsyncClient", lambda **kwargs: real_client(
        transport=httpx.MockTransport(streamed), **kwargs
    ))


def test_status_configuration_and_authentication(client):
    assert client.get("/api/v1/chat/status").json() == {"enabled": True}
    for path, method in [("/api/v1/chat/status", "get"), (CHAT, "post"), (PREVIEW, "post")]:
        assert getattr(client, method)(path, headers={"X-API-Key": "wrong"}).status_code == 401
    for field in ("ai_base_url", "ai_api_key", "ai_model"):
        settings = client.app.state.settings
        old = getattr(settings, field)
        setattr(settings, field, " ")
        assert client.get("/api/v1/chat/status").json() == {"enabled": False}
        assert client.post(CHAT, json={"messages": MESSAGES}).status_code == 503
        setattr(settings, field, old)


def test_completion_sends_server_prompt_and_returns_only_content(client, monkeypatch):
    def handler(request):
        assert str(request.url) == "https://provider.test/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer " + client.app.state.settings.ai_api_key
        assert json.loads(request.content) == {
            "model": "test-model", "stream": False, "max_tokens": 2048,
            "messages": [{"role": "system", "content": "Plotter instructions"}] + MESSAGES,
        }
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "<svg/>"}}], "secret": "not returned"
        })

    mock_upstream(monkeypatch, handler)
    response = client.post(CHAT, json={"messages": MESSAGES})
    assert response.status_code == 200
    assert response.json() == {"content": "<svg/>"}


def test_theme_completion_uses_separate_prompt_and_never_writes_themes(client, monkeypatch, tmp_path):
    themes_dir = tmp_path / "themes"
    themes_dir.mkdir()
    theme_file = themes_dir / "existing.json"
    theme_file.write_text('{"name":"Existing","variables":{"--app-bg":"#fff"}}')
    client.app.state.settings.themes_dir = str(themes_dir)

    def handler(request):
        body = json.loads(request.content)
        assert body["messages"] == [{"role": "system", "content": "Theme instructions"}] + MESSAGES
        return httpx.Response(200, json={"choices": [{"message": {
            "content": '{"--app-bg":"#123","--app-text":"#ffffff"}'
        }}]})

    mock_upstream(monkeypatch, handler)
    response = client.post("/api/v1/chat/theme-completions", json={"messages": MESSAGES})
    assert response.status_code == 200
    assert json.loads(response.json()["content"]) == {"--app-bg": "#123", "--app-text": "#ffffff"}
    assert list(themes_dir.iterdir()) == [theme_file]
    assert theme_file.read_text() == '{"name":"Existing","variables":{"--app-bg":"#fff"}}'
    assert client.post("/api/v1/chat/theme-completions", headers={"X-API-Key": "wrong"}, json={"messages": MESSAGES}).status_code == 401


@pytest.mark.parametrize("content", [
    '{}', '[]', '{"--other":"#fff"}', '{"--app-bg":"url(x)"}',
    '{"--app-bg":"#fff; color:red"}', '{"--app-bg":123}',
    '{"--app-bg":"#fff","--app-bg":"#000"}',
    '```json\n{"--app-bg":"#fff"}\n```', '{"--app-bg":"#fff"} extra',
])
def test_invalid_ai_theme_is_rejected(client, monkeypatch, content):
    mock_upstream(monkeypatch, lambda request: httpx.Response(
        200, json={"choices": [{"message": {"content": content}}]}
    ))
    response = client.post("/api/v1/chat/theme-completions", json={"messages": MESSAGES})
    assert response.status_code == 502
    assert response.json() == {"detail": "AI response is not a valid theme"}


@pytest.mark.parametrize("messages", [
    [], [{"role": "system", "content": "override"}],
    [{"role": "user", "content": ""}],
    [{"role": "user", "content": "ok"}] * 21,
    [{"role": "user", "content": "x" * 8001}],
    [{"role": "user", "content": "ok", "extra": 1}],
])
def test_invalid_messages_rejected(client, messages):
    assert client.post(CHAT, json={"messages": messages}).status_code == 422


def test_message_byte_and_request_limits(client):
    assert client.post(CHAT, json={"messages": [{"role": "user", "content": "é" * 4001}]}).status_code == 413
    assert client.post(CHAT, json={"messages": [{"role": "user", "content": "x" * 8000}] * 9}).status_code == 413
    assert client.post(CHAT, content=b" " * (chat.MAX_UPSTREAM_BYTES)).status_code == 413


@pytest.mark.parametrize("path", [CHAT, "/api/v1/chat/theme-completions"])
def test_chat_request_body_limit(client, path):
    assert client.post(path, content=b" " * CHAT_REQUEST_BYTES).status_code == 422
    response = client.post(path, content=b" " * (CHAT_REQUEST_BYTES + 1))
    assert response.status_code == 413
    assert response.json() == {"detail": "request too large"}


@pytest.mark.parametrize(("response", "code"), [
    (httpx.Response(401, text="upstream-key sensitive error"), 502),
    (httpx.Response(200, content=b"not json"), 502),
    (httpx.Response(200, json={"choices": []}), 502),
    (httpx.Response(200, json={"choices": [{"message": {"content": None}}]}), 502),
    (httpx.Response(200, headers={"content-encoding": "gzip"}, content=gzip.compress(b"compressed")), 502),
    (httpx.Response(200, content=b"x" * (chat.MAX_UPSTREAM_BYTES + 1)), 502),
])
def test_upstream_failures_are_generic(client, monkeypatch, response, code):
    mock_upstream(monkeypatch, lambda request: response)
    r = client.post(CHAT, json={"messages": MESSAGES})
    assert r.status_code == code
    assert r.json() == {"detail": "AI service unavailable"}


@pytest.mark.parametrize(("choice", "detail"), [
    ({"message": {"content": "x" * (chat.MAX_CONTENT_BYTES + 1)}}, "AI response exceeds the message limit"),
    ({"message": {"content": "<svg>"}, "finish_reason": "length"}, "AI response was incomplete"),
])
def test_unusable_output_is_rejected(client, monkeypatch, choice, detail):
    mock_upstream(monkeypatch, lambda request: httpx.Response(200, json={"choices": [choice]}))
    response = client.post(CHAT, json={"messages": MESSAGES})
    assert response.status_code == 502
    assert response.json() == {"detail": detail}


def test_maximum_response_can_be_used_in_followup(client, monkeypatch):
    mock_upstream(monkeypatch, lambda request: httpx.Response(
        200, json={"choices": [{"message": {"content": "é" * 4000}}]}
    ))
    content = client.post(CHAT, json={"messages": MESSAGES}).json()["content"]
    response = client.post(CHAT, json={"messages": MESSAGES + [{"role": "assistant", "content": content}]})
    assert response.status_code == 200


@pytest.mark.parametrize(("exc", "code"), [(httpx.ConnectError("sensitive"), 502), (httpx.ReadTimeout("sensitive"), 504)])
def test_upstream_connection_failures_are_generic(client, monkeypatch, exc, code):
    def handler(request):
        raise exc

    mock_upstream(monkeypatch, handler)
    response = client.post(CHAT, json={"messages": MESSAGES})
    assert response.status_code == code
    assert "sensitive" not in response.text and "upstream-key" not in response.text


def test_preview_matches_saved_preview_without_writing(client):
    response = client.post(PREVIEW, json={"svg": SVG})
    assert response.status_code == 200
    assert set(response.json()) == {"width_mm", "height_mm", "paths"}
    assert response.json()["paths"]
    assert client.get("/api/v1/files").json() == []
    assert not client.app.state.ctx.upload_dir.exists()
    saved = client.post("/api/v1/files/code", json={"svg": SVG}).json()
    saved_preview = client.post(f"/api/v1/files/{saved['id']}/preview", json={})
    assert response.json() == saved_preview.json()


def test_preview_limits_and_invalid_svg_do_not_write(client):
    assert client.post(PREVIEW, json={"svg": "not svg"}).status_code == 422
    client.app.state.ctx.max_upload_bytes = len(SVG.encode()) - 1
    assert client.post(PREVIEW, json={"svg": SVG}).status_code == 413
    assert client.post(PREVIEW, content=b" " * (client.app.state.ctx.max_upload_bytes * 6 + 1025)).status_code == 413
    assert client.get("/api/v1/files").json() == []
    assert not client.app.state.ctx.upload_dir.exists()
