from collections.abc import AsyncIterator

import httpx
from google import genai
from google.genai import errors, types

from app.core.config import settings
from app.services.llm.base import (
    GenerationRequest,
    LLMProvider,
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
    ) -> AsyncIterator[str]:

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

                for candidate in chunk.candidates or []:
                    reason = candidate.finish_reason

                    if reason and reason.value in {
                        "SAFETY",
                        "RECITATION",
                        "BLOCKLIST",
                        "PROHIBITED_CONTENT",
                        "SPII",
                    }:
                        raise LLMError(
                            provider=self.name,
                            message="Generation blocked",
                            fallback_allowed=False,
                        )

                if chunk.text:
                    yield chunk.text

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
