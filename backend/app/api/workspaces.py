from fastapi import APIRouter, HTTPException, Response, status

from app.api.dependencies import (
    CurrentUser,
    DBSession,
    OwnedWorkspace,
)
from app.repositories import workspaces
from app.schemas.workspace import (
    WorkspaceCreate,
    WorkspaceResponse,
)

router = APIRouter(
    prefix="/workspaces",
    tags=["Workspaces"],
)


@router.post(
    "",
    response_model=WorkspaceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_workspace(
    data: WorkspaceCreate,
    current_user: CurrentUser,
    session: DBSession,
):
    async with session.begin():
        workspace = await workspaces.create_workspace(
            session,
            current_user.id,
            data.name,
        )

    return workspace


@router.get("", response_model=list[WorkspaceResponse])
async def list_workspaces(
    current_user: CurrentUser,
    session: DBSession,
):
    return await workspaces.list_workspaces(
        session,
        current_user.id,
    )


@router.get(
    "/{workspace_id}",
    response_model=WorkspaceResponse,
)
async def get_workspace(workspace: OwnedWorkspace):
    return workspace


@router.delete(
    "/{workspace_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_workspace(
    workspace: OwnedWorkspace,
    session: DBSession,
):

    locked_workspace = await workspaces.lock_workspace(
        session,
        workspace.id,
    )

    if locked_workspace is None:
        raise HTTPException(
            status_code=404,
            detail="Workspace not found",
        )

    if await workspaces.has_active_jobs(
        session,
        locked_workspace.id,
    ):
        raise HTTPException(
            status_code=409,
            detail=("Workspace has active document processing or answer generation"),
        )

    await workspaces.delete_workspace(
        session,
        locked_workspace,
    )

    await session.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
