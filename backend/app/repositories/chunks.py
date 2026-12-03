from uuid import UUID

from sqlalchemy import delete, func, literal_column
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Chunk
from app.services.chunking import TextChunk


async def replace_document_chunks(
    session: AsyncSession,
    document_id: UUID,
    chunks: list[TextChunk],
    embeddings: list[list[float]],
) -> None:

    if len(chunks) != len(embeddings):
        raise ValueError("Chunk and embedding count mismatch")

    await session.execute(delete(Chunk).where(Chunk.document_id == document_id))

    records = []

    for chunk, embedding in zip(chunks, embeddings, strict=True):
        records.append(
            Chunk(
                document_id=document_id,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                source_metadata=chunk.source_metadata,
                embedding=embedding,
                search_vector=func.to_tsvector(
                    literal_column("'english'::regconfig"),
                    chunk.content,
                ),
            )
        )

    session.add_all(records)
    await session.flush()
