"""Retrieval service and the ADK function tool exposed to the agent."""

from __future__ import annotations

import asyncio
import contextvars
import time
from dataclasses import dataclass
from typing import Any

from prometheus_client import Counter, Histogram

from app.config import Settings
from app.rag.embeddings import NvidiaEmbedder
from app.rag.vectorstore import VectorStore
from app.schemas import Source

MAX_TOP_K = 20
SNIPPET_CHARS = 420

RAG_SEARCHES = Counter("rag_searches_total", "Knowledge-base searches")
RAG_EMPTY = Counter("rag_empty_searches_total", "Searches with no passage above MIN_SCORE")
RAG_TOP_SCORE = Histogram(
    "rag_top_score",
    "Best cosine score per search",
    buckets=[0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
)
RAG_STAGE = Histogram("rag_stage_seconds", "Latency per RAG stage", ["stage"])


@dataclass(slots=True)
class RetrievedPassage:
    source: str
    title: str
    section: str
    doc_type: str
    score: float
    text: str
    page: int | None = None

    def to_source(self) -> Source:
        return Source(
            source=self.source,
            title=self.title,
            page=self.page,
            section=self.section,
            doc_type=self.doc_type,
            score=round(self.score, 4),
            snippet=_flatten(self.text, SNIPPET_CHARS),
        )

    def to_tool_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "source": self.source,
            "title": self.title,
            "section": self.section,
            "doc_type": self.doc_type,
            "score": round(self.score, 4),
            "text": self.text,
        }
        if self.page is not None:
            payload["page"] = self.page
        return payload


class RetrievalService:
    def __init__(
        self,
        settings: Settings,
        *,
        embedder: NvidiaEmbedder | None = None,
        store: VectorStore | None = None,
    ) -> None:
        self.settings = settings
        self._embedder = embedder
        self._store = store

    @property
    def embedder(self) -> NvidiaEmbedder:
        if self._embedder is None:
            self._embedder = NvidiaEmbedder(self.settings)
        return self._embedder

    @property
    def store(self) -> VectorStore:
        if self._store is None:
            self._store = VectorStore(self.settings)
        return self._store

    async def retrieve(
        self,
        query: str,
        *,
        top_k: int | None = None,
        doc_type: str | None = None,
    ) -> list[RetrievedPassage]:
        RAG_SEARCHES.inc()
        limit = _clamp_top_k(top_k or self.settings.top_k)

        embed_started = time.perf_counter()
        vector = await self.embedder.embed_one(query, input_type="query")
        RAG_STAGE.labels(stage="embed").observe(time.perf_counter() - embed_started)

        filter_query = None
        if doc_type and doc_type.strip().lower() not in {"", "any", "all"}:
            filter_query = {"doc_type": {"$eq": doc_type.strip().lower()}}

        query_started = time.perf_counter()
        matches = await asyncio.to_thread(
            self.store.query,
            vector,
            top_k=limit,
            namespace=self.settings.pinecone_namespace,
            filter=filter_query,
        )
        RAG_STAGE.labels(stage="pinecone").observe(time.perf_counter() - query_started)

        passages: list[RetrievedPassage] = []
        for match in matches:
            if match["score"] < self.settings.min_score:
                continue
            metadata = match.get("metadata") or {}
            page = metadata.get("page")
            passages.append(
                RetrievedPassage(
                    source=str(metadata.get("source", "unknown")),
                    title=str(metadata.get("title", "")),
                    section=str(metadata.get("section", "")),
                    doc_type=str(metadata.get("doc_type", "general")),
                    score=float(match.get("score", 0.0)),
                    text=str(metadata.get("text") or ""),
                    page=int(page) if isinstance(page, (int, float)) else None,
                )
            )

        if passages:
            RAG_TOP_SCORE.observe(max(passage.score for passage in passages))
        else:
            RAG_EMPTY.inc()

        return passages

    async def aclose(self) -> None:
        if self._embedder is not None:
            await self._embedder.aclose()


_service: RetrievalService | None = None
_request_top_k: contextvars.ContextVar[int | None] = contextvars.ContextVar(
    "request_top_k", default=None
)


def set_request_top_k(value: int | None) -> contextvars.Token:
    return _request_top_k.set(value)


def reset_request_top_k(token: contextvars.Token) -> None:
    _request_top_k.reset(token)


def set_retrieval_service(service: RetrievalService | None) -> None:
    global _service
    _service = service


def get_retrieval_service() -> RetrievalService | None:
    return _service


async def search_knowledge_base(query: str, doc_type: str = "any", top_k: int = 6) -> dict:
    """Search the official Mumbai suburban railway reference knowledge base.

    Use this tool for every factual question about Mumbai local trains: routes,
    corridors, station lists, train types, timings and timetable guidance,
    tickets, UTS booking, season passes, refunds and cancellations, AC locals,
    platform guidance, passenger rules and safety.

    Args:
        query (str): A focused natural-language search query, for example
            "season ticket refund rules" or "Churchgate to Borivali fast train".
        doc_type (str, optional): Optional filter. One of "network", "timings",
            "tickets", "passes", "refunds", "ac_locals", "safety", "general",
            or "any" (default) for no filter.
        top_k (int, optional): Number of passages to return, between 1 and 20.
            Defaults to 6.

    Returns:
        dict: A "results" list of passages with source, title, page, section,
        doc_type, score and text, or a "no_results" status with guidance.
    """
    service = _service
    if service is None:
        return {
            "status": "error",
            "message": "Knowledge base is not initialised. Start the API first.",
        }

    try:
        cap = _request_top_k.get()
        if cap is not None:
            top_k = min(int(top_k or cap), cap)
        passages = await service.retrieve(query, top_k=top_k, doc_type=doc_type)
    except Exception as exc:  # surfaced to the model as a recoverable tool error
        return {
            "status": "error",
            "message": f"Knowledge base search failed: {exc}",
        }

    if not passages:
        return {
            "status": "no_results",
            "message": (
                "No matching passage was found in the reference documents. "
                "Tell the user the answer is not in the knowledge base instead of guessing."
            ),
            "results": [],
        }

    return {
        "status": "success",
        "query": query,
        "count": len(passages),
        "results": [passage.to_tool_payload() for passage in passages],
    }


def dedupe_sources(sources: list[Source]) -> list[Source]:
    """Keep the best-scoring copy of each distinct passage."""

    best: dict[tuple[str, int | None, str | None], Source] = {}
    for source in sources:
        key = (source.source, source.page, source.section)
        current = best.get(key)
        if current is None or source.score > current.score:
            best[key] = source
    return sorted(best.values(), key=lambda item: item.score, reverse=True)


def _clamp_top_k(value: int) -> int:
    return max(1, min(MAX_TOP_K, int(value)))


def _flatten(text: str, limit: int) -> str:
    flat = " ".join(text.split())
    if len(flat) <= limit:
        return flat
    return flat[: limit - 1].rstrip() + "…"
