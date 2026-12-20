"""Google ADK agent wiring and async runner management."""
from __future__ import annotations

import asyncio
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any, AsyncIterator

from opentelemetry import trace

from google.adk.agents.llm_agent import Agent
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.agent.prompts import SYSTEM_INSTRUCTION
from app.config import Settings
from app.errors import MissingCredentialError, UpstreamServiceError
from app.observability import LLM_LATENCY, record_usage
from app.rag.retriever import (
    RetrievalService,
    dedupe_sources,
    reset_request_top_k,
    search_knowledge_base,
    set_request_top_k,
    set_retrieval_service,
)
from app.schemas import Source

tracer = trace.get_tracer(__name__)

APP_NAME = "mumbai_local_assistant"
USER_ID = "web-user"
AGENT_NAME = "mumbai_local_assistant"
FUNCTION_NAME = "search_knowledge_base"


@dataclass(slots=True)
class AssistantReply:
    answer: str
    session_id: str
    sources: list[Source]
    latency_ms: int


class Assistant:
    def __init__(self, settings: Settings, retrieval: RetrievalService) -> None:
        self.settings = settings
        self.retrieval = retrieval
        self._runner: Runner | None = None
        self._sessions: InMemorySessionService | None = None
        self._agent: Agent | None = None
        self._lock = asyncio.Lock()

    @property
    def configured(self) -> bool:
        return self.settings.google_api_key is not None

    def new_session_id(self) -> str:
        return uuid.uuid4().hex

    async def _ensure_runner(self) -> Runner:
        if self._runner is not None:
            return self._runner

        async with self._lock:
            if self._runner is not None:
                return self._runner

            self.settings.require_google_key()
            # ADK/Gemini resolve credentials from the process environment, while
            # pydantic-settings only reads .env. Export the key explicitly so a
            # key placed in .env is actually used.
            os.environ["GOOGLE_API_KEY"] = self.settings.require_google_key()
            os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "false")
            set_retrieval_service(self.retrieval)

            self._agent = Agent(
                name=AGENT_NAME,
                model=self.settings.gemini_model,
                description=(
                    "Mumbai suburban railway assistant for routes, timings, tickets, "
                    "season passes, refunds and travel rules."
                ),
                instruction=SYSTEM_INSTRUCTION,
                tools=[search_knowledge_base],
            )
            self._sessions = InMemorySessionService()
            self._runner = Runner(
                agent=self._agent,
                app_name=APP_NAME,
                session_service=self._sessions,
                auto_create_session=True,
            )
            return self._runner

    async def ask(
        self,
        message: str,
        *,
        session_id: str | None = None,
        top_k: int | None = None,
    ) -> AssistantReply:
        if not self.configured:
            raise MissingCredentialError(
                "GOOGLE_API_KEY is not set. Add it to .env to enable the assistant."
            )

        runner = await self._ensure_runner()
        sid = session_id or self.new_session_id()
        started = time.perf_counter()
        token = set_request_top_k(top_k)

        collected: list[Source] = []
        texts: list[str] = []

        try:
            content = types.Content(role="user", parts=[types.Part(text=message)])
            with LLM_LATENCY.labels(self.settings.gemini_model).time():
                async for event in runner.run_async(
                    user_id=USER_ID,
                    session_id=sid,
                    new_message=content,
                ):
                    _raise_on_event_error(event)
                    self._record_usage(event)
                    collected.extend(_sources_from_event(event))
                    if event.is_final_response():
                        text = _event_text(event)
                        if text:
                            texts.append(text)
        finally:
            reset_request_top_k(token)

        answer = texts[-1] if texts else ""
        if not answer:
            raise UpstreamServiceError(
                "The assistant returned an empty response. Check the Gemini API key and quota."
            )

        return AssistantReply(
            answer=answer,
            session_id=sid,
            sources=dedupe_sources(collected),
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    async def stream(
        self,
        message: str,
        *,
        session_id: str | None = None,
        top_k: int | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Yield ``token`` / ``sources`` / ``done`` / ``error`` events."""

        if not self.configured:
            raise MissingCredentialError(
                "GOOGLE_API_KEY is not set. Add it to .env to enable the assistant."
            )

        runner = await self._ensure_runner()
        sid = session_id or self.new_session_id()
        token = set_request_top_k(top_k)

        displayed = ""
        collected: list[Source] = []
        config = RunConfig(streaming_mode=StreamingMode.SSE)

        try:
            content = types.Content(role="user", parts=[types.Part(text=message)])
            async for event in runner.run_async(
                user_id=USER_ID,
                session_id=sid,
                new_message=content,
                run_config=config,
            ):
                _raise_on_event_error(event)
                self._record_usage(event)
                collected.extend(_sources_from_event(event))

                if event.partial:
                    chunk = _event_text(event, strip=False)
                    if chunk.strip():
                        displayed += chunk
                        yield {"type": "token", "text": chunk}
                elif event.is_final_response() and not displayed:
                    final_text = _event_text(event)
                    if final_text:
                        async for piece in _soft_stream(final_text):
                            yield {"type": "token", "text": piece}
                        displayed = final_text
        finally:
            reset_request_top_k(token)

        if not displayed:
            yield {
                "type": "error",
                "code": "empty_response",
                "message": "The assistant returned an empty response.",
            }
            return

        yield {
            "type": "sources",
            "sources": [source.model_dump() for source in dedupe_sources(collected)],
        }
        yield {"type": "done", "session_id": sid}

    def _record_usage(self, event: Any) -> None:
        record_usage(
            event,
            self.settings.gemini_model,
            self.settings.gemini_input_usd_per_mtok,
            self.settings.gemini_output_usd_per_mtok,
        )

    async def aclose(self) -> None:
        self._runner = None
        self._agent = None


def _event_text(event: Any, *, strip: bool = True) -> str:
    content = getattr(event, "content", None)
    parts = getattr(content, "parts", None) or []
    pieces = []
    for part in parts:
        text = getattr(part, "text", None)
        if text and not getattr(part, "thought", False):
            pieces.append(text)
    joined = "".join(pieces)
    return joined.strip() if strip else joined


def _sources_from_event(event: Any) -> list[Source]:
    try:
        responses = event.get_function_responses()
    except Exception:  # pragma: no cover - defensive
        return []

    sources: list[Source] = []
    for response in responses:
        if getattr(response, "name", None) != FUNCTION_NAME:
            continue
        payload = getattr(response, "response", None) or {}
        if isinstance(payload, dict) and isinstance(payload.get("result"), dict):
            payload = payload["result"]
        if not isinstance(payload, dict):
            continue
        for item in payload.get("results") or []:
            if not isinstance(item, dict):
                continue
            text = str(item.get("text") or "")
            sources.append(
                Source(
                    source=str(item.get("source") or "unknown"),
                    title=item.get("title"),
                    page=item.get("page") if isinstance(item.get("page"), int) else None,
                    section=item.get("section"),
                    doc_type=item.get("doc_type"),
                    score=float(item.get("score") or 0.0),
                    snippet=_flatten(text, 420),
                )
            )
    return sources


def _raise_on_event_error(event: Any) -> None:
    if getattr(event, "error_code", None):
        raise UpstreamServiceError(
            "The assistant model returned an error.",
            detail=str(getattr(event, "error_message", "") or ""),
        )


async def _soft_stream(text: str, size: int = 28) -> AsyncIterator[str]:
    for start in range(0, len(text), size):
        if start:
            await asyncio.sleep(0.012)
        yield text[start : start + size]


def _flatten(text: str, limit: int) -> str:
    flat = " ".join(text.split())
    if len(flat) <= limit:
        return flat
    return flat[: limit - 1].rstrip() + "…"
