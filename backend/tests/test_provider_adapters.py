import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from app.services.llm import gemini, groq
from app.services.llm.base import (
    ChatMessage,
    GenerationRequest,
    TokenUsage,
)
from app.services.llm.exceptions import LLMError


class FakeSDKStream:
    def __init__(self, *events):
        self.events = events
        self.closed = False

    async def __aiter__(self):
        for event in self.events:
            if isinstance(event, Exception):
                raise event

            yield event

    async def aclose(self):
        self.closed = True

    async def close(self):
        self.closed = True


class FakeSDKStatusError(Exception):
    def __init__(self, code):
        super().__init__("Simulated SDK error")

        self.code = code
        self.status_code = code


class FakeSDKConnectionError(Exception):
    pass


@pytest.fixture
def generation_request():
    return GenerationRequest(
        system_prompt="Use supplied sources only.",
        messages=[
            ChatMessage(
                role="user",
                content="What is PostgreSQL?",
            ),
            ChatMessage(
                role="assistant",
                content="A relational database.",
            ),
            ChatMessage(
                role="user",
                content="Does it support SQL?",
            ),
        ],
        temperature=0.2,
        max_output_tokens=128,
    )


@pytest.fixture
def gemini_adapter(monkeypatch):
    generate = AsyncMock()

    sdk = SimpleNamespace(
        models=SimpleNamespace(
            generate_content_stream=generate,
        ),
        aclose=AsyncMock(),
    )

    constructor = Mock(
        return_value=SimpleNamespace(aio=sdk),
    )

    monkeypatch.setattr(
        gemini.genai,
        "Client",
        constructor,
    )

    provider = gemini.GeminiProvider()

    return provider, sdk, generate, constructor


@pytest.fixture
def groq_adapter(monkeypatch):
    generate = AsyncMock()

    sdk = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=generate,
            ),
        ),
        close=AsyncMock(),
    )

    constructor = Mock(return_value=sdk)

    monkeypatch.setattr(
        groq,
        "AsyncGroq",
        constructor,
    )

    provider = groq.GroqProvider()

    return provider, sdk, generate, constructor


def collect(provider, request):
    async def run():
        return [chunk async for chunk in provider.stream(request)]

    return asyncio.run(run())


def gemini_chunk(
    text="",
    finish=None,
    usage=None,
    block=None,
):
    return SimpleNamespace(
        text=text,
        candidates=(
            [
                SimpleNamespace(
                    finish_reason=SimpleNamespace(
                        value=finish,
                    ),
                )
            ]
            if finish
            else []
        ),
        usage_metadata=usage,
        prompt_feedback=(
            SimpleNamespace(
                block_reason=SimpleNamespace(
                    value=block,
                ),
            )
            if block
            else None
        ),
    )


def groq_chunk(
    text="",
    finish=None,
    usage=None,
    x_usage=None,
    choices=True,
):
    return SimpleNamespace(
        choices=(
            [
                SimpleNamespace(
                    finish_reason=finish,
                    delta=SimpleNamespace(
                        content=text,
                    ),
                )
            ]
            if choices
            else []
        ),
        usage=usage,
        x_groq=SimpleNamespace(
            usage=x_usage,
        ),
    )


def test_gemini_streaming(
    gemini_adapter,
    generation_request,
):
    provider, _, generate, _ = gemini_adapter

    stream = FakeSDKStream(
        gemini_chunk("Yes, "),
        gemini_chunk("it supports SQL."),
        gemini_chunk(),
        gemini_chunk(finish="STOP"),
    )

    generate.return_value = stream

    chunks = collect(
        provider,
        generation_request,
    )

    assert len(chunks) == 3

    assert "".join(chunk.text for chunk in chunks) == "Yes, it supports SQL."

    assert chunks[-1].finish_reason == "STOP"
    assert stream.closed

    kwargs = generate.call_args.kwargs

    assert kwargs["model"] == provider.model

    assert [content.role for content in kwargs["contents"]] == ["user", "model", "user"]

    config = kwargs["config"]

    assert config.system_instruction == (generation_request.system_prompt)

    assert config.temperature == pytest.approx(0.2)
    assert config.max_output_tokens == 128


def test_gemini_usage_metadata(
    gemini_adapter,
    generation_request,
):
    provider, _, generate, _ = gemini_adapter

    generate.return_value = FakeSDKStream(
        gemini_chunk(
            usage=SimpleNamespace(
                prompt_token_count=100,
                candidates_token_count=20,
                total_token_count=125,
                thoughts_token_count=5,
            ),
            finish="STOP",
        )
    )

    chunks = collect(
        provider,
        generation_request,
    )

    assert chunks[0].usage == TokenUsage(
        prompt_tokens=100,
        completion_tokens=20,
        total_tokens=125,
        reasoning_tokens=5,
    )


def test_gemini_prompt_block(
    gemini_adapter,
    generation_request,
):
    provider, _, generate, _ = gemini_adapter

    stream = FakeSDKStream(gemini_chunk(block="SAFETY"))

    generate.return_value = stream

    with pytest.raises(LLMError) as error:
        collect(provider, generation_request)

    assert error.value.fallback_allowed is False
    assert stream.closed


@pytest.mark.parametrize(
    "reason",
    [
        "SAFETY",
        "RECITATION",
        "BLOCKLIST",
        "PROHIBITED_CONTENT",
        "SPII",
        "IMAGE_SAFETY",
    ],
)
def test_gemini_candidate_block(
    gemini_adapter,
    generation_request,
    reason,
):
    provider, _, generate, _ = gemini_adapter

    stream = FakeSDKStream(gemini_chunk(finish=reason))

    generate.return_value = stream

    with pytest.raises(LLMError) as error:
        collect(provider, generation_request)

    assert error.value.fallback_allowed is False
    assert stream.closed


@pytest.mark.parametrize(
    ("code", "retryable", "fallback_allowed"),
    [
        (400, False, False),
        (401, False, True),
        (403, False, True),
        (404, False, True),
        (408, True, True),
        (429, True, True),
        (500, True, True),
        (503, True, True),
    ],
)
def test_gemini_status_errors(
    gemini_adapter,
    generation_request,
    monkeypatch,
    code,
    retryable,
    fallback_allowed,
):
    provider, _, generate, _ = gemini_adapter

    monkeypatch.setattr(
        gemini.errors,
        "APIError",
        FakeSDKStatusError,
    )

    generate.side_effect = FakeSDKStatusError(code)

    with pytest.raises(LLMError) as error:
        collect(provider, generation_request)

    assert error.value.provider == "gemini"
    assert error.value.status_code == code

    assert error.value.retryable is retryable

    assert error.value.fallback_allowed is fallback_allowed


@pytest.mark.parametrize(
    "exception",
    [
        TimeoutError("Simulated timeout"),
        httpx.ConnectError("Simulated connection error"),
    ],
)
def test_gemini_connection_errors(
    gemini_adapter,
    generation_request,
    exception,
):
    provider, _, generate, _ = gemini_adapter

    generate.side_effect = exception

    with pytest.raises(LLMError) as error:
        collect(provider, generation_request)

    assert error.value.retryable
    assert error.value.provider == "gemini"


def test_gemini_close(gemini_adapter):
    provider, sdk, _, _ = gemini_adapter

    asyncio.run(provider.close())

    sdk.aclose.assert_awaited_once()


def test_groq_streaming(
    groq_adapter,
    generation_request,
):
    provider, _, generate, constructor = groq_adapter

    stream = FakeSDKStream(
        groq_chunk("Yes, "),
        groq_chunk("it supports SQL."),
        groq_chunk(choices=False),
        groq_chunk(finish="stop"),
    )

    generate.return_value = stream

    chunks = collect(
        provider,
        generation_request,
    )

    assert len(chunks) == 3

    assert "".join(chunk.text for chunk in chunks) == "Yes, it supports SQL."

    assert chunks[-1].finish_reason == "stop"
    assert stream.closed

    kwargs = generate.call_args.kwargs

    assert kwargs["stream"] is True
    assert kwargs["model"] == provider.model
    assert kwargs["max_completion_tokens"] == 128

    assert kwargs["messages"][0] == {
        "role": "system",
        "content": generation_request.system_prompt,
    }

    assert [message["role"] for message in kwargs["messages"]] == [
        "system",
        "user",
        "assistant",
        "user",
    ]

    assert constructor.call_args.kwargs["max_retries"] == 0


@pytest.mark.parametrize(
    "metadata_location",
    ["usage", "x_groq"],
)
def test_groq_usage_metadata(
    groq_adapter,
    generation_request,
    metadata_location,
):
    provider, _, generate, _ = groq_adapter

    usage = SimpleNamespace(
        prompt_tokens=100,
        completion_tokens=20,
        total_tokens=120,
        completion_tokens_details=SimpleNamespace(
            reasoning_tokens=5,
        ),
    )

    chunk = groq_chunk(
        choices=False,
        usage=(usage if metadata_location == "usage" else None),
        x_usage=(usage if metadata_location == "x_groq" else None),
    )

    generate.return_value = FakeSDKStream(chunk)

    chunks = collect(
        provider,
        generation_request,
    )

    assert chunks[0].usage == TokenUsage(
        prompt_tokens=100,
        completion_tokens=20,
        total_tokens=120,
        reasoning_tokens=5,
    )


def test_groq_safety_block(
    groq_adapter,
    generation_request,
):
    provider, _, generate, _ = groq_adapter

    stream = FakeSDKStream(groq_chunk(finish="content_filter"))

    generate.return_value = stream

    with pytest.raises(LLMError) as error:
        collect(provider, generation_request)

    assert error.value.fallback_allowed is False
    assert stream.closed


@pytest.mark.parametrize(
    ("code", "retryable", "fallback_allowed"),
    [
        (400, False, False),
        (401, False, True),
        (403, False, True),
        (404, False, True),
        (408, True, True),
        (429, True, True),
        (500, True, True),
        (503, True, True),
    ],
)
def test_groq_status_errors(
    groq_adapter,
    generation_request,
    monkeypatch,
    code,
    retryable,
    fallback_allowed,
):
    provider, _, generate, _ = groq_adapter

    monkeypatch.setattr(
        groq,
        "APIStatusError",
        FakeSDKStatusError,
    )

    generate.side_effect = FakeSDKStatusError(code)

    with pytest.raises(LLMError) as error:
        collect(provider, generation_request)

    assert error.value.provider == "groq"
    assert error.value.status_code == code

    assert error.value.retryable is retryable

    assert error.value.fallback_allowed is fallback_allowed


def test_groq_connection_error(
    groq_adapter,
    generation_request,
    monkeypatch,
):
    provider, _, generate, _ = groq_adapter

    monkeypatch.setattr(
        groq,
        "APIConnectionError",
        FakeSDKConnectionError,
    )

    generate.side_effect = FakeSDKConnectionError("Simulated connection error")

    with pytest.raises(LLMError) as error:
        collect(provider, generation_request)

    assert error.value.retryable
    assert error.value.provider == "groq"


def test_groq_close(groq_adapter):
    provider, sdk, _, _ = groq_adapter

    asyncio.run(provider.close())

    sdk.close.assert_awaited_once()


@pytest.mark.parametrize(
    "fixture_name",
    ["gemini_adapter", "groq_adapter"],
)
def test_adapter_closes_abandoned_stream(
    request,
    generation_request,
    fixture_name,
):
    provider, _, generate, _ = request.getfixturevalue(fixture_name)

    chunk = (
        gemini_chunk("First token")
        if fixture_name == "gemini_adapter"
        else groq_chunk("First token")
    )

    stream = FakeSDKStream(chunk)

    generate.return_value = stream

    async def run():
        iterator = provider.stream(generation_request)

        try:
            first = await anext(iterator)

            assert first.text == "First token"

        finally:
            await iterator.aclose()

    asyncio.run(run())

    assert stream.closed
