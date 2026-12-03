from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.dependencies import (
    DBSession,
    LLMManagerDep,
    OwnedWorkspace,
)
from app.schemas.chat import ChatRequest
from app.services.rag import (
    prepare_chat,
    stream_chat,
)


router = APIRouter(
    tags=["Chat"],
)


@router.post(
    "/workspaces/{workspace_id}/chat",
    response_class=StreamingResponse,
)
async def chat(
    data: ChatRequest,
    workspace: OwnedWorkspace,
    session: DBSession,
    manager: LLMManagerDep,
):

    workspace_id = workspace.id

    # Release the connection used during
    # workspace ownership validation.
    await session.commit()

    prepared = await prepare_chat(
        workspace_id=workspace_id,
        data=data,
    )

    return StreamingResponse(
        stream_chat(
            workspace_id=workspace_id,
            prepared=prepared,
            question=data.question,
            manager=manager,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )
