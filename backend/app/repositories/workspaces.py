from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Workspace


async def create_workspace(
    session: AsyncSession,
    user_id: UUID,
    name: str,
) -> Workspace:
    workspace = Workspace(
        user_id=user_id,
        name=name,
    )

    session.add(workspace)
    await session.flush()
    await session.refresh(workspace)

    return workspace


async def list_workspaces(
    session: AsyncSession,
    user_id: UUID,
) -> list[Workspace]:
    stmt = (
        select(Workspace)
        .where(Workspace.user_id == user_id)
        .order_by(Workspace.created_at.desc())
    )

    result = await session.scalars(stmt)

    return list(result.all())


async def get_owned_workspace(
    session: AsyncSession,
    workspace_id: UUID,
    user_id: UUID,
) -> Workspace | None:
    stmt = select(Workspace).where(
        Workspace.id == workspace_id,
        Workspace.user_id == user_id,
    )

    return await session.scalar(stmt)


async def delete_workspace(
    session: AsyncSession,
    workspace: Workspace,
) -> None:
    await session.delete(workspace)
    await session.flush()
