from __future__ import annotations

import pytest

from app.rag.retriever import (
    RetrievalService,
    dedupe_sources,
    reset_request_top_k,
    search_knowledge_base,
    set_request_top_k,
    set_retrieval_service,
)
from app.schemas import Source


class FakeEmbedder:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    async def embed_one(self, text: str, *, input_type: str = "query"):
        self.calls.append((text, input_type))
        return [0.1, 0.2, 0.3, 0.4]

    async def aclose(self) -> None:
        return None


class FakeStore:
    def __init__(self, matches):
        self.matches = matches
        self.calls: list[dict] = []

    def query(self, vector, *, top_k, namespace=None, filter=None):
        self.calls.append(
            {"vector": list(vector), "top_k": top_k, "namespace": namespace, "filter": filter}
        )
        return self.matches


class FakeService:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def retrieve(self, query, *, top_k=None, doc_type=None):
        self.calls.append({"query": query, "top_k": top_k, "doc_type": doc_type})
        return []


def _match(score: float = 0.82):
    return {
        "id": "abc",
        "score": score,
        "metadata": {
            "source": "mumbai_local_train_reference.md",
            "title": "Mumbai Local Reference",
            "section": "Refund and Cancellation Rules",
            "doc_type": "refunds",
            "text": "Season ticket refunds are governed by specific railway rules.",
            "page": 3,
        },
    }


async def test_retrieval_service_maps_matches(settings):
    store = FakeStore([_match()])
    service = RetrievalService(settings, embedder=FakeEmbedder(), store=store)

    passages = await service.retrieve("season ticket refund", top_k=3)

    assert len(passages) == 1
    passage = passages[0]
    assert passage.source == "mumbai_local_train_reference.md"
    assert passage.page == 3
    assert passage.section == "Refund and Cancellation Rules"
    assert store.calls[0]["top_k"] == 3
    assert store.calls[0]["namespace"] == settings.pinecone_namespace
    assert store.calls[0]["filter"] is None


async def test_retrieval_service_applies_doc_type_filter(settings):
    store = FakeStore([_match()])
    service = RetrievalService(settings, embedder=FakeEmbedder(), store=store)

    await service.retrieve("refund", doc_type="refunds")

    assert store.calls[0]["filter"] == {"doc_type": {"$eq": "refunds"}}


async def test_retrieval_service_drops_low_scores(settings):
    settings.min_score = 0.5
    service = RetrievalService(settings, embedder=FakeEmbedder(), store=FakeStore([_match(0.2)]))

    assert await service.retrieve("refund") == []


async def test_tool_returns_grounded_payload(settings):
    service = RetrievalService(settings, embedder=FakeEmbedder(), store=FakeStore([_match()]))
    set_retrieval_service(service)

    result = await search_knowledge_base("season ticket refund")

    assert result["status"] == "success"
    assert result["count"] == 1
    payload = result["results"][0]
    assert payload["page"] == 3
    assert "Season ticket refunds" in payload["text"]
    assert payload["score"] == pytest.approx(0.82, abs=1e-3)


async def test_tool_reports_no_results():
    set_retrieval_service(FakeService())

    result = await search_knowledge_base("platform number for the 22:55 train")

    assert result["status"] == "no_results"
    assert result["results"] == []


async def test_tool_reports_uninitialised_service():
    result = await search_knowledge_base("anything")
    assert result["status"] == "error"


async def test_request_top_k_caps_tool_top_k():
    fake = FakeService()
    set_retrieval_service(fake)
    token = set_request_top_k(2)
    try:
        await search_knowledge_base("refund", top_k=10)
    finally:
        reset_request_top_k(token)

    assert fake.calls[0]["top_k"] == 2


def test_dedupe_sources_keeps_best_score():
    low = Source(source="a.md", page=1, section="X", score=0.4, snippet="low")
    high = Source(source="a.md", page=1, section="X", score=0.8, snippet="high")
    other = Source(source="b.md", page=2, section="Y", score=0.6, snippet="other")

    result = dedupe_sources([low, high, other])

    assert len(result) == 2
    assert result[0].snippet == "high"
    assert result[1].source == "b.md"
