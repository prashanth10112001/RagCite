import logging
from time import perf_counter
from uuid import UUID

from sqlalchemy import update
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models import Document
from app.models.enums import DocumentStatus
from app.repositories import chunks, documents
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


async def ingest_document(
    document_id: UUID,
    extension: str,
    content: bytes,
) -> None:

    started = perf_counter()

    try:
        # Claim the queued job atomically.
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

        # CPU-bound parsing runs outside the event loop.
        document_chunks = await run_in_threadpool(
            extract_and_chunk,
            extension,
            content,
        )

        # External API calls happen outside DB transactions.
        embeddings = await embed_documents([chunk.content for chunk in document_chunks])

        # Persist all chunks atomically.
        async with AsyncSessionLocal.begin() as session:
            document = await documents.get_document(
                session,
                document_id,
            )

            if document is None:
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

    except Exception as exc:
        logger.exception(
            "ingestion_failed document_id=%s error_type=%s",
            document_id,
            type(exc).__name__,
        )

        async with AsyncSessionLocal.begin() as session:
            document = await documents.get_document(
                session,
                document_id,
            )

            if document is not None:
                document.status = DocumentStatus.FAILED

                document.error_reason = (
                    "Document processing failed. "
                    "Check file contents and embedding model."
                )
