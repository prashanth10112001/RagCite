from fastapi import (
    APIRouter,
    HTTPException,
    Response,
    status,
)

from app.api.dependencies import (
    DBSession,
    OwnedConversation,
    OwnedWorkspace,
)
from app.repositories import conversations
from app.schemas.chat import (
    ConversationDetail,
    ConversationResponse,
    MessageResponse,
)


router = APIRouter(
    tags=["Conversations"],
)


@router.get(
    "/workspaces/{workspace_id}/conversations",
    response_model=list[ConversationResponse],
)
async def list_workspace_conversations(
    workspace: OwnedWorkspace,
    session: DBSession,
):

    return await conversations.list_conversations(
        session=session,
        workspace_id=workspace.id,
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetail,
)
async def get_conversation(
    conversation: OwnedConversation,
    session: DBSession,
):

    messages = await conversations.list_messages(
        session=session,
        conversation_id=conversation.id,
    )

    return ConversationDetail(
        **ConversationResponse.model_validate(conversation).model_dump(),
        messages=[MessageResponse.model_validate(message) for message in messages],
    )


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_conversation(
    conversation: OwnedConversation,
    session: DBSession,
):

    locked_conversation = await conversations.get_workspace_conversation(
        session=session,
        workspace_id=conversation.workspace_id,
        conversation_id=conversation.id,
        for_update=True,
    )

    if locked_conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found",
        )

    pending = await conversations.has_pending_message(
        session,
        locked_conversation.id,
    )

    if pending:
        raise HTTPException(
            status_code=409,
            detail="Conversation is currently generating an answer",
        )

    await conversations.delete_conversation(
        session,
        locked_conversation,
    )

    await session.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
