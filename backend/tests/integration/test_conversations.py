from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select

from tests.fake_llm import successful_answer

pytestmark = pytest.mark.integration


@pytest.fixture
def existing_chat(
    chat_corpus,
    llm_providers,
    send_chat,
):
    primary, _ = llm_providers

    primary.enqueue(*successful_answer("PostgreSQL is a database [1]."))

    result = send_chat(chat_corpus)

    return {
        **chat_corpus,
        "chat": result,
    }


def test_empty_conversation_list(
    client,
    chat_corpus,
):
    response = client.get(
        f"/api/workspaces/{chat_corpus['workspace']['id']}/conversations",
        headers=chat_corpus["user"]["headers"],
    )

    assert response.status_code == 200
    assert response.json() == []


def test_list_workspace_conversations(
    client,
    existing_chat,
):
    response = client.get(
        f"/api/workspaces/{existing_chat['workspace']['id']}/conversations",
        headers=existing_chat["user"]["headers"],
    )

    assert response.status_code == 200

    conversations = response.json()

    assert len(conversations) == 1

    assert conversations[0]["id"] == (existing_chat["chat"]["conversation_id"])


def test_follow_up_reuses_conversation(
    client,
    existing_chat,
    llm_providers,
    send_chat,
):
    primary, _ = llm_providers

    primary.enqueue("Does PostgreSQL support transactions?")

    primary.enqueue(*successful_answer("Yes, PostgreSQL supports transactions [1]."))

    conversation_id = existing_chat["chat"]["conversation_id"]

    result = send_chat(
        existing_chat,
        question="Does it support transactions?",
        conversation_id=conversation_id,
    )

    assert result["conversation_id"] == conversation_id

    assert result["terminal"]["refused"] is False

    assert primary.calls == 3

    response = client.get(
        f"/api/conversations/{conversation_id}",
        headers=existing_chat["user"]["headers"],
    )

    assert response.status_code == 200

    messages = response.json()["messages"]

    assert len(messages) == 4

    assert [message["role"] for message in messages] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]

    assert all(message["status"] == "completed" for message in messages)


def test_follow_up_supplies_history(
    existing_chat,
    llm_providers,
    send_chat,
):
    primary, _ = llm_providers

    primary.enqueue("Does PostgreSQL support SQL?")

    primary.enqueue(*successful_answer("Yes, PostgreSQL supports SQL [1]."))

    send_chat(
        existing_chat,
        question="Does it support SQL?",
        conversation_id=(existing_chat["chat"]["conversation_id"]),
    )

    rewrite_request = primary.requests[1]
    generation_request = primary.requests[2]

    assert rewrite_request.messages[0].content == ("What is PostgreSQL?")

    assert rewrite_request.messages[1].content == ("PostgreSQL is a database [1].")

    assert "Does it support SQL?" in (rewrite_request.messages[-1].content)

    assert generation_request.messages[0].role == "user"
    assert generation_request.messages[1].role == "assistant"

    assert "Current question: Does it support SQL?" in (
        generation_request.messages[-1].content
    )


def test_rewrite_failure_preserves_chat(
    existing_chat,
    llm_providers,
    send_chat,
):
    primary, _ = llm_providers

    primary.enqueue(RuntimeError("Simulated rewriting error"))

    primary.enqueue(*successful_answer("PostgreSQL supports SQL [1]."))

    result = send_chat(
        existing_chat,
        question="Does PostgreSQL support SQL?",
        conversation_id=(existing_chat["chat"]["conversation_id"]),
    )

    assert result["terminal"]["type"] == "done"
    assert result["terminal"]["refused"] is False


def test_nonexistent_conversation_detail(
    client,
    create_user,
):
    user = create_user()

    response = client.get(
        f"/api/conversations/{uuid4()}",
        headers=user["headers"],
    )

    assert response.status_code == 404


@pytest.mark.security
def test_cross_user_conversation_read(
    client,
    existing_chat,
    create_user,
):
    other = create_user()

    response = client.get(
        f"/api/conversations/{existing_chat['chat']['conversation_id']}",
        headers=other["headers"],
    )

    assert response.status_code == 404


@pytest.mark.security
def test_cross_user_conversation_delete(
    client,
    existing_chat,
    create_user,
):
    other = create_user()

    path = f"/api/conversations/{existing_chat['chat']['conversation_id']}"

    response = client.delete(
        path,
        headers=other["headers"],
    )

    assert response.status_code == 404

    response = client.get(
        path,
        headers=existing_chat["user"]["headers"],
    )

    assert response.status_code == 200


@pytest.mark.security
def test_cross_user_workspace_conversation_list(
    client,
    existing_chat,
    create_user,
):
    other = create_user()

    response = client.get(
        f"/api/workspaces/{existing_chat['workspace']['id']}/conversations",
        headers=other["headers"],
    )

    assert response.status_code == 404


@pytest.mark.security
def test_cross_workspace_conversation_rejected(
    client,
    existing_chat,
    create_workspace,
):
    second = create_workspace(
        existing_chat["user"],
        "Another workspace",
    )

    response = client.post(
        f"/api/workspaces/{second['id']}/chat",
        headers=existing_chat["user"]["headers"],
        json={
            "question": "What is PostgreSQL?",
            "conversation_id": (existing_chat["chat"]["conversation_id"]),
        },
    )

    assert response.status_code == 404


@pytest.mark.security
def test_cross_user_conversation_injection(
    client,
    existing_chat,
    create_user,
    create_workspace,
):
    other = create_user()

    workspace = create_workspace(other)

    response = client.post(
        f"/api/workspaces/{workspace['id']}/chat",
        headers=other["headers"],
        json={
            "question": "What is PostgreSQL?",
            "conversation_id": (existing_chat["chat"]["conversation_id"]),
        },
    )

    assert response.status_code == 404


def test_delete_conversation_cascades_messages(
    client,
    existing_chat,
    database_session,
):
    from app.models import Conversation, Message

    conversation_id = UUID(existing_chat["chat"]["conversation_id"])

    count_query = (
        select(func.count())
        .select_from(Message)
        .where(Message.conversation_id == conversation_id)
    )

    assert database_session.scalar(count_query) == 2

    database_session.rollback()

    response = client.delete(
        f"/api/conversations/{conversation_id}",
        headers=existing_chat["user"]["headers"],
    )

    assert response.status_code == 204

    assert (
        database_session.get(
            Conversation,
            conversation_id,
        )
        is None
    )

    assert database_session.scalar(count_query) == 0


def test_pending_conversation_rejects_chat(
    client,
    existing_chat,
    database_session,
):
    from app.models import Message
    from app.models.enums import MessageStatus

    assistant = database_session.get(
        Message,
        UUID(existing_chat["chat"]["assistant_message_id"]),
    )

    assistant.status = MessageStatus.PENDING

    database_session.commit()

    response = client.post(
        f"/api/workspaces/{existing_chat['workspace']['id']}/chat",
        headers=existing_chat["user"]["headers"],
        json={
            "question": "Another question",
            "conversation_id": (existing_chat["chat"]["conversation_id"]),
        },
    )

    assert response.status_code == 409


def test_pending_conversation_rejects_deletion(
    client,
    existing_chat,
    database_session,
):
    from app.models import Message
    from app.models.enums import MessageStatus

    assistant = database_session.get(
        Message,
        UUID(existing_chat["chat"]["assistant_message_id"]),
    )

    assistant.status = MessageStatus.PENDING

    database_session.commit()

    response = client.delete(
        f"/api/conversations/{existing_chat['chat']['conversation_id']}",
        headers=existing_chat["user"]["headers"],
    )

    assert response.status_code == 409


def test_workspace_deletion_cascades_conversations(
    client,
    existing_chat,
    database_session,
):
    from app.models import Conversation, Message

    conversation_id = UUID(existing_chat["chat"]["conversation_id"])

    response = client.delete(
        f"/api/workspaces/{existing_chat['workspace']['id']}",
        headers=existing_chat["user"]["headers"],
    )

    assert response.status_code == 204

    assert (
        database_session.get(
            Conversation,
            conversation_id,
        )
        is None
    )

    count = database_session.scalar(
        select(func.count())
        .select_from(Message)
        .where(Message.conversation_id == conversation_id)
    )

    assert count == 0
