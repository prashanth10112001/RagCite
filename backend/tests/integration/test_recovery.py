from uuid import UUID

import pytest

from tests.fake_llm import successful_answer

pytestmark = pytest.mark.integration


@pytest.fixture
def run_recovery(client):
    from app.services.recovery import (
        recover_interrupted_jobs,
    )

    def execute():
        return client.portal.call(recover_interrupted_jobs)

    return execute


def test_recovery_with_no_interrupted_jobs(
    run_recovery,
):
    result = run_recovery()

    assert result == {
        "recovered_documents": 0,
        "recovered_messages": 0,
    }


@pytest.mark.parametrize(
    "status_name",
    ["QUEUED", "PROCESSING"],
)
def test_recovers_interrupted_document(
    chat_corpus,
    database_session,
    run_recovery,
    status_name,
):
    from app.models import Document
    from app.models.enums import DocumentStatus

    document_id = UUID(chat_corpus["document"]["document_id"])

    document = database_session.get(
        Document,
        document_id,
    )

    document.status = getattr(
        DocumentStatus,
        status_name,
    )

    database_session.commit()

    result = run_recovery()

    assert result["recovered_documents"] == 1
    assert result["recovered_messages"] == 0

    database_session.refresh(document)

    assert document.status == DocumentStatus.FAILED

    assert "application restart" in (document.error_reason)


@pytest.mark.parametrize(
    "status_name",
    ["READY", "FAILED"],
)
def test_recovery_preserves_finished_documents(
    chat_corpus,
    database_session,
    run_recovery,
    status_name,
):
    from app.models import Document
    from app.models.enums import DocumentStatus

    document = database_session.get(
        Document,
        UUID(chat_corpus["document"]["document_id"]),
    )

    expected_status = getattr(
        DocumentStatus,
        status_name,
    )

    document.status = expected_status

    database_session.commit()

    result = run_recovery()

    assert result["recovered_documents"] == 0

    database_session.refresh(document)

    assert document.status == expected_status


def test_recovery_recovers_pending_assistant(
    chat_corpus,
    llm_providers,
    send_chat,
    database_session,
    run_recovery,
):
    from app.models import Message
    from app.models.enums import MessageStatus

    primary, _ = llm_providers

    primary.enqueue(*successful_answer("PostgreSQL is a database [1]."))

    chat = send_chat(chat_corpus)

    assistant = database_session.get(
        Message,
        UUID(chat["assistant_message_id"]),
    )

    assistant.status = MessageStatus.PENDING

    assistant.metrics = {
        "retrieval_ms": 15.0,
    }

    database_session.commit()

    result = run_recovery()

    assert result["recovered_messages"] == 1

    database_session.refresh(assistant)

    assert assistant.status == MessageStatus.FAILED

    assert assistant.metrics == {
        "retrieval_ms": 15.0,
        "error_type": "application_restart",
        "recovered": True,
    }

    user = database_session.get(
        Message,
        UUID(chat["meta"]["user_message_id"]),
    )

    assert user.status == MessageStatus.COMPLETED


def test_recovery_preserves_completed_messages(
    chat_corpus,
    llm_providers,
    send_chat,
    database_session,
    run_recovery,
):
    from app.models import Message
    from app.models.enums import MessageStatus

    primary, _ = llm_providers

    primary.enqueue(*successful_answer("PostgreSQL is a database [1]."))

    chat = send_chat(chat_corpus)

    assistant = database_session.get(
        Message,
        UUID(chat["assistant_message_id"]),
    )

    original_content = assistant.content
    original_metrics = dict(assistant.metrics)

    result = run_recovery()

    assert result["recovered_messages"] == 0

    database_session.refresh(assistant)

    assert assistant.status == MessageStatus.COMPLETED
    assert assistant.content == original_content
    assert assistant.metrics == original_metrics


def test_recovery_is_idempotent(
    chat_corpus,
    database_session,
    run_recovery,
):
    from app.models import Document
    from app.models.enums import DocumentStatus

    document = database_session.get(
        Document,
        UUID(chat_corpus["document"]["document_id"]),
    )

    document.status = DocumentStatus.PROCESSING

    database_session.commit()

    first = run_recovery()
    second = run_recovery()

    assert first["recovered_documents"] == 1

    assert second == {
        "recovered_documents": 0,
        "recovered_messages": 0,
    }
