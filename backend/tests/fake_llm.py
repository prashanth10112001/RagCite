from collections import deque

from app.services.llm.base import (
    GenerationRequest,
    LLMProvider,
    ProviderChunk,
    TokenUsage,
)
from app.services.llm.exceptions import LLMError


class ScriptedProvider(LLMProvider):
    def __init__(self, name):
        self.name = name
        self.model = f"{name}-test-model"

        self.scripts = deque()
        self.requests: list[GenerationRequest] = []

        self.closed = False

    @property
    def calls(self):
        return len(self.requests)

    def enqueue(self, *events):
        self.scripts.append(events)

    async def stream(self, request):
        self.requests.append(request)

        if not self.scripts:
            raise AssertionError(f"Unexpected LLM request: {self.name}")

        events = self.scripts.popleft()

        for event in events:
            if isinstance(event, Exception):
                raise event

            yield event

    async def close(self):
        self.closed = True


def successful_answer(*parts):
    return [
        *[ProviderChunk(text=part) for part in parts],
        ProviderChunk(
            usage=TokenUsage(
                prompt_tokens=100,
                completion_tokens=20,
                total_tokens=120,
            ),
            finish_reason="STOP",
        ),
    ]


def rate_limit_error(provider="gemini"):
    return LLMError(
        provider=provider,
        message="Simulated provider rate limit",
        status_code=429,
        retryable=True,
    )
