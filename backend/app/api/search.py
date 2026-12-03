from fastapi import APIRouter, Depends

from app.api.dependencies import (
    DBSession,
    limit_search,
    OwnedWorkspace,
)
from app.schemas.retrieval import (
    SearchRequest,
    SearchResponse,
)
from app.services.retrieval import retrieve


router = APIRouter(tags=["Search"])


@router.post(
    "/workspaces/{workspace_id}/search",
    response_model=SearchResponse,
    dependencies=[Depends(limit_search)],
)
async def search_workspace(
    data: SearchRequest,
    workspace: OwnedWorkspace,
    session: DBSession,
):

    workspace_id = workspace.id

    # Release the connection used by the ownership check.
    await session.commit()

    return await retrieve(
        workspace_id=workspace_id,
        query=data.query,
        mode=data.mode,
        top_k=data.top_k,
    )
