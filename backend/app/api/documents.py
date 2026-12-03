from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    File,
    HTTPException,
    Response,
    UploadFile,
    status,
    Depends,
    Request,
)
from anyio import CancelScope
from sqlalchemy.exc import IntegrityError

from app.api.dependencies import DBSession, OwnedDocument, OwnedWorkspace, limit_upload
from app.models.enums import DocumentStatus
from app.repositories import documents, workspaces
from app.schemas.document import (
    DocumentResponse,
    DocumentUploadResponse,
)
from app.services.file_validation import validate_upload
from app.services.ingestion import ingest_document, ingest_with_capacity

router = APIRouter(tags=["Documents"])


@router.post(
    "/workspaces/{workspace_id}/documents",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(limit_upload)],
)
async def upload_document(
    workspace: OwnedWorkspace,
    session: DBSession,
    background_tasks: BackgroundTasks,
    file: Annotated[UploadFile, File()],
    request: Request,
):

    workspace_id = workspace.id

    await session.commit()

    limiter = request.app.state.ingestion_limiter

    if not await limiter.try_acquire():
        await file.close()

        raise HTTPException(
            status_code=503,
            detail=("Document processing is busy. Please try again later."),
            headers={
                "Retry-After": "30",
            },
        )

    handed_off = False

    try:
        try:
            (
                filename,
                extension,
                content,
                file_hash,
            ) = await validate_upload(file)

        finally:
            await file.close()

        locked_workspace = await workspaces.lock_workspace(
            session,
            workspace_id,
        )

        if locked_workspace is None:
            raise HTTPException(
                status_code=404,
                detail="Workspace not found",
            )

        existing = await documents.get_document_by_hash(
            session,
            workspace_id,
            file_hash,
        )

        if existing is not None:
            response = DocumentUploadResponse(
                document_id=existing.id,
                filename=existing.filename,
                status=existing.status,
                duplicate=True,
            )

            await session.commit()

            return response

        try:
            document = await documents.create_document(
                session=session,
                workspace_id=workspace_id,
                filename=filename,
                file_type=extension.lstrip("."),
                file_hash=file_hash,
                file_size=len(content),
            )

            await session.commit()

        except IntegrityError as exc:
            await session.rollback()

            if (
                getattr(
                    exc.orig,
                    "sqlstate",
                    None,
                )
                != "23505"
            ):
                raise

            existing = await documents.get_document_by_hash(
                session,
                workspace_id,
                file_hash,
            )

            if existing is None:
                raise

            return DocumentUploadResponse(
                document_id=existing.id,
                filename=existing.filename,
                status=existing.status,
                duplicate=True,
            )

        response = DocumentUploadResponse(
            document_id=document.id,
            filename=document.filename,
            status=document.status,
        )

        background_tasks.add_task(
            ingest_with_capacity,
            document.id,
            extension,
            content,
            limiter,
        )

        handed_off = True

        return response

    finally:
        if not handed_off:
            with CancelScope(shield=True):
                await limiter.release()


@router.get(
    "/workspaces/{workspace_id}/documents",
    response_model=list[DocumentResponse],
)
async def list_workspace_documents(
    workspace: OwnedWorkspace,
    session: DBSession,
):
    return await documents.list_documents(
        session,
        workspace.id,
    )


@router.get(
    "/documents/{document_id}/status",
    response_model=DocumentResponse,
)
async def get_document_status(
    document: OwnedDocument,
):
    return document


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_document(
    document: OwnedDocument,
    session: DBSession,
):
    if document.status in {
        DocumentStatus.QUEUED,
        DocumentStatus.PROCESSING,
    }:
        raise HTTPException(
            status_code=409,
            detail="Document is currently processing",
        )

    await documents.delete_document(
        session,
        document,
    )

    await session.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
