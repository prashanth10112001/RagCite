import asyncio

import pytest

from app.core.config import settings
from app.models import Message
from app.models.enums import (
    MessageRole,
    MessageStatus,
)
from app.services.llm.base import ChatMessage
from app.services.llm.manager import LLMManager
from app.services.rag import (
    build_history,
    rewrite_query,
)
from tests.fake_llm import ScriptedProvider


def make_message(
    role,
    content,
    status=MessageStatus.COMPLETED,
):
    return Message(
        role=role,
        content=content,
        status=status,
    )


def test_empty_history():
    assert build_history([]) == []


def test_history_preserves_message_order():
    history = build_history(
        [
            make_message(
                MessageRole.USER,
                "First question",
            ),
            make_message(
                MessageRole.ASSISTANT,
                "First answer",
            ),
            make_message(
                MessageRole.USER,
                "Second question",
            ),
        ]
    )

    assert history == [
        ChatMessage(
            role="user",
            content="First question",
        ),
        ChatMessage(
            role="assistant",
            content="First answer",
        ),
        ChatMessage(
            role="user",
            content="Second question",
        ),
    ]


@pytest.mark.parametrize(
    "status",
    [
        MessageStatus.PENDING,
        MessageStatus.FAILED,
        MessageStatus.CANCELLED,
    ],
)
def test_history_excludes_incomplete_messages(
    status,
):
    history = build_history(
        [
            make_message(
                MessageRole.USER,
                "Question",
            ),
            make_message(
                MessageRole.ASSISTANT,
                "Incomplete response",
                status=status,
            ),
        ]
    )

    assert history == [
        ChatMessage(
            role="user",
            content="Question",
        )
    ]


def test_history_excludes_blank_messages():
    history = build_history(
        [
            make_message(
                MessageRole.USER,
                "Question",
            ),
            make_message(
                MessageRole.ASSISTANT,
                "   ",
            ),
        ]
    )

    assert len(history) == 1
    assert history[0].content == "Question"


def test_history_removes_leading_assistant():
    history = build_history(
        [
            make_message(
                MessageRole.ASSISTANT,
                "Old answer",
            ),
            make_message(
                MessageRole.USER,
                "New question",
            ),
        ]
    )

    assert history == [
        ChatMessage(
            role="user",
            content="New question",
        )
    ]


def test_history_merges_consecutive_roles():
    history = build_history(
        [
            make_message(
                MessageRole.USER,
                "First question",
            ),
            make_message(
                MessageRole.USER,
                "Second question",
            ),
        ]
    )

    assert history == [
        ChatMessage(
            role="user",
            content=("First question\nSecond question"),
        )
    ]


def test_history_character_budget(monkeypatch):
    monkeypatch.setattr(
        settings,
        "rag_history_max_chars",
        12,
    )

    history = build_history(
        [
            make_message(
                MessageRole.USER,
                "An old and very long question",
            ),
            make_message(
                MessageRole.USER,
                "New question",
            ),
        ]
    )

    assert len(history) == 1
    assert history[0].content == "New question"


def test_rewrite_without_history():
    provider = ScriptedProvider("gemini")
    manager = LLMManager([provider])

    result = asyncio.run(
        rewrite_query(
            question="What is PostgreSQL?",
            history=[],
            manager=manager,
        )
    )

    assert result == "What is PostgreSQL?"
    assert provider.calls == 0


def test_rewrite_disabled(monkeypatch):
    monkeypatch.setattr(
        settings,
        "rag_query_rewrite_enabled",
        False,
    )

    provider = ScriptedProvider("gemini")
    manager = LLMManager([provider])

    result = asyncio.run(
        rewrite_query(
            question="What about transactions?",
            history=[
                ChatMessage(
                    role="user",
                    content="What is PostgreSQL?",
                ),
            ],
            manager=manager,
        )
    )

    assert result == "What about transactions?"
    assert provider.calls == 0


def test_successful_query_rewrite(monkeypatch):
    monkeypatch.setattr(
        settings,
        "rag_query_rewrite_enabled",
        True,
    )

    provider = ScriptedProvider("gemini")

    provider.enqueue(
        "Does PostgreSQL ",
        "support transactions?",
    )

    manager = LLMManager([provider])

    result = asyncio.run(
        rewrite_query(
            question="Does it support transactions?",
            history=[
                ChatMessage(
                    role="user",
                    content="What is PostgreSQL?",
                ),
            ],
            manager=manager,
        )
    )

    assert result == ("Does PostgreSQL support transactions?")

    assert provider.calls == 1


def test_query_rewrite_failure(monkeypatch):
    monkeypatch.setattr(
        settings,
        "rag_query_rewrite_enabled",
        True,
    )

    provider = ScriptedProvider("gemini")

    provider.enqueue(RuntimeError("Simulated rewrite failure"))

    manager = LLMManager([provider])

    result = asyncio.run(
        rewrite_query(
            question="Original question",
            history=[
                ChatMessage(
                    role="user",
                    content="Previous question",
                ),
            ],
            manager=manager,
        )
    )

    assert result == "Original question"


def test_blank_rewritten_query(monkeypatch):
    monkeypatch.setattr(
        settings,
        "rag_query_rewrite_enabled",
        True,
    )

    provider = ScriptedProvider("gemini")
    provider.enqueue("   ")

    manager = LLMManager([provider])

    result = asyncio.run(
        rewrite_query(
            question="Original question",
            history=[
                ChatMessage(
                    role="user",
                    content="Previous question",
                ),
            ],
            manager=manager,
        )
    )

    assert result == "Original question"


def test_rewritten_query_length_limit(
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "rag_query_rewrite_enabled",
        True,
    )

    monkeypatch.setattr(
        settings,
        "max_query_length",
        10,
    )

    provider = ScriptedProvider("gemini")
    provider.enqueue("x" * 100)

    manager = LLMManager([provider])

    result = asyncio.run(
        rewrite_query(
            question="Question",
            history=[
                ChatMessage(
                    role="user",
                    content="Previous question",
                ),
            ],
            manager=manager,
        )
    )

    assert result == "x" * 10
