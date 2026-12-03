from uuid import UUID

from sqlalchemy import func, literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Chunk, Document
from app.models.enums import DocumentStatus
from app.schemas.retrieval import SearchResult


def base_search_statement():
    return select(
        Chunk.id.label("chunk_id"),
        Chunk.document_id,
        Document.filename,
        Chunk.chunk_index,
        Chunk.content,
        Chunk.source_metadata,
    ).join(
        Document,
        Chunk.document_id == Document.id,
    )


async def semantic_search(
    session: AsyncSession,
    workspace_id: UUID,
    query_embedding: list[float],
    limit: int,
) -> list[SearchResult]:

    distance = Chunk.embedding.cosine_distance(query_embedding)

    stmt = (
        base_search_statement()
        .add_columns(distance.label("distance"))
        .where(
            Document.workspace_id == workspace_id,
            Document.status == DocumentStatus.READY,
            Chunk.embedding.is_not(None),
        )
        .order_by(distance.asc())
        .limit(limit)
    )

    result = await session.execute(stmt)

    rows = result.mappings().all()

    results = []

    for rank, row in enumerate(rows, start=1):
        similarity = 1.0 - float(row["distance"])

        results.append(
            SearchResult(
                chunk_id=row["chunk_id"],
                document_id=row["document_id"],
                filename=row["filename"],
                chunk_index=row["chunk_index"],
                content=row["content"],
                source_metadata=row["source_metadata"],
                score=similarity,
                vector_score=similarity,
                vector_rank=rank,
            )
        )

    return results


async def keyword_search(
    session: AsyncSession,
    workspace_id: UUID,
    query: str,
    limit: int,
) -> list[SearchResult]:

    ts_query = func.websearch_to_tsquery(
        literal_column("'english'::regconfig"),
        query,
    )

    rank_score = func.ts_rank_cd(
        Chunk.search_vector,
        ts_query,
    )

    stmt = (
        base_search_statement()
        .add_columns(rank_score.label("rank_score"))
        .where(
            Document.workspace_id == workspace_id,
            Document.status == DocumentStatus.READY,
            Chunk.search_vector.bool_op("@@")(ts_query),
        )
        .order_by(
            rank_score.desc(),
            Chunk.id.asc(),
        )
        .limit(limit)
    )

    result = await session.execute(stmt)

    rows = result.mappings().all()

    results = []

    for rank, row in enumerate(rows, start=1):
        score = float(row["rank_score"])

        results.append(
            SearchResult(
                chunk_id=row["chunk_id"],
                document_id=row["document_id"],
                filename=row["filename"],
                chunk_index=row["chunk_index"],
                content=row["content"],
                source_metadata=row["source_metadata"],
                score=score,
                keyword_score=score,
                keyword_rank=rank,
            )
        )

    return results
