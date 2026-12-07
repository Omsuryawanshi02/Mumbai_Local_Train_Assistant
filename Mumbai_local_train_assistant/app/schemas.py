"""Pydantic request/response models shared by the API, agent and ingestion."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class Source(BaseModel):
    """A knowledge-base passage cited in an answer."""

    source: str = Field(description="File the passage came from.")
    title: str | None = None
    page: int | None = Field(default=None, description="PDF page number, 1-based.")
    section: str | None = None
    doc_type: str | None = None
    score: float = 0.0
    snippet: str = ""


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    top_k: int | None = Field(default=None, ge=1, le=20)

    @field_validator("message")
    @classmethod
    def _message_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("message must not be blank")
        return cleaned


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    sources: list[Source] = Field(default_factory=list)
    latency_ms: int
    model: str


class IndexInfo(BaseModel):
    name: str
    dimension: int | None = None
    metric: str | None = None
    vector_count: int | None = None
    ready: bool = False


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    app: str
    model: str
    embedding_model: str
    knowledge_files: int
    index: IndexInfo
    missing_config: list[str] = Field(default_factory=list)


class IngestReport(BaseModel):
    files: int
    documents: int
    chunks: int
    upserted: int = 0
    skipped: list[str] = Field(default_factory=list)
    index: IndexInfo | None = None
    dry_run: bool = False
    preview: list[dict] = Field(default_factory=list)
