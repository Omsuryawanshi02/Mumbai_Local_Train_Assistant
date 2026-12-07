from __future__ import annotations

import pytest

from app.errors import EmptyCorpusError
from app.rag import ingest as ingest_module
from app.rag.ingest import ingest_corpus
from app.rag.vectorstore import VectorStoreStats


def _stats(count: int) -> VectorStoreStats:
    return VectorStoreStats(
        name="mumbai-local-kb",
        dimension=4,
        metric="cosine",
        total_vector_count=count,
        namespaces={"knowledge": count},
    )


async def test_ingest_embeds_chunks_and_stores_text(settings, monkeypatch):
    (settings.knowledge_path / "refunds.md").write_text(
        "# Refund Rules\n\nSeason ticket refunds follow specific railway rules.\n\n"
        "# Cancellation\n\nUse the cancellation option shown by the current UTS service.\n",
        encoding="utf-8",
    )
    (settings.knowledge_path / "passes.md").write_text(
        "# Season Tickets\n\nMonthly, quarterly and half-yearly season tickets are listed.\n",
        encoding="utf-8",
    )

    embed_calls: list[tuple[str, int]] = []
    vectors: list[dict] = []
    resets: list[bool] = []
    closed: list[bool] = []

    class FakeEmbedder:
        def __init__(self, _settings):
            pass

        async def embed(self, texts, *, input_type="passage"):
            embed_calls.append((input_type, len(texts)))
            return [[0.1, 0.2, 0.3, 0.4] for _ in texts]

        async def aclose(self):
            closed.append(True)

    class FakeStore:
        def __init__(self, _settings):
            pass

        def ensure_index(self, *, create=True):
            assert create is True
            return _stats(0)

        def delete_all(self, namespace=None):
            assert namespace == settings.pinecone_namespace
            resets.append(True)

        def upsert(self, batch, namespace=None):
            assert namespace == settings.pinecone_namespace
            vectors.extend(batch)
            return len(batch)

        def stats(self):
            return _stats(len(vectors))

    monkeypatch.setattr(ingest_module, "NvidiaEmbedder", FakeEmbedder)
    monkeypatch.setattr(ingest_module, "VectorStore", FakeStore)

    report = await ingest_corpus(settings, reset=True, log=lambda _: None)

    assert report.files == 2
    assert report.chunks == report.upserted == len(vectors)
    assert report.index is not None
    assert report.index.vector_count == len(vectors)
    assert resets == [True]
    assert closed == [True]
    assert all(call[0] == "passage" for call in embed_calls)
    assert all(vector["metadata"]["text"] for vector in vectors)
    assert all(len(vector["values"]) == settings.embed_dim for vector in vectors)
    assert len({vector["id"] for vector in vectors}) == len(vectors)


async def test_dry_run_does_not_touch_services(settings, monkeypatch):
    (settings.knowledge_path / "refunds.md").write_text(
        "# Refunds\n\nSeason ticket refunds are restricted.\n",
        encoding="utf-8",
    )

    class Exploding:
        def __init__(self, _settings):
            raise AssertionError("dry run must not create clients")

    monkeypatch.setattr(ingest_module, "NvidiaEmbedder", Exploding)
    monkeypatch.setattr(ingest_module, "VectorStore", Exploding)

    report = await ingest_corpus(settings, dry_run=True, log=lambda _: None)

    assert report.dry_run is True
    assert report.chunks >= 1
    assert report.upserted == 0
    assert report.preview


async def test_empty_corpus_is_reported(settings):
    with pytest.raises(EmptyCorpusError, match="No supported files"):
        await ingest_corpus(settings, log=lambda _: None)


async def test_unreadable_pdf_is_skipped_not_fatal(settings):
    (settings.knowledge_path / "broken.pdf").write_bytes(b"not a real pdf")
    (settings.knowledge_path / "refunds.md").write_text(
        "# Refunds\n\nSeason ticket refunds are restricted.\n",
        encoding="utf-8",
    )

    report = await ingest_corpus(settings, dry_run=True, log=lambda _: None)

    assert report.files == 2
    assert report.chunks >= 1
    assert any("broken.pdf" in reason for reason in report.skipped)
