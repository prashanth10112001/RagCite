import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import aclosing
from time import perf_counter

from app.core.config import settings
from app.services.llm.base import (
    GenerationChunk,
    GenerationRequest,
    LLMProvider,
)
from app.services.llm.exceptions import (
    LLMError,
    LLMStreamInterruptedError,
    LLMUnavailableError,
)


logger = logging.getLogger(__name__)


class LLMManager:
    def __init__(
        self,
        providers: list[LLMProvider],
    ):
        self.providers = providers

    async def stream(
        self,
        request: GenerationRequest,
    ) -> AsyncIterator[GenerationChunk]:

        started = perf_counter()
        last_error = None

        for provider in self.providers:
            for attempt in range(settings.llm_max_retries + 1):
                emitted = False

                try:
                    async with aclosing(provider.stream(request)) as stream:
                        while True:
                            timeout = (
                                settings.llm_stream_idle_timeout_seconds
                                if emitted
                                else settings.llm_first_token_timeout_seconds
                            )

                            try:
                                text = await asyncio.wait_for(
                                    anext(stream),
                                    timeout=timeout,
                                )

                            except StopAsyncIteration:
                                break

                            if not text:
                                continue

                            if not emitted:
                                emitted = True

                                logger.info(
                                    "llm_first_token provider=%s "
                                    "model=%s duration_ms=%s",
                                    provider.name,
                                    provider.model,
                                    round((perf_counter() - started) * 1000),
                                )

                            yield GenerationChunk(
                                text=text,
                                provider=provider.name,
                                model=provider.model,
                            )

                    if not emitted:
                        raise LLMError(
                            provider=provider.name,
                            message="Provider returned empty response",
                            retryable=True,
                        )

                    logger.info(
                        "llm_completed provider=%s model=%s duration_ms=%s",
                        provider.name,
                        provider.model,
                        round((perf_counter() - started) * 1000),
                    )

                    return

                except (LLMError, TimeoutError) as exc:
                    last_error = exc

                    if emitted:
                        logger.warning(
                            "llm_stream_interrupted provider=%s",
                            provider.name,
                        )

                        raise LLMStreamInterruptedError(
                            "Answer generation interrupted"
                        ) from exc

                    if isinstance(exc, LLMError):
                        retryable = exc.retryable
                        fallback_allowed = exc.fallback_allowed
                        status_code = exc.status_code

                    else:
                        retryable = True
                        fallback_allowed = True
                        status_code = None

                    logger.warning(
                        "llm_attempt_failed provider=%s "
                        "attempt=%s status_code=%s error_type=%s",
                        provider.name,
                        attempt + 1,
                        status_code,
                        type(exc).__name__,
                    )

                    if not fallback_allowed:
                        raise

                    # Avoid waiting through repeated quota errors.
                    if status_code == 429:
                        break

                    if retryable and attempt < settings.llm_max_retries:
                        await asyncio.sleep(
                            settings.llm_retry_delay_seconds * (2**attempt)
                        )

                        continue

                    break

            logger.warning(
                "llm_provider_exhausted provider=%s",
                provider.name,
            )

        raise LLMUnavailableError("All configured LLM providers failed") from last_error

    async def generate(
        self,
        request: GenerationRequest,
    ) -> str:

        parts = []

        async for chunk in self.stream(request):
            parts.append(chunk.text)

        return "".join(parts)

    async def close(self) -> None:
        for provider in self.providers:
            await provider.close()


def create_llm_manager() -> LLMManager:
    from app.services.llm.gemini import GeminiProvider
    from app.services.llm.groq import GroqProvider

    factories = {
        "gemini": GeminiProvider,
        "groq": GroqProvider,
    }

    api_keys = {
        "gemini": settings.gemini_api_key,
        "groq": settings.groq_api_key,
    }

    names = [settings.llm_primary_provider]

    if settings.llm_fallback_enabled and settings.llm_fallback_provider not in names:
        names.append(settings.llm_fallback_provider)

    providers = []

    for name in names:
        if not api_keys[name]:
            logger.warning(
                "llm_provider_skipped provider=%s reason=missing_key",
                name,
            )

            continue

        providers.append(factories[name]())

    if not providers:
        raise RuntimeError("No LLM providers configured")

    return LLMManager(providers)
