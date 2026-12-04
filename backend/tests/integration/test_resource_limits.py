import asyncio
from uuid import UUID, uuid4

import pytest

from tests.fake_llm import (
    rate_limit_error,
    successful_answer,
)

pytestmark = pytest.mark.integration


def test_chat_capacity_exhausted(
    client,
    chat_corpus,
    llm_providers,
    monkeypatch,
):
    limiter = client.app.state.chat_limiter

    monkeypatch.setattr(
        limiter,
        "capacity",
        1,
    )

    assert client.portal.call(limiter.try_acquire)

    try:
        response = client.post(
            f"/api/workspaces/{chat_corpus['workspace']['id']}/chat",
            headers=chat_corpus["user"]["headers"],
            json={
                "question": "What is PostgreSQL?",
            },
        )

        assert response.status_code == 503
        assert response.headers["retry-after"] == "10"

        primary, fallback = llm_providers

        assert primary.calls == 0
        assert fallback.calls == 0

        conversations = client.get(
            f"/api/workspaces/{chat_corpus['workspace']['id']}/conversations",
            headers=chat_corpus["user"]["headers"],
        )

        assert conversations.status_code == 200
        assert conversations.json() == []

        assert limiter.active == 1

    finally:
        client.portal.call(limiter.release)

    assert limiter.active == 0


def test_ingestion_capacity_exhausted(
    client,
    create_user,
    create_workspace,
    monkeypatch,
):
    user = create_user()
    workspace = create_workspace(user)

    limiter = client.app.state.ingestion_limiter

    monkeypatch.setattr(
        limiter,
        "capacity",
        1,
    )

    assert client.portal.call(limiter.try_acquire)

    try:
        response = client.post(
            f"/api/workspaces/{workspace['id']}/documents",
            headers=user["headers"],
            files={
                "file": (
                    "sample.txt",
                    b"PostgreSQL database",
                ),
            },
        )

        assert response.status_code == 503
        assert response.headers["retry-after"] == "30"

        documents = client.get(
            f"/api/workspaces/{workspace['id']}/documents",
            headers=user["headers"],
        )

        assert documents.status_code == 200
        assert documents.json() == []

        assert limiter.active == 1

    finally:
        client.portal.call(limiter.release)

    assert limiter.active == 0


def test_chat_capacity_released_after_prepare_failure(
    client,
    chat_corpus,
    llm_providers,
    send_chat,
):
    limiter = client.app.state.chat_limiter

    response = client.post(
        f"/api/workspaces/{chat_corpus['workspace']['id']}/chat",
        headers=chat_corpus["user"]["headers"],
        json={
            "question": "What is PostgreSQL?",
            "conversation_id": str(uuid4()),
        },
    )

    assert response.status_code == 404

    assert limiter.active == 0

    primary, _ = llm_providers

    primary.enqueue(*successful_answer("PostgreSQL is a database [1]."))

    result = send_chat(chat_corpus)

    assert result["terminal"]["status"] == "completed"
    assert limiter.active == 0


def test_chat_capacity_released_after_provider_failure(
    client,
    chat_corpus,
    llm_providers,
    send_chat,
):
    limiter = client.app.state.chat_limiter

    primary, fallback = llm_providers

    primary.enqueue(rate_limit_error("gemini"))

    fallback.enqueue(rate_limit_error("groq"))

    failed = send_chat(chat_corpus)

    assert failed["terminal"]["type"] == "error"
    assert limiter.active == 0

    primary.enqueue(*successful_answer("PostgreSQL is a database [1]."))

    recovered = send_chat(chat_corpus)

    assert recovered["terminal"]["status"] == "completed"
    assert limiter.active == 0


def test_upload_capacity_released_after_invalid_file(
    client,
    create_user,
    create_workspace,
    upload_document,
):
    user = create_user()
    workspace = create_workspace(user)

    limiter = client.app.state.ingestion_limiter

    response = client.post(
        f"/api/workspaces/{workspace['id']}/documents",
        headers=user["headers"],
        files={
            "file": (
                "invalid.exe",
                b"Unsupported file",
            ),
        },
    )

    assert response.status_code == 415
    assert limiter.active == 0

    upload_document(user, workspace)

    assert limiter.active == 0


def test_duplicate_upload_releases_capacity(
    client,
    create_user,
    create_workspace,
    upload_document,
):
    user = create_user()
    workspace = create_workspace(user)

    limiter = client.app.state.ingestion_limiter

    first = upload_document(user, workspace)
    assert limiter.active == 0

    second = upload_document(user, workspace)

    assert second["duplicate"] is True

    assert first["document_id"] == (second["document_id"])

    assert limiter.active == 0


def test_cancelled_ingestion_releases_capacity(
    client,
    chat_corpus,
    database_session,
    monkeypatch,
):
    from app.models import Document
    from app.models.enums import DocumentStatus
    from app.services import ingestion

    document_id = UUID(chat_corpus["document"]["document_id"])

    document = database_session.get(
        Document,
        document_id,
    )

    document.status = DocumentStatus.QUEUED

    database_session.commit()

    async def cancel_embeddings(texts):
        raise asyncio.CancelledError

    monkeypatch.setattr(
        ingestion,
        "embed_documents",
        cancel_embeddings,
    )

    limiter = client.app.state.ingestion_limiter

    async def run():
        assert await limiter.try_acquire()

        with pytest.raises(asyncio.CancelledError):
            await ingestion.ingest_with_capacity(
                document_id,
                ".txt",
                b"PostgreSQL database",
                limiter,
            )

        assert limiter.active == 0

    client.portal.call(run)

    database_session.refresh(document)

    assert document.status == DocumentStatus.FAILED

    assert document.error_reason == ("Document processing interrupted")
