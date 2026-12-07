"""FastAPI application: chat UI, RAG chat endpoints and health probes."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from sse_starlette.sse import EventSourceResponse

from app.agent.assistant import Assistant
from app.config import Settings, get_settings
from app.errors import AppError
from app.rag.loaders import count_supported_files
from app.rag.retriever import RetrievalService
from app.rag.vectorstore import VectorStore
from app.schemas import ChatRequest, ChatResponse, HealthResponse, IndexInfo

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        retrieval = RetrievalService(settings)
        assistant = Assistant(settings, retrieval)
        app.state.settings = settings
        app.state.retrieval = retrieval
        app.state.assistant = assistant
        logger.info("Started %s (model=%s)", settings.app_name, settings.gemini_model)
        try:
            yield
        finally:
            await retrieval.aclose()

    app = FastAPI(
        title=settings.app_name,
        description="RAG assistant for Mumbai suburban railway routes, timings, tickets, passes and refunds.",
        version="1.0.0",
        lifespan=lifespan,
    )

    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.code, "message": exc.message, "detail": exc.detail},
        )

    def get_assistant(request: Request) -> Assistant:
        return request.app.state.assistant

    # ------------------------------------------------------------------ UI

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        if not settings.web_index.exists():
            raise AppError("Chat UI is missing from the deployment.", detail=str(settings.web_index))
        return FileResponse(settings.web_index, media_type="text/html")

    @app.get("/favicon.ico", include_in_schema=False)
    async def favicon() -> Response:
        return Response(status_code=204)

    # -------------------------------------------------------------- health

    @app.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        missing = []
        if not settings.google_api_key:
            missing.append("GOOGLE_API_KEY")
        if not settings.nvidia_api_key:
            missing.append("NVIDIA_API_KEY")
        if not settings.pinecone_api_key:
            missing.append("PINECONE_API_KEY")

        index_info = IndexInfo(name=settings.pinecone_index_name)
        if settings.pinecone_api_key:
            # The first Pinecone call of a fresh process also builds the client,
            # which can exceed a tight timeout. Retry once before reporting a
            # problem.
            for attempt in range(2):
                try:
                    index_info = await asyncio.wait_for(
                        asyncio.to_thread(_probe_index, settings), timeout=10.0
                    )
                    break
                except Exception as exc:
                    logger.warning("Health index probe failed (attempt %d): %s", attempt + 1, exc)
                    index_info = IndexInfo(name=settings.pinecone_index_name, ready=False)

        knowledge_files = count_supported_files(settings.knowledge_path)
        healthy = not missing and index_info.ready and knowledge_files > 0

        return HealthResponse(
            status="ok" if healthy else "degraded",
            app=settings.app_name,
            model=settings.gemini_model,
            embedding_model=settings.nvidia_embed_model,
            knowledge_files=knowledge_files,
            index=index_info,
            missing_config=missing,
        )

    # ---------------------------------------------------------------- chat

    @app.post("/chat", response_model=ChatResponse)
    async def chat(
        payload: ChatRequest,
        assistant: Assistant = Depends(get_assistant),
    ) -> ChatResponse:
        started = time.perf_counter()
        reply = await assistant.ask(
            payload.message,
            session_id=payload.session_id,
            top_k=payload.top_k,
        )
        return ChatResponse(
            session_id=reply.session_id,
            answer=reply.answer,
            sources=reply.sources,
            latency_ms=int((time.perf_counter() - started) * 1000),
            model=settings.gemini_model,
        )

    @app.post("/chat/stream")
    async def chat_stream(
        payload: ChatRequest,
        assistant: Assistant = Depends(get_assistant),
    ) -> EventSourceResponse:
        async def events() -> AsyncIterator[dict[str, str]]:
            try:
                async for item in assistant.stream(
                    payload.message,
                    session_id=payload.session_id,
                    top_k=payload.top_k,
                ):
                    yield {"event": item["type"], "data": json.dumps(item, ensure_ascii=False)}
            except AppError as exc:
                yield {
                    "event": "error",
                    "data": json.dumps(
                        {"type": "error", "code": exc.code, "message": exc.message},
                        ensure_ascii=False,
                    ),
                }
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Unhandled streaming error")
                yield {
                    "event": "error",
                    "data": json.dumps(
                        {
                            "type": "error",
                            "code": "internal_error",
                            "message": "Something went wrong while answering. Please try again.",
                        }
                    ),
                }

        return EventSourceResponse(events(), ping=15)

    return app


def _probe_index(settings: Settings) -> IndexInfo:
    stats = VectorStore(settings).ensure_index(create=False)
    vector_count = stats.namespaces.get(settings.pinecone_namespace)
    if vector_count is None:
        vector_count = stats.total_vector_count or 0
    return IndexInfo(
        name=stats.name,
        dimension=stats.dimension,
        metric=stats.metric,
        vector_count=vector_count,
        ready=True,
    )


app = create_app()
