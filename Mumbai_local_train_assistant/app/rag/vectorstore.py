"""Pinecone vector store wrapper (serverless index, cosine similarity)."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any, Sequence

from pinecone import Pinecone, ServerlessSpec

from app.config import Settings
from app.errors import IndexDimensionError, IndexNotFoundError, UpstreamServiceError

logger = logging.getLogger(__name__)

UPSERT_BATCH_SIZE = 100


@dataclass(slots=True)
class VectorStoreStats:
    name: str
    dimension: int | None
    metric: str | None
    total_vector_count: int | None
    namespaces: dict[str, int]


def _field(obj: Any, name: str, default: Any) -> Any:
    """Read a field from either a Pinecone model or a plain dict."""

    value = getattr(obj, name, None)
    if value is None and isinstance(obj, dict):
        value = obj.get(name)
    return default if value is None else value


class VectorStore:
    def __init__(self, settings: Settings, *, client: Pinecone | None = None) -> None:
        self._settings = settings
        self._client = client
        self._index = None

    @property
    def client(self) -> Pinecone:
        if self._client is None:
            self._client = Pinecone(api_key=self._settings.require_pinecone_key())
        return self._client

    @property
    def index(self):
        if self._index is None:
            self.ensure_index(create=False)
            self._index = self.client.index(self._settings.pinecone_index_name)
        return self._index

    def ensure_index(self, *, create: bool = True) -> VectorStoreStats:
        name = self._settings.pinecone_index_name
        existing = {index.name for index in self.client.list_indexes()}
        created = name not in existing

        if created:
            if not create:
                raise IndexNotFoundError(
                    f"Pinecone index '{name}' does not exist. Run `python -m scripts.ingest` first."
                )
            logger.info("Creating Pinecone index '%s' (%d dims)", name, self._settings.embed_dim)
            self.client.create_index(
                name=name,
                dimension=self._settings.embed_dim,
                metric="cosine",
                spec=ServerlessSpec(
                    cloud=self._settings.pinecone_cloud,
                    region=self._settings.pinecone_region,
                ),
            )
            self._wait_until_ready(name)

        description = self.client.describe_index(name)
        dimension = getattr(description, "dimension", None)
        metric = getattr(description, "metric", None)

        if dimension is not None and int(dimension) != self._settings.embed_dim:
            raise IndexDimensionError(
                f"Pinecone index '{name}' has dimension {dimension}, but EMBED_DIM is "
                f"{self._settings.embed_dim}. Use a matching index or change EMBED_DIM "
                "and re-ingest."
            )

        return VectorStoreStats(
            name=name,
            dimension=int(dimension) if dimension is not None else None,
            metric=metric,
            total_vector_count=self._total_count_safe(),
            namespaces=self._namespace_counts_safe(name),
        )

    def upsert(self, vectors: Sequence[dict[str, Any]], namespace: str | None = None) -> int:
        namespace = namespace or self._settings.pinecone_namespace
        total = 0
        for start in range(0, len(vectors), UPSERT_BATCH_SIZE):
            batch = list(vectors[start : start + UPSERT_BATCH_SIZE])
            try:
                self.index.upsert(vectors=batch, namespace=namespace, show_progress=False)
            except Exception as exc:  # pragma: no cover - network failure path
                raise UpstreamServiceError("Pinecone upsert failed.", detail=str(exc)) from exc
            total += len(batch)
        return total

    def query(
        self,
        vector: Sequence[float],
        *,
        top_k: int,
        namespace: str | None = None,
        filter: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        namespace = namespace or self._settings.pinecone_namespace
        try:
            response = self.index.query(
                vector=list(vector),
                top_k=top_k,
                namespace=namespace,
                include_metadata=True,
                include_values=False,
                filter=filter,
            )
        except Exception as exc:  # pragma: no cover - network failure path
            raise UpstreamServiceError("Pinecone query failed.", detail=str(exc)) from exc

        matches = getattr(response, "matches", None)
        if matches is None and isinstance(response, dict):
            matches = response.get("matches", [])

        return [
            {
                "id": _field(match, "id", ""),
                "score": float(_field(match, "score", 0.0)),
                "metadata": _field(match, "metadata", {}) or {},
            }
            for match in (matches or [])
        ]

    def delete_all(self, namespace: str | None = None) -> None:
        namespace = namespace or self._settings.pinecone_namespace
        try:
            self.index.delete(delete_all=True, namespace=namespace)
        except Exception as exc:  # pragma: no cover - network failure path
            message = str(exc).lower()
            # A brand-new index has no namespace yet; Pinecone answers 404.
            if "namespace not found" in message or "[404]" in message:
                logger.info("Namespace '%s' is already empty.", namespace)
                return
            raise UpstreamServiceError("Pinecone delete failed.", detail=str(exc)) from exc

    def stats(self, namespace: str | None = None) -> VectorStoreStats:
        namespace = namespace or self._settings.pinecone_namespace
        description = self.client.describe_index(self._settings.pinecone_index_name)
        try:
            raw = self.index.describe_index_stats()
        except Exception as exc:  # pragma: no cover - network failure path
            raise UpstreamServiceError("Pinecone stats failed.", detail=str(exc)) from exc

        namespaces: dict[str, int] = {}
        raw_namespaces = getattr(raw, "namespaces", None) or {}
        for name, value in raw_namespaces.items():
            count = getattr(value, "vector_count", None)
            if count is None and isinstance(value, dict):
                count = value.get("vector_count")
            namespaces[name] = int(count or 0)

        total = getattr(raw, "total_vector_count", None)
        return VectorStoreStats(
            name=self._settings.pinecone_index_name,
            dimension=int(description.dimension) if description.dimension is not None else None,
            metric=description.metric,
            total_vector_count=int(total) if total is not None else None,
            namespaces=namespaces,
        )

    def _wait_until_ready(self, name: str, timeout: float = 120.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                description = self.client.describe_index(name)
            except Exception:  # pragma: no cover - transient control-plane error
                time.sleep(2.0)
                continue
            status = getattr(description, "status", None)
            ready = getattr(status, "ready", None)
            if ready is None and isinstance(status, dict):
                ready = status.get("ready")
            if ready or status is None:
                return
            time.sleep(2.0)
        logger.warning("Index '%s' was not ready after %.0fs; continuing.", name, timeout)

    def _total_count_safe(self) -> int | None:
        try:
            # Use a direct handle: going through ``self.index`` would re-enter
            # ``ensure_index`` and recurse.
            stats = self.client.index(self._settings.pinecone_index_name).describe_index_stats()
            total = getattr(stats, "total_vector_count", None)
            return int(total) if total is not None else None
        except Exception:  # pragma: no cover - index may still be warming up
            return None

    def _namespace_counts_safe(self, name: str) -> dict[str, int]:
        try:
            stats = self.client.index(name).describe_index_stats()
        except Exception:  # pragma: no cover
            return {}
        counts: dict[str, int] = {}
        for namespace, value in (getattr(stats, "namespaces", None) or {}).items():
            count = getattr(value, "vector_count", None)
            if count is None and isinstance(value, dict):
                count = value.get("vector_count")
            counts[namespace] = int(count or 0)
        return counts
