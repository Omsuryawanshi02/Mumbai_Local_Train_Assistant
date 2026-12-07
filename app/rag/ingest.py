"""Corpus ingestion: files -> chunks -> NVIDIA embeddings -> Pinecone."""

from __future__ import annotations

from typing import Callable

from app.config import Settings
from app.errors import EmptyCorpusError
from app.rag.chunker import split_documents
from app.rag.embeddings import NvidiaEmbedder
from app.rag.loaders import discover_files, load_corpus
from app.rag.vectorstore import VectorStore
from app.schemas import IndexInfo, IngestReport

Logger = Callable[[str], None]

EMBED_LOG_EVERY = 5


async def ingest_corpus(
    settings: Settings,
    *,
    reset: bool = False,
    dry_run: bool = False,
    log: Logger = print,
) -> IngestReport:
    root = settings.knowledge_path
    files = discover_files(root)
    if not files:
        raise EmptyCorpusError(
            f"No supported files found in {root}. Add .md, .txt, .pdf or .csv files first."
        )

    log(f"Found {len(files)} source file(s) in {root}")
    documents, skipped = load_corpus(root)
    if not documents:
        raise EmptyCorpusError(
            "None of the source files produced extractable text. Scanned PDFs need OCR."
        )

    log(f"Loaded {len(documents)} document segment(s)")

    chunks = split_documents(
        documents,
        chunk_size=settings.chunk_size,
        overlap=settings.chunk_overlap,
    )
    if not chunks:
        raise EmptyCorpusError("Chunking produced no text. Check the source documents.")

    log(f"Created {len(chunks)} chunk(s)")

    preview = [
        {
            "id": chunk.id,
            "source": chunk.metadata.get("source"),
            "page": chunk.metadata.get("page"),
            "section": chunk.metadata.get("section"),
            "chars": len(chunk.text),
            "preview": _shorten(chunk.text, 180),
        }
        for chunk in chunks[:5]
    ]

    if dry_run:
        return IngestReport(
            files=len(files),
            documents=len(documents),
            chunks=len(chunks),
            skipped=skipped,
            dry_run=True,
            preview=preview,
        )

    store = VectorStore(settings)
    index_stats = store.ensure_index(create=True)
    log(
        f"Pinecone index '{index_stats.name}' ready "
        f"(dimension={index_stats.dimension}, metric={index_stats.metric})"
    )

    if reset:
        log(f"Deleting existing vectors in namespace '{settings.pinecone_namespace}'")
        store.delete_all(namespace=settings.pinecone_namespace)

    embedder = NvidiaEmbedder(settings)
    upserted = 0
    total_batches = (len(chunks) + settings.embed_batch_size - 1) // settings.embed_batch_size

    try:
        for batch_number, start in enumerate(
            range(0, len(chunks), settings.embed_batch_size), start=1
        ):
            batch = chunks[start : start + settings.embed_batch_size]
            embeddings = await embedder.embed(
                [chunk.text for chunk in batch],
                input_type="passage",
            )
            vectors = [
                {
                    "id": chunk.id,
                    "values": vector,
                    "metadata": {**chunk.metadata, "text": chunk.text},
                }
                for chunk, vector in zip(batch, embeddings)
            ]
            upserted += store.upsert(vectors, namespace=settings.pinecone_namespace)
            if batch_number % EMBED_LOG_EVERY == 0 or batch_number == total_batches:
                log(f"Embedded and upserted batch {batch_number}/{total_batches}")
    finally:
        await embedder.aclose()

    final_stats = store.stats()
    vector_count = final_stats.namespaces.get(settings.pinecone_namespace, 0)

    log(f"Upserted {upserted} vector(s); namespace now holds {vector_count} vector(s)")

    index_info = IndexInfo(
        name=final_stats.name,
        dimension=final_stats.dimension,
        metric=final_stats.metric,
        vector_count=vector_count,
        ready=True,
    )

    return IngestReport(
        files=len(files),
        documents=len(documents),
        chunks=len(chunks),
        upserted=upserted,
        skipped=skipped,
        index=index_info,
        dry_run=False,
        preview=preview,
    )


def _shorten(text: str, limit: int) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1].rstrip() + "…"
