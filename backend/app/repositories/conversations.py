from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Conversation,
    Message,
    Workspace,
)
from app.models.enums import (
    MessageRole,
    MessageStatus,
)


async def create_conversation(
    session: AsyncSession,
    workspace_id: UUID,
    title: str,
) -> Conversation:

    conversation = Conversation(
        workspace_id=workspace_id,
        title=title,
    )

    session.add(conversation)

    await session.flush()
    await session.refresh(conversation)

    return conversation


async def get_workspace_conversation(
    session: AsyncSession,
    workspace_id: UUID,
    conversation_id: UUID,
    for_update: bool = False,
) -> Conversation | None:

    stmt = select(Conversation).where(
        Conversation.id == conversation_id,
        Conversation.workspace_id == workspace_id,
    )

    if for_update:
        stmt = stmt.with_for_update()

    return await session.scalar(stmt)


async def get_owned_conversation(
    session: AsyncSession,
    conversation_id: UUID,
    user_id: UUID,
) -> Conversation | None:

    stmt = (
        select(Conversation)
        .join(
            Workspace,
            Conversation.workspace_id == Workspace.id,
        )
        .where(
            Conversation.id == conversation_id,
            Workspace.user_id == user_id,
        )
    )

    return await session.scalar(stmt)


async def list_conversations(
    session: AsyncSession,
    workspace_id: UUID,
) -> list[Conversation]:

    stmt = (
        select(Conversation)
        .where(
            Conversation.workspace_id == workspace_id,
        )
        .order_by(
            Conversation.updated_at.desc(),
            Conversation.id.desc(),
        )
    )

    result = await session.scalars(stmt)

    return list(result.all())


def message_role_order():
    return case(
        (Message.role == MessageRole.USER, 0),
        else_=1,
    )


async def get_recent_messages(
    session: AsyncSession,
    conversation_id: UUID,
    limit: int,
) -> list[Message]:

    stmt = (
        select(Message)
        .where(
            Message.conversation_id == conversation_id,
            Message.status == MessageStatus.COMPLETED,
        )
        .order_by(
            Message.created_at.desc(),
            message_role_order().desc(),
            Message.id.desc(),
        )
        .limit(limit)
    )

    result = await session.scalars(stmt)

    return list(reversed(result.all()))


async def list_messages(
    session: AsyncSession,
    conversation_id: UUID,
) -> list[Message]:

    stmt = (
        select(Message)
        .where(
            Message.conversation_id == conversation_id,
        )
        .order_by(
            Message.created_at.asc(),
            message_role_order().asc(),
            Message.id.asc(),
        )
    )

    result = await session.scalars(stmt)

    return list(result.all())


async def has_pending_message(
    session: AsyncSession,
    conversation_id: UUID,
) -> bool:

    stmt = (
        select(Message.id)
        .where(
            Message.conversation_id == conversation_id,
            Message.role == MessageRole.ASSISTANT,
            Message.status == MessageStatus.PENDING,
        )
        .limit(1)
    )

    return await session.scalar(stmt) is not None


async def create_message(
    session: AsyncSession,
    conversation_id: UUID,
    role: MessageRole,
    content: str,
    status: MessageStatus,
    sources: list[dict] | None = None,
    provider: str | None = None,
    model: str | None = None,
    fallback_used: bool = False,
    metrics: dict | None = None,
) -> Message:

    message = Message(
        conversation_id=conversation_id,
        role=role,
        content=content,
        status=status,
        sources=sources or [],
        provider=provider,
        model=model,
        fallback_used=fallback_used,
        metrics=metrics or {},
    )

    session.add(message)

    await session.flush()
    await session.refresh(message)

    return message


async def get_message(
    session: AsyncSession,
    message_id: UUID,
) -> Message | None:

    return await session.get(
        Message,
        message_id,
    )


async def finalize_message(
    session: AsyncSession,
    message_id: UUID,
    status: MessageStatus,
    content: str,
    sources: list[dict],
    provider: str | None,
    model: str | None,
    fallback_used: bool,
    metrics: dict,
) -> Message:

    stmt = select(Message).where(Message.id == message_id).with_for_update()

    message = await session.scalar(stmt)

    if message is None:
        raise LookupError("Message not found")

    if message.status != MessageStatus.PENDING:
        raise ValueError("Message is no longer pending")

    message.status = status
    message.content = content
    message.sources = sources
    message.provider = provider
    message.model = model
    message.fallback_used = fallback_used
    message.metrics = metrics

    await session.flush()
    await session.refresh(message)

    return message


async def touch_conversation(
    session: AsyncSession,
    conversation_id: UUID,
) -> None:

    conversation = await session.get(
        Conversation,
        conversation_id,
    )

    if conversation is not None:
        conversation.updated_at = datetime.now(timezone.utc)


async def delete_conversation(
    session: AsyncSession,
    conversation: Conversation,
) -> None:

    await session.delete(conversation)
    await session.flush()
