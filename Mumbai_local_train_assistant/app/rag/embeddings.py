"""NVIDIA NIM embedding client (OpenAI-compatible /v1/embeddings endpoint)."""

from __future__ import annotations

import asyncio
from typing import Iterable, Sequence

import httpx

from app.config import Settings
from app.errors import UpstreamServiceError

_RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}
_MAX_ATTEMPTS = 4


class NvidiaEmbedder:
    """Thin async client around NVIDIA's hosted NeMo Retriever embeddings.

    ``input_type`` matters for retrieval quality: use ``"passage"`` for corpus
    chunks and ``"query"`` for user questions.
    """

    def __init__(
        self,
        settings: Settings,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._client = client
        self._owns_client = client is None

    async def embed(self, texts: Sequence[str], *, input_type: str = "passage") -> list[list[float]]:
        if not texts:
            return []
        if input_type not in {"query", "passage"}:
            raise ValueError("input_type must be 'query' or 'passage'")

        vectors: list[list[float]] = []
        for batch in _batched(list(texts), self._settings.embed_batch_size):
            vectors.extend(await self._embed_batch(batch, input_type=input_type))
        return vectors

    async def embed_one(self, text: str, *, input_type: str = "query") -> list[float]:
        vectors = await self.embed([text], input_type=input_type)
        return vectors[0]

    async def _embed_batch(self, batch: list[str], *, input_type: str) -> list[list[float]]:
        payload = {
            "input": batch,
            "model": self._settings.nvidia_embed_model,
            "input_type": input_type,
            "encoding_format": "float",
            "truncate": "END",
        }
        headers = {
            "Authorization": f"Bearer {self._settings.require_nvidia_key()}",
            "Accept": "application/json",
        }
        client = self._get_client()
        url = f"{self._settings.nvidia_base_url.rstrip('/')}/embeddings"

        last_error: Exception | None = None
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                response = await client.post(url, json=payload, headers=headers)
            except (httpx.TransportError, httpx.TimeoutException) as exc:
                last_error = exc
                if attempt == _MAX_ATTEMPTS:
                    break
                await asyncio.sleep(2 ** (attempt - 1))
                continue

            if response.status_code in _RETRYABLE_STATUS and attempt < _MAX_ATTEMPTS:
                last_error = UpstreamServiceError(
                    f"NVIDIA embeddings returned HTTP {response.status_code}."
                )
                await asyncio.sleep(2 ** (attempt - 1))
                continue

            if response.status_code >= 400:
                raise UpstreamServiceError(
                    f"NVIDIA embeddings returned HTTP {response.status_code}.",
                    detail=_safe_error_body(response),
                )

            return self._parse_embeddings(response, expected=len(batch))

        raise UpstreamServiceError(
            "NVIDIA embeddings request failed after retries.",
            detail=str(last_error) if last_error else None,
        )

    def _parse_embeddings(self, response: httpx.Response, *, expected: int) -> list[list[float]]:
        try:
            payload = response.json()
            items = payload["data"]
            items = sorted(items, key=lambda item: item.get("index", 0))
            vectors = [item["embedding"] for item in items]
        except (ValueError, KeyError, TypeError) as exc:
            raise UpstreamServiceError(
                "NVIDIA embeddings returned an unexpected response shape."
            ) from exc

        if len(vectors) != expected:
            raise UpstreamServiceError(
                f"NVIDIA embeddings returned {len(vectors)} vectors for {expected} inputs."
            )

        for vector in vectors:
            if len(vector) != self._settings.embed_dim:
                raise UpstreamServiceError(
                    "Embedding dimension does not match EMBED_DIM: "
                    f"got {len(vector)}, expected {self._settings.embed_dim}. "
                    "Update EMBED_DIM and recreate the Pinecone index."
                )

        return vectors

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._settings.embed_timeout_seconds)
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and self._owns_client:
            await self._client.aclose()
            self._client = None


def _batched(items: list[str], size: int) -> Iterable[list[str]]:
    if size <= 0:
        raise ValueError("batch size must be positive")
    for start in range(0, len(items), size):
        yield items[start : start + size]


def _safe_error_body(response: httpx.Response) -> str:
    text = response.text or ""
    return text[:500]
