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
class GenerationChunk:
    text: str
    provider: str
    model: str


class LLMProvider(ABC):
    name: str
    model: str

    @abstractmethod
    def stream(
        self,
        request: GenerationRequest,
    ) -> AsyncIterator[str]:
        raise NotImplementedError

    @abstractmethod
    async def close(self) -> None:
        raise NotImplementedError
