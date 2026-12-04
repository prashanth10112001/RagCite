import asyncio
import json
import os
from uuid import uuid4

import pytest


@pytest.fixture
def client(monkeypatch):
    from sqlalchemy.engine import make_url

    if os.environ.get("APP_ENV") != "testing":
        pytest.fail(
            "Integration tests require APP_ENV=testing. "
            "Use scripts/run_integration_tests.py."
        )

    database_url = os.environ.get(
        "DATABASE_URL",
        "",
    )

    if not database_url:
        pytest.fail("Test DATABASE_URL is missing")

    url = make_url(database_url)

    if (
        url.drivername != "postgresql+psycopg"
        or url.database != "ragcite_test"
        or url.host != "127.0.0.1"
        or url.port != 5433
        or url.username != "ragcite_test"
    ):
        pytest.fail("Unsafe integration database configuration")

    from fastapi.testclient import TestClient

    from app import main
    from app.core.config import settings
    from app.db.session import engine
    from app.services import ingestion, retrieval
    from app.services.llm.manager import LLMManager
    from tests.fake_llm import ScriptedProvider
    from tests.fixtures import deterministic_embedding

    if make_url(settings.database_url) != url or engine.url != url:
        pytest.fail("Application database was initialized with an unexpected URL")

    primary_provider = ScriptedProvider("gemini")
    fallback_provider = ScriptedProvider("groq")

    llm_manager = LLMManager(
        [
            primary_provider,
            fallback_provider,
        ]
    )

    async def fake_initialize_embedding_model():
        pass

    async def fake_embed_documents(texts):
        return [deterministic_embedding(text) for text in texts]

    async def fake_embed_query(question):
        return deterministic_embedding(question)

    monkeypatch.setattr(
        settings,
        "recover_interrupted_jobs_on_startup",
        False,
    )

    monkeypatch.setattr(
        main,
        "initialize_embedding_model",
        fake_initialize_embedding_model,
    )

    monkeypatch.setattr(
        main,
        "create_llm_manager",
        lambda: llm_manager,
    )

    # Disable rate limiting for general integration
    # tests. Dedicated security tests enable it.
    monkeypatch.setattr(
        settings,
        "rate_limit_enabled",
        False,
    )

    monkeypatch.setattr(
        ingestion,
        "embed_documents",
        fake_embed_documents,
    )

    monkeypatch.setattr(
        retrieval,
        "embed_query",
        fake_embed_query,
    )

    monkeypatch.setattr(
        settings,
        "llm_primary_provider",
        "gemini",
    )

    monkeypatch.setattr(
        settings,
        "llm_fallback_provider",
        "groq",
    )

    monkeypatch.setattr(
        settings,
        "llm_fallback_enabled",
        True,
    )

    monkeypatch.setattr(
        settings,
        "llm_max_retries",
        0,
    )

    monkeypatch.setattr(
        settings,
        "rag_query_rewrite_enabled",
        True,
    )

    monkeypatch.setattr(
        settings,
        "rag_min_similarity",
        0.50,
    )

    monkeypatch.setattr(
        settings,
        "prompt_injection_detection_enabled",
        True,
    )

    from sqlalchemy import create_engine, delete

    from app.models import User

    def cleanup_test_data():
        cleanup_engine = create_engine(
            database_url,
            hide_parameters=True,
        )

        try:
            with cleanup_engine.begin() as connection:
                connection.execute(delete(User))
        finally:
            cleanup_engine.dispose()

    cleanup_test_data()

    try:
        with TestClient(
            main.app,
            backend="asyncio",
            backend_options={
                "loop_factory": asyncio.SelectorEventLoop,
            },
        ) as test_client:
            yield test_client

    finally:
        cleanup_test_data()


@pytest.fixture
def create_user(client):
    def factory():
        email = f"test-{uuid4().hex}@example.com"

        password = "IntegrationTestPassword123!"

        response = client.post(
            "/api/auth/register",
            json={
                "email": email,
                "password": password,
            },
        )

        assert response.status_code == 201, response.text

        user = response.json()

        response = client.post(
            "/api/auth/login",
            data={
                "username": email,
                "password": password,
            },
        )

        assert response.status_code == 200, response.text

        token = response.json()["access_token"]

        return {
            "id": user["id"],
            "email": email,
            "password": password,
            "token": token,
            "headers": {
                "Authorization": f"Bearer {token}",
            },
        }

    return factory


@pytest.fixture
def create_workspace(client):
    def factory(user, name="Test workspace"):
        response = client.post(
            "/api/workspaces",
            json={
                "name": name,
            },
            headers=user["headers"],
        )

        assert response.status_code == 201, response.text

        return response.json()

    return factory


@pytest.fixture
def upload_document(client):
    def factory(
        user,
        workspace,
        filename="sample.txt",
        content=b"PostgreSQL is a relational database.",
        expect_ready=True,
    ):
        response = client.post(
            f"/api/workspaces/{workspace['id']}/documents",
            headers=user["headers"],
            files={
                "file": (
                    filename,
                    content,
                    "application/octet-stream",
                ),
            },
        )

        assert response.status_code == 202, response.text

        upload = response.json()

        if expect_ready:
            status_response = client.get(
                f"/api/documents/{upload['document_id']}/status",
                headers=user["headers"],
            )

            assert status_response.status_code == 200

            document = status_response.json()

            assert document["status"] == "ready", document

            assert document["chunk_count"] > 0

        return upload

    return factory


@pytest.fixture
def database_session(client):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.core.config import settings

    sync_engine = create_engine(
        settings.database_url,
        hide_parameters=True,
    )

    try:
        with Session(sync_engine) as session:
            yield session

    finally:
        sync_engine.dispose()


@pytest.fixture
def llm_providers(client):
    manager = client.app.state.llm_manager

    primary, fallback = manager.providers

    yield primary, fallback

    assert not primary.scripts, "Unused primary provider scripts"

    assert not fallback.scripts, "Unused fallback provider scripts"


@pytest.fixture
def chat_corpus(
    create_user,
    create_workspace,
    upload_document,
):
    user = create_user()

    workspace = create_workspace(
        user,
        "RAG integration workspace",
    )

    document = upload_document(
        user,
        workspace,
        filename="postgresql.txt",
        content=(
            b"PostgreSQL is a relational database. It supports SQL and transactions."
        ),
    )

    return {
        "user": user,
        "workspace": workspace,
        "document": document,
    }


@pytest.fixture
def send_chat(client):
    def factory(
        corpus,
        question="What is PostgreSQL?",
        conversation_id=None,
    ):
        response = client.post(
            f"/api/workspaces/{corpus['workspace']['id']}/chat",
            headers=corpus["user"]["headers"],
            json={
                "question": question,
                "conversation_id": conversation_id,
            },
        )

        assert response.status_code == 200, response.text

        assert "text/event-stream" in (response.headers["content-type"])

        events = []
        data_lines = []

        for line in response.text.splitlines():
            if line.startswith("data:"):
                data_lines.append(line[5:].lstrip(" "))

            elif not line and data_lines:
                events.append(json.loads("\n".join(data_lines)))

                data_lines.clear()

        assert not data_lines, "Incomplete SSE event"

        assert events
        assert events[0]["type"] == "meta"

        terminal_events = [
            event for event in events if event["type"] in {"done", "error"}
        ]

        assert len(terminal_events) == 1
        assert events[-1] == terminal_events[0]

        answer = ""
        sources = []

        for event in events:
            if event["type"] == "token":
                answer += event["text"]

            elif event["type"] == "replace":
                answer = event["text"]

            elif event["type"] == "sources":
                sources = event["sources"]

        return {
            "response": response,
            "events": events,
            "types": [event["type"] for event in events],
            "meta": events[0],
            "terminal": events[-1],
            "answer": answer,
            "sources": sources,
            "conversation_id": (events[0]["conversation_id"]),
            "assistant_message_id": (events[0]["assistant_message_id"]),
        }

    return factory
