from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class ChatMessage:
    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True, slots=True)
class GenerationRequest:
    system_prompt: str
    messages: list[ChatMessage]
    temperature: float
    max_output_tokens: int


@dataclass(frozen=True, slots=True)
class TokenUsage:
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    reasoning_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class ProviderChunk:
    text: str = ""
    usage: TokenUsage | None = None
    finish_reason: str | None = None


@dataclass(frozen=True, slots=True)
class GenerationChunk:
    text: str
    provider: str
    model: str

    usage: TokenUsage | None = None
    finish_reason: str | None = None


class LLMProvider(ABC):
    name: str
    model: str

    @abstractmethod
    def stream(
        self,
        request: GenerationRequest,
    ) -> AsyncIterator[str | ProviderChunk]:

        raise NotImplementedError

    @abstractmethod
    async def close(self) -> None:

        raise NotImplementedError
