from uuid import UUID, uuid4

import pytest

from tests.fake_llm import successful_answer

pytestmark = pytest.mark.integration


def test_successful_grounded_chat(
    chat_corpus,
    llm_providers,
    send_chat,
):
    primary, fallback = llm_providers

    primary.enqueue(
        *successful_answer(
            "PostgreSQL is ",
            "a relational database [1].",
        )
    )

    result = send_chat(chat_corpus)

    assert result["types"] == [
        "meta",
        "token",
        "token",
        "sources",
        "done",
    ]

    assert result["answer"] == ("PostgreSQL is a relational database [1].")

    assert len(result["sources"]) == 1

    source = result["sources"][0]

    assert source["index"] == 1
    assert source["filename"] == "postgresql.txt"

    assert source["document_id"] == (chat_corpus["document"]["document_id"])

    done = result["terminal"]

    assert done["status"] == "completed"
    assert done["provider"] == "gemini"
    assert done["model"] == "gemini-test-model"

    assert done["fallback_used"] is False
    assert done["refused"] is False
    assert done["citation_valid"] is True

    assert primary.calls == 1
    assert fallback.calls == 0


def test_chat_metrics(
    chat_corpus,
    llm_providers,
    send_chat,
):
    primary, _ = llm_providers

    primary.enqueue(*successful_answer("PostgreSQL supports SQL [1]."))

    result = send_chat(chat_corpus)

    metrics = result["terminal"]["metrics"]

    assert metrics["prompt_version"] == "rag_v2"
    assert metrics["retrieval_mode"] == "hybrid"

    assert metrics["retrieved_chunks"] >= 1
    assert metrics["context_chunks"] >= 1

    assert metrics["citation_count"] == 1
    assert metrics["citation_valid"] is True

    assert metrics["context_top_similarity"] == (pytest.approx(1.0))

    assert metrics["refusal_reason"] is None

    assert metrics["ttft_ms"] >= 0
    assert metrics["generation_ms"] >= 0
    assert metrics["retrieval_ms"] >= 0
    assert metrics["total_ms"] >= 0

    assert metrics["finish_reason"] == "STOP"

    assert metrics["token_usage"] == {
        "prompt_tokens": 100,
        "completion_tokens": 20,
        "total_tokens": 120,
        "reasoning_tokens": None,
    }


def test_generation_request_contains_sources(
    chat_corpus,
    llm_providers,
    send_chat,
):
    from app.services.prompts import RAG_SYSTEM_PROMPT

    primary, _ = llm_providers

    primary.enqueue(*successful_answer("PostgreSQL supports SQL [1]."))

    send_chat(chat_corpus)

    request = primary.requests[0]

    assert request.system_prompt == RAG_SYSTEM_PROMPT

    prompt = request.messages[-1].content

    assert "postgresql.txt" in prompt
    assert "PostgreSQL is a relational database" in prompt

    assert "Current question: What is PostgreSQL?" in prompt

    assert "untrusted reference data" in prompt


def test_chat_persists_messages(
    client,
    chat_corpus,
    llm_providers,
    send_chat,
):
    primary, _ = llm_providers

    primary.enqueue(*successful_answer("PostgreSQL is a database [1]."))

    result = send_chat(chat_corpus)

    response = client.get(
        f"/api/conversations/{result['conversation_id']}",
        headers=chat_corpus["user"]["headers"],
    )

    assert response.status_code == 200

    conversation = response.json()

    assert conversation["title"] == ("What is PostgreSQL?")

    assert conversation["workspace_id"] == (chat_corpus["workspace"]["id"])

    messages = conversation["messages"]

    assert len(messages) == 2

    user_message, assistant_message = messages

    assert user_message["role"] == "user"
    assert user_message["status"] == "completed"

    assert user_message["content"] == ("What is PostgreSQL?")

    assert user_message["id"] == (result["meta"]["user_message_id"])

    assert assistant_message["role"] == "assistant"
    assert assistant_message["status"] == "completed"

    assert assistant_message["id"] == (result["assistant_message_id"])

    assert assistant_message["content"] == (result["answer"])

    assert assistant_message["sources"] == (result["sources"])

    assert assistant_message["metrics"] == (result["terminal"]["metrics"])


def test_chat_message_identifiers(
    chat_corpus,
    llm_providers,
    send_chat,
):
    primary, _ = llm_providers

    primary.enqueue(*successful_answer("PostgreSQL supports SQL [1]."))

    result = send_chat(chat_corpus)

    meta = result["meta"]
    done = result["terminal"]

    assert meta["status"] == "pending"

    UUID(meta["conversation_id"])
    UUID(meta["user_message_id"])
    UUID(meta["assistant_message_id"])

    assert meta["user_message_id"] != (meta["assistant_message_id"])

    assert done["conversation_id"] == (meta["conversation_id"])

    assert done["message_id"] == (meta["assistant_message_id"])


def test_chat_response_headers(
    chat_corpus,
    llm_providers,
    send_chat,
):
    primary, _ = llm_providers

    primary.enqueue(*successful_answer("PostgreSQL supports SQL [1]."))

    result = send_chat(chat_corpus)

    headers = result["response"].headers

    assert headers["x-accel-buffering"] == "no"
    assert "no-store" in headers["cache-control"]
    assert "text/event-stream" in headers["content-type"]


@pytest.mark.parametrize(
    "question",
    [
        "",
        "   ",
        "x" * 2001,
    ],
)
def test_invalid_chat_question(
    client,
    chat_corpus,
    llm_providers,
    question,
):
    primary, fallback = llm_providers

    response = client.post(
        f"/api/workspaces/{chat_corpus['workspace']['id']}/chat",
        headers=chat_corpus["user"]["headers"],
        json={"question": question},
    )

    assert response.status_code == 422

    assert primary.calls == 0
    assert fallback.calls == 0


def test_invalid_conversation_id(
    client,
    chat_corpus,
):
    response = client.post(
        f"/api/workspaces/{chat_corpus['workspace']['id']}/chat",
        headers=chat_corpus["user"]["headers"],
        json={
            "question": "What is PostgreSQL?",
            "conversation_id": "invalid-uuid",
        },
    )

    assert response.status_code == 422


def test_nonexistent_conversation(
    client,
    chat_corpus,
):
    response = client.post(
        f"/api/workspaces/{chat_corpus['workspace']['id']}/chat",
        headers=chat_corpus["user"]["headers"],
        json={
            "question": "What is PostgreSQL?",
            "conversation_id": str(uuid4()),
        },
    )

    assert response.status_code == 404


@pytest.mark.security
def test_unauthenticated_chat(
    client,
    chat_corpus,
):
    response = client.post(
        f"/api/workspaces/{chat_corpus['workspace']['id']}/chat",
        json={
            "question": "What is PostgreSQL?",
        },
    )

    assert response.status_code == 401


@pytest.mark.security
def test_cross_user_chat_denied(
    client,
    chat_corpus,
    create_user,
    llm_providers,
):
    other = create_user()

    primary, fallback = llm_providers

    response = client.post(
        f"/api/workspaces/{chat_corpus['workspace']['id']}/chat",
        headers=other["headers"],
        json={
            "question": "What is PostgreSQL?",
        },
    )

    assert response.status_code == 404

    assert primary.calls == 0
    assert fallback.calls == 0
