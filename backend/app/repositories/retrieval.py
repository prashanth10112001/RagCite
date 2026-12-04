import re

from app.core.config import settings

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


QUERY_FILLER_WORDS = frozenset(
    {
        "what",
        "which",
        "who",
        "where",
        "when",
        "why",
        "how",
        "does",
        "do",
        "did",
        "is",
        "are",
        "was",
        "were",
        "the",
        "a",
        "an",
        "of",
        "for",
        "to",
        "in",
        "on",
        "and",
        "or",
        "with",
        "it",
        "its",
        "according",
        "uploaded",
        "document",
        "documents",
        "please",
        "explain",
        "describe",
        "tell",
        "me",
    }
)


def build_relaxed_query(query: str) -> str:

    words = re.findall(
        r"[^\W_]+",
        query.casefold(),
    )

    terms = [word for word in words if word not in QUERY_FILLER_WORDS]

    unique_terms = list(dict.fromkeys(terms))[:20]

    return " OR ".join(unique_terms)


async def execute_keyword_search(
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
        settings.keyword_rank_normalization,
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

    for rank, row in enumerate(
        rows,
        start=1,
    ):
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


async def keyword_search(
    session: AsyncSession,
    workspace_id: UUID,
    query: str,
    limit: int,
) -> list[SearchResult]:

    strict_results = await execute_keyword_search(
        session=session,
        workspace_id=workspace_id,
        query=query,
        limit=limit,
    )

    if not settings.keyword_relaxed_search_enabled or len(strict_results) >= limit:
        return strict_results

    relaxed_query = build_relaxed_query(query)

    if not relaxed_query:
        return strict_results

    # Preserve explicit phrase, exclusion and Boolean
    # search intent rather than broadening those queries.
    if (
        '"' in query
        or re.search(r"(^|\s)-\S", query)
        or re.search(r"\bOR\b", query, re.IGNORECASE)
    ):
        return strict_results

    relaxed_results = await execute_keyword_search(
        session=session,
        workspace_id=workspace_id,
        query=relaxed_query,
        limit=limit,
    )

    combined = list(strict_results)

    seen = {result.chunk_id for result in strict_results}

    for result in relaxed_results:
        if result.chunk_id in seen:
            continue

        combined.append(result)
        seen.add(result.chunk_id)

        if len(combined) >= limit:
            break

    return [
        result.model_copy(update={"keyword_rank": rank})
        for rank, result in enumerate(
            combined[:limit],
            start=1,
        )
    ]
