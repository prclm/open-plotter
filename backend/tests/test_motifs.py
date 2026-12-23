import httpx
import pytest
from fastapi.testclient import TestClient

from kutraker.config import Settings
from kutraker.main import create_app
from kutraker.motif_provider import MotifProviderError, ProviderResponse, ShapeJourneyProvider


@pytest.fixture
def client(tmp_path):
    settings = Settings(
        db_path=":memory:", upload_dir=str(tmp_path), api_key="local-key",
        motif_provider="shape_journey", shape_journey_url="http://motif.test",
    )
    with TestClient(create_app(settings), headers={"X-API-Key": "local-key"}) as c:
        yield c


def test_status_is_authenticated_and_disabled_by_default(tmp_path, client):
    assert client.get("/api/v1/motifs/status", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/api/v1/motifs/status").json() == {"enabled": True, "provider": "shape_journey"}
    with TestClient(create_app(Settings(db_path=":memory:", upload_dir=str(tmp_path)))) as disabled:
        assert disabled.get("/api/v1/motifs/status").json() == {"enabled": False, "provider": None}
        assert disabled.get("/api/v1/motifs/sessions/ses_1").status_code == 503


def test_fixed_routes_headers_and_error_propagation(client):
    calls = []

    class FakeProvider:
        async def request(self, method, path, body, headers, limit):
            calls.append((method, path, body, headers, limit))
            return ProviderResponse(412, b'{"error":{"code":"precondition_failed"}}', "application/json", '"session-3"')

    client.app.state.motif_provider = FakeProvider()
    url = "/api/v1/motifs/sessions/ses_1/generations"
    assert client.post(url, json={}).status_code == 400
    assert client.post(url, headers={"Idempotency-Key": "key"}, json={}).status_code == 428
    result = client.post(url, headers={"Idempotency-Key": "key", "If-Match": '"session-2"'}, json={"candidate_count": 1})
    assert result.status_code == 412
    assert result.json()["error"]["code"] == "precondition_failed"
    assert result.headers["etag"] == '"session-3"'
    assert calls[0][1] == "sessions/ses_1/generations"
    assert calls[0][3]["Idempotency-Key"] == "key"
    assert "X-API-Key" not in calls[0][3]
    assert client.get("/api/v1/motifs/sessions/ses_1?x=1").status_code == 400
    assert client.get("/api/v1/motifs/health").status_code == 404
    assert client.post("/api/v1/motifs/sessions/ses_1/resolution", json={}).status_code == 404
    assert len(calls) == 1


def test_mutation_failure_is_explicitly_uncertain_and_never_retried(client):
    calls = []

    class FailingProvider:
        async def request(self, *args):
            calls.append(args)
            raise MotifProviderError("Provider connection failed")

    client.app.state.motif_provider = FailingProvider()
    result = client.post(
        "/api/v1/motifs/sessions/ses_1/generations",
        headers={"Idempotency-Key": "paid-key", "If-Match": '"session-1"'},
        json={"candidate_count": 1},
    )
    assert result.status_code == 502
    assert "outcome may be unknown" in result.json()["detail"]
    assert len(calls) == 1


def test_request_size_is_bounded_before_provider(client):
    result = client.post(
        "/api/v1/motifs/sessions", headers={"Idempotency-Key": "key"},
        content=b"x" * (1024 * 1024 + 1),
    )
    assert result.status_code == 413


@pytest.mark.asyncio
async def test_provider_rejects_redirects_oversized_and_compressed_responses(monkeypatch):
    real_client = httpx.AsyncClient

    class BodyStream(httpx.AsyncByteStream):
        def __init__(self, content):
            self.content = content

        async def __aiter__(self):
            yield self.content

    responses = iter([
        httpx.Response(200, stream=BodyStream(b"ok")),
        httpx.Response(302, headers={"location": "http://other.test"}, stream=BodyStream(b"")),
        httpx.Response(200, stream=BodyStream(b"12345")),
        httpx.Response(200, stream=BodyStream(b"compressed"), headers={"content-encoding": "gzip"}),
    ])

    def handler(request):
        assert request.headers["accept-encoding"] == "identity"
        return next(responses)

    monkeypatch.setattr("kutraker.motif_provider.httpx.AsyncClient", lambda **kwargs: real_client(
        transport=httpx.MockTransport(handler), **kwargs
    ))
    provider = ShapeJourneyProvider("http://motif.test")
    assert (await provider.request("GET", "sessions/ses_1", b"", {}, 4)).content == b"ok"
    with pytest.raises(MotifProviderError, match="redirect"):
        await provider.request("GET", "sessions/ses_1", b"", {}, 4)
    with pytest.raises(MotifProviderError, match="size limit"):
        await provider.request("GET", "sessions/ses_1", b"", {}, 4)
    with pytest.raises(MotifProviderError, match="content encoding"):
        await provider.request("GET", "sessions/ses_1", b"", {}, 4)


@pytest.mark.parametrize("url", [
    "file:///etc/passwd", "http://user:pass@host", "http://host/path",
    "http://host?key=value", "http://host/#fragment",
])
def test_provider_requires_an_origin_without_credentials(url):
    with pytest.raises(ValueError):
        ShapeJourneyProvider(url)
