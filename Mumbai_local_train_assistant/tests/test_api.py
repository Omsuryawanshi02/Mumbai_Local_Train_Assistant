from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.agent.assistant import AssistantReply
from app.config import Settings
from app.main import create_app
from app.schemas import Source


class FakeAssistant:
    configured = True

    def __init__(self) -> None:
        self.messages: list[str] = []

    async def ask(self, message, *, session_id=None, top_k=None):
        self.messages.append(message)
        return AssistantReply(
            answer="A second-class ticket is not valid on an AC local. [reference.md]",
            session_id=session_id or "testsession",
            sources=[
                Source(
                    source="mumbai_local_train_reference.md",
                    title="Mumbai Local Reference",
                    section="AC Local Services",
                    score=0.81,
                    snippet="Passengers must hold a valid ticket for the AC service.",
                )
            ],
            latency_ms=12,
        )

    async def stream(self, message, *, session_id=None, top_k=None):
        self.messages.append(message)
        yield {"type": "token", "text": "A second-class ticket is "}
        yield {"type": "token", "text": "not valid on an AC local."}
        yield {"type": "sources", "sources": []}
        yield {"type": "done", "session_id": session_id or "testsession"}


@pytest.fixture
def client(settings: Settings):
    app = create_app(settings)
    with TestClient(app) as test_client:
        app.state.assistant = FakeAssistant()
        yield test_client


def test_health_reports_configuration_gaps(tmp_path: Path):
    knowledge = tmp_path / "knowledge"
    knowledge.mkdir()
    (knowledge / "doc.md").write_text("Mumbai local reference", encoding="utf-8")

    settings = Settings(
        _env_file=None,
        knowledge_dir=knowledge,
        embed_dim=4,
    )
    app = create_app(settings)

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["knowledge_files"] == 1
    assert set(payload["missing_config"]) == {
        "GOOGLE_API_KEY",
        "NVIDIA_API_KEY",
        "PINECONE_API_KEY",
    }


def test_chat_returns_answer_and_sources(client: TestClient):
    response = client.post("/chat", json={"message": "Can I use a second-class ticket on an AC local?"})

    assert response.status_code == 200
    payload = response.json()
    assert "AC local" in payload["answer"]
    assert payload["session_id"] == "testsession"
    assert payload["sources"][0]["section"] == "AC Local Services"
    assert payload["model"]


def test_chat_reuses_session_id(client: TestClient):
    response = client.post(
        "/chat",
        json={"message": "What about refunds?", "session_id": "mysession"},
    )

    assert response.status_code == 200
    assert response.json()["session_id"] == "mysession"


def test_chat_rejects_blank_and_oversized_messages(client: TestClient):
    blank = client.post("/chat", json={"message": "   "})
    oversized = client.post("/chat", json={"message": "x" * 2001})
    bad_session = client.post("/chat", json={"message": "hi", "session_id": "bad id!"})

    assert blank.status_code == 422
    assert oversized.status_code == 422
    assert bad_session.status_code == 422


def test_stream_emits_sse_events(client: TestClient):
    response = client.post("/chat/stream", json={"message": "Tell me about AC locals"})

    assert response.status_code == 200
    assert "event: token" in response.text
    assert "event: done" in response.text
    assert "not valid on an AC local." in response.text


def test_index_page_served(client: TestClient):
    response = client.get("/")
    assert response.status_code == 200
    assert "Mumbai Local" in response.text


def test_chat_without_google_key_returns_503(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        google_api_key=None,
        nvidia_api_key="test-nvidia",
        pinecone_api_key=None,
        knowledge_dir=tmp_path,
        embed_dim=4,
    )
    app = create_app(settings)

    with TestClient(app) as client:
        chat = client.post("/chat", json={"message": "hello"})
        stream = client.post("/chat/stream", json={"message": "hello"})

    assert chat.status_code == 503
    assert chat.json()["error"] == "missing_credential"
    assert "GOOGLE_API_KEY" in chat.json()["message"]

    assert stream.status_code == 200
    assert "event: error" in stream.text
    assert "missing_credential" in stream.text
