import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import aclosing
from dataclasses import asdict, dataclass
from time import perf_counter
from uuid import UUID

from anyio import CancelScope
from fastapi import HTTPException

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models import Message
from app.models.enums import (
    MessageRole,
    MessageStatus,
)
from app.repositories import conversations, workspaces
from app.schemas.chat import (
    ChatRequest,
    Citation,
)
from app.services.citations import validate_citations
from app.services.guardrails import detect_prompt_injection
from app.services.llm.base import ChatMessage
from app.services.llm.manager import LLMManager
from app.services.prompts import (
    PROMPT_VERSION,
    REFUSAL_MESSAGE,
    build_generation_request,
    build_rewrite_request,
    build_sources,
)
from app.services.retrieval import retrieve
from app.utils.sse import sse_event

logger = logging.getLogger(__name__)


@dataclass
class PreparedChat:
    conversation_id: UUID
    user_message_id: UUID
    assistant_message_id: UUID
    history: list[ChatMessage]


def elapsed_ms(started: float) -> float:

    return round(
        (perf_counter() - started) * 1000,
        2,
    )


def build_history(
    messages: list[Message],
) -> list[ChatMessage]:

    history = []
    total_chars = 0

    for message in reversed(messages):
        if message.status != MessageStatus.COMPLETED:
            continue

        if message.role == MessageRole.USER:
            role = "user"

        elif message.role == MessageRole.ASSISTANT:
            role = "assistant"

        else:
            continue

        if not message.content.strip():
            continue

        if total_chars + len(message.content) > settings.rag_history_max_chars:
            break

        history.append(
            ChatMessage(
                role=role,
                content=message.content,
            )
        )

        total_chars += len(message.content)

    history.reverse()

    # Avoid beginning the history with an assistant
    # message from a truncated conversation.
    while history and history[0].role == "assistant":
        history.pop(0)

    # Merge consecutive messages with the same role.
    # This can happen after an interrupted generation.
    normalized = []

    for message in history:
        if normalized and normalized[-1].role == message.role:
            previous = normalized[-1]

            normalized[-1] = ChatMessage(
                role=message.role,
                content=(previous.content + "\n" + message.content),
            )

        else:
            normalized.append(message)

    return normalized


async def prepare_chat(
    workspace_id: UUID,
    data: ChatRequest,
) -> PreparedChat:

    async with AsyncSessionLocal.begin() as session:
        locked_workspace = await workspaces.lock_workspace(
            session,
            workspace_id,
        )

        if locked_workspace is None:
            raise HTTPException(
                status_code=404,
                detail="Workspace not found",
            )
        if data.conversation_id is None:
            conversation = await conversations.create_conversation(
                session=session,
                workspace_id=workspace_id,
                title=data.question[:100],
            )

            history = []

        else:
            conversation = await conversations.get_workspace_conversation(
                session=session,
                workspace_id=workspace_id,
                conversation_id=data.conversation_id,
                for_update=True,
            )

            if conversation is None:
                raise HTTPException(
                    status_code=404,
                    detail="Conversation not found",
                )

            pending = await conversations.has_pending_message(
                session,
                conversation.id,
            )

            if pending:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "An answer is already being generated in this conversation."
                    ),
                )

            previous_messages = await conversations.get_recent_messages(
                session=session,
                conversation_id=conversation.id,
                limit=settings.rag_history_max_messages,
            )

            history = build_history(previous_messages)

        user_message = await conversations.create_message(
            session=session,
            conversation_id=conversation.id,
            role=MessageRole.USER,
            content=data.question,
            status=MessageStatus.COMPLETED,
        )

        assistant_message = await conversations.create_message(
            session=session,
            conversation_id=conversation.id,
            role=MessageRole.ASSISTANT,
            content="",
            status=MessageStatus.PENDING,
        )

        await conversations.touch_conversation(
            session,
            conversation.id,
        )

        prepared = PreparedChat(
            conversation_id=conversation.id,
            user_message_id=user_message.id,
            assistant_message_id=assistant_message.id,
            history=history,
        )

    return prepared


async def rewrite_query(
    question: str,
    history: list[ChatMessage],
    manager: LLMManager,
) -> str:

    if not history or not settings.rag_query_rewrite_enabled:
        return question

    try:
        request = build_rewrite_request(
            question,
            history,
        )

        async with asyncio.timeout(settings.rag_query_rewrite_timeout_seconds):
            async with aclosing(manager.stream(request)) as stream:
                parts = []

                async for chunk in stream:
                    parts.append(chunk.text)

        rewritten = "".join(parts).strip()

        if rewritten:
            return rewritten[: settings.max_query_length]

    # Query rewriting is optional; failures fall back to the original query.
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "query_rewrite_failed error_type=%s",
            type(exc).__name__,
        )

    return question


async def persist_completed_answer(
    prepared: PreparedChat,
    answer: str,
    sources: list[Citation],
    provider: str | None,
    model: str | None,
    fallback_used: bool,
    metrics: dict,
) -> None:

    async with AsyncSessionLocal.begin() as session:
        await conversations.finalize_message(
            session=session,
            message_id=prepared.assistant_message_id,
            status=MessageStatus.COMPLETED,
            content=answer,
            sources=[source.model_dump(mode="json") for source in sources],
            provider=provider,
            model=model,
            fallback_used=fallback_used,
            metrics=metrics,
        )

        await conversations.touch_conversation(
            session,
            prepared.conversation_id,
        )


async def persist_failed_answer(
    prepared: PreparedChat,
    provider: str | None,
    model: str | None,
    fallback_used: bool,
    metrics: dict,
    status: MessageStatus = MessageStatus.FAILED,
) -> None:

    try:
        async with AsyncSessionLocal.begin() as session:
            await conversations.finalize_message(
                session=session,
                message_id=prepared.assistant_message_id,
                status=status,
                content="",
                sources=[],
                provider=provider,
                model=model,
                fallback_used=fallback_used,
                metrics=metrics,
            )

            await conversations.touch_conversation(
                session,
                prepared.conversation_id,
            )

    # Best-effort persistence must not mask the original generation failure.
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "message_failure_persistence_failed message_id=%s error_type=%s",
            prepared.assistant_message_id,
            type(exc).__name__,
        )


async def stream_chat(
    workspace_id: UUID,
    prepared: PreparedChat,
    question: str,
    manager: LLMManager,
) -> AsyncIterator[str]:

    finalized = False

    started = perf_counter()

    provider = None
    model = None
    fallback_used = False

    sources = []
    answer_parts = []

    generation_started = None

    metrics = {
        "prompt_version": PROMPT_VERSION,
        "rewrite_ms": 0.0,
        "retrieval_ms": 0.0,
        "generation_ms": 0.0,
        "ttft_ms": None,
        "total_ms": 0.0,
        "top_similarity": None,
        "context_top_similarity": None,
        "retrieved_chunks": 0,
        "context_chunks": 0,
        "citation_count": 0,
        "citation_valid": None,
        "invalid_citations": [],
        "refused": False,
        "question_injection_flags": [],
        "source_injection_count": 0,
        "token_usage": None,
        "finish_reason": None,
        "retrieval_mode": "hybrid",
        "retrieval_top_k": settings.retrieval_top_k,
        "rrf_k": settings.rrf_k,
        "vector_search_weight": settings.vector_search_weight,
        "keyword_search_weight": settings.keyword_search_weight,
        "keyword_relaxed_search_enabled": (settings.keyword_relaxed_search_enabled),
        "keyword_rank_normalization": (settings.keyword_rank_normalization),
        "min_similarity": settings.rag_min_similarity,
        "refusal_reason": None,
    }

    try:
        # 1. Send conversation and message identifiers.
        yield sse_event(
            "meta",
            conversation_id=str(prepared.conversation_id),
            user_message_id=str(prepared.user_message_id),
            assistant_message_id=str(prepared.assistant_message_id),
            status=MessageStatus.PENDING.value,
        )

        if settings.prompt_injection_detection_enabled:
            metrics["question_injection_flags"] = detect_prompt_injection(question)

            if metrics["question_injection_flags"]:
                logger.warning(
                    "prompt_injection_suspected conversation_id=%s flags=%s",
                    prepared.conversation_id,
                    metrics["question_injection_flags"],
                )

        # 2. Rewrite follow-up questions.
        rewrite_started = perf_counter()

        search_query = await rewrite_query(
            question=question,
            history=prepared.history,
            manager=manager,
        )

        metrics["rewrite_ms"] = elapsed_ms(rewrite_started)

        # 3. Retrieve relevant chunks.
        retrieval_started = perf_counter()

        retrieval = await retrieve(
            workspace_id=workspace_id,
            query=search_query,
            mode="hybrid",
            top_k=settings.retrieval_top_k,
        )

        metrics["retrieval_ms"] = elapsed_ms(retrieval_started)

        metrics["retrieved_chunks"] = retrieval.result_count

        metrics["top_similarity"] = retrieval.top_vector_similarity

        # 4. Build bounded document context.
        sources = build_sources(retrieval.results)

        if settings.prompt_injection_detection_enabled:
            metrics["source_injection_count"] = sum(
                bool(detect_prompt_injection(source.content)) for source in sources
            )

            if metrics["source_injection_count"]:
                logger.warning(
                    "source_injection_suspected conversation_id=%s source_count=%s",
                    prepared.conversation_id,
                    metrics["source_injection_count"],
                )

        metrics["context_chunks"] = len(sources)

        context_similarity = max(
            (
                source.vector_score
                for source in sources
                if source.vector_score is not None
            ),
            default=None,
        )

        metrics["context_top_similarity"] = context_similarity

        sufficient_evidence = (
            bool(sources)
            and context_similarity is not None
            and context_similarity >= settings.rag_min_similarity
        )

        # 5. Refuse without answer generation when
        # retrieved evidence is insufficient.
        if not sufficient_evidence:
            metrics["refusal_reason"] = "insufficient_retrieved_evidence"

            answer_parts.append(REFUSAL_MESSAGE)

            sources = []

            metrics["ttft_ms"] = elapsed_ms(started)

            yield sse_event(
                "token",
                text=REFUSAL_MESSAGE,
            )

        else:
            # 6. Construct grounded generation request.
            request = build_generation_request(
                question=question,
                history=prepared.history,
                sources=sources,
            )

            generation_started = perf_counter()

            deadline = generation_started + settings.rag_max_generation_seconds

            # 7. Stream answer from Gemini/Groq.
            async with aclosing(manager.stream(request)) as stream:
                while True:
                    remaining = deadline - perf_counter()

                    if remaining <= 0:
                        raise TimeoutError("Generation deadline exceeded")

                    try:
                        chunk = await asyncio.wait_for(
                            anext(stream),
                            timeout=remaining,
                        )

                    except StopAsyncIteration:
                        break

                    provider = chunk.provider
                    model = chunk.model

                    fallback_used = provider != settings.llm_primary_provider

                    if chunk.usage is not None:
                        metrics["token_usage"] = asdict(chunk.usage)

                    if chunk.finish_reason:
                        metrics["finish_reason"] = chunk.finish_reason

                    if not chunk.text:
                        continue

                    if metrics["ttft_ms"] is None:
                        metrics["ttft_ms"] = elapsed_ms(started)

                    answer_parts.append(chunk.text)

                    yield sse_event(
                        "token",
                        text=chunk.text,
                    )

            metrics["generation_ms"] = elapsed_ms(generation_started)

        # 8. Validate final answer and citations.
        raw_answer = "".join(answer_parts)

        validation = validate_citations(
            raw_answer,
            sources,
        )

        metrics["citation_count"] = len(validation.sources)

        metrics["citation_valid"] = validation.citation_valid

        metrics["invalid_citations"] = sorted(validation.invalid_citations)

        metrics["refused"] = validation.refused

        if validation.refused and metrics["refusal_reason"] is None:
            if raw_answer.strip() == REFUSAL_MESSAGE:
                metrics["refusal_reason"] = "model_refusal"

            elif not validation.valid_citations:
                metrics["refusal_reason"] = "missing_valid_citations"

            else:
                metrics["refusal_reason"] = "citation_validation"

        metrics["total_ms"] = elapsed_ms(started)

        # 9. Persist completed assistant response.
        await persist_completed_answer(
            prepared=prepared,
            answer=validation.answer,
            sources=validation.sources,
            provider=provider,
            model=model,
            fallback_used=fallback_used,
            metrics=metrics,
        )

        finalized = True

        # 10. Correct provisional streamed text.
        if validation.answer != raw_answer:
            yield sse_event(
                "replace",
                text=validation.answer,
            )

        # 11. Send validated sources.
        yield sse_event(
            "sources",
            sources=[source.model_dump(mode="json") for source in validation.sources],
        )

        logger.info(
            "rag_completed conversation_id=%s "
            "message_id=%s provider=%s model=%s "
            "fallback_used=%s metrics=%s",
            prepared.conversation_id,
            prepared.assistant_message_id,
            provider,
            model,
            fallback_used,
            metrics,
        )

        # 12. Send successful completion event.
        yield sse_event(
            "done",
            conversation_id=str(prepared.conversation_id),
            message_id=str(prepared.assistant_message_id),
            status=MessageStatus.COMPLETED.value,
            provider=provider,
            model=model,
            fallback_used=fallback_used,
            refused=validation.refused,
            citation_valid=validation.citation_valid,
            metrics=metrics,
        )

    except (asyncio.CancelledError, GeneratorExit):
        metrics["total_ms"] = elapsed_ms(started)

        if generation_started is not None:
            metrics["generation_ms"] = elapsed_ms(generation_started)

        metrics["error_type"] = "client_disconnected"

        logger.warning(
            "rag_cancelled conversation_id=%s message_id=%s",
            prepared.conversation_id,
            prepared.assistant_message_id,
        )

        if not finalized:
            with CancelScope(shield=True):
                await persist_failed_answer(
                    prepared=prepared,
                    provider=provider,
                    model=model,
                    fallback_used=fallback_used,
                    metrics=metrics,
                    status=MessageStatus.CANCELLED,
                )

        raise
    # Convert unexpected generation failures into controlled SSE errors.
    except Exception as exc:  # noqa: BLE001
        metrics["total_ms"] = elapsed_ms(started)

        if generation_started is not None:
            metrics["generation_ms"] = elapsed_ms(generation_started)

        metrics["error_type"] = type(exc).__name__

        logger.error(
            "rag_failed conversation_id=%s message_id=%s error_type=%s",
            prepared.conversation_id,
            prepared.assistant_message_id,
            type(exc).__name__,
        )

        if not finalized:
            await persist_failed_answer(
                prepared=prepared,
                provider=provider,
                model=model,
                fallback_used=fallback_used,
                metrics=metrics,
            )

        yield sse_event(
            "error",
            conversation_id=str(prepared.conversation_id),
            message_id=str(prepared.assistant_message_id),
            message="Unable to complete the answer. Please try again.",
        )
