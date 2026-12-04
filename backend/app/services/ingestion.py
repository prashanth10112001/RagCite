import asyncio
import logging
from time import perf_counter
from uuid import UUID

from anyio import CancelScope
from sqlalchemy import select, update
from starlette.concurrency import run_in_threadpool

from app.core.concurrency import ConcurrencyLimiter
from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models import Document
from app.models.enums import DocumentStatus
from app.repositories import chunks
from app.services.chunking import create_chunks
from app.services.embeddings import embed_documents
from app.services.loaders.factory import get_loader

logger = logging.getLogger(__name__)


def extract_and_chunk(extension: str, content: bytes):
    loader = get_loader(extension)
    sections = loader.load(content)

    if not sections:
        raise ValueError("No extractable text found")

    total_chars = sum(len(section.text) for section in sections)

    if total_chars > settings.max_extracted_chars:
        raise ValueError("Extracted text exceeds limit")

    result = create_chunks(sections)

    if not result:
        raise ValueError("No valid chunks generated")

    return result


async def ingest_with_capacity(
    document_id: UUID,
    extension: str,
    content: bytes,
    limiter: ConcurrencyLimiter,
) -> None:

    try:
        await ingest_document(
            document_id,
            extension,
            content,
        )

    finally:
        with CancelScope(shield=True):
            await limiter.release()


async def mark_ingestion_failed(
    document_id: UUID,
    reason: str,
) -> None:

    try:
        async with AsyncSessionLocal.begin() as session:
            stmt = (
                update(Document)
                .where(
                    Document.id == document_id,
                    Document.status.in_(
                        [
                            DocumentStatus.QUEUED,
                            DocumentStatus.PROCESSING,
                        ]
                    ),
                )
                .values(
                    status=DocumentStatus.FAILED,
                    error_reason=reason,
                )
            )

            await session.execute(stmt)

    # Best-effort failure persistence must not mask the original error.
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "ingestion_failure_persistence_failed document_id=%s error_type=%s",
            document_id,
            type(exc).__name__,
        )


async def ingest_document(
    document_id: UUID,
    extension: str,
    content: bytes,
) -> None:

    started = perf_counter()

    try:
        async with AsyncSessionLocal.begin() as session:
            stmt = (
                update(Document)
                .where(
                    Document.id == document_id,
                    Document.status == DocumentStatus.QUEUED,
                )
                .values(
                    status=DocumentStatus.PROCESSING,
                    error_reason=None,
                )
                .returning(Document.id)
            )

            claimed_id = await session.scalar(stmt)

        if claimed_id is None:
            return

        document_chunks = await run_in_threadpool(
            extract_and_chunk,
            extension,
            content,
        )

        embeddings = await embed_documents([chunk.content for chunk in document_chunks])

        async with AsyncSessionLocal.begin() as session:
            stmt = select(Document).where(Document.id == document_id).with_for_update()

            document = await session.scalar(stmt)

            if document is None or document.status != DocumentStatus.PROCESSING:
                return

            await chunks.replace_document_chunks(
                session,
                document_id,
                document_chunks,
                embeddings,
            )

            document.status = DocumentStatus.READY

            document.chunk_count = len(document_chunks)

            document.error_reason = None

        logger.info(
            "document_ingested document_id=%s chunks=%s duration_ms=%s",
            document_id,
            len(document_chunks),
            round((perf_counter() - started) * 1000),
        )

    except asyncio.CancelledError:
        with CancelScope(shield=True):
            await mark_ingestion_failed(
                document_id,
                "Document processing interrupted",
            )

        raise

    # Handle unexpected ingestion failures and persist the failed state.
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "ingestion_failed document_id=%s error_type=%s",
            document_id,
            type(exc).__name__,
        )

        await mark_ingestion_failed(
            document_id,
            ("Document processing failed. Check file contents and embedding model."),
        )
