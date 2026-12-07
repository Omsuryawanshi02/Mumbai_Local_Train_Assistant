from __future__ import annotations

from pathlib import Path

import pytest

from app.config import Settings
from app.rag import retriever


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    knowledge = tmp_path / "knowledge"
    knowledge.mkdir()
    return Settings(
        _env_file=None,
        google_api_key="test-google",
        nvidia_api_key="test-nvidia",
        pinecone_api_key=None,
        embed_dim=4,
        embed_batch_size=2,
        knowledge_dir=knowledge,
        chunk_size=300,
        chunk_overlap=60,
    )


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for name in (
        "GOOGLE_API_KEY",
        "NVIDIA_API_KEY",
        "PINECONE_API_KEY",
        "GOOGLE_GENAI_USE_VERTEXAI",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def _reset_retrieval_service():
    retriever.set_retrieval_service(None)
    yield
    retriever.set_retrieval_service(None)
