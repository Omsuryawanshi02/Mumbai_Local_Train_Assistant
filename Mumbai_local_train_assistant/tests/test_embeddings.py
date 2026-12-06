from __future__ import annotations

import json

import httpx
import pytest

from app.config import Settings
from app.errors import UpstreamServiceError
from app.rag.embeddings import NvidiaEmbedder


def _settings(embed_dim: int = 4, batch_size: int = 2) -> Settings:
    return Settings(
        _env_file=None,
        nvidia_api_key="test-key",
        embed_dim=embed_dim,
        embed_batch_size=batch_size,
        google_api_key="test",
        pinecone_api_key=None,
    )


def _client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_batches_requests_and_preserves_order():
    calls: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        calls.append(payload)
        assert request.headers["authorization"] == "Bearer test-key"
        return httpx.Response(
            200,
            json={
                "data": [
                    {"index": index, "embedding": [float(index)] * 4}
                    for index in range(len(payload["input"]))
                ]
            },
        )

    embedder = NvidiaEmbedder(_settings(batch_size=2), client=_client(handler))
    vectors = await embedder.embed(["a", "b", "c"], input_type="passage")

    assert len(vectors) == 3
    assert len(calls) == 2
    assert calls[0]["input_type"] == "passage"
    assert calls[0]["truncate"] == "END"
    await embedder.aclose()


async def test_input_type_is_sent_for_queries():
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        seen.append(payload["input_type"])
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.5] * 4}]})

    embedder = NvidiaEmbedder(_settings(), client=_client(handler))
    await embedder.embed_one("refund rules", input_type="query")

    assert seen == ["query"]
    await embedder.aclose()


async def test_dimension_mismatch_is_reported():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.5] * 3}]})

    embedder = NvidiaEmbedder(_settings(embed_dim=4), client=_client(handler))

    with pytest.raises(UpstreamServiceError, match="Embedding dimension"):
        await embedder.embed_one("hello")
    await embedder.aclose()


async def test_http_error_is_wrapped():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"detail": "bad model"})

    embedder = NvidiaEmbedder(_settings(), client=_client(handler))

    with pytest.raises(UpstreamServiceError) as error:
        await embedder.embed_one("hello")

    assert "400" in str(error.value)
    await embedder.aclose()


async def test_payload_size_mismatch_is_reported():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.1] * 4}]})

    embedder = NvidiaEmbedder(_settings(batch_size=5), client=_client(handler))

    with pytest.raises(UpstreamServiceError, match="returned 1 vectors"):
        await embedder.embed(["one", "two"])
    await embedder.aclose()
