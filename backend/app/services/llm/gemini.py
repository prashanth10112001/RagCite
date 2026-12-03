from collections.abc import AsyncIterator

import httpx
from google import genai
from google.genai import errors, types

from app.core.config import settings
from app.services.llm.base import (
    GenerationRequest,
    LLMProvider,
    ProviderChunk,
    TokenUsage,
)
from app.services.llm.exceptions import LLMError


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self):
        self.model = settings.gemini_model

        self.client = genai.Client(
            api_key=settings.gemini_api_key,
        ).aio

    async def stream(
        self,
        request: GenerationRequest,
    ) -> AsyncIterator[ProviderChunk]:

        contents = [
            types.Content(
                role=("model" if message.role == "assistant" else "user"),
                parts=[types.Part.from_text(text=message.content)],
            )
            for message in request.messages
        ]

        response = None

        try:
            response = await self.client.models.generate_content_stream(
                model=self.model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=request.system_prompt,
                    temperature=request.temperature,
                    max_output_tokens=request.max_output_tokens,
                ),
            )

            async for chunk in response:
                if chunk.prompt_feedback:
                    reason = chunk.prompt_feedback.block_reason

                    if reason and reason.value != "BLOCK_REASON_UNSPECIFIED":
                        raise LLMError(
                            provider=self.name,
                            message="Generation blocked",
                            fallback_allowed=False,
                        )

                finish_reason = None

                for candidate in chunk.candidates or []:
                    reason = candidate.finish_reason

                    if reason:
                        reason_value = getattr(
                            reason,
                            "value",
                            str(reason),
                        )

                        if reason_value in {
                            "SAFETY",
                            "RECITATION",
                            "BLOCKLIST",
                            "PROHIBITED_CONTENT",
                            "SPII",
                            "IMAGE_SAFETY",
                        }:
                            raise LLMError(
                                provider=self.name,
                                message="Generation blocked",
                                fallback_allowed=False,
                            )

                        if reason_value != "FINISH_REASON_UNSPECIFIED":
                            finish_reason = reason_value

                usage = None

                if chunk.usage_metadata:
                    metadata = chunk.usage_metadata

                    usage = TokenUsage(
                        prompt_tokens=getattr(
                            metadata,
                            "prompt_token_count",
                            None,
                        ),
                        completion_tokens=getattr(
                            metadata,
                            "candidates_token_count",
                            None,
                        ),
                        total_tokens=getattr(
                            metadata,
                            "total_token_count",
                            None,
                        ),
                        reasoning_tokens=getattr(
                            metadata,
                            "thoughts_token_count",
                            None,
                        ),
                    )

                text = chunk.text or ""

                if text or usage or finish_reason:
                    yield ProviderChunk(
                        text=text,
                        usage=usage,
                        finish_reason=finish_reason,
                    )
        except errors.APIError as exc:
            code = exc.code

            raise LLMError(
                provider=self.name,
                message="Gemini API request failed",
                status_code=code,
                retryable=(code in {408, 429} or 500 <= code < 600),
                fallback_allowed=(
                    code in {401, 403, 404, 408, 429} or 500 <= code < 600
                ),
            ) from exc

        except (TimeoutError, httpx.TransportError) as exc:
            raise LLMError(
                provider=self.name,
                message="Gemini connection failed",
                retryable=True,
            ) from exc

        finally:
            if response is not None:
                close = getattr(response, "aclose", None)

                if close is not None:
                    await close()

    async def close(self) -> None:
        await self.client.aclose()
