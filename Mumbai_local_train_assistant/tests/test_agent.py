from __future__ import annotations

import os
from types import SimpleNamespace

import pytest

from app.agent.assistant import Assistant
from app.errors import MissingCredentialError
from app.rag.retriever import RetrievalService


class FakeRunner:
    def __init__(self, events):
        self.events = events
        self.calls: list[dict] = []

    async def run_async(self, **kwargs):
        self.calls.append(kwargs)
        for event in self.events:
            yield event


def _part(text=None, thought=False):
    return SimpleNamespace(text=text, thought=thought)


def _event(parts=None, responses=None, final=False, partial=False, error_code=None):
    return SimpleNamespace(
        content=SimpleNamespace(parts=parts or []),
        partial=partial,
        error_code=error_code,
        error_message="boom" if error_code else None,
        is_final_response=lambda: final,
        get_function_responses=lambda: responses or [],
    )


def _tool_response():
    return SimpleNamespace(
        name="search_knowledge_base",
        response={
            "status": "success",
            "results": [
                {
                    "source": "mumbai_local_train_reference.md",
                    "title": "Mumbai Local Reference",
                    "section": "Season Tickets and Passes",
                    "doc_type": "passes",
                    "score": 0.71,
                    "page": 2,
                    "text": "Monthly, quarterly and half-yearly season tickets are listed.",
                }
            ],
        },
    )


async def test_ask_collects_answer_and_sources(settings):
    runner = FakeRunner(
        [
            _event(responses=[_tool_response()]),
            _event(parts=[_part("Season tickets are monthly, quarterly or half-yearly.")], final=True),
        ]
    )
    assistant = Assistant(settings, RetrievalService(settings))
    assistant._runner = runner

    reply = await assistant.ask("What season tickets exist?", session_id="session1")

    assert reply.session_id == "session1"
    assert "quarterly" in reply.answer
    assert len(reply.sources) == 1
    assert reply.sources[0].section == "Season Tickets and Passes"
    assert reply.sources[0].page == 2
    assert runner.calls[0]["session_id"] == "session1"


async def test_ask_raises_on_model_event_error(settings):
    assistant = Assistant(settings, RetrievalService(settings))
    assistant._runner = FakeRunner([_event(final=True, error_code="quota")])

    with pytest.raises(Exception, match="error"):
        await assistant.ask("hello")


async def test_stream_emits_tokens_sources_and_done(settings):
    runner = FakeRunner(
        [
            _event(responses=[_tool_response()]),
            _event(parts=[_part("Season tickets are ")], partial=True),
            _event(parts=[_part("monthly, quarterly or half-yearly.")], partial=True),
            _event(parts=[_part("Season tickets are monthly, quarterly or half-yearly.")], final=True),
        ]
    )
    assistant = Assistant(settings, RetrievalService(settings))
    assistant._runner = runner

    events = [event async for event in assistant.stream("Season tickets?", session_id="s2")]

    tokens = [event["text"] for event in events if event["type"] == "token"]
    assert "".join(tokens) == "Season tickets are monthly, quarterly or half-yearly."
    sources = [event for event in events if event["type"] == "sources"]
    assert sources and sources[0]["sources"][0]["section"] == "Season Tickets and Passes"
    assert events[-1] == {"type": "done", "session_id": "s2"}


async def test_missing_google_key_is_rejected(settings):
    settings.google_api_key = None
    assistant = Assistant(settings, RetrievalService(settings))

    with pytest.raises(MissingCredentialError):
        await assistant.ask("hello")


async def test_google_key_is_exported_for_adk(settings, monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    assistant = Assistant(settings, RetrievalService(settings))

    await assistant._ensure_runner()

    assert os.environ["GOOGLE_API_KEY"] == "test-google"
