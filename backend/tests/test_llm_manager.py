import asyncio

import pytest

from app.core.config import settings
from app.services.llm.base import (
    ChatMessage,
    GenerationRequest,
    LLMProvider,
    ProviderChunk,
    TokenUsage,
)
from app.services.llm.exceptions import (
    LLMError,
    LLMStreamInterruptedError,
    LLMUnavailableError,
)
from app.services.llm.manager import LLMManager
from tests.fake_llm import ScriptedProvider


class FakeProvider(LLMProvider):
    def __init__(self, name, events):
        self.name = name
        self.model = "test-model"
        self.events = events
        self.calls = 0

    async def stream(self, request):
        self.calls += 1

        for event in self.events:
            if isinstance(event, Exception):
                raise event

            yield event

    async def close(self):
        pass


def make_request():
    return GenerationRequest(
        system_prompt="Answer using provided context.",
        messages=[
            ChatMessage(
                role="user",
                content="What is PostgreSQL?",
            )
        ],
        temperature=0.2,
        max_output_tokens=128,
    )


def make_rate_limit_error(provider):
    return LLMError(
        provider=provider,
        message="Rate limited",
        status_code=429,
        retryable=True,
    )


def test_primary_provider_success():
    primary = FakeProvider(
        "gemini",
        ["Hello", " world"],
    )

    fallback = FakeProvider(
        "groq",
        ["Fallback response"],
    )

    manager = LLMManager([primary, fallback])

    result = asyncio.run(manager.generate(make_request()))

    assert result == "Hello world"
    assert primary.calls == 1
    assert fallback.calls == 0


def test_fallback_on_rate_limit():
    primary = FakeProvider(
        "gemini",
        [make_rate_limit_error("gemini")],
    )

    fallback = FakeProvider(
        "groq",
        ["Fallback successful"],
    )

    manager = LLMManager([primary, fallback])

    result = asyncio.run(manager.generate(make_request()))

    assert result == "Fallback successful"
    assert primary.calls == 1
    assert fallback.calls == 1


def test_all_providers_fail():
    primary = FakeProvider(
        "gemini",
        [make_rate_limit_error("gemini")],
    )

    fallback = FakeProvider(
        "groq",
        [make_rate_limit_error("groq")],
    )

    manager = LLMManager([primary, fallback])

    with pytest.raises(LLMUnavailableError):
        asyncio.run(manager.generate(make_request()))


def test_no_fallback_after_partial_output():
    primary = FakeProvider(
        "gemini",
        [
            "Partial answer",
            make_rate_limit_error("gemini"),
        ],
    )

    fallback = FakeProvider(
        "groq",
        ["Fallback response"],
    )

    manager = LLMManager([primary, fallback])

    with pytest.raises(LLMStreamInterruptedError):
        asyncio.run(manager.generate(make_request()))

    assert fallback.calls == 0


def test_no_fallback_for_safety_block():
    primary = FakeProvider(
        "gemini",
        [
            LLMError(
                provider="gemini",
                message="Blocked",
                fallback_allowed=False,
            )
        ],
    )

    fallback = FakeProvider(
        "groq",
        ["Fallback response"],
    )

    manager = LLMManager([primary, fallback])

    with pytest.raises(LLMError):
        asyncio.run(manager.generate(make_request()))

    assert fallback.calls == 0


def test_stream_preserves_provider_metadata():
    provider = FakeProvider(
        "groq",
        ["First", " Second"],
    )

    manager = LLMManager([provider])

    async def collect():
        return [chunk async for chunk in manager.stream(make_request())]

    chunks = asyncio.run(collect())

    assert len(chunks) == 2
    assert chunks[0].provider == "groq"
    assert chunks[0].model == "test-model"
    assert chunks[0].text == "First"


def test_token_usage_metadata():

    usage = TokenUsage(
        prompt_tokens=100,
        completion_tokens=20,
        total_tokens=120,
    )

    provider = FakeProvider(
        "gemini",
        [
            ProviderChunk(text="Hello"),
            ProviderChunk(
                usage=usage,
                finish_reason="STOP",
            ),
        ],
    )

    manager = LLMManager([provider])

    async def collect():

        return [chunk async for chunk in manager.stream(make_request())]

    chunks = asyncio.run(collect())

    assert chunks[0].text == "Hello"
    assert chunks[-1].text == ""
    assert chunks[-1].usage == usage
    assert chunks[-1].finish_reason == "STOP"


def test_truncated_generation_is_not_completed():

    provider = FakeProvider(
        "gemini",
        [
            ProviderChunk(text="Partial answer"),
            ProviderChunk(finish_reason="MAX_TOKENS"),
        ],
    )

    fallback = FakeProvider(
        "groq",
        ["Unexpected fallback"],
    )

    manager = LLMManager([provider, fallback])

    with pytest.raises(LLMStreamInterruptedError):
        asyncio.run(manager.generate(make_request()))

    assert fallback.calls == 0


def test_latest_usage_snapshot():

    provider = FakeProvider(
        "gemini",
        [
            ProviderChunk(text="Hello"),
            ProviderChunk(usage=TokenUsage(total_tokens=100)),
            ProviderChunk(
                usage=TokenUsage(total_tokens=120),
                finish_reason="STOP",
            ),
        ],
    )

    manager = LLMManager([provider])

    async def collect():

        return [chunk async for chunk in manager.stream(make_request())]

    chunks = asyncio.run(collect())

    assert chunks[-1].usage.total_tokens == 120


def test_retry_after_transient_provider_error(
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "llm_max_retries",
        1,
    )

    monkeypatch.setattr(
        settings,
        "llm_retry_delay_seconds",
        0,
    )

    provider = ScriptedProvider("gemini")

    provider.enqueue(
        LLMError(
            provider="gemini",
            message="Temporary server error",
            status_code=503,
            retryable=True,
        )
    )

    provider.enqueue("Recovered response")

    manager = LLMManager([provider])

    result = asyncio.run(manager.generate(make_request()))

    assert result == "Recovered response"
    assert provider.calls == 2


def test_empty_provider_response(monkeypatch):
    monkeypatch.setattr(
        settings,
        "llm_max_retries",
        0,
    )

    provider = FakeProvider(
        "gemini",
        [],
    )

    manager = LLMManager([provider])

    with pytest.raises(LLMUnavailableError):
        asyncio.run(manager.generate(make_request()))


def test_empty_primary_uses_fallback(monkeypatch):
    monkeypatch.setattr(
        settings,
        "llm_max_retries",
        0,
    )

    primary = FakeProvider(
        "gemini",
        [],
    )

    fallback = FakeProvider(
        "groq",
        ["Fallback answer"],
    )

    manager = LLMManager([primary, fallback])

    result = asyncio.run(manager.generate(make_request()))

    assert result == "Fallback answer"
    assert primary.calls == 1
    assert fallback.calls == 1


def test_manager_closes_all_providers():
    primary = ScriptedProvider("gemini")
    fallback = ScriptedProvider("groq")

    manager = LLMManager([primary, fallback])

    asyncio.run(manager.close())

    assert primary.closed
    assert fallback.closed


def test_first_token_timeout_uses_fallback(
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "llm_first_token_timeout_seconds",
        0.05,
    )

    monkeypatch.setattr(
        settings,
        "llm_max_retries",
        0,
    )

    class SlowProvider(FakeProvider):
        async def stream(self, request):
            self.calls += 1

            await asyncio.sleep(10)

            yield "Unexpected late answer"

    primary = SlowProvider(
        "gemini",
        [],
    )

    fallback = FakeProvider(
        "groq",
        ["Fallback after timeout"],
    )

    manager = LLMManager([primary, fallback])

    async def run():
        return await asyncio.wait_for(
            manager.generate(make_request()),
            timeout=3,
        )

    result = asyncio.run(run())

    assert result == "Fallback after timeout"
    assert fallback.calls == 1


def test_idle_timeout_after_partial_output(
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "llm_stream_idle_timeout_seconds",
        0.05,
    )

    monkeypatch.setattr(
        settings,
        "llm_max_retries",
        0,
    )

    class InterruptedProvider(FakeProvider):
        async def stream(self, request):
            self.calls += 1

            yield "Partial answer"

            await asyncio.sleep(10)

            yield "Unexpected late token"

    primary = InterruptedProvider(
        "gemini",
        [],
    )

    fallback = FakeProvider(
        "groq",
        ["Unexpected fallback"],
    )

    manager = LLMManager([primary, fallback])

    async def run():
        return await asyncio.wait_for(
            manager.generate(make_request()),
            timeout=3,
        )

    with pytest.raises(LLMStreamInterruptedError):
        asyncio.run(run())

    assert fallback.calls == 0
