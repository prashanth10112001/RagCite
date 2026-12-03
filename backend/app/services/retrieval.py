import logging
from time import perf_counter
from uuid import UUID

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.repositories import retrieval as repository
from app.schemas.retrieval import (
    SearchMode,
    SearchResponse,
    SearchResult,
)
from app.services.embeddings import embed_query
from app.services.ranking import reciprocal_rank_fusion


logger = logging.getLogger(__name__)


async def retrieve(
    workspace_id: UUID,
    query: str,
    mode: SearchMode = "hybrid",
    top_k: int = settings.retrieval_top_k,
) -> SearchResponse:

    started = perf_counter()

    semantic_results: list[SearchResult] = []
    keyword_results: list[SearchResult] = []

    query_embedding = None

    # Generate embeddings before opening a database session.
    if mode in {"semantic", "hybrid"}:
        query_embedding = await embed_query(query)

    async with AsyncSessionLocal() as session:
        if query_embedding is not None:
            semantic_results = await repository.semantic_search(
                session=session,
                workspace_id=workspace_id,
                query_embedding=query_embedding,
                limit=max(
                    settings.vector_search_top_k,
                    top_k,
                ),
            )

        if mode in {"keyword", "hybrid"}:
            keyword_results = await repository.keyword_search(
                session=session,
                workspace_id=workspace_id,
                query=query,
                limit=max(
                    settings.keyword_search_top_k,
                    top_k,
                ),
            )

    if mode == "semantic":
        results = semantic_results[:top_k]

    elif mode == "keyword":
        results = keyword_results[:top_k]

    else:
        results = reciprocal_rank_fusion(
            semantic_results=semantic_results,
            keyword_results=keyword_results,
            top_k=top_k,
        )

    duration_ms = round(
        (perf_counter() - started) * 1000,
        2,
    )

    top_vector_similarity = max(
        (
            result.vector_score
            for result in semantic_results
            if result.vector_score is not None
        ),
        default=None,
    )

    logger.info(
        "retrieval_completed workspace_id=%s mode=%s "
        "semantic_candidates=%s keyword_candidates=%s "
        "results=%s duration_ms=%s",
        workspace_id,
        mode,
        len(semantic_results),
        len(keyword_results),
        len(results),
        duration_ms,
    )

    return SearchResponse(
        query=query,
        mode=mode,
        result_count=len(results),
        duration_ms=duration_ms,
        top_vector_similarity=top_vector_similarity,
        results=results,
    )
