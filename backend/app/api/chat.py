from contextlib import aclosing

from anyio import CancelScope
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask

from app.api.dependencies import (
    DBSession,
    LLMManagerDep,
    OwnedWorkspace,
    limit_chat,
)
from app.core.config import settings
from app.models.enums import MessageStatus
from app.schemas.chat import ChatRequest
from app.services.rag import (
    persist_failed_answer,
    prepare_chat,
    stream_chat,
)
from app.utils.sse import with_heartbeat


router = APIRouter(tags=["Chat"])


@router.post(
    "/workspaces/{workspace_id}/chat",
    response_class=StreamingResponse,
    dependencies=[Depends(limit_chat)],
)
async def chat(
    data: ChatRequest,
    workspace: OwnedWorkspace,
    session: DBSession,
    manager: LLMManagerDep,
    request: Request,
):

    workspace_id = workspace.id

    await session.commit()

    limiter = request.app.state.chat_limiter

    if not await limiter.try_acquire():
        raise HTTPException(
            status_code=503,
            detail="Chat service is busy",
            headers={
                "Retry-After": "10",
            },
        )

    try:
        prepared = await prepare_chat(
            workspace_id=workspace_id,
            data=data,
        )

    except BaseException:
        with CancelScope(shield=True):
            await limiter.release()

        raise

    released = False

    async def release_capacity():

        nonlocal released

        if not released:
            released = True
            await limiter.release()

    async def generate():

        try:
            stream = with_heartbeat(
                stream_chat(
                    workspace_id=workspace_id,
                    prepared=prepared,
                    question=data.question,
                    manager=manager,
                ),
                interval=settings.sse_heartbeat_seconds,
            )

            async with aclosing(stream):
                async for event in stream:
                    yield event

        finally:
            with CancelScope(shield=True):
                await release_capacity()

    async def response_cleanup():

        with CancelScope(shield=True):
            await release_capacity()

            # Covers responses that end before the
            # streaming generator begins or completes.
            await cleanup_pending_chat(prepared)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store, no-transform",
            "X-Accel-Buffering": "no",
        },
        background=BackgroundTask(response_cleanup),
    )


async def cleanup_pending_chat(prepared):

    from app.db.session import AsyncSessionLocal
    from app.repositories import conversations

    async with AsyncSessionLocal() as session:
        message = await conversations.get_message(
            session,
            prepared.assistant_message_id,
        )

        if message is None or message.status != MessageStatus.PENDING:
            return

    await persist_failed_answer(
        prepared=prepared,
        provider=None,
        model=None,
        fallback_used=False,
        metrics={
            "error_type": "stream_terminated",
        },
        status=MessageStatus.CANCELLED,
    )
