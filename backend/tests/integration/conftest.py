import asyncio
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
    from tests.fixtures import deterministic_embedding

    if make_url(settings.database_url) != url or engine.url != url:
        pytest.fail("Application database was initialized with an unexpected URL")

    class FakeLLMManager:
        async def close(self):
            pass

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
        lambda: FakeLLMManager(),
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
