from uuid import UUID

from app.core.config import settings
from app.schemas.retrieval import SearchResult


def reciprocal_rank_fusion(
    semantic_results: list[SearchResult],
    keyword_results: list[SearchResult],
    top_k: int,
) -> list[SearchResult]:

    fused: dict[UUID, SearchResult] = {}

    for rank, result in enumerate(
        semantic_results,
        start=1,
    ):
        contribution = settings.vector_search_weight / (settings.rrf_k + rank)

        fused[result.chunk_id] = result.model_copy(
            update={
                "score": contribution,
                "vector_rank": rank,
            }
        )

    for rank, result in enumerate(
        keyword_results,
        start=1,
    ):
        contribution = settings.keyword_search_weight / (settings.rrf_k + rank)

        existing = fused.get(result.chunk_id)

        if existing is not None:
            existing.score += contribution
            existing.keyword_score = result.keyword_score
            existing.keyword_rank = rank

        else:
            fused[result.chunk_id] = result.model_copy(
                update={
                    "score": contribution,
                    "keyword_rank": rank,
                }
            )

    ranked_results = sorted(
        fused.values(),
        key=lambda item: (
            -item.score,
            str(item.chunk_id),
        ),
    )

    return ranked_results[:top_k]
