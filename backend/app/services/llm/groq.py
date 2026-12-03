from collections.abc import AsyncIterator

from groq import (
    APIConnectionError,
    APIStatusError,
    AsyncGroq,
)

from app.core.config import settings
from app.services.llm.base import (
    GenerationRequest,
    LLMProvider,
    ProviderChunk,
    TokenUsage,
)
from app.services.llm.exceptions import LLMError


class GroqProvider(LLMProvider):
    name = "groq"

    def __init__(self):
        self.model = settings.groq_model

        self.client = AsyncGroq(
            api_key=settings.groq_api_key,
            max_retries=0,
            timeout=settings.llm_stream_idle_timeout_seconds,
        )

    async def stream(
        self,
        request: GenerationRequest,
    ) -> AsyncIterator[ProviderChunk]:

        messages = [
            {
                "role": "system",
                "content": request.system_prompt,
            }
        ]

        messages.extend(
            {
                "role": message.role,
                "content": message.content,
            }
            for message in request.messages
        )

        response = None

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=request.temperature,
                max_completion_tokens=request.max_output_tokens,
                stream=True,
            )

            async for chunk in response:
                usage = None

                raw_usage = getattr(
                    chunk,
                    "usage",
                    None,
                )

                if raw_usage is None:
                    groq_metadata = getattr(
                        chunk,
                        "x_groq",
                        None,
                    )

                    raw_usage = getattr(
                        groq_metadata,
                        "usage",
                        None,
                    )

                if raw_usage is not None:
                    completion_details = getattr(
                        raw_usage,
                        "completion_tokens_details",
                        None,
                    )

                    usage = TokenUsage(
                        prompt_tokens=getattr(
                            raw_usage,
                            "prompt_tokens",
                            None,
                        ),
                        completion_tokens=getattr(
                            raw_usage,
                            "completion_tokens",
                            None,
                        ),
                        total_tokens=getattr(
                            raw_usage,
                            "total_tokens",
                            None,
                        ),
                        reasoning_tokens=getattr(
                            completion_details,
                            "reasoning_tokens",
                            None,
                        ),
                    )

                text = ""
                finish_reason = None

                if chunk.choices:
                    choice = chunk.choices[0]

                    finish_reason = choice.finish_reason

                    if finish_reason == "content_filter":
                        raise LLMError(
                            provider=self.name,
                            message="Generation blocked",
                            fallback_allowed=False,
                        )

                    text = choice.delta.content or ""

                if text or usage or finish_reason:
                    yield ProviderChunk(
                        text=text,
                        usage=usage,
                        finish_reason=finish_reason,
                    )
        except APIStatusError as exc:
            code = exc.status_code

            raise LLMError(
                provider=self.name,
                message="Groq API request failed",
                status_code=code,
                retryable=(code in {408, 429} or 500 <= code < 600),
                fallback_allowed=(
                    code in {401, 403, 404, 408, 429} or 500 <= code < 600
                ),
            ) from exc

        except APIConnectionError as exc:
            raise LLMError(
                provider=self.name,
                message="Groq connection failed",
                retryable=True,
            ) from exc

        finally:
            if response is not None:
                await response.close()

    async def close(self) -> None:
        await self.client.close()
