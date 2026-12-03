from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Document, Workspace
from app.models.enums import DocumentStatus


async def get_document(
    session: AsyncSession,
    document_id: UUID,
) -> Document | None:
    return await session.get(Document, document_id)


async def get_document_by_hash(
    session: AsyncSession,
    workspace_id: UUID,
    file_hash: str,
) -> Document | None:

    stmt = select(Document).where(
        Document.workspace_id == workspace_id,
        Document.file_hash == file_hash,
    )

    return await session.scalar(stmt)


async def create_document(
    session: AsyncSession,
    workspace_id: UUID,
    filename: str,
    file_type: str,
    file_hash: str,
    file_size: int,
) -> Document:

    document = Document(
        workspace_id=workspace_id,
        filename=filename,
        file_type=file_type,
        file_hash=file_hash,
        file_size=file_size,
        status=DocumentStatus.QUEUED,
    )

    session.add(document)
    await session.flush()
    await session.refresh(document)

    return document


async def list_documents(
    session: AsyncSession,
    workspace_id: UUID,
) -> list[Document]:

    stmt = (
        select(Document)
        .where(Document.workspace_id == workspace_id)
        .order_by(Document.created_at.desc())
    )

    result = await session.scalars(stmt)

    return list(result.all())


async def get_owned_document(
    session: AsyncSession,
    document_id: UUID,
    user_id: UUID,
) -> Document | None:

    stmt = (
        select(Document)
        .join(Document.workspace)
        .where(
            Document.id == document_id,
            Workspace.user_id == user_id,
        )
    )

    return await session.scalar(stmt)


async def delete_document(
    session: AsyncSession,
    document: Document,
) -> None:

    await session.delete(document)
    await session.flush()
