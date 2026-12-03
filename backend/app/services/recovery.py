import logging

from sqlalchemy import update

from app.db.session import AsyncSessionLocal
from app.models import Document, Message
from app.models.enums import (
    DocumentStatus,
    MessageRole,
    MessageStatus,
)


logger = logging.getLogger(__name__)


async def recover_interrupted_jobs() -> dict:

    async with AsyncSessionLocal.begin() as session:
        document_stmt = (
            update(Document)
            .where(
                Document.status.in_(
                    [
                        DocumentStatus.QUEUED,
                        DocumentStatus.PROCESSING,
                    ]
                )
            )
            .values(
                status=DocumentStatus.FAILED,
                error_reason=(
                    "Processing interrupted by application restart. "
                    "Delete and re-upload the document."
                ),
            )
            .returning(Document.id)
        )

        document_ids = (await session.scalars(document_stmt)).all()

        message_stmt = (
            update(Message)
            .where(
                Message.role == MessageRole.ASSISTANT,
                Message.status == MessageStatus.PENDING,
            )
            .values(
                status=MessageStatus.FAILED,
                metrics=Message.metrics.op("||")(
                    {
                        "error_type": "application_restart",
                        "recovered": True,
                    }
                ),
            )
            .returning(Message.id)
        )

        message_ids = (await session.scalars(message_stmt)).all()

    result = {
        "recovered_documents": len(document_ids),
        "recovered_messages": len(message_ids),
    }

    logger.info(
        "startup_recovery_completed documents=%s messages=%s",
        result["recovered_documents"],
        result["recovered_messages"],
    )

    return result
